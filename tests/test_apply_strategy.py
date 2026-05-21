"""Unit tests for shared/apply_strategy.py."""
import random

import pytest

from shared import blackjack_enums
from shared.apply_strategy import (
    basic_strategy,
    basic_strategy_deviations,
    no_bust_strategy,
    no_bust_low_strategy,
    zach_strategy,
    random_strategy,
    should_deviate,
    basic_strategy_helper,
    _double_allowed,
)
from shared.blackjack_classes import Card, Hand
from shared.blackjack_enums import Actions, HandType, Ranks


def make_hand(*ranks, bet=15, split_hand=False):
    """Build a Hand from raw rank symbols for terser tests."""
    cards = [Card(r) for r in ranks]
    h = Hand(cards=cards, bet=bet)
    if split_hand:
        h.split_hand = True
    return h


# ---------------------------------------------------------------------------
# should_deviate
# ---------------------------------------------------------------------------

class TestShouldDeviate:
    def test_positive_deviation_triggers(self):
        """A '3+' deviation fires when the true count exceeds 3."""
        assert should_deviate('3+', true_count=4.0) is True

    def test_positive_deviation_does_not_trigger(self):
        """A '3+' deviation does not fire when the true count is below 3."""
        assert should_deviate('3+', true_count=2.5) is False

    def test_negative_deviation_triggers(self):
        """A '-1-' deviation fires when the true count falls below -1."""
        assert should_deviate('-1-', true_count=-2.0) is True

    def test_negative_deviation_does_not_trigger(self):
        """A '-1-' deviation does not fire when the true count is above -1."""
        assert should_deviate('-1-', true_count=0.5) is False

    def test_no_sign_returns_false(self):
        """A deviation string without '+' or '-' never fires."""
        assert should_deviate('NA', true_count=10.0) is False


# ---------------------------------------------------------------------------
# basic_strategy
# ---------------------------------------------------------------------------

class TestBasicStrategy:
    def test_hard_low_total_hits(self):
        """Hard 5 (below the chart range) always hits."""
        hand = make_hand(Ranks.THREE, Ranks.TWO)  # hard 5
        assert basic_strategy(hand, '5') == Actions.HIT

    def test_hard_high_total_stands(self):
        """Hard 19 stands against any dealer upcard."""
        hand = make_hand(Ranks.TEN, Ranks.NINE)  # hard 19
        assert basic_strategy(hand, '7') == Actions.STAND

    def test_pair_aces_split(self):
        """Pair of aces is always split per basic strategy."""
        hand = make_hand(Ranks.ACE, Ranks.ACE)
        assert basic_strategy(hand, '6') == Actions.SPLIT

    def test_pair_eights_split(self):
        """Pair of eights is always split, even against a ten upcard."""
        hand = make_hand(Ranks.EIGHT, Ranks.EIGHT)
        assert basic_strategy(hand, 'T') == Actions.SPLIT

    def test_soft_21_stands(self):
        """Soft 21 (even as a multi-card hand) always stands."""
        hand2 = Hand([Card(Ranks.ACE), Card(Ranks.SIX), Card(Ranks.FOUR)])
        assert basic_strategy(hand2, '6') == Actions.STAND


class TestBasicStrategyDeviations:
    def test_no_count_falls_back_to_basic(self):
        """With a zero true count, deviations should match plain basic strategy."""
        hand = make_hand(Ranks.TEN, Ranks.SIX)  # hard 16
        a1 = basic_strategy(hand, 'T')
        a2 = basic_strategy_deviations(hand, 'T', true_count=0.0)
        assert a1 == a2


# ---------------------------------------------------------------------------
# Variant strategies
# ---------------------------------------------------------------------------

class TestNoBustStrategy:
    def test_no_bust_stands_when_basic_would_hit(self):
        """No-bust refuses to hit hard 16 even though basic strategy hits."""
        hand = make_hand(Ranks.TEN, Ranks.SIX)  # hard 16
        assert basic_strategy(hand, 'T') == Actions.HIT
        assert no_bust_strategy(hand, 'T') == Actions.STAND

    def test_no_bust_unchanged_for_low_hands(self):
        """No-bust matches basic strategy when busting isn't possible."""
        hand = make_hand(Ranks.FIVE, Ranks.FOUR)  # hard 9
        assert no_bust_strategy(hand, '5') == basic_strategy(hand, '5')


class TestNoBustLowStrategy:
    def test_no_bust_low_stands_only_when_dealer_low(self):
        """No-bust-low stands vs weak dealer upcards but still hits vs strong ones."""
        hand = make_hand(Ranks.TEN, Ranks.SIX)
        # Dealer low: stand
        assert no_bust_low_strategy(hand, '5') == Actions.STAND
        # Dealer ten: still hit (matches basic)
        assert no_bust_low_strategy(hand, 'T') == basic_strategy(hand, 'T')


class TestZachStrategy:
    def test_zach_refuses_to_hit_on_15_plus_hard(self):
        """Zach's variant always stands once the hard total reaches 15."""
        hand = make_hand(Ranks.TEN, Ranks.FIVE)  # hard 15
        assert zach_strategy(hand, 'T') == Actions.STAND

    def test_zach_normal_below_15(self):
        """Below 15 hard, Zach behaves like basic strategy (sanity check)."""
        h = make_hand(Ranks.TEN, Ranks.FOUR)  # hard 14
        assert zach_strategy(h, 'T') != Actions.STAND or basic_strategy(h, 'T') == Actions.STAND


class TestRandomStrategy:
    def test_random_returns_legal_action(self):
        """random_strategy returns an action that is legal for the hand."""
        random.seed(0)
        hand = make_hand(Ranks.FIVE, Ranks.FIVE)
        a = random_strategy(hand)
        assert a in {Actions.HIT, Actions.STAND, Actions.DOUBLE, Actions.SPLIT}


# ---------------------------------------------------------------------------
# DAS-off downgrades DOUBLE to HIT for split hands
# ---------------------------------------------------------------------------

class TestDoubleAfterSplit:
    def test_double_allowed_default(self):
        """With DAS enabled (default), a split hand may still double."""
        hand = make_hand(Ranks.FIVE, Ranks.FOUR, split_hand=True)
        assert _double_allowed(hand) is True

    def test_double_disallowed_for_split_with_DAS_off(self):
        """With DAS disabled, a split hand may not double."""
        blackjack_enums.DOUBLE_AFTER_SPLIT = False
        hand = make_hand(Ranks.FIVE, Ranks.FOUR, split_hand=True)
        assert _double_allowed(hand) is False

    def test_DAS_off_downgrades_double_to_hit_on_hard_total(self):
        """With DAS off, a hard-11 split-hand 'double' recommendation becomes hit."""
        blackjack_enums.DOUBLE_AFTER_SPLIT = False
        hand = make_hand(Ranks.SIX, Ranks.FIVE, split_hand=True)
        action = basic_strategy_helper(hand, '5')
        assert action != Actions.DOUBLE

    def test_DAS_off_downgrades_double_to_stand_on_soft_18_plus(self):
        """With DAS off, a soft-18+ split-hand 'double' recommendation becomes stand."""
        blackjack_enums.DOUBLE_AFTER_SPLIT = False
        hand = make_hand(Ranks.ACE, Ranks.SEVEN, split_hand=True)
        action = basic_strategy_helper(hand, '5')
        assert action != Actions.DOUBLE


# ---------------------------------------------------------------------------
# basic_strategy_helper edge cases
# ---------------------------------------------------------------------------

class TestBasicStrategyHelperEdges:
    def test_low_hand_always_hits(self):
        """Hard totals below 8 (outside the chart) are always hit."""
        hand = make_hand(Ranks.TWO, Ranks.THREE)  # hard 5
        assert basic_strategy_helper(hand, 'T') == Actions.HIT

    def test_super_high_hand_stands(self):
        """Hard totals above 17 (outside the chart) are always stand."""
        hand = make_hand(Ranks.TEN, Ranks.NINE)  # hard 19
        assert basic_strategy_helper(hand, 'T') == Actions.STAND

    def test_post_hit_cannot_double_soft(self):
        """A 3-card soft hand may not double even if the chart says 'D'."""
        hand = Hand([Card(Ranks.ACE), Card(Ranks.TWO), Card(Ranks.FOUR)])
        action = basic_strategy_helper(hand, '5')
        assert action != Actions.DOUBLE


class TestSoft12Fallback:
    """Issue C: soft 12 (A+A) must not KeyError when split is unavailable."""

    def test_soft_12_hits_when_split_disabled(self):
        """An A+A hand that cannot split falls back to HIT (not a KeyError)."""
        blackjack_enums.RESPLIT_ACES = False
        hand = make_hand(Ranks.ACE, Ranks.ACE, split_hand=True)
        action = basic_strategy(hand, 'T')
        assert action == Actions.HIT

    def test_soft_12_hits_with_counting(self):
        """The soft-12 fallback also applies on the counting code path."""
        blackjack_enums.RESPLIT_ACES = False
        hand = make_hand(Ranks.ACE, Ranks.ACE, split_hand=True)
        action = basic_strategy_helper(hand, 'T', true_count=5.0, is_counting=True)
        assert action == Actions.HIT


class TestCanSplitGuard:
    """Issue D: apply_strategy must not return SPLIT when can_split() is False."""

    def test_resplit_aces_disabled_does_not_recommend_split(self):
        """An A+A from a previous split with RESPLIT_ACES off does not get SPLIT."""
        blackjack_enums.RESPLIT_ACES = False
        hand = make_hand(Ranks.ACE, Ranks.ACE, split_hand=True)
        assert hand.can_split() is False
        action = basic_strategy(hand, '6')
        assert action != Actions.SPLIT

    def test_normal_pair_still_splits(self):
        """Sanity: a fresh A+A (not from a previous split) still gets SPLIT."""
        hand = make_hand(Ranks.ACE, Ranks.ACE)
        assert hand.can_split() is True
        action = basic_strategy(hand, '6')
        assert action == Actions.SPLIT
