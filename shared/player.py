"""Module for blackjack player class."""
from shared import blackjack_enums
from shared.apply_strategy import basic_strategy, basic_strategy_deviations, no_bust_low_strategy, \
    no_bust_strategy, random_strategy, zach_strategy
from shared.blackjack_classes import Card, Hand
from shared.blackjack_enums import BET_SPREAD_RATIO, BLACKJACK_PAYOUT, COUNT_RATIO, INSURANCE_COST, \
    INSURANCE_LIMIT, RANK_TO_STRING, STARTING_MONEY, Actions, PlayerStatus, Results, StrategyType, \
    MIN_BET, MAX_BET


# True count at which the bet spread ramps from MIN_BET up to MAX_BET.  Below
# zero we stay at MIN_BET; above this value we are capped at MAX_BET.  Picked
# to match traditional "1-12" / "1-15" bet spreads at +5 true count.
BET_SPREAD_RAMP_CEILING = 5.0


def _interpolated_bet(true_count: float, min_bet: float, max_bet: float,
                      ceiling: float = BET_SPREAD_RAMP_CEILING) -> float:
    """Return a bet linearly interpolated between ``min_bet`` and ``max_bet``.

    The interpolation runs from true count 0 (-> ``min_bet``) to
    ``ceiling`` (-> ``max_bet``).  Counts below zero return ``min_bet``;
    counts above ``ceiling`` return ``max_bet``.

    Replaces the previous exponential spread (BET_SPREAD_RATIO ** TC), which
    blew up at high counts (e.g. TC=5 with ratio=2.5 -> 97x MIN_BET, large
    enough to bankrupt the player in a single losing hand).
    """
    if true_count <= 0:
        return min_bet
    if true_count >= ceiling:
        return max_bet
    fraction = true_count / ceiling
    return min_bet + fraction * (max_bet - min_bet)


class Player:
    """Class representing a blackjack player."""
    def __init__(self, name, strategy, num_hands = 1, hands = None, dealer = False):
        self.name = name
        self.strategy = strategy
        self.num_hands = num_hands
        self.hands = hands if hands else []
        self.dealer = dealer
        self.total_money = STARTING_MONEY
        self.max_money = STARTING_MONEY
        self.min_money = STARTING_MONEY
        self.status = PlayerStatus.ACTIVE
        self.totals = [STARTING_MONEY]

        self.wins = 0
        self.losses = 0
        self.pushes =  0
        self.blackjacks = 0
        self.insured = 0

        # All players start at min bets except for the dealer
        self.base_bet = MIN_BET if not dealer else 0

        # Initialize hands
        for _ in range(num_hands):
            self.hands.append(Hand())

    def __str__(self):
        """String representation of a player."""
        hand: Hand
        print_string = 'Player ' + self.name + ' has these hands:\n\t' \
            if self.status == PlayerStatus.ACTIVE \
            else 'Player ' + self.name + ' is NO LONGER ACTIVE\n\t'

        if self.status == PlayerStatus.ACTIVE:
            for hand in self.hands:
                print_string += str(hand) + '\n\t\t'

                if self.strategy != StrategyType.DEALER and self.status == PlayerStatus.ACTIVE:
                    assert hand and hand.result
                    if hand.split_hand:
                        print_string += 'Hand Split' + '\n\t\t'
                    if hand.doubled_hand:
                        print_string += 'Hand Doubled Down' + '\n\t\t'

                    if hand.result == Results.BLACKJACK:
                        value = ' ' + str(BLACKJACK_PAYOUT * hand.bet)
                    elif hand.result == Results.LOSE:
                        value = ' -' + str(hand.bet)
                    elif hand.result == Results.WIN:
                        value = ' ' + str(hand.bet)
                    else:
                        value = ''

                    print_string += 'Hand status: ' + hand.result.name + value + '\n\n\t'

        if self.strategy != StrategyType.DEALER:
            print_string += 'Player ' + self.name + ' currently has this much money: ' + \
                str(self.total_money) + '\n\t'
            print_string += 'Max money: ' + str(self.max_money) + '\n\t'
            print_string += 'Min money: ' + str(self.min_money) + '\n\t'
            print_string += 'Difference: ' + str(self.total_money - STARTING_MONEY) + '\n\n\t'
            print_string += 'Wins: ' + str(self.wins) + '\n\t'
            print_string += 'Losses: ' + str(self.losses) + '\n\t'
            print_string += 'Pushes: ' + str(self.pushes) + '\n\t'
            print_string += 'Blackjacks: ' + str(self.blackjacks) + '\n\t'
            print_string += 'Insured: ' + str(self.insured) + '\n\t' + \
                '\n\t---------------------\n\n\t'

        return print_string

    def apply_strategy(self, hand_index: int, dealer_upcard: Card, true_count: float):
        """Apply player strategy to target hand.
           Return whether to hit, stand, double, or split."""
        current_hand = self.hands[hand_index]
        dealer_card_val = RANK_TO_STRING[dealer_upcard.rank]
        match self.strategy:
            # Dealer
            case StrategyType.DEALER:
                return Actions.STAND if current_hand.dealer_stand() \
                    else Actions.HIT

            # Basic
            case StrategyType.BASIC:
                return basic_strategy(current_hand, dealer_card_val)

            # Basic with counting deviations
            case StrategyType.BASIC_COUNTING:
                return basic_strategy_deviations(current_hand, dealer_card_val,
                                                 true_count)

            # No bust
            case StrategyType.NO_BUST:
                return no_bust_strategy(current_hand, dealer_card_val)

            # No bust low
            case StrategyType.NO_BUST_LOW:
                return no_bust_low_strategy(current_hand, dealer_card_val)

            # Martingale
            case StrategyType.MARTINGALE:
                return basic_strategy(current_hand, dealer_card_val)

            # Zach
            case StrategyType.ZACH:
                return zach_strategy(current_hand, dealer_card_val)

            # Random
            case StrategyType.RANDOM:
                return random_strategy(current_hand)

            # Default
            case _:
                raise NotImplementedError

    def take_insurance(self, true_count: float):
        """Whether player will take insurance."""
        if self.strategy != StrategyType.BASIC_COUNTING:
            return False
        if self.total_money < INSURANCE_COST * self.base_bet:
            return False
        return true_count >= INSURANCE_LIMIT

    def payout(self, result, bet):
        """Payout players based on game results."""
        match result:
            case Results.LOSE:
                self.total_money -= bet
                self.losses += 1
            case Results.WIN:
                self.total_money += bet
                self.wins += 1
            case Results.BLACKJACK:
                self.total_money += (BLACKJACK_PAYOUT * bet)
                self.blackjacks += 1
            case Results.PUSH:
                self.pushes += 1
            case Results.INSURED:
                self.insured += 1
            case Results.EVEN_MONEY:
                self.insured += 1
                self.total_money += bet
            case _:
                assert False

        self.max_money = max(self.max_money, self.total_money)
        self.min_money = min(self.min_money, self.total_money)

        # Mark player as inactive if they run out of money
        if self.total_money < self.num_hands * MIN_BET:
            self.status = PlayerStatus.INACTIVE
            self.hands.clear()

        # Save current total
        self.totals.append(self.total_money)

    def update_bets(self, true_count: float):
        """Update bets based on current game state, if necessary."""
        hand: Hand

        if self.strategy not in {StrategyType.BASIC_COUNTING, StrategyType.MARTINGALE}:
            return

        # Re-read MIN/MAX_BET so that runtime config changes are observed.
        min_bet = getattr(blackjack_enums, 'MIN_BET', MIN_BET)
        max_bet = getattr(blackjack_enums, 'MAX_BET', MAX_BET)

        if self.strategy == StrategyType.BASIC_COUNTING:
            # Linear interpolation between MIN_BET and MAX_BET keyed off true
            # count.  See _interpolated_bet for the curve - replaces the old
            # exponential spread that drove counters to ruin.  This naturally
            # handles fractional positive counts too (a true count of 0.5
            # now produces a bet slightly above MIN_BET instead of falling
            # back to MIN_BET via floor()).
            self.base_bet = _interpolated_bet(true_count, min_bet, max_bet)
            self.base_bet = min(self.base_bet, self.total_money / self.num_hands)
        elif self.strategy == StrategyType.MARTINGALE:
            # True Martingale: the bet next round should recover all losses
            # incurred in the current round (modulo the existing base_bet,
            # which is the "starting" bet to return to after a win).
            profit = 0
            for hand in self.hands:
                if hand.result == Results.LOSE:
                    profit -= hand.bet
                elif hand.result == Results.WIN:
                    profit += hand.bet
                elif hand.result == Results.BLACKJACK:
                    profit += BLACKJACK_PAYOUT * hand.bet
                elif hand.result == Results.EVEN_MONEY:
                    # Player BJ vs dealer BJ + insurance: collected the bet as
                    # even-money payout.  Net P/L = +bet.
                    profit += hand.bet
                # Results.PUSH and Results.INSURED net to zero (insurance
                # exactly covers the lost stake), no change to profit.

            self.base_bet -= (profit / self.num_hands)
            self.base_bet = max(min_bet, self.base_bet)
            self.base_bet = min(self.base_bet, max_bet)
            self.base_bet = min(self.base_bet, self.total_money / self.num_hands)

    def reset_hands(self):
        """Reset hands for the player."""
        self.hands.clear()
        for _ in range(self.num_hands):
            self.hands.append(Hand(bet=int(self.base_bet)))
