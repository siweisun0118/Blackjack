"""Perform simulations to calculate correct actions for each hand."""
import copy
import csv
import multiprocessing
import os
from pprint import pprint
import random
import shutil
import sys
import time
from typing import Tuple

import pandas as pd

from shared.blackjack_classes import ActionExpectations, Card, Shoe, Hand
from shared.blackjack_enums import ACTION_TO_STRING, CALCULATIONS_DIRECTORY, \
    COUNTS, HANDS_TO_SIMULATE, \
    NEGATIVE_COUNTS, NUM_DECKS, ORDERED_RANKS, POSITIVE_COUNTS, \
    TABLE_TYPE_TO_HAND_TOTAL, TARGET_DIRECTORY, Actions, HandType, TableType
from shared.config import build_email_body, run_directory_name
from shared.game import Game
from calcs.email_results import send_email
from calcs.output import COMPLETED_CALCULATIONS_DIR, save_run, zip_run


def _mp_context():
    """Return a 'fork' multiprocessing context so child processes inherit the
    configured globals. Falls back to the default context if fork is
    unavailable (non-POSIX platforms)."""
    try:
        return multiprocessing.get_context('fork')
    except ValueError:
        return multiprocessing.get_context()


def build_deck_with_count_and_hand(true_count=0, num_decks=8):
    """Build a deck based on the count."""
    shoe = Shoe(num_decks=num_decks)
    shoe.shuffle()

    rounded_count = round(true_count * num_decks)
    for i in range(len(shoe.shoe) - 1, -1, -1):
        current_card = shoe.shoe[i]

        if rounded_count == 0:
            break

        if rounded_count > 0 and current_card.rank in POSITIVE_COUNTS:
            del shoe.shoe[i]
            rounded_count -= 1
        elif rounded_count < 0 and current_card.rank in NEGATIVE_COUNTS:
            del shoe.shoe[i]
            rounded_count += 1

    shoe.shuffle()
    return shoe

def simulate_hands(memo_table, table_type: TableType, state: Tuple[Hand, int], true_count: int,
                   num_decks=8, num_hands=HANDS_TO_SIMULATE) -> None:
    """Simulate hands from the current state."""
    dealer_hand, current_hand_total = state
    dealer_upcard = dealer_hand.cards[0]
    assert len(dealer_hand.cards) == 1

    possible_actions = [Actions.HIT, Actions.STAND, Actions.DOUBLE]
    if table_type == TableType.SPLIT:
        possible_actions.append(Actions.SPLIT)
    assert current_hand_total == 'A' or current_hand_total <= 21

    if memo_table[true_count][dealer_upcard.rank][table_type][current_hand_total]:
        return

    results = []
    for action in possible_actions:
        num_iterations = 0
        expected_value = 0.0
        while num_iterations < num_hands:
            # Regenerate hands and deck
            current_deck = build_deck_with_count_and_hand(true_count, num_decks)

            dealer_hand_copy = copy.deepcopy(dealer_hand)
            dealer_hand_copy.cards.append(current_deck.deal_one())
            dealer_total = dealer_hand_copy.get_best_total()

            # Nothing you can do when dealer has blackjack
            if dealer_total == HandType.BLACKJACK:
                continue

            # Calculate expected value and update memo_table
            expected_value += Game.play_hands_static(action, table_type, current_deck, memo_table,
                                                    dealer_upcard, true_count, current_hand_total,
                                                    dealer_hand_copy)

            num_iterations += 1

        results.append(expected_value / num_hands)

    memo_table[true_count][dealer_upcard.rank][table_type][current_hand_total] = \
        ActionExpectations(results[0], results[1], results[2],
                           results[3] if len(results) == 4 else None)

def build_base_memo_table(memo_table: dict, count: int):
    """Build base strategy tables."""
    assert count not in memo_table

    memo_table[count] = {}
    for upcard in ORDERED_RANKS:
        memo_table[count][upcard] = {}

        for table_type in TableType:
            if table_type == TableType.SURRENDER:
                continue

            memo_table[count][upcard][table_type] = {}

            for hand in TABLE_TYPE_TO_HAND_TOTAL[table_type]:
                memo_table[count][upcard][table_type][hand] = ActionExpectations()

def memo_table_to_csv(memo_table, count, out_dir=TARGET_DIRECTORY + CALCULATIONS_DIRECTORY):
    """Convert memo table to csv file."""
    os.makedirs(out_dir, exist_ok=True)
    for table_type in TableType:
        if table_type == TableType.SURRENDER:
            continue

        # Header row
        data_to_write = [[table_type.name] + list(TABLE_TYPE_TO_HAND_TOTAL[table_type])]

        # Data
        for upcard in memo_table[count]:
            actions_to_do = [upcard.name]
            for hand_total in memo_table[count][upcard][table_type]:
                result = memo_table[count][upcard][table_type][hand_total].get_max(True, True)
                action = ACTION_TO_STRING[result[0]]
                actions_to_do.append(action + ':' + str(round(result[1], 3)))

            data_to_write.append(actions_to_do)

        # Transpose table so that it's easier to read
        df = pd.DataFrame(data_to_write)
        df = df.transpose()
        data_to_write = df.values.tolist()

        with open(out_dir + str(count) + '_' + table_type.name +
                    '.csv', 'w', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerows(data_to_write)

def simulate_per_count(return_queue, memo_table, count,
                       out_dir=TARGET_DIRECTORY + CALCULATIONS_DIRECTORY):
    """Simulate hands for each count."""
    completed_iterations = 0
    total_iterations = len(ORDERED_RANKS) * sum(len(ranks)
                            for _, ranks in TABLE_TYPE_TO_HAND_TOTAL.items())

    for table_type in (TableType.HARD, TableType.SOFT, TableType.SPLIT):
        for dealer_upcard in ORDERED_RANKS:
            dealer_hand = Hand([Card(dealer_upcard)])
            for player_hand_total in reversed(TABLE_TYPE_TO_HAND_TOTAL[table_type]):
                simulate_hands(memo_table, table_type,
                                (dealer_hand, player_hand_total), count,
                                NUM_DECKS, HANDS_TO_SIMULATE)

                completed_iterations += 1
                print('Completed:', count, table_type.name, dealer_upcard.name,
                      str(completed_iterations) + '/' + str(total_iterations),
                      'Basic Strategy')

    memo_table_to_csv(memo_table, count, out_dir)
    return_queue.put((count, memo_table))

def build_memo_table(memo_table, out_dir=TARGET_DIRECTORY + CALCULATIONS_DIRECTORY):
    """Create and completely fill out memo table. Spawns child processes for performance."""
    # Table structure: count -> table type -> dealer upcard -> hand total -> action
    # Build base tables
    for count in COUNTS:
        build_base_memo_table(memo_table, count)

    ctx = _mp_context()
    return_queue = ctx.Queue(maxsize=len(COUNTS))
    max_cores = multiprocessing.cpu_count()
    processes_count = 0
    processes = []
    for count in COUNTS:
        p = ctx.Process(target=simulate_per_count,
                        args=(return_queue, memo_table, count, out_dir))
        processes.append(p)
        p.start()
        processes_count += 1

        if processes_count == max_cores:
            # Process will not end if there's something in the queue, so we have to
            # grab the result of each process before we continue
            for _ in range(processes_count):
                result = return_queue.get()
                count = result[0]
                memo_table[count] = result[1][count]

            processes_count = 0

    for _ in range(processes_count):
        result = return_queue.get()
        count = result[0]
        memo_table[count] = result[1][count]

    for process in processes:
        process.join()

    # Save a human-readable dump of the memo table alongside the CSVs.
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, 'calculations.txt'), 'w', encoding='utf-8') as f:
        pprint(memo_table, stream=f)

def simulate_dealer_per_count(return_queue, count):
    """Simulate dealer bust probability based on the count."""
    bust_table = {}
    for dealer_upcard_rank in ORDERED_RANKS:
        bust_table[dealer_upcard_rank] = 0
        for _ in range(HANDS_TO_SIMULATE):
            shoe = build_deck_with_count_and_hand(count)
            dealer_total = Game.dealer_hand_static(shoe, Hand([Card(dealer_upcard_rank)]))

            if isinstance(dealer_total, HandType) and dealer_total == HandType.BUST:
                bust_table[dealer_upcard_rank] += 1

        bust_table[dealer_upcard_rank] /= HANDS_TO_SIMULATE
        print('Completed:', count, dealer_upcard_rank.name, 'Bust')

    return_queue.put((count, bust_table))

def simulate_dealer_hands(out_dir=TARGET_DIRECTORY + CALCULATIONS_DIRECTORY):
    """Simulate dealer hands and count the number of dealer busts."""
    bust_odds = {}

    ctx = _mp_context()
    return_queue = ctx.Queue(maxsize=len(COUNTS))
    max_cores = multiprocessing.cpu_count()
    processes_count = 0
    processes = []
    for count in COUNTS:
        p = ctx.Process(target=simulate_dealer_per_count, args=(return_queue, count))
        processes.append(p)
        p.start()
        processes_count += 1

        if processes_count == max_cores:
            # Process will not end if there's something in the queue, so we have to
            # grab the result of each process before we continue
            for _ in range(processes_count):
                result = return_queue.get()
                count = result[0]
                bust_odds[count] = result[1]

            processes_count = 0

    for _ in range(processes_count):
        result = return_queue.get()
        count = result[0]
        bust_odds[count] = result[1]

    for process in processes:
        process.join()

    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, 'dealer_bust.txt'), 'w', encoding='utf-8') as f:
        pprint(bust_odds, stream=f)

def resolve_run_dir(choices, input_fn=input):
    """Return the run directory for these settings, handling overwrite.

    If a run with the same settings already exists, the user is asked to
    confirm overwriting. Declining exits the process with status 0. On
    confirmation (or when the directory does not exist) the directory is
    (re)created and returned.
    """
    run_dir = os.path.join(COMPLETED_CALCULATIONS_DIR, run_directory_name(choices))
    if os.path.isdir(run_dir):
        answer = input_fn(
            f'A run with these settings already exists at "{run_dir}".\n'
            'Overwrite it? [y/N]: ')
        if (answer or '').strip().lower() not in {'y', 'yes'}:
            print('Run already completed with these settings; not overwriting. Exiting.')
            sys.exit(0)
        shutil.rmtree(run_dir)

    os.makedirs(run_dir, exist_ok=True)
    return run_dir


def main(choices=None, basic_strategy=True, dealer_bust=True):
    """Driver method for building strategy tables.

    ``choices`` is the configuration selected via shared/config.py (already
    applied to the globals before this module was imported). It is used to name
    the output directory and to build the results email body.
    """
    random.seed()
    start_time = time.time()

    # Determine (and, if necessary, confirm overwrite of) the run directory.
    run_dir = resolve_run_dir(choices)
    out_dir = run_dir + os.sep

    # Table 1: basic strategy tables
    if basic_strategy:
        basic_strategy_table = {}
        build_memo_table(basic_strategy_table, out_dir)
        # Verbose settings file + JSON of every situation and its action outcomes.
        save_run(run_dir, choices, basic_strategy_table)

    if basic_strategy and dealer_bust:
        print('Completed basic strategy calculations, moving onto dealer bust odds.')

    # Table 2: dealer bust odds
    if dealer_bust:
        simulate_dealer_hands(out_dir)

    time_taken = int(time.time() - start_time)
    print('Time Taken:', time_taken, 'seconds')
    print('Hands simulated per iteration:', HANDS_TO_SIMULATE)

    # Archive the run and email a zipped copy as confirmation.
    zip_path = zip_run(run_dir)
    send_email(body=build_email_body(choices, time_taken), attachments=[zip_path])

if __name__ == '__main__':
    main()
