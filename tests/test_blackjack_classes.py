"""Unit tests for shared/blackjack_classes.py."""
import pytest

from shared import blackjack_classes
from shared.blackjack_classes import (
    ActionExpectations, Card, Hand, Shoe,
)
from shared.blackjack_enums import Actions, HandType, Ranks, Results, Suits


# --------------------------------------------------------------------------- #
# Card
# --------------------------------------------------------------------------- #
def test_card_value_ten_ranks():
    assert Card(Ranks.TEN).get_card_value() == 10
    assert Card(Ranks.JACK).get_card_value() == 10
    assert Card(Ranks.QUEEN).get_card_value() == 10
    assert Card(Ranks.KING).get_card_value() == 10


def test_card_value_ace_is_rank_marker():
    # Aces return the Ranks.ACE sentinel rather than a number.
    assert Card(Ranks.ACE).get_card_value() == Ranks.ACE


def test_card_value_number_card():
    assert Card(Ranks.FIVE).get_card_value() == 5


def test_card_equality_is_by_rank_only():
    assert Card(Ranks.TEN, Suits.SPADES) == Card(Ranks.TEN, Suits.HEARTS)
    # Different ranks are not equal even if both are ten-valued.
    assert Card(Ranks.TEN) != Card(Ranks.KING)


# --------------------------------------------------------------------------- #
# Hand totals / classification
# --------------------------------------------------------------------------- #
def test_hard_total():
    hand = Hand([Card(Ranks.TEN), Card(Ranks.SEVEN)])
    assert hand.total == 17
    assert hand.hand_type == HandType.HARD


def test_soft_total():
    hand = Hand([Card(Ranks.ACE), Card(Ranks.SIX)])
    assert hand.total == 17
    assert hand.hand_type == HandType.SOFT


def test_blackjack_detection():
    hand = Hand([Card(Ranks.ACE), Card(Ranks.KING)])
    assert hand.total == HandType.BLACKJACK
    assert hand.hand_type == HandType.BLACKJACK
    assert hand.can_get_more is False


def test_bust_detection():
    hand = Hand([Card(Ranks.TEN), Card(Ranks.TEN), Card(Ranks.FIVE)])
    assert hand.total == HandType.BUST
    assert hand.hand_type == HandType.BUST
    assert hand.result == Results.LOSE
    assert hand.can_get_more is False


def test_ace_demotes_to_avoid_bust():
    # A,6,10 -> ace counts as 1 -> hard 17
    hand = Hand([Card(Ranks.ACE), Card(Ranks.SIX), Card(Ranks.TEN)])
    assert hand.total == 17
    assert hand.hand_type == HandType.HARD


def test_get_best_hard_total_counts_ace_as_one():
    hand = Hand([Card(Ranks.ACE), Card(Ranks.ACE)])
    assert hand.get_best_hard_total() == 2


# --------------------------------------------------------------------------- #
# Simulated hand generators
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize('value', [4, 5, 12, 15, 20, 21])
def test_generate_simulated_hard_hand(value):
    hand = Hand.generate_simulated_hard_hand(value)
    assert hand.total == value
    assert hand.hand_type == HandType.HARD


@pytest.mark.parametrize('value', [12, 13, 18, 21])
def test_generate_simulated_soft_hand(value):
    hand = Hand.generate_simulated_soft_hand(value)
    # value 12 is the A,A special case (soft 12)
    assert hand.total == value


def test_generate_simulated_split_hand_pairs():
    hand = Hand.generate_simulated_split_hand(8)
    assert len(hand) == 2
    assert hand.cards[0] == hand.cards[1]
    aces = Hand.generate_simulated_split_hand('A')
    assert all(card.rank == Ranks.ACE for card in aces.cards)


# --------------------------------------------------------------------------- #
# can_split / can_double
# --------------------------------------------------------------------------- #
def test_can_split_true_for_pair():
    assert Hand([Card(Ranks.EIGHT), Card(Ranks.EIGHT)]).can_split() is True


def test_can_split_false_for_non_pair():
    assert Hand([Card(Ranks.EIGHT), Card(Ranks.NINE)]).can_split() is False


def test_can_double_two_cards():
    assert Hand([Card(Ranks.FIVE), Card(Ranks.SIX)]).can_double() is True
    hand = Hand([Card(Ranks.FIVE), Card(Ranks.SIX), Card(Ranks.TWO)])
    assert hand.can_double() is False


# --------------------------------------------------------------------------- #
# dealer_stand respects HIT_SOFT_17 / DEALER_STAND
# --------------------------------------------------------------------------- #
def _dealer_hand(ranks):
    hand = Hand([Card(r) for r in ranks], dealer=True)
    hand.total = hand.get_best_total()
    return hand


def test_dealer_stands_on_hard_17_and_above():
    assert _dealer_hand([Ranks.TEN, Ranks.SEVEN]).dealer_stand() is True
    assert _dealer_hand([Ranks.TEN, Ranks.EIGHT]).dealer_stand() is True


def test_dealer_hits_below_threshold():
    assert _dealer_hand([Ranks.TEN, Ranks.SIX]).dealer_stand() is False


def test_dealer_hits_soft_17_by_default():
    # Default rules HIT_SOFT_17 = True
    assert _dealer_hand([Ranks.ACE, Ranks.SIX]).dealer_stand() is False


def test_dealer_stands_soft_17_when_rule_disabled(monkeypatch):
    monkeypatch.setattr(blackjack_classes, 'HIT_SOFT_17', False)
    assert _dealer_hand([Ranks.ACE, Ranks.SIX]).dealer_stand() is True


def test_dealer_stand_threshold_configurable(monkeypatch):
    monkeypatch.setattr(blackjack_classes, 'DEALER_STAND', 16)
    # With a stand-on-16 rule the dealer now stands on hard 16.
    assert _dealer_hand([Ranks.TEN, Ranks.SIX]).dealer_stand() is True


# --------------------------------------------------------------------------- #
# split() respects ONE_CARD_AFTER_ACE_SPLIT
# --------------------------------------------------------------------------- #
def test_split_aces_one_card_default():
    hand = Hand([Card(Ranks.ACE), Card(Ranks.ACE)])
    new_hand = hand.split()
    # Default ONE_CARD_AFTER_ACE_SPLIT = True -> neither hand may draw.
    assert hand.can_get_more is False
    assert new_hand.can_get_more is False


def test_split_aces_can_draw_when_rule_disabled(monkeypatch):
    monkeypatch.setattr(blackjack_classes, 'ONE_CARD_AFTER_ACE_SPLIT', False)
    hand = Hand([Card(Ranks.ACE), Card(Ranks.ACE)])
    new_hand = hand.split()
    assert hand.can_get_more is True
    assert new_hand.can_get_more is True


def test_split_non_ace_keeps_drawing():
    hand = Hand([Card(Ranks.EIGHT), Card(Ranks.EIGHT)])
    new_hand = hand.split()
    assert hand.can_get_more is True
    assert new_hand.can_get_more is True
    assert hand.split_hand and new_hand.split_hand


# --------------------------------------------------------------------------- #
# split_until_cannot_split respects MAX_SPLIT / RESPLIT_ACES
# --------------------------------------------------------------------------- #
def _stacked_shoe(rank, count=60):
    shoe = Shoe(num_decks=1)
    shoe.shoe = [Card(rank) for _ in range(count)]
    return shoe


def test_split_until_cannot_split_respects_max_split(monkeypatch):
    monkeypatch.setattr(blackjack_classes, 'MAX_SPLIT', 3)
    shoe = _stacked_shoe(Ranks.EIGHT)
    hands = Hand.split_until_cannot_split([Hand.generate_simulated_split_hand(8)], shoe)
    assert len(hands) == 3


def test_split_until_cannot_split_max_split_four(monkeypatch):
    monkeypatch.setattr(blackjack_classes, 'MAX_SPLIT', 4)
    shoe = _stacked_shoe(Ranks.EIGHT)
    hands = Hand.split_until_cannot_split([Hand.generate_simulated_split_hand(8)], shoe)
    assert len(hands) == 4


def test_resplit_aces_disabled(monkeypatch):
    # Allow drawing after ace split so the resplit branch is reachable.
    monkeypatch.setattr(blackjack_classes, 'ONE_CARD_AFTER_ACE_SPLIT', False)
    monkeypatch.setattr(blackjack_classes, 'RESPLIT_ACES', False)
    monkeypatch.setattr(blackjack_classes, 'MAX_SPLIT', 4)
    shoe = _stacked_shoe(Ranks.ACE)
    hands = Hand.split_until_cannot_split([Hand.generate_simulated_split_hand('A')], shoe)
    # First split is always allowed; re-splitting the resulting ace pairs is not.
    assert len(hands) == 2


def test_resplit_aces_enabled(monkeypatch):
    monkeypatch.setattr(blackjack_classes, 'ONE_CARD_AFTER_ACE_SPLIT', False)
    monkeypatch.setattr(blackjack_classes, 'RESPLIT_ACES', True)
    monkeypatch.setattr(blackjack_classes, 'MAX_SPLIT', 4)
    shoe = _stacked_shoe(Ranks.ACE)
    hands = Hand.split_until_cannot_split([Hand.generate_simulated_split_hand('A')], shoe)
    assert len(hands) == 4


# --------------------------------------------------------------------------- #
# Hand actions
# --------------------------------------------------------------------------- #
def test_hit_appends_and_updates_total():
    hand = Hand([Card(Ranks.FIVE), Card(Ranks.SIX)])
    hand.hit(Card(Ranks.TWO))
    assert len(hand) == 3
    assert hand.total == 13


def test_double_doubles_bet_and_locks_hand():
    hand = Hand([Card(Ranks.FIVE), Card(Ranks.SIX)], bet=10)
    hand.double(Card(Ranks.TEN))
    assert hand.bet == 20
    assert hand.doubled_hand is True
    assert hand.can_get_more is False


def test_stand_locks_hand():
    hand = Hand([Card(Ranks.TEN), Card(Ranks.TEN)])
    hand.stand()
    assert hand.can_get_more is False


# --------------------------------------------------------------------------- #
# Shoe
# --------------------------------------------------------------------------- #
def test_shoe_build_size():
    shoe = Shoe(num_decks=2)
    assert len(shoe) == 2 * 52


def test_shoe_deal_reduces_size():
    shoe = Shoe(num_decks=1)
    start = len(shoe)
    card = shoe.deal_one()
    assert isinstance(card, Card)
    assert len(shoe) == start - 1


def test_shoe_build_deck_excludes_none_suit():
    shoe = Shoe(num_decks=1)
    assert all(card.suit != Suits.NONE for card in shoe.shoe)


# --------------------------------------------------------------------------- #
# ActionExpectations
# --------------------------------------------------------------------------- #
def test_action_expectations_bool():
    assert bool(ActionExpectations()) is False
    assert bool(ActionExpectations(hit=0.1, stand=0.2)) is True


def test_get_max_prefers_double_when_allowed():
    ae = ActionExpectations(hit=0.1, stand=0.2, double=0.9, split=None)
    assert ae.get_max(can_double=True, can_split=False) == (Actions.DOUBLE, 0.9)
    # When doubling is not allowed, fall back to the next best (stand).
    assert ae.get_max(can_double=False, can_split=False) == (Actions.STAND, 0.2)


def test_get_max_split_only_when_allowed():
    ae = ActionExpectations(hit=0.1, stand=0.2, double=0.3, split=0.95)
    assert ae.get_max(can_double=True, can_split=True) == (Actions.SPLIT, 0.95)
    assert ae.get_max(can_double=True, can_split=False) == (Actions.DOUBLE, 0.3)
