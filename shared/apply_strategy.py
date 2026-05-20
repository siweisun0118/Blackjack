"""Module that applies blackjack strategy logic."""
import random

from shared.blackjack_classes import Hand, Strategies
from shared.blackjack_enums import RANK_TO_STRING, STRING_TO_ACTION, Actions, HandType


# Instantiate strategies class
strat = Strategies()


def basic_strategy(current_hand, dealer_card_val: str) -> Actions:
    """Apply basic strategy and return the correct action."""
    return basic_strategy_helper(current_hand, dealer_card_val)

def basic_strategy_deviations(current_hand, dealer_card_val: str,
                              true_count: float) -> Actions:
    """Apply basic strategy with card counting."""
    return basic_strategy_helper(current_hand, dealer_card_val, true_count, True)

def no_bust_strategy(current_hand, dealer_card_val: str):
    """Apply strategy that just tries not to bust."""
    hand_value = current_hand.total

    # Follow basic strategy except...
    action_to_do = basic_strategy_helper(current_hand, dealer_card_val)

    # ...except we refuse to bust
    if hand_value > 11 and current_hand.hand_type != HandType.SOFT\
        and action_to_do == Actions.HIT:
        return Actions.STAND
    return action_to_do

def no_bust_low_strategy(current_hand, dealer_card_val: str):
    """Apply strategy that just tries not to bust, except when dealer has high card."""
    hand_value = current_hand.total

    # Follow basic strategy except...
    action_to_do = basic_strategy_helper(current_hand, dealer_card_val)

    # ...except we refuse to bust when dealer hand is low
    if hand_value > 11 and current_hand.hand_type != HandType.SOFT \
        and dealer_card_val not in {'T', 'A'} and int(dealer_card_val) < 7\
        and action_to_do == Actions.HIT:
        return Actions.STAND
    return action_to_do

def zach_strategy(current_hand, dealer_card_val: str):
    """Apply Zach's strategy."""
    hand_value = current_hand.total

    # Follow basic strategy except...
    action_to_do = basic_strategy_helper(current_hand, dealer_card_val)

    # ...except Zach refuses to hit above or equal to 15
    if hand_value >= 15 and current_hand.hand_type != HandType.SOFT and action_to_do == Actions.HIT:
        return Actions.STAND
    return action_to_do

def random_strategy(current_hand):
    """Generate actions randomly."""
    available_actions = [Actions.HIT, Actions.STAND]

    # Can we split or double?
    if len(current_hand.cards) == 2:
        if current_hand.cards[0] == current_hand.cards[1]:
            available_actions.append(Actions.SPLIT)

        available_actions.append(Actions.DOUBLE)

    return random.choice(available_actions)

def should_deviate(deviation: str, true_count: float):
    """Whether we should deviate from basic strategy."""
    deviate = False
    if '+' in deviation or '-' in deviation:
        required_count = int(deviation[:-1])
        side = deviation[-1]

        if side == '+' and true_count > required_count:
            deviate = True
        elif side == '-' and true_count < required_count:
            deviate = True

    return deviate

def basic_strategy_helper(current_hand: Hand, dealer_card_val: str,
                          true_count = 0.0, is_counting = False) -> Actions:
    """Helper method for implementing basic strategy."""
    hand_value = current_hand.total
    hand_value_str: str = str(hand_value)

    assert isinstance(hand_value, int)

    # Splitting
    if len(current_hand.cards) == 2:
        if current_hand.cards[0] == current_hand.cards[1]:
            player_card_val = RANK_TO_STRING[current_hand.cards[0].rank]
            basic_strat: str = Strategies.split_strategy[player_card_val][dealer_card_val]
            deviation: str = Strategies.split_dev[player_card_val][dealer_card_val]

            # Split deviations always split
            if is_counting:
                if should_deviate(deviation, true_count):
                    return Actions.SPLIT
            if Strategies.split_strategy[player_card_val][dealer_card_val] == 'Y':
                return Actions.SPLIT

    # Soft totals
    if current_hand.hand_type == HandType.SOFT:
        if hand_value == 21:
            return Actions.STAND

        basic_strat: str = Strategies.soft_totals_strategy[hand_value_str][dealer_card_val]
        deviation: str = Strategies.soft_totals_dev[hand_value_str][dealer_card_val]

        # Can't double after hitting
        if len(current_hand.cards) > 2 and basic_strat == 'D':
            if hand_value >= 18:
                basic_strat = 'S'
            else:
                basic_strat = 'H'

        # Soft total deviations should double, unless not allowed
        if is_counting:
            if should_deviate(deviation, true_count):
                return Actions.DOUBLE if len(current_hand.cards) == 2 else Actions.STAND
        return STRING_TO_ACTION[basic_strat]

    # Hard totals
    if hand_value < 8:
        return Actions.HIT
    if hand_value > 17:
        return Actions.STAND

    basic_strat = Strategies.hard_totals_strategy[hand_value_str][dealer_card_val]
    deviation: str = Strategies.hard_totals_dev[hand_value_str][dealer_card_val]

    # Can't double after hitting
    if len(current_hand.cards) > 2 and basic_strat == 'D':
        basic_strat = 'H'

    # Hard total deviations vary based on whether the total is greater than 11
    if is_counting:
        if should_deviate(deviation, true_count):
            if hand_value > 11:
                return Actions.STAND if basic_strat == 'H' else Actions.HIT
            if hand_value <= 11:
                return Actions.DOUBLE if len(current_hand.cards) == 2 else Actions.HIT

    assert STRING_TO_ACTION[basic_strat] != Actions.NOSPLIT
    return STRING_TO_ACTION[basic_strat]
