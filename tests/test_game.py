"""Unit tests for shared/game.py."""
import random

import pytest

from shared import blackjack_enums
from shared.blackjack_classes import Card, Hand, Shoe
from shared.blackjack_enums import (
    Actions,
    HandType,
    NEGATIVE_COUNTS,
    POSITIVE_COUNTS,
    Ranks,
    Results,
    StrategyType,
    TableType,
)
from shared.game import Game, _true_count
from shared.player import Player


# ---------------------------------------------------------------------------
# _true_count helper (the bug fix from issues.txt)
# ---------------------------------------------------------------------------

class TestTrueCount:
    def test_full_shoe_normalises_by_total_decks(self):
        """With a full 8-deck shoe, the true count is running / 8."""
        shoe = Shoe(num_decks=8)
        assert _true_count(4, shoe) == pytest.approx(0.5, rel=1e-3)

    def test_half_shoe_normalises_by_remaining(self):
        """After dealing 4 decks, the denominator is the remaining 4 decks, not 8."""
        shoe = Shoe(num_decks=8)
        for _ in range(208):
            shoe.deal_one()
        assert _true_count(4, shoe) == pytest.approx(1.0, rel=1e-3)

    def test_empty_shoe_does_not_divide_by_zero(self):
        """An empty shoe is clamped instead of producing a divide-by-zero."""
        shoe = Shoe(num_decks=1)
        for _ in range(len(shoe)):
            shoe.deal_one()
        v = _true_count(2, shoe)
        assert isinstance(v, float)


class TestGameInit:
    def test_dealer_added(self):
        """A Game is initialised with a dealer player at the end of the list."""
        game = Game(num_decks=2)
        assert game.players[-1].strategy == StrategyType.DEALER

    def test_default_num_decks_from_globals(self):
        """Game() with no num_decks argument reads NUM_DECKS from globals."""
        blackjack_enums.NUM_DECKS = 4
        game = Game()
        assert game.shoe.num_decks == 4

    def test_explicit_num_decks_wins(self):
        """An explicit num_decks argument overrides the global default."""
        game = Game(num_decks=2)
        assert game.shoe.num_decks == 2


class TestCounting:
    def test_count_increments_for_low_card(self):
        """get_next_card on a low card increments the running count."""
        random.seed(0)
        game = Game(num_decks=1)
        game.shoe.shoe.append(Card(Ranks.TWO))
        before = game.count
        game.get_next_card()
        assert game.count == before + 1

    def test_count_decrements_for_high_card(self):
        """get_next_card on a high card decrements the running count."""
        game = Game(num_decks=1)
        game.shoe.shoe.append(Card(Ranks.ACE))
        before = game.count
        game.get_next_card()
        assert game.count == before - 1

    def test_count_unchanged_for_neutral_card(self):
        """get_next_card on a neutral (7-9) card leaves the count unchanged."""
        game = Game(num_decks=1)
        game.shoe.shoe.append(Card(Ranks.SEVEN))
        before = game.count
        game.get_next_card()
        assert game.count == before

    def test_dealer_facedown_does_not_update_count(self):
        """A dealer face-down draw does not affect the running count."""
        game = Game(num_decks=1)
        game.shoe.shoe.append(Card(Ranks.TWO))
        before = game.count
        game.get_next_card(dealer_facedown=True)
        assert game.count == before


class TestShoeRebuild:
    def test_rebuild_resets_count_and_refills_shoe(self):
        """rebuild_and_shuffle_shoe() resets the count and refills the shoe."""
        game = Game(num_decks=1)
        game.count = 7
        for _ in range(10):
            game.shoe.deal_one()
        game.rebuild_and_shuffle_shoe()
        assert game.count == 0
        assert len(game.shoe) == 52


# ---------------------------------------------------------------------------
# play_hands_static
# ---------------------------------------------------------------------------

class TestPlayHandsStatic:
    def _make_memo(self):
        """Build a memo table pre-filled with zero EVs so lookups succeed."""
        from shared.blackjack_classes import ActionExpectations
        from shared.blackjack_enums import COUNTS, ORDERED_RANKS, TABLE_TYPE_TO_HAND_TOTAL
        memo = {}
        for c in COUNTS:
            memo[c] = {}
            for up in ORDERED_RANKS:
                memo[c][up] = {}
                for tt in TableType:
                    if tt == TableType.SURRENDER:
                        continue
                    memo[c][up][tt] = {}
                    for total in TABLE_TYPE_TO_HAND_TOTAL[tt]:
                        # Stand EV 0 so the lookup always returns 0.
                        memo[c][up][tt][total] = ActionExpectations(
                            hit=0.0, stand=0.0, double=0.0, split=0.0,
                        )
        return memo

    def test_dealer_blackjack_loses_one_unit(self):
        """When the dealer reveals a blackjack, play_hands_static returns -1."""
        memo = self._make_memo()
        # Rig the dealer's deck so the next card is a TEN -> blackjack with the ACE upcard
        shoe = Shoe(num_decks=1)
        shoe.shoe = [Card(Ranks.QUEEN)]  # next deal yields a ten
        dealer_hand = Hand([Card(Ranks.ACE)])
        dealer_hand.cards.append(shoe.deal_one())
        result = Game.play_hands_static(
            initial_action=Actions.STAND,
            initial_table=TableType.HARD,
            shoe=Shoe(num_decks=1),
            memo_table=memo,
            upcard=Card(Ranks.ACE),
            count=0,
            player_initial_hand_total=18,
            dealer_hand=dealer_hand,
        )
        assert result == -1

    def test_simulated_soft_21_is_treated_as_blackjack(self):
        """The calc tables only model 2-card hands; a "soft 21 stand" entry
        is the canonical natural blackjack and is paid out at the BJ rate
        regardless of how the helper assembled the hand.
        """
        memo = self._make_memo()
        random.seed(0)
        shoe = Shoe(num_decks=4)
        dealer_hand = Hand([Card(Ranks.SEVEN)])
        dealer_hand.cards.append(Card(Ranks.TEN))
        result = Game.play_hands_static(
            initial_action=Actions.STAND,
            initial_table=TableType.SOFT,
            shoe=shoe,
            memo_table=memo,
            upcard=Card(Ranks.SEVEN),
            count=0,
            player_initial_hand_total=21,
            dealer_hand=dealer_hand,
        )
        # Should be paid out as a natural blackjack.
        from shared.blackjack_enums import BLACKJACK_PAYOUT
        assert result == BLACKJACK_PAYOUT

    def test_hard_initial_hit_to_soft_21_does_not_pay_blackjack(self):
        """Regression: dirty-21 reached via Ace draw from a HARD initial hand.

        The cell ``memo[SOFT][21].stand`` legitimately holds BLACKJACK_PAYOUT
        (it represents the canonical 2-card natural blackjack).  When a HARD
        initial HIT lands an Ace and the resulting hand is soft 21, the
        broader dirty-21 check must route the hand through dealer comparison
        rather than reading the BJ-tainted cell.
        """
        from shared.blackjack_enums import BLACKJACK_PAYOUT

        # Build a memo where SOFT-21 STAND is exactly BLACKJACK_PAYOUT (like
        # the real calc engine produces).
        memo = self._make_memo()
        for c in memo:
            for up in memo[c]:
                memo[c][up][TableType.SOFT][21].stand = BLACKJACK_PAYOUT

        # Rig the shoe: the very next deal (player HIT) is an Ace; subsequent
        # cards finish the dealer at 17.
        shoe = Shoe(num_decks=4)
        shoe.shoe = [
            Card(Ranks.FIVE),     # dealer second hit: 12+5 = 17
            Card(Ranks.SEVEN),    # dealer first hit: 5+7 = 12
            Card(Ranks.ACE),      # <-- player HIT: HARD 10 -> SOFT 21
        ]
        dealer_hand = Hand([Card(Ranks.FIVE)])
        dealer_hand.cards.append(Card(Ranks.SEVEN))  # face-down already known: 5+7=12

        result = Game.play_hands_static(
            initial_action=Actions.HIT,
            initial_table=TableType.HARD,
            shoe=shoe,
            memo_table=memo,
            upcard=Card(Ranks.FIVE),
            count=0,
            player_initial_hand_total=10,
            dealer_hand=dealer_hand,
        )
        # Player has 21 (non-natural), dealer has 17 -> win +1, NOT +1.5.
        assert result == 1, f'expected +1 for dirty 21, got {result}'


# ---------------------------------------------------------------------------
# dealer_hand_static
# ---------------------------------------------------------------------------

class TestDealerHandStatic:
    def test_dealer_finishes_at_or_above_17(self):
        """dealer_hand_static plays the dealer to a stand or bust."""
        random.seed(1)
        shoe = Shoe(num_decks=2)
        dealer_hand = Hand([Card(Ranks.SIX)])
        total = Game.dealer_hand_static(shoe, dealer_hand)
        # Either a numeric total >= 17 or BUST
        if isinstance(total, int):
            assert total >= 17
        else:
            assert total == HandType.BUST


# ---------------------------------------------------------------------------
# determine_winners / payout_players / reset_hands
# ---------------------------------------------------------------------------

class TestDeterminationAndPayout:
    def _setup_game(self):
        """Build a one-player game with a dealer 17 and a player 20."""
        player = Player('P', StrategyType.BASIC, num_hands=1)
        game = Game(players=[player], num_decks=1)
        game.dealer_upcard = Card(Ranks.SEVEN)
        # Dealer hand = 17 (Seven + Jack)
        dealer = game.players[-1]
        dealer.hands = [Hand([Card(Ranks.SEVEN), Card(Ranks.JACK)])]
        dealer.hands[0].total = dealer.hands[0].get_best_total()
        # Player hand = 20
        player.hands = [Hand([Card(Ranks.TEN), Card(Ranks.TEN)])]
        player.hands[0].total = player.hands[0].get_best_total()
        player.hands[0].can_get_more = False
        return game, player

    def test_player_higher_total_wins(self):
        """Player 20 vs dealer 17 -> result WIN."""
        game, player = self._setup_game()
        game.determine_winners()
        assert player.hands[0].result == Results.WIN

    def test_dealer_higher_total_loses(self):
        """Player 16 vs dealer 17 -> result LOSE."""
        game, player = self._setup_game()
        player.hands[0] = Hand([Card(Ranks.SEVEN), Card(Ranks.NINE)])
        player.hands[0].total = player.hands[0].get_best_total()
        player.hands[0].can_get_more = False
        game.determine_winners()
        assert player.hands[0].result == Results.LOSE

    def test_dealer_bust_player_wins(self):
        """When the dealer busts, every non-busted player hand wins."""
        game, player = self._setup_game()
        dealer = game.players[-1]
        dealer.hands = [Hand([Card(Ranks.TEN), Card(Ranks.SIX), Card(Ranks.TEN)])]
        dealer.hands[0].total = dealer.hands[0].get_best_total()
        game.determine_winners()
        assert player.hands[0].result == Results.WIN

    def test_payout_subtracts_for_loss(self):
        """A LOSE result decreases the player's total money."""
        game, player = self._setup_game()
        player.hands[0].result = Results.LOSE
        starting_money = player.total_money
        game.payout_players()
        assert player.total_money < starting_money


# ---------------------------------------------------------------------------
# game_loop smoke test
# ---------------------------------------------------------------------------

class TestGameLoopSmoke:
    def test_short_game_runs(self):
        """A short game_loop returns per-player money deltas without crashing."""
        blackjack_enums.ROUNDS = 2
        random.seed(0)
        player = Player('Basic', StrategyType.BASIC, num_hands=1)
        game = Game(players=[player], num_decks=2)
        results = game.game_loop()
        assert 'Basic' in results
        assert isinstance(results['Basic'], (int, float))
