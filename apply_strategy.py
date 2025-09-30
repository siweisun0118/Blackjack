"""Module that applies blackjack strategy logic."""
import blackjack_classes as c
from blackjack_enums import RANK_TO_STRING, STRING_TO_ACTION, Actions, HandType


def basic_strategy(current_hand, dealer_card_val: str, hand_value: str):
    """Apply basic strategy and return the correct action."""
    # Check if we should split first
    if len(current_hand.cards) == 2:
        if current_hand.cards[0] == current_hand.cards[1]:
            # Get value into a usable format
            player_card_val = RANK_TO_STRING[current_hand.cards[0].rank]

            if c.Player.split_strategy[player_card_val][dealer_card_val] == 'Y':
                return Actions.SPLIT

    # Check soft totals
    if current_hand.hand_type == HandType.SOFT:
        if int(hand_value) == 21:
            return Actions.STAND

        action_to_do = c.Player.soft_totals_strategy[hand_value][dealer_card_val]

        # Can't double after hitting
        if len(current_hand.cards) > 2 and action_to_do == 'D':
            if current_hand.total >= 18:
                basic_strat = 'S'
            else:
                basic_strat = 'H'

        return STRING_TO_ACTION[action_to_do]

    # Check hard totals
    if int(hand_value) < 8:
        return Actions.HIT
    if int(hand_value) > 17:
        return Actions.STAND

    action_to_do = c.Player.hard_totals_strategy[hand_value][dealer_card_val]

    # Can't double after hitting
    if len(current_hand.cards) > 2 and action_to_do == 'D':
        action_to_do = 'H'

    return STRING_TO_ACTION[action_to_do]

def basic_strategy_deviations(current_hand, dealer_card_val: str,
                              hand_value: str, true_count: float) -> Actions:
    """Apply basic strategy with card counting."""
    # Splitting
    if len(current_hand.cards) == 2:
        if current_hand.cards[0] == current_hand.cards[1]:
            player_card_val = RANK_TO_STRING[current_hand.cards[0].rank]
            basic_strat: str = c.Player.split_strategy[player_card_val][dealer_card_val]
            deviation: str = c.Player.split_dev[player_card_val][dealer_card_val]

            # Split deviations always split
            if should_deviate(deviation, true_count):
                return Actions.SPLIT
            if c.Player.split_strategy[player_card_val][dealer_card_val] == 'Y':
                return Actions.SPLIT

    # Soft totals
    if current_hand.hand_type == HandType.SOFT:
        if int(hand_value) == 21:
            return Actions.STAND

        basic_strat: str = c.Player.soft_totals_strategy[hand_value][dealer_card_val]
        deviation: str = c.Player.soft_totals_dev[hand_value][dealer_card_val]

        # Can't double after hitting
        if len(current_hand.cards) > 2 and basic_strat == 'D':
            if current_hand.total >= 18:
                basic_strat = 'S'
            else:
                basic_strat = 'H'

        # Soft total deviations should double, unless not allowed
        if should_deviate(deviation, true_count):
            return Actions.DOUBLE if len(current_hand.cards) == 2 else Actions.STAND
        return STRING_TO_ACTION[basic_strat]

    # Hard totals
    if int(hand_value) < 8:
        return Actions.HIT
    if int(hand_value) > 17:
        return Actions.STAND

    basic_strat = c.Player.hard_totals_strategy[hand_value][dealer_card_val]
    deviation: str = c.Player.hard_totals_dev[hand_value][dealer_card_val]

    # Can't double after hitting
    if len(current_hand.cards) > 2 and basic_strat == 'D':
        basic_strat = 'H'

    # Hard total deviations vary based on whether the total is greater than 11
    if should_deviate(deviation, true_count):
        if int(hand_value) > 11:
            return Actions.STAND if basic_strat == 'H' else Actions.HIT
        if int(hand_value) <= 11:
            return Actions.DOUBLE if len(current_hand.cards) == 2 else Actions.HIT
    return STRING_TO_ACTION[basic_strat]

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

def no_bust_strategy(current_hand, dealer_card_val: str, hand_value: str):
    """Apply strategy that just tries not to bust."""
    # Check if we should split first
    if len(current_hand.cards) == 2:
        if current_hand.cards[0] == current_hand.cards[1]:
            # Get value into a usable format
            player_card_val = RANK_TO_STRING[current_hand.cards[0].rank]

            if c.Player.split_strategy[player_card_val][dealer_card_val] == 'Y':
                return Actions.SPLIT

    # Check soft totals
    if current_hand.hand_type == HandType.SOFT:
        if int(hand_value) == 21:
            return Actions.STAND

        action_to_do = c.Player.soft_totals_strategy[hand_value][dealer_card_val]

        # Can't double after hitting
        if len(current_hand.cards) > 2 and action_to_do == 'D':
            if current_hand.total >= 18:
                action_to_do = 'S'
            else:
                action_to_do = 'H'

        return STRING_TO_ACTION[action_to_do]

    # Check hard totals, except we refuse to bust
    if int(hand_value) < 8:
        return Actions.HIT
    if int(hand_value) > 11:
        return Actions.STAND

    action_to_do = c.Player.hard_totals_strategy[hand_value][dealer_card_val]

    # Can't double after hitting
    if len(current_hand.cards) > 2 and action_to_do == 'D':
        action_to_do = 'H'

    return STRING_TO_ACTION[action_to_do]
