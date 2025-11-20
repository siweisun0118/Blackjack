"""Perform simulations to calculate correct actions for each hand."""
import copy
import csv
from multiprocessing import Process
import os
# from pprint import pprint
import random
# import sys
import time
from typing import Tuple

import pandas as pd
# from progress.bar import ChargingBar

from blackjack_classes import ActionExpectations, Card, Shoe, Hand
from blackjack_enums import ACTION_TO_STRING, \
    COUNTS, HANDS_TO_SIMULATE, \
    NEGATIVE_COUNTS, ORDERED_RANKS, POSITIVE_COUNTS, \
    TABLE_TYPE_TO_HAND_TOTAL, TARGET_DIRECTORY, Actions, HandType, TableType
from game import Game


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

    return shoe

def simulate_hands(memo_table, table_type: TableType, state: Tuple[Hand, int], true_count: int,
                   num_decks=8, num_hands=10000) -> None:
    """Simulate hands from the current state."""
    dealer_hand, current_hand_total = state
    dealer_upcard = dealer_hand.cards[0]
    assert len(dealer_hand.cards) == 1

    possible_actions = [Actions.HIT, Actions.STAND, Actions.DOUBLE]
    if table_type == TableType.SPLIT:
        possible_actions.append(Actions.SPLIT)
    assert current_hand_total == 'A' or current_hand_total <= 21

    if memo_table[table_type][dealer_upcard.rank][true_count][current_hand_total]:
        return

    results = []
    completed_actions = []
    for action in possible_actions:
        num_blackjacks = 0
        expected_value = 0.0
        for _ in range(num_hands):
            # Regenerate hands and deck
            current_deck = build_deck_with_count_and_hand(true_count, num_decks)
            current_deck.shuffle()

            dealer_hand_copy = copy.deepcopy(dealer_hand)
            dealer_hand_copy.cards.append(current_deck.deal_one())
            dealer_total = dealer_hand_copy.get_best_total()

            # Nothing you can do when dealer has blackjack
            if dealer_total == HandType.BLACKJACK:
                num_blackjacks += 1
                continue

            # Calculate expected value and update memo_table
            expected_value += Game.play_hands_static(action, table_type, current_deck, memo_table,
                                                    dealer_upcard, true_count, current_hand_total,
                                                    dealer_hand_copy)

        results.append(expected_value / (num_hands - num_blackjacks))
        completed_actions.append(action)

        print('Completed:', true_count, table_type.name, dealer_upcard.rank.name,
              current_hand_total, completed_actions)

    memo_table[table_type][dealer_upcard.rank][true_count][current_hand_total] = \
        ActionExpectations(results[0], results[1], results[2],
                           results[3] if len(results) == 4 else None)

def build_base_memo_table(memo_table: dict, table_type: TableType):
    """Build base strategy tables."""
    assert table_type not in memo_table

    memo_table[table_type] = {}
    for upcard in ORDERED_RANKS:
        memo_table[table_type][upcard] = {}

        for count in COUNTS:
            memo_table[table_type][upcard][count] = {}

            for hand in TABLE_TYPE_TO_HAND_TOTAL[table_type]:
                memo_table[table_type][upcard][count][hand] = ActionExpectations()

def memo_table_to_csv(memo_table, count, out_dir=TARGET_DIRECTORY + 'calculated_strategies'):
    """Convert memo table to csv file."""
    os.makedirs(out_dir, exist_ok=True)
    for table_type in TableType:
        if table_type == TableType.SURRENDER:
            continue

        # Header row
        data_to_write = [[table_type.name] + list(TABLE_TYPE_TO_HAND_TOTAL[table_type])]

        # Data
        for upcard in memo_table[table_type]:
            actions_to_do = [upcard.name]
            for hand_total in memo_table[table_type][upcard][count]:
                result = memo_table[table_type][upcard][count][hand_total].get_max(True, True)
                action = ACTION_TO_STRING[result[0]]
                actions_to_do.append(action + ':' + str(round(result[1], 3)))

            data_to_write.append(actions_to_do)

        # Transpose table so that it's easier to read
        df = pd.DataFrame(data_to_write)
        df = df.transpose()
        data_to_write = df.values.tolist()

        with open(out_dir + '/' + str(count) + '_' + table_type.name +
                    '.csv', 'w', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerows(data_to_write)

def simulate_per_count(memo_table, count):
    """Simulate hands for each count."""
    for table_type in (TableType.HARD, TableType.SOFT, TableType.SPLIT):
        for dealer_upcard in ORDERED_RANKS:
            dealer_hand = Hand([Card(dealer_upcard)])
            for player_hand_total in reversed(TABLE_TYPE_TO_HAND_TOTAL[table_type]):
                simulate_hands(memo_table, table_type,
                                (dealer_hand, player_hand_total), count, 8, HANDS_TO_SIMULATE)
    memo_table_to_csv(memo_table, count)

def main():
    """Driver method for building strategy tables."""
    random.seed()

    # Table structure: table type -> dealer upcard -> count -> hand total -> action
    memo_table = {}

    # Build base tables
    for table_type in TableType:
        if table_type == TableType.SURRENDER:
            continue

        build_base_memo_table(memo_table, table_type)

    # total = len(range(-10, 11)) * len(ORDERED_RANKS) * sum(len(table_type[1]) for table_type in
    #                            TABLE_TYPE_TO_HAND_TOTAL.items())
    # current = 0

    # prog_bar = ChargingBar('Processing', max=len(range(-10, 11)))
    # prog_bar.start()

    processes = []
    for count in range(-10, 11):
        # if table_type == TableType.SURRENDER:
        #     continue

        p = Process(target=simulate_per_count, args=(memo_table, count))
        processes.append(p)
        p.start()

    for process in processes:
        process.join()
        # prog_bar.next()

    print()
    # prog_bar.finish()
    # pprint(memo_table)


if __name__ == '__main__':
    start_time = time.time()
    main()
    print('Time Taken:', int(time.time() - start_time), 'seconds')
