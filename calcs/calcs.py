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
from progress.bar import ChargingBar

from shared.blackjack_classes import ActionExpectations, Card, Shoe, Hand
from shared.blackjack_enums import ACTION_TO_STRING, CALCULATIONS_DIRECTORY, \
    COUNTS, HANDS_TO_SIMULATE, \
    NEGATIVE_COUNTS, NUM_DECKS, ORDERED_RANKS, POSITIVE_COUNTS, \
    TABLE_TYPE_TO_HAND_TOTAL, TARGET_DIRECTORY, Actions, HandType, TableType
from shared.config import build_email_body, run_directory_name
from shared.game import Game
from calcs.email_results import send_email
from calcs.output import COMPLETED_CALCULATIONS_DIR, save_run, zip_run


# The basic-strategy tables simulated per count (one progress tick each).
SIM_TABLES = (TableType.HARD, TableType.SOFT, TableType.SPLIT)
# Number of independent pre-built decks kept per count. Several decks per count
# stop an unlucky count-adjustment (e.g. one that strips most aces) from biasing
# every hand simulated at that count.
DECKS_PER_COUNT = 4


def _mp_context():
    """Return a 'fork' multiprocessing context so child processes inherit the
    configured globals. Falls back to the default context if fork is
    unavailable (non-POSIX platforms)."""
    try:
        return multiprocessing.get_context('fork')
    except ValueError:
        return multiprocessing.get_context()


def adjust_shoe_to_count(shoe: Shoe, true_count: float, num_decks: int) -> None:
    """Remove cards from ``shoe`` in place so its composition matches ``true_count``.

    A positive count means low cards have been removed (deck rich in high cards);
    a negative count means high cards have been removed.
    """
    rounded_count = round(true_count * num_decks)
    for i in range(len(shoe.shoe) - 1, -1, -1):
        if rounded_count == 0:
            break
        current_card = shoe.shoe[i]
        if rounded_count > 0 and current_card.rank in POSITIVE_COUNTS:
            del shoe.shoe[i]
            rounded_count -= 1
        elif rounded_count < 0 and current_card.rank in NEGATIVE_COUNTS:
            del shoe.shoe[i]
            rounded_count += 1


def build_count_decks(num_decks=NUM_DECKS, copies=DECKS_PER_COUNT) -> dict:
    """Pre-build, once, the decks used for every count in COUNTS.

    Returns ``{count: [shoe, ...]}`` with ``copies`` shoes per count, each built
    from ``num_decks`` decks, adjusted to that count and shuffled. Building these
    up front avoids reconstructing and re-shuffling a full shoe for every single
    simulated hand (the previous approach).
    """
    count_decks = {}
    for count in COUNTS:
        decks = []
        for _ in range(copies):
            shoe = Shoe(num_decks=num_decks)
            adjust_shoe_to_count(shoe, count, num_decks)
            shoe.shuffle()
            decks.append(shoe)
        count_decks[count] = decks
    return count_decks


def draw_deck(decks: list) -> Shoe:
    """Return a fresh, shuffled copy of one of the pre-built count decks.

    Uses a SHALLOW copy of the card list rather than a deep copy. Card objects
    are never mutated during a simulation (only the shoe's list is consumed via
    pop / reordered by shuffle), so the immutable Card objects can safely be
    shared between the pre-built deck and every drawn copy. The copy gets its own
    list -- so dealing/shuffling never touches the source deck -- and is
    re-shuffled so repeated draws of the same pre-built deck still produce
    independent deal orders. This is ~20x faster than a deep copy.
    """
    source = random.choice(decks)
    shoe = Shoe.__new__(Shoe)
    shoe.num_decks = source.num_decks
    shoe.shoe = source.shoe[:]   # copy the list of references, not the Cards
    shoe.shuffle()
    return shoe


def simulate_hands(memo_table, table_type: TableType, state: Tuple[Hand, int], true_count: int,
                   decks_for_count: list, num_hands=HANDS_TO_SIMULATE) -> None:
    """Simulate hands from the current state using the pre-built count decks."""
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
            # Take a fresh copy of one of the pre-built decks for this count.
            current_deck = draw_deck(decks_for_count)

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

def simulate_per_count(progress_queue, memo_table, count, decks_for_count,
                       out_dir=TARGET_DIRECTORY + CALCULATIONS_DIRECTORY):
    """Simulate every basic-strategy table for a single count.

    Sends a ('tick', count) message whenever a table (HARD/SOFT/SPLIT) is
    finished and a ('result', count, memo_table) message at the end.
    """
    for table_type in SIM_TABLES:
        for dealer_upcard in ORDERED_RANKS:
            dealer_hand = Hand([Card(dealer_upcard)])
            for player_hand_total in reversed(TABLE_TYPE_TO_HAND_TOTAL[table_type]):
                simulate_hands(memo_table, table_type,
                                (dealer_hand, player_hand_total), count,
                                decks_for_count, HANDS_TO_SIMULATE)

        # One progress tick per completed table.
        progress_queue.put(('tick', count))

    memo_table_to_csv(memo_table, count, out_dir)
    progress_queue.put(('result', count, memo_table))

def build_memo_table(memo_table, count_decks, out_dir=TARGET_DIRECTORY + CALCULATIONS_DIRECTORY):
    """Create and completely fill out memo table. Spawns child processes for performance.

    Concurrency is capped at the CPU count; a single progress bar advances one
    step each time a worker finishes a table.
    """
    # Table structure: count -> table type -> dealer upcard -> hand total -> action
    # Build base tables
    for count in COUNTS:
        build_base_memo_table(memo_table, count)

    ctx = _mp_context()
    queue = ctx.Queue()
    max_cores = max(1, multiprocessing.cpu_count())
    processes = []

    counts = list(COUNTS)
    next_idx = 0

    def launch(count):
        proc = ctx.Process(target=simulate_per_count,
                           args=(queue, memo_table, count, count_decks[count], out_dir))
        proc.start()
        processes.append(proc)

    bar = ChargingBar('Basic strategy', max=len(counts) * len(SIM_TABLES))
    bar.start()

    # Launch an initial batch up to the core count.
    active = 0
    while next_idx < len(counts) and active < max_cores:
        launch(counts[next_idx])
        next_idx += 1
        active += 1

    results = 0
    while results < len(counts):
        message = queue.get()
        if message[0] == 'tick':
            bar.next()
        else:  # ('result', count, child_memo_table)
            _, count, child_memo = message
            memo_table[count] = child_memo[count]
            results += 1
            active -= 1
            # Backfill a new worker as each one finishes.
            if next_idx < len(counts):
                launch(counts[next_idx])
                next_idx += 1
                active += 1

    bar.finish()
    for process in processes:
        process.join()

    # Save a human-readable dump of the memo table alongside the CSVs.
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, 'calculations.txt'), 'w', encoding='utf-8') as f:
        pprint(memo_table, stream=f)

def simulate_dealer_per_count(progress_queue, count, decks_for_count):
    """Simulate dealer bust probability based on the count.

    Sends a single ('result', count, bust_table) message when the count is done.
    """
    bust_table = {}
    for dealer_upcard_rank in ORDERED_RANKS:
        bust_table[dealer_upcard_rank] = 0
        for _ in range(HANDS_TO_SIMULATE):
            shoe = draw_deck(decks_for_count)
            dealer_total = Game.dealer_hand_static(shoe, Hand([Card(dealer_upcard_rank)]))

            if isinstance(dealer_total, HandType) and dealer_total == HandType.BUST:
                bust_table[dealer_upcard_rank] += 1

        bust_table[dealer_upcard_rank] /= HANDS_TO_SIMULATE

    progress_queue.put(('result', count, bust_table))

def simulate_dealer_hands(count_decks, out_dir=TARGET_DIRECTORY + CALCULATIONS_DIRECTORY):
    """Simulate dealer hands and count the number of dealer busts.

    A separate progress bar advances once per count as each worker completes.
    """
    bust_odds = {}

    ctx = _mp_context()
    queue = ctx.Queue()
    max_cores = max(1, multiprocessing.cpu_count())
    processes = []

    counts = list(COUNTS)
    next_idx = 0

    def launch(count):
        proc = ctx.Process(target=simulate_dealer_per_count,
                           args=(queue, count, count_decks[count]))
        proc.start()
        processes.append(proc)

    bar = ChargingBar('Dealer bust   ', max=len(counts))
    bar.start()

    active = 0
    while next_idx < len(counts) and active < max_cores:
        launch(counts[next_idx])
        next_idx += 1
        active += 1

    results = 0
    while results < len(counts):
        _, count, bust_table = queue.get()
        bust_odds[count] = bust_table
        results += 1
        active -= 1
        bar.next()
        if next_idx < len(counts):
            launch(counts[next_idx])
            next_idx += 1
            active += 1

    bar.finish()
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

    # Pre-build the count-adjusted decks once and reuse them for every hand.
    print('Building decks for each count...')
    count_decks = build_count_decks()

    # Table 1: basic strategy tables
    if basic_strategy:
        basic_strategy_table = {}
        build_memo_table(basic_strategy_table, count_decks, out_dir)
        # Verbose settings file + JSON of every situation and its action outcomes.
        save_run(run_dir, choices, basic_strategy_table)

    # Table 2: dealer bust odds
    if dealer_bust:
        simulate_dealer_hands(count_decks, out_dir)

    time_taken = int(time.time() - start_time)
    print('Time Taken:', time_taken, 'seconds')
    print('Hands simulated per iteration:', HANDS_TO_SIMULATE)

    # Archive the run and email a zipped copy as confirmation.
    zip_path = zip_run(run_dir)
    send_email(body=build_email_body(choices, time_taken), attachments=[zip_path])

    # The zip was only needed to email the results; remove it afterwards so it
    # does not clutter the repository (the run directory itself is kept).
    if os.path.exists(zip_path):
        os.remove(zip_path)

if __name__ == '__main__':
    main()
