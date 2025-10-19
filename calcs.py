"""Perform simulations to calculate correct actions for each hand."""
import random
from typing import Tuple

from blackjack_classes import Card, Shoe, Hand
from blackjack_enums import NEGATIVE_COUNTS, POSITIVE_COUNTS, Actions, Suits


def build_deck_with_count(shoe: Shoe, count: int = 0):
    """Build a deck based on the count."""
    shoe.build_deck()

    current = 0
    to_remove = []
    removed_enough = False
    if count > 0:
        # Need to remove big cards
        target_list = NEGATIVE_COUNTS
    else:
        # Need to remove small cards
        target_list = POSITIVE_COUNTS

    # Remove cards as necessary
    while not removed_enough:
        for rank in target_list:
            for suit in Suits:
                to_remove.append(Card(rank, suit))
                current += 1

                if current >= count:
                    removed_enough = True
                    break

            if removed_enough:
                break
    shoe.shoe = [item for item in shoe.shoe if not item in to_remove or to_remove.remove(item)]
    random.shuffle(shoe.shoe)

def simulate_hands(state: Tuple[Hand, Card], current_deck: Shoe, num_hands=10000):
    """Simulate hands from the current state."""
    current_hand, dealer_upcard = state
    possible_actions = [Actions.HIT, Actions.DOUBLE, Actions.STAND]

    if current_hand.can_split():
        possible_actions.append(Actions.SPLIT)

    for _ in range(num_hands):
        for action in possible_actions:
            match action:
                case Actions.HIT:
                    current_hand.hit(current_deck.deal_one())
