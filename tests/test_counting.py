"""Tests for correct card counting in shared/game.py.

Key invariant: at the end of a round the running count must equal the sum of the
count-values of every card that has left the shoe (each dealt card counted
exactly once). This validates the dealer-hole-card fix (Issue 2): the hole card
is counted once and the upcard is not double-counted.
"""
import random

from shared.blackjack_classes import Card, Shoe
from shared.blackjack_enums import (
    CARDS_IN_DECK, NEGATIVE_COUNTS, POSITIVE_COUNTS, Ranks, StrategyType,
)
from shared.game import Game
from shared.player import Player


def _count_value(card):
    """Hi-Lo value: low cards (2-6) +1, high cards (10/face/ace) -1, else 0."""
    if card.rank in NEGATIVE_COUNTS:
        return -1
    if card.rank in POSITIVE_COUNTS:
        return 1
    return 0


def _deck_sum(cards):
    """Sum the Hi-Lo count values of a collection of cards."""
    return sum(_count_value(c) for c in cards)


def _fresh_game(num_players=3, seed=0):
    """Build a seeded game with the given number of basic-strategy players."""
    random.seed(seed)
    players = [Player(f'P{i}', StrategyType.BASIC, 1) for i in range(num_players)]
    return Game(players=players)


def _play_one_round(game):
    """Run a single round (deal, play, determine winners, payout)."""
    game.deal()
    game.play_hands()
    game.determine_winners()
    game.payout_players()


# --------------------------------------------------------------------------- #
# get_next_card primitives
# --------------------------------------------------------------------------- #
def test_low_card_increments_count():
    """Dealing a low card (2-6) increases the running count by one."""
    game = _fresh_game(num_players=1)
    game.shoe.shoe = [Card(Ranks.FIVE)]
    game.get_next_card()
    assert game.count == 1


def test_high_card_decrements_count():
    """Dealing a high card (10/face/ace) decreases the running count by one."""
    game = _fresh_game(num_players=1)
    game.shoe.shoe = [Card(Ranks.KING)]
    game.get_next_card()
    assert game.count == -1


def test_neutral_card_does_not_change_count():
    """Dealing a neutral card (7-9) leaves the running count unchanged."""
    game = _fresh_game(num_players=1)
    game.shoe.shoe = [Card(Ranks.EIGHT)]
    game.get_next_card()
    assert game.count == 0


def test_facedown_card_not_counted():
    """A card dealt face-down is not added to the running count."""
    game = _fresh_game(num_players=1)
    game.shoe.shoe = [Card(Ranks.FIVE)]
    game.get_next_card(dealer_facedown=True)
    assert game.count == 0


# --------------------------------------------------------------------------- #
# Full-round invariants
# --------------------------------------------------------------------------- #
def test_running_count_matches_cards_dealt_full_round():
    """After a full round the running count equals the count of all dealt cards."""
    # Deal from a known full deck to several players + dealer and play a round.
    game = _fresh_game(num_players=3, seed=1)
    initial = list(game.shoe.shoe)
    initial_sum = _deck_sum(initial)

    _play_one_round(game)

    remaining_sum = _deck_sum(game.shoe.shoe)
    # Every card that left the shoe (incl. the dealer hole card) is counted once.
    assert game.count == initial_sum - remaining_sum


def test_dealer_hole_card_hidden_until_round_end():
    """During a round the dealer's face-down hole card is excluded from the count."""
    game = _fresh_game(num_players=2, seed=2)
    initial_sum = _deck_sum(game.shoe.shoe)

    game.deal()   # before the round ends, the hole card must NOT be counted

    remaining_sum = _deck_sum(game.shoe.shoe)
    hole_card = game.players[-1].hands[0].cards[0]
    dealt_sum = initial_sum - remaining_sum
    assert game.count == dealt_sum - _count_value(hole_card)


def test_hole_card_added_to_count_after_round():
    """payout_players adds exactly the hole card's value to the running count."""
    game = _fresh_game(num_players=2, seed=3)
    game.deal()
    hole_card = game.players[-1].hands[0].cards[0]
    count_after_deal = game.count

    game.play_hands()
    game.determine_winners()

    # Snapshot count contributed only by player/dealer draws during play.
    count_before_payout = game.count
    game.payout_players()
    # payout_players adds exactly the hole card's value to the running count.
    assert game.count == count_before_payout + _count_value(hole_card)
    # And it really did change (or not) based on the hole card specifically.
    assert game.count - count_after_deal == \
        (count_before_payout - count_after_deal) + _count_value(hole_card)


def test_multiple_rounds_keep_count_consistent():
    """The count invariant holds across several rounds without a reshuffle."""
    game = _fresh_game(num_players=2, seed=4)
    initial = list(game.shoe.shoe)
    initial_sum = _deck_sum(initial)

    # Play several rounds without reshuffling (call methods directly).
    for _ in range(3):
        if len(game.shoe) < 15:
            break
        _play_one_round(game)
        game.reset_hands()

    remaining_sum = _deck_sum(game.shoe.shoe)
    assert game.count == initial_sum - remaining_sum


# --------------------------------------------------------------------------- #
# true_count (Issue 1): uses decks remaining, not total decks
# --------------------------------------------------------------------------- #
def test_true_count_uses_remaining_decks():
    """true_count divides the running count by the decks remaining, not total."""
    game = _fresh_game(num_players=1)
    game.count = 10
    # Exactly two decks remaining -> true count 5.
    game.shoe.shoe = [Card(Ranks.TWO)] * (2 * CARDS_IN_DECK)
    assert game.true_count() == 5.0


def test_true_count_grows_as_shoe_depletes():
    """The same running count yields a larger true count as the shoe shrinks."""
    game = _fresh_game(num_players=1)
    game.count = 4
    game.shoe.shoe = [Card(Ranks.TWO)] * (4 * CARDS_IN_DECK)   # 4 decks -> tc 1
    assert game.true_count() == 1.0
    game.shoe.shoe = [Card(Ranks.TWO)] * (1 * CARDS_IN_DECK)   # 1 deck  -> tc 4
    assert game.true_count() == 4.0


def test_true_count_handles_empty_shoe():
    """true_count does not divide by zero when the shoe is empty."""
    game = _fresh_game(num_players=1)
    game.count = 3
    game.shoe.shoe = []
    assert game.true_count() == 3.0
