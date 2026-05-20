"""Unit tests for shared/player.py."""
from shared import player as player_module
from shared.blackjack_classes import Card, Hand
from shared.blackjack_enums import (
    Actions, Ranks, Results, StrategyType, PlayerStatus,
    STARTING_MONEY, MIN_BET, BLACKJACK_PAYOUT,
)
from shared.player import Player


# --------------------------------------------------------------------------- #
# Initialization
# --------------------------------------------------------------------------- #
def test_player_starts_active_with_starting_money():
    p = Player('P', StrategyType.BASIC, 2)
    assert p.total_money == STARTING_MONEY
    assert p.status == PlayerStatus.ACTIVE
    assert p.base_bet == MIN_BET
    assert len(p.hands) == 2


def test_dealer_has_zero_base_bet():
    dealer = Player('D', StrategyType.DEALER, 1, None, True)
    assert dealer.base_bet == 0


# --------------------------------------------------------------------------- #
# payout
# --------------------------------------------------------------------------- #
def test_payout_win_adds_bet():
    p = Player('P', StrategyType.BASIC, 1)
    p.payout(Results.WIN, 100)
    assert p.total_money == STARTING_MONEY + 100
    assert p.wins == 1


def test_payout_lose_subtracts_bet():
    p = Player('P', StrategyType.BASIC, 1)
    p.payout(Results.LOSE, 100)
    assert p.total_money == STARTING_MONEY - 100
    assert p.losses == 1


def test_payout_blackjack_uses_payout_multiplier():
    p = Player('P', StrategyType.BASIC, 1)
    p.payout(Results.BLACKJACK, 100)
    assert p.total_money == STARTING_MONEY + BLACKJACK_PAYOUT * 100
    assert p.blackjacks == 1


def test_payout_push_no_money_change():
    p = Player('P', StrategyType.BASIC, 1)
    p.payout(Results.PUSH, 100)
    assert p.total_money == STARTING_MONEY
    assert p.pushes == 1


def test_payout_marks_inactive_when_broke():
    p = Player('P', StrategyType.BASIC, 1)
    p.total_money = MIN_BET   # below num_hands*MIN_BET after a loss
    p.payout(Results.LOSE, MIN_BET)
    assert p.status == PlayerStatus.INACTIVE
    assert p.hands == []


# --------------------------------------------------------------------------- #
# take_insurance
# --------------------------------------------------------------------------- #
def test_take_insurance_only_for_counting_strategy():
    counting = Player('C', StrategyType.BASIC_COUNTING, 1)
    assert counting.take_insurance(5.0) is True
    assert counting.take_insurance(2.0) is False

    basic = Player('B', StrategyType.BASIC, 1)
    assert basic.take_insurance(5.0) is False


# --------------------------------------------------------------------------- #
# update_bets
# --------------------------------------------------------------------------- #
def test_update_bets_basic_does_nothing():
    p = Player('B', StrategyType.BASIC, 1)
    p.update_bets(10.0)
    assert p.base_bet == MIN_BET


def test_update_bets_counting_ramps_with_count():
    p = Player('C', StrategyType.BASIC_COUNTING, 1)
    p.update_bets(0.0)
    assert p.base_bet == MIN_BET            # spread^0 == 1
    p.update_bets(4.0)
    assert p.base_bet > MIN_BET             # higher count -> bigger bet


def test_update_bets_capped_by_bankroll():
    p = Player('C', StrategyType.BASIC_COUNTING, 1)
    p.total_money = MIN_BET                 # can't bet more than the bankroll
    p.update_bets(10.0)
    assert p.base_bet <= p.total_money


# --------------------------------------------------------------------------- #
# apply_strategy dispatch
# --------------------------------------------------------------------------- #
def test_apply_strategy_dealer_stands_on_17():
    dealer = Player('D', StrategyType.DEALER, 1, None, True)
    dealer.hands = [Hand([Card(Ranks.TEN), Card(Ranks.SEVEN)])]
    assert dealer.apply_strategy(0, Card(Ranks.TEN), 0.0) == Actions.STAND


def test_apply_strategy_dealer_hits_low():
    dealer = Player('D', StrategyType.DEALER, 1, None, True)
    dealer.hands = [Hand([Card(Ranks.TEN), Card(Ranks.SIX)])]
    assert dealer.apply_strategy(0, Card(Ranks.TEN), 0.0) == Actions.HIT


def test_apply_strategy_basic_returns_action():
    p = Player('B', StrategyType.BASIC, 1)
    p.hands = [Hand([Card(Ranks.TEN), Card(Ranks.SEVEN)])]   # hard 17 -> stand
    assert p.apply_strategy(0, Card(Ranks.TEN), 0.0) == Actions.STAND


def test_apply_strategy_random_is_legal():
    p = Player('R', StrategyType.RANDOM, 1)
    p.hands = [Hand([Card(Ranks.FIVE), Card(Ranks.SIX)])]
    for _ in range(20):
        assert p.apply_strategy(0, Card(Ranks.TEN), 0.0) in {
            Actions.HIT, Actions.STAND, Actions.DOUBLE}


# --------------------------------------------------------------------------- #
# reset_hands
# --------------------------------------------------------------------------- #
def test_reset_hands_rebuilds_to_num_hands():
    p = Player('P', StrategyType.BASIC, 3)
    p.hands.clear()
    p.reset_hands()
    assert len(p.hands) == 3
