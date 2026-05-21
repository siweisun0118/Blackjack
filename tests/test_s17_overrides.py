"""Tests for the S17 strategy overrides (issues.txt Issue 10)."""
import pytest

from shared import blackjack_enums
from shared.apply_strategy import basic_strategy, _apply_s17_override
from shared.blackjack_classes import Card, Hand
from shared.blackjack_enums import Actions, Ranks


def _hand(*ranks):
    """Build a simple Hand from raw rank symbols for terser tests."""
    return Hand(cards=[Card(r) for r in ranks])


class TestS17OverridesH17Mode:
    def test_h17_returns_original(self):
        """When HIT_SOFT_17 is True the override layer is a no-op."""
        blackjack_enums.HIT_SOFT_17 = True
        result = _apply_s17_override('hard', '11', 'A', 'D')
        assert result == 'D'


class TestS17OverridesS17Mode:
    def setup_method(self):
        """Force S17 (HIT_SOFT_17=False) before each test in this class."""
        blackjack_enums.HIT_SOFT_17 = False

    def test_hard_11_vs_ace_downgrades_to_hit(self):
        """S17: hard 11 vs Ace downgrades 'D' to 'H'."""
        result = _apply_s17_override('hard', '11', 'A', 'D')
        assert result == 'H'

    def test_soft_18_vs_ace_overrides_to_stand(self):
        """S17: soft 18 vs Ace overrides 'H' to 'S'."""
        result = _apply_s17_override('soft', '18', 'A', 'H')
        assert result == 'S'

    def test_soft_19_vs_6_overrides_to_stand(self):
        """S17: soft 19 vs 6 overrides 'D' to 'S'."""
        result = _apply_s17_override('soft', '19', '6', 'D')
        assert result == 'S'

    def test_unaffected_cell_passes_through(self):
        """A cell that S17 doesn't change passes through unaltered."""
        result = _apply_s17_override('hard', '11', '5', 'D')
        assert result == 'D'


class TestS17AffectsBasicStrategy:
    def test_s17_hard_11_vs_ace_yields_hit(self):
        """End-to-end: under S17, basic_strategy returns HIT on hard 11 vs A."""
        blackjack_enums.HIT_SOFT_17 = False
        hand = _hand(Ranks.THREE, Ranks.EIGHT)
        action = basic_strategy(hand, 'A')
        assert action == Actions.HIT

    def test_h17_hard_11_vs_ace_yields_double(self):
        """End-to-end: under H17, basic_strategy returns DOUBLE on hard 11 vs A."""
        blackjack_enums.HIT_SOFT_17 = True
        hand = _hand(Ranks.THREE, Ranks.EIGHT)
        action = basic_strategy(hand, 'A')
        assert action == Actions.DOUBLE

    def test_s17_soft_18_vs_ace_yields_stand(self):
        """End-to-end: under S17, basic_strategy returns STAND on soft 18 vs A."""
        blackjack_enums.HIT_SOFT_17 = False
        hand = _hand(Ranks.ACE, Ranks.SEVEN)
        action = basic_strategy(hand, 'A')
        assert action == Actions.STAND
