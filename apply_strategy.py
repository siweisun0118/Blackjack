"""Module that applies blackjack strategy logic."""
import blackjack_classes as c
from blackjack_enums import RANK_TO_STRING, STRING_TO_ACTION, Actions, HandType
import player as p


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
    if hand_value > 11 and current_hand.hand_type != HandType.SOFT:
        return Actions.STAND
    return action_to_do

def no_bust_low_strategy(current_hand, dealer_card_val: str):
    """Apply strategy that just tries not to bust, except when dealer has high card."""
    hand_value = current_hand.total

    # Follow basic strategy except...
    action_to_do = basic_strategy_helper(current_hand, dealer_card_val)

    # ...except we refuse to bust when dealer hand is low
    if hand_value > 11 and current_hand.hand_type != HandType.SOFT \
        and dealer_card_val not in {'T', 'A'} and int(dealer_card_val) < 7:
        return Actions.STAND
    return action_to_do

def zach_strategy(current_hand, dealer_card_val: str):
    """Apply Zach's strategy."""
    hand_value = current_hand.total

    # Follow basic strategy except...
    action_to_do = basic_strategy_helper(current_hand, dealer_card_val)

    # ...except Zach refuses to hit above 15
    if hand_value >= 15 and current_hand.hand_type != HandType.SOFT:
        return Actions.STAND
    return action_to_do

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

def basic_strategy_helper(current_hand, dealer_card_val: str,
                          true_count = 0.0, is_counting = False) -> Actions:
    """Helper method for implementing basic strategy."""
    hand_value: int = current_hand.total
    hand_value_str: str = str(hand_value)

    # Splitting
    if len(current_hand.cards) == 2:
        if current_hand.cards[0] == current_hand.cards[1]:
            player_card_val = RANK_TO_STRING[current_hand.cards[0].rank]
            basic_strat: str = p.Player.split_strategy[player_card_val][dealer_card_val]
            deviation: str = p.Player.split_dev[player_card_val][dealer_card_val]

            # Split deviations always split
            if is_counting:
                if should_deviate(deviation, true_count):
                    return Actions.SPLIT
            if p.Player.split_strategy[player_card_val][dealer_card_val] == 'Y':
                return Actions.SPLIT

    # Soft totals
    if current_hand.hand_type == HandType.SOFT:
        if hand_value == 21:
            return Actions.STAND

        basic_strat: str = p.Player.soft_totals_strategy[hand_value_str][dealer_card_val]
        deviation: str = p.Player.soft_totals_dev[hand_value_str][dealer_card_val]

        # Can't double after hitting
        if len(current_hand.cards) > 2 and basic_strat == 'D':
            if current_hand.total >= 18:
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

    basic_strat = p.Player.hard_totals_strategy[hand_value_str][dealer_card_val]
    deviation: str = p.Player.hard_totals_dev[hand_value_str][dealer_card_val]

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
