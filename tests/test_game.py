"""Unit tests for shared/game.py."""
from shared import game as game_module
from shared.blackjack_classes import ActionExpectations, Card, Hand, Shoe
from shared.blackjack_enums import (
    Actions, HandType, Ranks, Results, StrategyType, TableType,
)
from shared.game import Game
from shared.player import Player


def _shoe(ranks):
    """Build a single-deck shoe whose deal order is ``ranks`` (front first)."""
    shoe = Shoe(num_decks=1)
    # deal_one pops from the end, so reverse to make ranks deal front-to-back.
    shoe.shoe = [Card(r) for r in reversed(ranks)]
    return shoe


# --------------------------------------------------------------------------- #
# dealer_hand_static
# --------------------------------------------------------------------------- #
def test_dealer_hand_static_stands_on_17():
    """The dealer draws to a hard 17 and stops."""
    shoe = _shoe([Ranks.SEVEN])
    total = Game.dealer_hand_static(shoe, Hand([Card(Ranks.TEN)]))
    assert total == 17


def test_dealer_hand_static_draws_until_threshold():
    """The dealer keeps drawing through low totals until it reaches 17+."""
    # 6 -> +5 = 11 -> +4 = 15 -> +6 = 21
    shoe = _shoe([Ranks.FIVE, Ranks.FOUR, Ranks.SIX])
    total = Game.dealer_hand_static(shoe, Hand([Card(Ranks.SIX)]))
    assert total == 21


def test_dealer_hand_static_busts():
    """The dealer busts when a draw pushes its total over 21."""
    shoe = _shoe([Ranks.TEN])
    total = Game.dealer_hand_static(shoe, Hand([Card(Ranks.TEN), Card(Ranks.SIX)]))
    assert total == HandType.BUST


# --------------------------------------------------------------------------- #
# play_hands_static: STAND outcomes (no memo lookup needed)
# --------------------------------------------------------------------------- #
def _stand_outcome(dealer_draw_ranks):
    """Player stands on hard 20; dealer draws the given ranks. Returns net win."""
    shoe = _shoe(dealer_draw_ranks)
    dealer_hand = Hand([Card(Ranks.TEN)])
    return Game.play_hands_static(
        Actions.STAND, TableType.HARD, shoe, {}, dealer_hand.cards[0],
        0, 20, dealer_hand)


def test_play_hands_static_stand_wins():
    """Standing on 20 beats a dealer 19 for a +1 unit result."""
    assert _stand_outcome([Ranks.NINE]) == 1.0


def test_play_hands_static_stand_pushes():
    """Standing on 20 against a dealer 20 is a push (net 0)."""
    assert _stand_outcome([Ranks.TEN]) == 0.0


def test_play_hands_static_stand_loses():
    """Standing on 20 against a dealer 21 loses 1 unit."""
    # dealer draws 5 then 6 -> 21
    assert _stand_outcome([Ranks.FIVE, Ranks.SIX]) == -1.0


def test_play_hands_static_dealer_bust_pays_player():
    """A standing player wins 1 unit when the dealer busts."""
    # player stands on 20; dealer 10 -> +6 = 16 -> +10 = 26 bust -> +1
    shoe = _shoe([Ranks.SIX, Ranks.TEN])
    dealer_hand = Hand([Card(Ranks.TEN)])
    net = Game.play_hands_static(
        Actions.STAND, TableType.HARD, shoe, {}, dealer_hand.cards[0],
        0, 20, dealer_hand)
    assert net == 1.0


# --------------------------------------------------------------------------- #
# play_hands_static: DOUBLE_AFTER_SPLIT wiring
# --------------------------------------------------------------------------- #
def _split_double_after_split_net(monkeypatch, das_enabled):
    """Run a split that yields two post-split hands able to double, given DAS."""
    monkeypatch.setattr(game_module, 'DOUBLE_AFTER_SPLIT', das_enabled)
    # Pair of 8s -> split into two [8,5]=13 hands; dealer draws 9 -> 19.
    shoe = _shoe([Ranks.FIVE, Ranks.FIVE, Ranks.NINE])
    dealer_hand = Hand([Card(Ranks.TEN)])
    # Memo entry for the post-split total 13 where DOUBLE is the best action.
    memo = {0: {Ranks.TEN: {TableType.HARD: {
        13: ActionExpectations(hit=0.1, stand=0.0, double=0.5, split=None),
    }}}}
    return Game.play_hands_static(
        Actions.SPLIT, TableType.SPLIT, shoe, memo, dealer_hand.cards[0],
        0, 8, dealer_hand)


def test_double_after_split_enabled_uses_double_ev(monkeypatch):
    """With DOUBLE_AFTER_SPLIT on, post-split hands use the higher double EV."""
    net = _split_double_after_split_net(monkeypatch, das_enabled=True)
    # Two hands, each able to double -> 2 * 0.5
    assert net == 1.0


def test_double_after_split_disabled_falls_back(monkeypatch):
    """With DOUBLE_AFTER_SPLIT off, post-split hands cannot use the double EV."""
    net = _split_double_after_split_net(monkeypatch, das_enabled=False)
    # Two hands, doubling not allowed -> 2 * best of hit/stand (0.1)
    assert abs(net - 0.2) < 1e-9


# --------------------------------------------------------------------------- #
# Game instance: determine_winners
# --------------------------------------------------------------------------- #
def _game_with_player_dealer(player_cards, dealer_cards):
    """Build a one-player game with fixed player and dealer hands."""
    game = Game(players=[Player('P', StrategyType.BASIC, 1)])
    player, dealer = game.players[0], game.players[-1]
    player.hands = [Hand([Card(r) for r in player_cards])]
    dealer.hands = [Hand([Card(r) for r in dealer_cards])]
    game.dealer_upcard = dealer.hands[0].cards[-1]
    return game, player


def test_determine_winners_player_beats_dealer():
    """A higher player total than the dealer is recorded as a WIN."""
    game, player = _game_with_player_dealer(
        [Ranks.TEN, Ranks.NINE], [Ranks.TEN, Ranks.EIGHT])  # 19 vs 18
    game.determine_winners()
    assert player.hands[0].result == Results.WIN


def test_determine_winners_push():
    """Equal player and dealer totals are recorded as a PUSH."""
    game, player = _game_with_player_dealer(
        [Ranks.TEN, Ranks.EIGHT], [Ranks.TEN, Ranks.EIGHT])  # 18 vs 18
    game.determine_winners()
    assert player.hands[0].result == Results.PUSH


def test_determine_winners_dealer_beats_player():
    """A higher dealer total than the player is recorded as a LOSE."""
    game, player = _game_with_player_dealer(
        [Ranks.TEN, Ranks.SEVEN], [Ranks.TEN, Ranks.NINE])  # 17 vs 19
    game.determine_winners()
    assert player.hands[0].result == Results.LOSE


def test_determine_winners_dealer_bust_player_wins():
    """A non-busted player wins when the dealer busts."""
    game, player = _game_with_player_dealer(
        [Ranks.TEN, Ranks.SEVEN], [Ranks.TEN, Ranks.TEN, Ranks.FIVE])  # 17 vs bust
    game.determine_winners()
    assert player.hands[0].result == Results.WIN


# --------------------------------------------------------------------------- #
# Game helpers: count adjustment and shoe management
# --------------------------------------------------------------------------- #
def test_get_next_card_adjusts_running_count():
    """Dealing a low card increments the running count by one."""
    game = Game(players=[Player('P', StrategyType.BASIC, 1)])
    game.shoe.shoe = [Card(Ranks.FIVE)]   # a low card -> +1 to running count
    start = game.count
    game.get_next_card()
    assert game.count == start + 1


def test_get_next_card_facedown_does_not_count():
    """The dealer's face-down card is not added to the running count when dealt."""
    game = Game(players=[Player('P', StrategyType.BASIC, 1)])
    game.shoe.shoe = [Card(Ranks.KING)]   # high card normally -1
    start = game.count
    game.get_next_card(dealer_facedown=True)
    assert game.count == start


def test_rebuild_and_shuffle_resets_count():
    """Rebuilding the shoe resets the running count to zero."""
    game = Game(players=[Player('P', StrategyType.BASIC, 1)])
    game.count = 7
    game.rebuild_and_shuffle_shoe()
    assert game.count == 0
