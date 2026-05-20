"""Module for blackjack player class."""
from shared.apply_strategy import basic_strategy, basic_strategy_deviations, no_bust_low_strategy, \
    no_bust_strategy, random_strategy, zach_strategy
from shared.blackjack_classes import Card, Hand
from shared.blackjack_enums import BET_SPREAD_RATIO, BLACKJACK_PAYOUT, COUNT_RATIO, INSURANCE_COST, \
    INSURANCE_LIMIT, RANK_TO_STRING, STARTING_MONEY, Actions, PlayerStatus, Results, StrategyType, \
    MIN_BET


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

        if self.strategy == StrategyType.BASIC_COUNTING:
            self.base_bet = max(MIN_BET, MIN_BET * (BET_SPREAD_RATIO ** \
                (true_count // COUNT_RATIO)))
            self.base_bet = min(self.base_bet, self.total_money / self.num_hands)
        elif self.strategy == StrategyType.MARTINGALE:
            profit = 0
            for hand in self.hands:
                if hand.result == Results.LOSE:
                    profit -= hand.bet
                elif hand.result == Results.WIN:
                    profit += hand.bet
                elif hand.result == Results.BLACKJACK:
                    profit += BLACKJACK_PAYOUT * hand.bet

            self.base_bet -= (profit / self.num_hands)
            self.base_bet = max(MIN_BET, self.base_bet)
            self.base_bet = min(self.base_bet, self.total_money / self.num_hands)

    def reset_hands(self):
        """Reset hands for the player."""
        self.hands.clear()
        for _ in range(self.num_hands):
            self.hands.append(Hand(bet=int(self.base_bet)))
