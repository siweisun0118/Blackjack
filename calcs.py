"""Perform simulations to calculate correct actions for each hand."""
from pprint import pprint
from typing import Tuple

from blackjack_classes import ActionExpectations, Card, Shoe, Hand
from blackjack_enums import COUNTS, MAX_TOTAL, NEGATIVE_COUNTS, POSITIVE_COUNTS, TABLE_TYPE_TO_HAND, Actions, Ranks, TableType


def build_deck_with_count_and_hand(shown_cards: list[Card], true_count=0, num_decks=8):
    """Build a deck based on the count."""
    shoe = Shoe(num_decks=num_decks)
    shoe.shuffle()

    rounded_count = round(true_count * num_decks)
    for i in range(len(shoe.shoe) - 1, -1, -1):
        current_card = shoe.shoe[i]

        if current_card in shown_cards:
            del current_card
        elif rounded_count > 0 and current_card in POSITIVE_COUNTS:
            del current_card
            rounded_count -= 1
        elif rounded_count < 0 and current_card in NEGATIVE_COUNTS:
            del current_card
            rounded_count += 1

    return shoe

def simulate_hands(memo_table, state: Tuple[Hand, Hand], true_count: int,
                   num_decks=8, num_hands=10000):
    """Simulate hands from the current state."""
    current_hand, dealer_hand = state
    dealer_upcard = dealer_hand.cards[0]
    possible_actions = [Actions.HIT, Actions.DOUBLE, Actions.STAND]

    # Pare down the deck based on specifications
    shown_cards = current_hand.cards + [dealer_upcard]
    current_deck = build_deck_with_count_and_hand(shown_cards, true_count, num_decks)

    if current_hand.can_split():
        possible_actions.append(Actions.SPLIT)

    for _ in range(num_hands):
        for action in possible_actions:
            match action:
                case Actions.HIT:
                    current_hand.hit(current_deck.deal_one())

def build_base_memo_table(memo_table: dict, table_type: TableType):
    """Build strategy tables and make sure 21 always stands."""
    assert table_type not in memo_table

    memo_table[table_type] = {}
    for upcard in Ranks:
        memo_table[table_type][upcard] = {}

        for count in COUNTS:
            memo_table[table_type][upcard][count] = {}

            for hand in TABLE_TYPE_TO_HAND[table_type]:
                if hand == MAX_TOTAL:
                    memo_table[table_type][upcard][count][hand] = \
                        ActionExpectations(0.0, 1.0, None, 0.0)
                else:
                    memo_table[table_type][upcard][count][hand] = ActionExpectations()

def main():
    """Driver method for building strategy tables."""
    # Table structure: table type (hard, soft, split) -> dealer upcard -> count -> hand -> action
    memo_table = {}

    # Build base tables
    for table_type in TableType:
        if table_type == TableType.SURRENDER:
            continue

        build_base_memo_table(memo_table, table_type)

    pprint(memo_table)

if __name__ == '__main__':
    main()
