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
    """A new player begins active with the starting bankroll, min bet, and hands."""
    p = Player('P', StrategyType.BASIC, 2)
    assert p.total_money == STARTING_MONEY
    assert p.status == PlayerStatus.ACTIVE
    assert p.base_bet == MIN_BET
    assert len(p.hands) == 2


def test_dealer_has_zero_base_bet():
    """The dealer player is created with a base bet of zero."""
    dealer = Player('D', StrategyType.DEALER, 1, None, True)
    assert dealer.base_bet == 0


# --------------------------------------------------------------------------- #
# payout
# --------------------------------------------------------------------------- #
def test_payout_win_adds_bet():
    """A win adds the bet to the bankroll and increments the win count."""
    p = Player('P', StrategyType.BASIC, 1)
    p.payout(Results.WIN, 100)
    assert p.total_money == STARTING_MONEY + 100
    assert p.wins == 1


def test_payout_lose_subtracts_bet():
    """A loss subtracts the bet and increments the loss count."""
    p = Player('P', StrategyType.BASIC, 1)
    p.payout(Results.LOSE, 100)
    assert p.total_money == STARTING_MONEY - 100
    assert p.losses == 1


def test_payout_blackjack_uses_payout_multiplier():
    """A blackjack pays the bet times the blackjack payout multiplier."""
    p = Player('P', StrategyType.BASIC, 1)
    p.payout(Results.BLACKJACK, 100)
    assert p.total_money == STARTING_MONEY + BLACKJACK_PAYOUT * 100
    assert p.blackjacks == 1


def test_payout_push_no_money_change():
    """A push leaves the bankroll unchanged and counts a push."""
    p = Player('P', StrategyType.BASIC, 1)
    p.payout(Results.PUSH, 100)
    assert p.total_money == STARTING_MONEY
    assert p.pushes == 1


def test_payout_marks_inactive_when_broke():
    """A player who can no longer cover the minimum bet goes inactive."""
    p = Player('P', StrategyType.BASIC, 1)
    p.total_money = MIN_BET   # below num_hands*MIN_BET after a loss
    p.payout(Results.LOSE, MIN_BET)
    assert p.status == PlayerStatus.INACTIVE
    assert p.hands == []


# --------------------------------------------------------------------------- #
# take_insurance
# --------------------------------------------------------------------------- #
def test_take_insurance_only_for_counting_strategy():
    """Only a counting player takes insurance, and only above the count limit."""
    counting = Player('C', StrategyType.BASIC_COUNTING, 1)
    assert counting.take_insurance(5.0) is True
    assert counting.take_insurance(2.0) is False

    basic = Player('B', StrategyType.BASIC, 1)
    assert basic.take_insurance(5.0) is False


# --------------------------------------------------------------------------- #
# update_bets
# --------------------------------------------------------------------------- #
def test_update_bets_basic_does_nothing():
    """A flat-betting basic player never changes its base bet."""
    p = Player('B', StrategyType.BASIC, 1)
    p.update_bets(10.0)
    assert p.base_bet == MIN_BET


def test_update_bets_counting_ramps_with_count():
    """A counting player bets the minimum at count 0 and more at higher counts."""
    p = Player('C', StrategyType.BASIC_COUNTING, 1)
    p.update_bets(0.0)
    assert p.base_bet == MIN_BET            # spread^0 == 1
    p.update_bets(4.0)
    assert p.base_bet > MIN_BET             # higher count -> bigger bet


def test_update_bets_capped_by_bankroll():
    """A counting player never bets more than its remaining bankroll."""
    p = Player('C', StrategyType.BASIC_COUNTING, 1)
    p.total_money = MIN_BET                 # can't bet more than the bankroll
    p.update_bets(10.0)
    assert p.base_bet <= p.total_money


# --------------------------------------------------------------------------- #
# apply_strategy dispatch
# --------------------------------------------------------------------------- #
def test_apply_strategy_dealer_stands_on_17():
    """A dealer player stands on a hard 17 via apply_strategy."""
    dealer = Player('D', StrategyType.DEALER, 1, None, True)
    dealer.hands = [Hand([Card(Ranks.TEN), Card(Ranks.SEVEN)])]
    assert dealer.apply_strategy(0, Card(Ranks.TEN), 0.0) == Actions.STAND


def test_apply_strategy_dealer_hits_low():
    """A dealer player hits a 16 via apply_strategy."""
    dealer = Player('D', StrategyType.DEALER, 1, None, True)
    dealer.hands = [Hand([Card(Ranks.TEN), Card(Ranks.SIX)])]
    assert dealer.apply_strategy(0, Card(Ranks.TEN), 0.0) == Actions.HIT


def test_apply_strategy_basic_returns_action():
    """A basic-strategy player returns the expected action (stand on hard 17)."""
    p = Player('B', StrategyType.BASIC, 1)
    p.hands = [Hand([Card(Ranks.TEN), Card(Ranks.SEVEN)])]   # hard 17 -> stand
    assert p.apply_strategy(0, Card(Ranks.TEN), 0.0) == Actions.STAND


def test_apply_strategy_random_is_legal():
    """A random-strategy player always returns a legal action."""
    p = Player('R', StrategyType.RANDOM, 1)
    p.hands = [Hand([Card(Ranks.FIVE), Card(Ranks.SIX)])]
    for _ in range(20):
        assert p.apply_strategy(0, Card(Ranks.TEN), 0.0) in {
            Actions.HIT, Actions.STAND, Actions.DOUBLE}


# --------------------------------------------------------------------------- #
# reset_hands
# --------------------------------------------------------------------------- #
def test_reset_hands_rebuilds_to_num_hands():
    """reset_hands restores the player's configured number of hands."""
    p = Player('P', StrategyType.BASIC, 3)
    p.hands.clear()
    p.reset_hands()
    assert len(p.hands) == 3
