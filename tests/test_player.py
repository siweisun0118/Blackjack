"""Unit tests for shared/player.py."""
from shared import blackjack_enums
from shared.blackjack_classes import Card, Hand
from shared.blackjack_enums import (
    Actions,
    Ranks,
    Results,
    StrategyType,
)
from shared.player import Player


class TestPlayerInit:
    def test_player_starts_with_starting_money(self):
        """A new non-dealer player starts with STARTING_MONEY."""
        p = Player('P', StrategyType.BASIC, num_hands=1)
        assert p.total_money == blackjack_enums.STARTING_MONEY

    def test_player_creates_correct_number_of_hands(self):
        """num_hands controls how many empty Hand objects the player starts with."""
        p = Player('P', StrategyType.BASIC, num_hands=3)
        assert len(p.hands) == 3

    def test_dealer_no_base_bet(self):
        """The dealer carries a base_bet of zero (they don't wager)."""
        p = Player('Dealer', StrategyType.DEALER, num_hands=1, dealer=True)
        assert p.base_bet == 0


class TestPlayerStrategy:
    def test_basic_strategy_uses_basic(self):
        """A BASIC player's apply_strategy returns a legal Action."""
        p = Player('P', StrategyType.BASIC, num_hands=1)
        p.hands = [Hand([Card(Ranks.TEN), Card(Ranks.NINE)])]
        action = p.apply_strategy(0, Card(Ranks.SIX), true_count=0.0)
        assert action in {Actions.HIT, Actions.STAND, Actions.DOUBLE, Actions.SPLIT}

    def test_dealer_strategy_hits_or_stands(self):
        """A DEALER player stands on hard 17."""
        p = Player('D', StrategyType.DEALER, num_hands=1, dealer=True)
        p.hands = [Hand([Card(Ranks.SEVEN), Card(Ranks.TEN)])]
        action = p.apply_strategy(0, Card(Ranks.SIX), true_count=0.0)
        assert action == Actions.STAND  # 17 hard

    def test_random_strategy_legal_action(self):
        """A RANDOM player returns one of the legal actions."""
        import random
        random.seed(0)
        p = Player('R', StrategyType.RANDOM, num_hands=1)
        p.hands = [Hand([Card(Ranks.FIVE), Card(Ranks.FIVE)])]
        action = p.apply_strategy(0, Card(Ranks.FIVE), 0.0)
        assert action in {Actions.HIT, Actions.STAND, Actions.DOUBLE, Actions.SPLIT}


class TestTakeInsurance:
    def test_only_basic_counting_takes_insurance(self):
        """Non-counting players never take insurance even at high true counts."""
        for strat in (StrategyType.BASIC, StrategyType.DEALER, StrategyType.MARTINGALE):
            p = Player('P', strat, num_hands=1)
            assert p.take_insurance(true_count=5.0) is False

    def test_counter_takes_insurance_above_limit(self):
        """A counter takes insurance only when the true count exceeds INSURANCE_LIMIT."""
        blackjack_enums.INSURANCE_LIMIT = 3
        p = Player('C', StrategyType.BASIC_COUNTING, num_hands=1)
        assert p.take_insurance(true_count=4.0) is True
        assert p.take_insurance(true_count=2.0) is False

    def test_no_insurance_if_too_poor(self):
        """An out-of-money player cannot take insurance regardless of count."""
        p = Player('C', StrategyType.BASIC_COUNTING, num_hands=1)
        p.total_money = 0
        assert p.take_insurance(true_count=10.0) is False


class TestPayout:
    def test_lose_subtracts_bet(self):
        """A LOSE result subtracts the bet from the player's money."""
        p = Player('P', StrategyType.BASIC, num_hands=1)
        start = p.total_money
        p.payout(Results.LOSE, bet=50)
        assert p.total_money == start - 50

    def test_win_adds_bet(self):
        """A WIN result adds the bet to the player's money."""
        p = Player('P', StrategyType.BASIC, num_hands=1)
        start = p.total_money
        p.payout(Results.WIN, bet=50)
        assert p.total_money == start + 50

    def test_blackjack_pays_one_and_a_half(self):
        """A BLACKJACK result pays out at the BLACKJACK_PAYOUT rate."""
        blackjack_enums.BLACKJACK_PAYOUT = 1.5
        p = Player('P', StrategyType.BASIC, num_hands=1)
        start = p.total_money
        p.payout(Results.BLACKJACK, bet=100)
        assert p.total_money == start + 150

    def test_push_does_not_change_money(self):
        """A PUSH result leaves the player's money unchanged."""
        p = Player('P', StrategyType.BASIC, num_hands=1)
        start = p.total_money
        p.payout(Results.PUSH, bet=50)
        assert p.total_money == start

    def test_running_out_of_money_marks_inactive(self):
        """A losing payout that drops money below MIN_BET marks the player INACTIVE."""
        p = Player('P', StrategyType.BASIC, num_hands=1)
        p.total_money = 5  # below MIN_BET
        p.payout(Results.LOSE, bet=5)
        from shared.blackjack_enums import PlayerStatus
        assert p.status == PlayerStatus.INACTIVE


class TestUpdateBets:
    def test_basic_player_does_not_update_bets(self):
        """A BASIC strategy player ignores update_bets calls."""
        p = Player('B', StrategyType.BASIC, num_hands=1)
        before = p.base_bet
        p.update_bets(true_count=5.0)
        assert p.base_bet == before

    def test_counter_scales_linearly_with_count(self):
        """A counter's bet is linearly interpolated halfway up the ramp."""
        blackjack_enums.MIN_BET = 10
        blackjack_enums.MAX_BET = 100
        p = Player('C', StrategyType.BASIC_COUNTING, num_hands=1)
        p.total_money = 1_000_000  # ensure not clamped by bankroll
        p.update_bets(true_count=2.5)  # halfway up the 0..5 ramp
        assert p.base_bet == 55  # midway between 10 and 100

    def test_counter_negative_count_pins_min_bet(self):
        """Negative true counts pin the counter at MIN_BET."""
        p = Player('C', StrategyType.BASIC_COUNTING, num_hands=1)
        p.update_bets(true_count=-3.0)
        assert p.base_bet == blackjack_enums.MIN_BET

    def test_counter_high_count_pins_max_bet(self):
        """A counter at very high TC is capped at MAX_BET."""
        blackjack_enums.MIN_BET = 10
        blackjack_enums.MAX_BET = 200
        p = Player('C', StrategyType.BASIC_COUNTING, num_hands=1)
        p.total_money = 1_000_000
        p.update_bets(true_count=20.0)
        assert p.base_bet == 200

    def test_counter_neutral_count_at_min_bet(self):
        """At true count 0 the counter bets MIN_BET."""
        p = Player('C', StrategyType.BASIC_COUNTING, num_hands=1)
        p.update_bets(true_count=0.0)
        assert p.base_bet == blackjack_enums.MIN_BET

    def test_counter_fractional_positive_count_above_min(self):
        """Issue 9 regression: TC=0.5 should not round down to MIN_BET."""
        blackjack_enums.MIN_BET = 10
        blackjack_enums.MAX_BET = 100
        p = Player('C', StrategyType.BASIC_COUNTING, num_hands=1)
        p.total_money = 1_000_000
        p.update_bets(true_count=0.5)
        assert p.base_bet > blackjack_enums.MIN_BET


class TestMartingale:
    def test_martingale_recovers_after_loss(self):
        """After a loss, the Martingale bet increases by the lost amount."""
        p = Player('M', StrategyType.MARTINGALE, num_hands=1)
        p.hands = [Hand([Card(Ranks.TEN), Card(Ranks.SIX)], bet=50)]
        p.hands[0].result = Results.LOSE
        before = p.base_bet
        p.update_bets(true_count=0.0)
        assert p.base_bet == before + 50

    def test_martingale_resets_after_win(self):
        """After a win, the Martingale bet drops back toward MIN_BET."""
        p = Player('M', StrategyType.MARTINGALE, num_hands=1)
        p.base_bet = 100
        p.hands = [Hand([Card(Ranks.TEN), Card(Ranks.NINE)], bet=100)]
        p.hands[0].result = Results.WIN
        p.update_bets(true_count=0.0)
        assert p.base_bet < 100

    def test_martingale_counts_even_money(self):
        """An EVEN_MONEY result counts as +bet for Martingale recovery."""
        p = Player('M', StrategyType.MARTINGALE, num_hands=1)
        p.base_bet = 100
        p.hands = [Hand([Card(Ranks.ACE), Card(Ranks.KING)], bet=100)]
        p.hands[0].result = Results.EVEN_MONEY
        p.update_bets(true_count=0.0)
        assert p.base_bet < 100

    def test_martingale_ignores_push(self):
        """A PUSH result contributes zero to Martingale's profit calculation."""
        p = Player('M', StrategyType.MARTINGALE, num_hands=1)
        p.base_bet = 100
        p.hands = [Hand([Card(Ranks.TEN), Card(Ranks.SEVEN)], bet=100)]
        p.hands[0].result = Results.PUSH
        p.update_bets(true_count=0.0)
        assert p.base_bet == 100


class TestResetHands:
    def test_reset_creates_num_hands(self):
        """reset_hands repopulates the player with their configured num_hands."""
        p = Player('P', StrategyType.BASIC, num_hands=2)
        p.hands = []
        p.reset_hands()
        assert len(p.hands) == 2
