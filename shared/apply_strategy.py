"""Module that applies blackjack strategy logic."""
import random

from shared import blackjack_enums
from shared.blackjack_classes import Hand, Strategies
from shared.blackjack_enums import RANK_TO_STRING, STRING_TO_ACTION, Actions, HandType


# Instantiate strategies class
strat = Strategies()


# ---------------------------------------------------------------------------
# S17 basic-strategy overrides (issues.txt Issue 10).
#
# The bundled CSV tables in ``Basic Strategy/`` encode an H17 chart (dealer
# hits soft 17).  When the user configures S17 the deviations vs H17 are
# small but real - listed below per the standard Wizard-of-Odds /
# BJA "4+ decks" chart.  Anything not overridden falls through to the
# loaded H17 table.
#
# Keys are stringified player totals (matching the JSON shape produced by
# strategy_parser).  Values are dealer-upcard -> action character maps.
# ---------------------------------------------------------------------------

S17_HARD_OVERRIDES = {
    # 11 vs Ace: H17 doubles, S17 hits.
    '11': {'A': 'H'},
}

S17_SOFT_OVERRIDES = {
    # Soft 18 vs Ace: H17 hits, S17 stands.
    '18': {'A': 'S'},
    # Soft 19 vs 6: H17 doubles, S17 stands.
    '19': {'6': 'S'},
    # Soft 20 vs 6: H17 doubles (with some charts), S17 stands.
    '20': {'6': 'S'},
}

S17_SPLIT_OVERRIDES = {
    # No mainstream split changes between H17 and S17 with current rules.
}


def _apply_s17_override(table_kind: str, hand_total_str: str, dealer_card_val: str,
                        basic_strat: str) -> str:
    """Return the S17-adjusted basic strategy character when applicable.

    ``table_kind`` is one of ``"hard"``, ``"soft"``, or ``"split"``.
    """
    if getattr(blackjack_enums, 'HIT_SOFT_17', True):
        return basic_strat
    overrides = {
        'hard': S17_HARD_OVERRIDES,
        'soft': S17_SOFT_OVERRIDES,
        'split': S17_SPLIT_OVERRIDES,
    }.get(table_kind, {})
    return overrides.get(hand_total_str, {}).get(dealer_card_val, basic_strat)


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

def _double_allowed(current_hand: Hand) -> bool:
    """Return True if doubling is permitted on this hand given the rule set.

    Specifically, when ``DOUBLE_AFTER_SPLIT`` is disabled and this is a hand
    born from a split, ``D`` recommendations must be downgraded.
    """
    if current_hand.split_hand and not getattr(blackjack_enums,
                                               'DOUBLE_AFTER_SPLIT', True):
        return False
    return True


def basic_strategy_helper(current_hand: Hand, dealer_card_val: str,
                          true_count = 0.0, is_counting = False) -> Actions:
    """Helper method for implementing basic strategy."""
    hand_value = current_hand.total
    hand_value_str: str = str(hand_value)

    assert isinstance(hand_value, int)

    # Splitting.  Only consider the split branch when the rules actually
    # allow a split on this hand - otherwise we'd recommend an action the
    # game engine can't carry out (it would assertion-fail inside
    # Hand.split).  Falls through to the soft/hard branches below when
    # split is not legal here.
    if len(current_hand.cards) == 2 \
            and current_hand.cards[0] == current_hand.cards[1] \
            and current_hand.can_split():
        player_card_val = RANK_TO_STRING[current_hand.cards[0].rank]
        basic_strat: str = Strategies.split_strategy[player_card_val][dealer_card_val]
        basic_strat = _apply_s17_override('split', player_card_val,
                                          dealer_card_val, basic_strat)
        deviation: str = Strategies.split_dev[player_card_val][dealer_card_val]

        # Split deviations always split
        if is_counting:
            if should_deviate(deviation, true_count):
                return Actions.SPLIT
        if basic_strat == 'Y':
            return Actions.SPLIT

    # Soft totals
    if current_hand.hand_type == HandType.SOFT:
        if hand_value == 21:
            return Actions.STAND

        # Soft 12 (A+A) is missing from the bundled chart because the player
        # is expected to split A+A.  Under restrictive rules (e.g. no
        # resplit aces leaving an A+A on the felt) we can still land here -
        # always HIT in that case: a one-card soft 12 cannot bust and any
        # standing total below 13 is dominated by the dealer's expected
        # outcomes.  This matches every published basic-strategy chart.
        if hand_value == 12:
            return Actions.HIT

        basic_strat: str = Strategies.soft_totals_strategy[hand_value_str][dealer_card_val]
        basic_strat = _apply_s17_override('soft', hand_value_str, dealer_card_val,
                                          basic_strat)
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
                if len(current_hand.cards) == 2 and _double_allowed(current_hand):
                    return Actions.DOUBLE
                return Actions.STAND
        action = STRING_TO_ACTION[basic_strat]
        # Downgrade DOUBLE to HIT/STAND if doubling not allowed by ruleset.
        if action == Actions.DOUBLE and not _double_allowed(current_hand):
            action = Actions.STAND if hand_value >= 18 else Actions.HIT
        return action

    # Hard totals
    if hand_value < 8:
        return Actions.HIT
    if hand_value > 17:
        return Actions.STAND

    basic_strat = Strategies.hard_totals_strategy[hand_value_str][dealer_card_val]
    basic_strat = _apply_s17_override('hard', hand_value_str, dealer_card_val,
                                      basic_strat)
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
                if len(current_hand.cards) == 2 and _double_allowed(current_hand):
                    return Actions.DOUBLE
                return Actions.HIT

    assert STRING_TO_ACTION[basic_strat] != Actions.NOSPLIT
    action = STRING_TO_ACTION[basic_strat]
    # Downgrade DOUBLE to HIT if doubling not allowed by ruleset.
    if action == Actions.DOUBLE and not _double_allowed(current_hand):
        action = Actions.HIT
    return action
