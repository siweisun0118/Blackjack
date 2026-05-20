"""Unit tests for shared/apply_strategy.py."""
import pytest

from shared import apply_strategy
from shared.apply_strategy import (
    basic_strategy, basic_strategy_deviations, basic_strategy_helper,
    no_bust_strategy, no_bust_low_strategy, random_strategy, should_deviate,
    zach_strategy,
)
from shared.blackjack_classes import Card, Hand, Strategies
from shared.blackjack_enums import (
    Actions, HandType, Ranks, STRING_TO_ACTION,
)


# --------------------------------------------------------------------------- #
# should_deviate
# --------------------------------------------------------------------------- #
def test_should_deviate_positive_side():
    """A '+' deviation triggers only when the true count strictly exceeds it."""
    assert should_deviate('4+', 5.0) is True   # count above threshold
    assert should_deviate('4+', 3.0) is False
    assert should_deviate('4+', 4.0) is False   # strictly greater required


def test_should_deviate_negative_side():
    """A '-' deviation triggers only when the true count is below it."""
    assert should_deviate('0-', -1.0) is True   # count below threshold
    assert should_deviate('0-', 1.0) is False


def test_should_deviate_no_directional_marker():
    """A deviation string without a +/- marker never triggers."""
    assert should_deviate('', 10.0) is False
    assert should_deviate('Y', 10.0) is False


# --------------------------------------------------------------------------- #
# random_strategy
# --------------------------------------------------------------------------- #
def test_random_strategy_returns_legal_action():
    """random_strategy on two cards returns only hit/stand/double."""
    hand = Hand([Card(Ranks.FIVE), Card(Ranks.SIX)])
    for _ in range(50):
        action = random_strategy(hand)
        assert action in {Actions.HIT, Actions.STAND, Actions.DOUBLE}


def test_random_strategy_allows_split_on_pair():
    """random_strategy can return SPLIT when the hand is a pair."""
    hand = Hand([Card(Ranks.EIGHT), Card(Ranks.EIGHT)])
    seen = {random_strategy(hand) for _ in range(200)}
    assert Actions.SPLIT in seen


def test_random_strategy_no_split_or_double_after_three_cards():
    """With three cards random_strategy returns only hit or stand."""
    hand = Hand([Card(Ranks.FIVE), Card(Ranks.FIVE), Card(Ranks.TWO)])
    for _ in range(50):
        assert random_strategy(hand) in {Actions.HIT, Actions.STAND}


# --------------------------------------------------------------------------- #
# basic_strategy_helper (hard/soft/split, terminal cases)
# --------------------------------------------------------------------------- #
def test_low_hard_total_always_hits():
    """A hard total below 8 always hits regardless of the dealer card."""
    hand = Hand([Card(Ranks.TWO), Card(Ranks.THREE)])   # hard 5
    assert basic_strategy_helper(hand, 'T') == Actions.HIT


def test_high_hard_total_always_stands():
    """A hard total above 17 always stands."""
    hand = Hand([Card(Ranks.TEN), Card(Ranks.NINE)])   # hard 19
    assert basic_strategy_helper(hand, 'T') == Actions.STAND


def test_soft_21_stands():
    """A soft 21 always stands."""
    hand = Hand.generate_simulated_soft_hand(21)
    assert basic_strategy_helper(hand, 'T') == Actions.STAND


def test_pair_of_aces_splits():
    """A pair of aces is always split under basic strategy."""
    hand = Hand([Card(Ranks.ACE), Card(Ranks.ACE)])
    assert basic_strategy(hand, 'T') == Actions.SPLIT


def test_hard_total_matches_loaded_table():
    """A two-card hard total returns exactly the loaded basic-strategy entry."""
    hand = Hand([Card(Ranks.TEN), Card(Ranks.SIX)])
    expected = STRING_TO_ACTION[Strategies.hard_totals_strategy['16']['T']]
    assert basic_strategy(hand, 'T') == expected


def test_double_downgraded_to_hit_after_three_cards():
    """A 'double' table entry becomes a hit once the hand has three cards."""
    hand = Hand([Card(Ranks.FIVE), Card(Ranks.FOUR), Card(Ranks.TWO)])  # hard 11
    if Strategies.hard_totals_strategy['11']['6'] == 'D':
        assert basic_strategy(hand, '6') == Actions.HIT


# --------------------------------------------------------------------------- #
# Counting deviations
# --------------------------------------------------------------------------- #
def test_no_deviation_at_count_zero_matches_basic():
    """At true count 0 no deviation fires, so counting equals basic strategy."""
    for cards, dealer in [
        ([Card(Ranks.TEN), Card(Ranks.SIX)], 'T'),
        ([Card(Ranks.TEN), Card(Ranks.TWO)], '3'),
        ([Card(Ranks.ACE), Card(Ranks.SEVEN)], '9'),
    ]:
        hand_a = Hand([Card(c.rank) for c in cards])
        hand_b = Hand([Card(c.rank) for c in cards])
        assert basic_strategy_deviations(hand_a, dealer, 0.0) == \
            basic_strategy(hand_b, dealer)


# --------------------------------------------------------------------------- #
# Variant strategies: overrides relative to basic strategy
# --------------------------------------------------------------------------- #
def test_no_bust_stands_instead_of_busting():
    """no_bust converts a basic-strategy hit on a stiff hard total into a stand."""
    hand = Hand([Card(Ranks.TEN), Card(Ranks.SIX)])   # hard 16
    base = basic_strategy(hand, 'T')
    result = no_bust_strategy(Hand([Card(Ranks.TEN), Card(Ranks.SIX)]), 'T')
    if base == Actions.HIT:
        assert result == Actions.STAND
    else:
        assert result == base


def test_no_bust_low_only_overrides_for_low_dealer():
    """no_bust_low only refuses to bust when the dealer shows a low card."""
    # hard 12 vs 3: basic hits; dealer card is low -> override to STAND.
    base_low = basic_strategy(Hand([Card(Ranks.TEN), Card(Ranks.TWO)]), '3')
    res_low = no_bust_low_strategy(Hand([Card(Ranks.TEN), Card(Ranks.TWO)]), '3')
    if base_low == Actions.HIT:
        assert res_low == Actions.STAND
    # hard 12 vs ten: dealer high -> no override, follows basic.
    base_high = basic_strategy(Hand([Card(Ranks.TEN), Card(Ranks.TWO)]), 'T')
    res_high = no_bust_low_strategy(Hand([Card(Ranks.TEN), Card(Ranks.TWO)]), 'T')
    assert res_high == base_high


def test_zach_refuses_to_hit_fifteen_or_higher():
    """Zach's strategy stands instead of hitting a hard 15 or higher."""
    hand = Hand([Card(Ranks.TEN), Card(Ranks.FIVE)])   # hard 15
    base = basic_strategy(hand, 'T')
    result = zach_strategy(Hand([Card(Ranks.TEN), Card(Ranks.FIVE)]), 'T')
    if base == Actions.HIT:
        assert result == Actions.STAND


def test_variant_strategies_do_not_touch_soft_hands():
    """Variant strategies leave soft hands to play exactly as basic strategy."""
    # Soft 18 vs 9: variants only override hard-total hits, so soft play is basic.
    soft = Hand([Card(Ranks.ACE), Card(Ranks.SEVEN)])
    base = basic_strategy(Hand([Card(Ranks.ACE), Card(Ranks.SEVEN)]), '9')
    assert soft.hand_type == HandType.SOFT
    assert no_bust_strategy(soft, '9') == base
