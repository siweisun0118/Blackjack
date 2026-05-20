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
    """All ten-valued ranks (10/J/Q/K) report a card value of 10."""
    assert Card(Ranks.TEN).get_card_value() == 10
    assert Card(Ranks.JACK).get_card_value() == 10
    assert Card(Ranks.QUEEN).get_card_value() == 10
    assert Card(Ranks.KING).get_card_value() == 10


def test_card_value_ace_is_rank_marker():
    """An ace's value is the Ranks.ACE sentinel rather than a number."""
    assert Card(Ranks.ACE).get_card_value() == Ranks.ACE


def test_card_value_number_card():
    """A numeric card reports its face value."""
    assert Card(Ranks.FIVE).get_card_value() == 5


def test_card_equality_is_by_rank_only():
    """Cards compare equal by rank (ignoring suit) and unequal across ranks."""
    assert Card(Ranks.TEN, Suits.SPADES) == Card(Ranks.TEN, Suits.HEARTS)
    # Different ranks are not equal even if both are ten-valued.
    assert Card(Ranks.TEN) != Card(Ranks.KING)


# --------------------------------------------------------------------------- #
# Hand totals / classification
# --------------------------------------------------------------------------- #
def test_hard_total():
    """A hand with no usable ace is totalled and classified as HARD."""
    hand = Hand([Card(Ranks.TEN), Card(Ranks.SEVEN)])
    assert hand.total == 17
    assert hand.hand_type == HandType.HARD


def test_soft_total():
    """An ace counted as 11 yields a SOFT hand with the higher total."""
    hand = Hand([Card(Ranks.ACE), Card(Ranks.SIX)])
    assert hand.total == 17
    assert hand.hand_type == HandType.SOFT


def test_blackjack_detection():
    """A two-card ace+ten is detected as a blackjack that cannot draw."""
    hand = Hand([Card(Ranks.ACE), Card(Ranks.KING)])
    assert hand.total == HandType.BLACKJACK
    assert hand.hand_type == HandType.BLACKJACK
    assert hand.can_get_more is False


def test_bust_detection():
    """A hand over 21 is marked BUST, loses, and cannot draw further."""
    hand = Hand([Card(Ranks.TEN), Card(Ranks.TEN), Card(Ranks.FIVE)])
    assert hand.total == HandType.BUST
    assert hand.hand_type == HandType.BUST
    assert hand.result == Results.LOSE
    assert hand.can_get_more is False


def test_ace_demotes_to_avoid_bust():
    """An ace is counted as 1 (not 11) when 11 would bust the hand."""
    # A,6,10 -> ace counts as 1 -> hard 17
    hand = Hand([Card(Ranks.ACE), Card(Ranks.SIX), Card(Ranks.TEN)])
    assert hand.total == 17
    assert hand.hand_type == HandType.HARD


def test_get_best_hard_total_counts_ace_as_one():
    """get_best_hard_total treats every ace as 1 regardless of soft value."""
    hand = Hand([Card(Ranks.ACE), Card(Ranks.ACE)])
    assert hand.get_best_hard_total() == 2


# --------------------------------------------------------------------------- #
# Simulated hand generators
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize('value', [4, 5, 12, 15, 20, 21])
def test_generate_simulated_hard_hand(value):
    """generate_simulated_hard_hand builds a HARD hand of the requested total."""
    hand = Hand.generate_simulated_hard_hand(value)
    assert hand.total == value
    assert hand.hand_type == HandType.HARD


@pytest.mark.parametrize('value', [12, 13, 18, 21])
def test_generate_simulated_soft_hand(value):
    """generate_simulated_soft_hand builds a hand with the requested soft total."""
    hand = Hand.generate_simulated_soft_hand(value)
    # value 12 is the A,A special case (soft 12)
    assert hand.total == value


def test_generate_simulated_split_hand_pairs():
    """generate_simulated_split_hand builds a matching pair (incl. aces)."""
    hand = Hand.generate_simulated_split_hand(8)
    assert len(hand) == 2
    assert hand.cards[0] == hand.cards[1]
    aces = Hand.generate_simulated_split_hand('A')
    assert all(card.rank == Ranks.ACE for card in aces.cards)


# --------------------------------------------------------------------------- #
# can_split / can_double
# --------------------------------------------------------------------------- #
def test_can_split_true_for_pair():
    """A fresh two-card pair can be split."""
    assert Hand([Card(Ranks.EIGHT), Card(Ranks.EIGHT)]).can_split() is True


def test_can_split_false_for_non_pair():
    """A two-card non-pair cannot be split."""
    assert Hand([Card(Ranks.EIGHT), Card(Ranks.NINE)]).can_split() is False


def test_can_double_two_cards():
    """Doubling is allowed on two cards but not after a third card is drawn."""
    assert Hand([Card(Ranks.FIVE), Card(Ranks.SIX)]).can_double() is True
    hand = Hand([Card(Ranks.FIVE), Card(Ranks.SIX), Card(Ranks.TWO)])
    assert hand.can_double() is False


# --------------------------------------------------------------------------- #
# dealer_stand respects HIT_SOFT_17 / DEALER_STAND
# --------------------------------------------------------------------------- #
def _dealer_hand(ranks):
    """Build a dealer hand from the given ranks with its total computed."""
    hand = Hand([Card(r) for r in ranks], dealer=True)
    hand.total = hand.get_best_total()
    return hand


def test_dealer_stands_on_hard_17_and_above():
    """The dealer stands on hard 17 and higher totals."""
    assert _dealer_hand([Ranks.TEN, Ranks.SEVEN]).dealer_stand() is True
    assert _dealer_hand([Ranks.TEN, Ranks.EIGHT]).dealer_stand() is True


def test_dealer_hits_below_threshold():
    """The dealer hits a total below the stand threshold (hard 16)."""
    assert _dealer_hand([Ranks.TEN, Ranks.SIX]).dealer_stand() is False


def test_dealer_hits_soft_17_by_default():
    """With the default HIT_SOFT_17=True rule the dealer hits a soft 17."""
    # Default rules HIT_SOFT_17 = True
    assert _dealer_hand([Ranks.ACE, Ranks.SIX]).dealer_stand() is False


def test_dealer_stands_soft_17_when_rule_disabled(monkeypatch):
    """With HIT_SOFT_17=False the dealer stands on a soft 17."""
    monkeypatch.setattr(blackjack_classes, 'HIT_SOFT_17', False)
    assert _dealer_hand([Ranks.ACE, Ranks.SIX]).dealer_stand() is True


def test_dealer_stand_threshold_configurable(monkeypatch):
    """Lowering DEALER_STAND to 16 makes the dealer stand on hard 16."""
    monkeypatch.setattr(blackjack_classes, 'DEALER_STAND', 16)
    assert _dealer_hand([Ranks.TEN, Ranks.SIX]).dealer_stand() is True


# --------------------------------------------------------------------------- #
# split() respects ONE_CARD_AFTER_ACE_SPLIT
# --------------------------------------------------------------------------- #
def test_split_aces_one_card_default():
    """By default, splitting aces locks both hands to a single card."""
    hand = Hand([Card(Ranks.ACE), Card(Ranks.ACE)])
    new_hand = hand.split()
    assert hand.can_get_more is False
    assert new_hand.can_get_more is False


def test_split_aces_can_draw_when_rule_disabled(monkeypatch):
    """With ONE_CARD_AFTER_ACE_SPLIT=False, split aces may keep drawing."""
    monkeypatch.setattr(blackjack_classes, 'ONE_CARD_AFTER_ACE_SPLIT', False)
    hand = Hand([Card(Ranks.ACE), Card(Ranks.ACE)])
    new_hand = hand.split()
    assert hand.can_get_more is True
    assert new_hand.can_get_more is True


def test_split_non_ace_keeps_drawing():
    """Splitting a non-ace pair leaves both hands able to draw."""
    hand = Hand([Card(Ranks.EIGHT), Card(Ranks.EIGHT)])
    new_hand = hand.split()
    assert hand.can_get_more is True
    assert new_hand.can_get_more is True
    assert hand.split_hand and new_hand.split_hand


# --------------------------------------------------------------------------- #
# split_until_cannot_split respects MAX_SPLIT / RESPLIT_ACES
# --------------------------------------------------------------------------- #
def _stacked_shoe(rank, count=60):
    """Build a single-deck shoe stacked entirely with one rank."""
    shoe = Shoe(num_decks=1)
    shoe.shoe = [Card(rank) for _ in range(count)]
    return shoe


def test_split_until_cannot_split_respects_max_split(monkeypatch):
    """Repeated splitting stops at MAX_SPLIT hands (here 3)."""
    monkeypatch.setattr(blackjack_classes, 'MAX_SPLIT', 3)
    shoe = _stacked_shoe(Ranks.EIGHT)
    hands = Hand.split_until_cannot_split([Hand.generate_simulated_split_hand(8)], shoe)
    assert len(hands) == 3


def test_split_until_cannot_split_max_split_four(monkeypatch):
    """With MAX_SPLIT=4 a pair-rich shoe splits into exactly four hands."""
    monkeypatch.setattr(blackjack_classes, 'MAX_SPLIT', 4)
    shoe = _stacked_shoe(Ranks.EIGHT)
    hands = Hand.split_until_cannot_split([Hand.generate_simulated_split_hand(8)], shoe)
    assert len(hands) == 4


def test_resplit_aces_disabled(monkeypatch):
    """With RESPLIT_ACES=False, split aces are not re-split (first split only)."""
    # Allow drawing after ace split so the resplit branch is reachable.
    monkeypatch.setattr(blackjack_classes, 'ONE_CARD_AFTER_ACE_SPLIT', False)
    monkeypatch.setattr(blackjack_classes, 'RESPLIT_ACES', False)
    monkeypatch.setattr(blackjack_classes, 'MAX_SPLIT', 4)
    shoe = _stacked_shoe(Ranks.ACE)
    hands = Hand.split_until_cannot_split([Hand.generate_simulated_split_hand('A')], shoe)
    assert len(hands) == 2


def test_resplit_aces_enabled(monkeypatch):
    """With RESPLIT_ACES=True, split aces keep re-splitting up to MAX_SPLIT."""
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
    """Hitting appends a card and recomputes the hand total."""
    hand = Hand([Card(Ranks.FIVE), Card(Ranks.SIX)])
    hand.hit(Card(Ranks.TWO))
    assert len(hand) == 3
    assert hand.total == 13


def test_double_doubles_bet_and_locks_hand():
    """Doubling draws one card, doubles the bet, and locks the hand."""
    hand = Hand([Card(Ranks.FIVE), Card(Ranks.SIX)], bet=10)
    hand.double(Card(Ranks.TEN))
    assert hand.bet == 20
    assert hand.doubled_hand is True
    assert hand.can_get_more is False


def test_stand_locks_hand():
    """Standing prevents the hand from receiving more cards."""
    hand = Hand([Card(Ranks.TEN), Card(Ranks.TEN)])
    hand.stand()
    assert hand.can_get_more is False


# --------------------------------------------------------------------------- #
# Shoe
# --------------------------------------------------------------------------- #
def test_shoe_build_size():
    """A shoe holds num_decks * 52 cards after construction."""
    shoe = Shoe(num_decks=2)
    assert len(shoe) == 2 * 52


def test_shoe_deal_reduces_size():
    """Dealing a card returns a Card and shrinks the shoe by one."""
    shoe = Shoe(num_decks=1)
    start = len(shoe)
    card = shoe.deal_one()
    assert isinstance(card, Card)
    assert len(shoe) == start - 1


def test_shoe_build_deck_excludes_none_suit():
    """The debug-only NONE suit is never included in a built shoe."""
    shoe = Shoe(num_decks=1)
    assert all(card.suit != Suits.NONE for card in shoe.shoe)


# --------------------------------------------------------------------------- #
# ActionExpectations
# --------------------------------------------------------------------------- #
def test_action_expectations_bool():
    """An ActionExpectations is falsy until both hit and stand have data."""
    assert bool(ActionExpectations()) is False
    assert bool(ActionExpectations(hit=0.1, stand=0.2)) is True


def test_get_max_prefers_double_when_allowed():
    """get_max picks DOUBLE when allowed and best, else the next-best action."""
    ae = ActionExpectations(hit=0.1, stand=0.2, double=0.9, split=None)
    assert ae.get_max(can_double=True, can_split=False) == (Actions.DOUBLE, 0.9)
    # When doubling is not allowed, fall back to the next best (stand).
    assert ae.get_max(can_double=False, can_split=False) == (Actions.STAND, 0.2)


def test_get_max_split_only_when_allowed():
    """get_max only chooses SPLIT when splitting is permitted."""
    ae = ActionExpectations(hit=0.1, stand=0.2, double=0.3, split=0.95)
    assert ae.get_max(can_double=True, can_split=True) == (Actions.SPLIT, 0.95)
    assert ae.get_max(can_double=True, can_split=False) == (Actions.DOUBLE, 0.3)
