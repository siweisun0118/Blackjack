"""Objects classes used in Blackjack, with the exception of the main Game object."""
import json
import random

from apply_strategy import basic_strategy, basic_strategy_deviations, no_bust_low_strategy, \
    no_bust_strategy, random_strategy, zach_strategy
from blackjack_enums import BET_SPREAD_RATIO, BLACKJACK_PAYOUT, INSURANCE_COST, INSURANCE_LIMIT, MAX_TOTAL, \
    RANK_TO_STRING, STARTING_MONEY, Actions, HandType, PlayerStatus, Ranks, \
    Results, Suits, StrategyType, TEN_RANKS, MIN_BET
from strategy_parser import SPLITTING_JSON, HARD_TOTALS_JSON, SOFT_TOTALS_JSON, \
    SPLITTING_DEV_JSON, HARD_TOTALS_DEV_JSON, SOFT_TOTALS_DEV_JSON


class Card:
    """Class representing a single card."""
    def __init__(self, rank, suit = Suits.NONE):
        self.suit = suit
        self.rank = rank

    def __eq__(self, other):
        """Check card rank equality."""
        return self.rank == other.rank

    def __str__(self):
        """String representation of a card for printing."""
        return self.rank.name + ' of ' + self.suit.name

    def get_card_value(self):
        """Get value(s) of a single card."""
        if self.rank in TEN_RANKS:
            return 10
        if self.rank == Ranks.ACE:
            return Ranks.ACE
        return self.rank.value

class Hand:
    """Class representing a hand in Blackjack."""
    def __init__(self, cards = None, dealer = False, bet = MIN_BET):
        self.cards = cards if cards else []
        self.hand_type = HandType.HARD
        self.total = self.get_best_total()
        self.dealer = dealer
        self.can_get_more = True
        self.result = None
        self.bet = bet
        self.split_hand = False
        self.doubled_hand = False

    def __str__(self):
        """String representation of a hand."""
        print_string = '\t'
        for card in self.cards:
            print_string += str(card) + '\n\t\t'

        print_string += 'Total: '
        match self.hand_type:
            case HandType.BLACKJACK:
                print_string += 'Blackjack'
            case HandType.BUST:
                print_string += 'Bust'
            case HandType.SOFT:
                print_string += 'Soft ' + str(self.total)
            case _:
                print_string += 'Hard ' + str(self.total)

        return print_string + '\n'

    def get_best_total(self):
        """Get best total score for current hand."""
        # Check for blackjack
        if len(self.cards) == 2 and not self.split_hand:
            hand = {card.get_card_value() for card in self.cards}
            if Ranks.ACE in hand and 10 in hand:
                self.can_get_more = False
                self.hand_type = HandType.BLACKJACK
                return HandType.BLACKJACK

        # Not blackjack: calculate as normal
        total = 0
        for card in self.cards:
            value = card.get_card_value()

            # Special handling for aces
            if value == Ranks.ACE:
                self.hand_type = HandType.SOFT
                total += 1
            else:
                total += value

        # Aces can be 1 or 11
        if self.hand_type == HandType.SOFT and total <= MAX_TOTAL - 10:
            return total + 10

        # Too many
        if total > MAX_TOTAL:
            self.hand_type = HandType.BUST
            self.result = Results.LOSE
            self.can_get_more = False
            return HandType.BUST

        self.hand_type = HandType.HARD
        return total

    def hit(self, card):
        """Player hit on hand."""
        self.cards.append(card)
        self.total = self.get_best_total()

    def double(self, card):
        """Player doubles down on hand."""
        self.hit(card)
        self.can_get_more = False
        self.bet *= 2
        self.doubled_hand = True

    def stand(self):
        """Player stands on hand."""
        self.can_get_more = False

    def split(self):
        """Player splits on hand. Returns reference to new hand."""
        new_hand = Hand([self.cards[1]])
        new_hand.total = new_hand.get_best_total()
        new_hand.split_hand = True
        new_hand.bet = self.bet

        self.cards = [self.cards[0]]
        self.total = self.get_best_total()
        self.split_hand = True

        # Only allowed one more card after splitting aces
        if self.cards[0].rank == Ranks.ACE:
            new_hand.can_get_more = False
            self.can_get_more = False

        return new_hand

    def dealer_stand(self):
        """Check if dealer should stand on this hand."""
        assert self.total not in (HandType.HARD, HandType.SOFT)
        if self.total == HandType.BLACKJACK or self.total == HandType.BUST or self.total > 17:
            return True
        if self.total == 17 and self.hand_type != HandType.SOFT:
            return True
        return False

class Shoe:
    """Class representing the entire shoe."""
    def __init__(self, num_decks = 8):
        self.num_decks = num_decks
        self.shoe = []

        self.shuffle()

    def __str__(self):
        string_to_print = "Current Remaining Shoe:\n"
        for card in reversed(self.shoe):
            string_to_print += (str(card) + '\n')

        return string_to_print

    def __len__(self):
        return len(self.shoe)

    def shuffle(self):
        """Reset and reshuffle the current shoe."""
        for _ in range(self.num_decks):
            for suit in Suits:
                if suit == Suits.NONE:
                    continue
                for rank in Ranks:
                    self.shoe.append(Card(rank, suit))

        random.shuffle(self.shoe)

    def deal_one(self) -> Card:
        """Deal out a single card from the top (back) of the shoe."""
        return self.shoe.pop()

class Player:
    """Class representing a blackjack player."""
    split_strategy = {}
    soft_totals_strategy = {}
    hard_totals_strategy = {}
    split_dev = {}
    soft_totals_dev = {}
    hard_totals_dev = {}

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

        # Read in strategies
        self.read_in_strategies()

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

    @classmethod
    def read_in_strategies(cls):
        """Read in strategies as class variables."""
        with open(SPLITTING_JSON, 'r', encoding='utf-8') as f:
            cls.split_strategy = json.load(f)
        with open(SOFT_TOTALS_JSON, 'r', encoding='utf-8') as f:
            cls.soft_totals_strategy = json.load(f)
        with open(HARD_TOTALS_JSON, 'r', encoding='utf-8') as f:
            cls.hard_totals_strategy = json.load(f)
        with open(SPLITTING_DEV_JSON, 'r', encoding='utf-8') as f:
            cls.split_dev = json.load(f)
        with open(SOFT_TOTALS_DEV_JSON, 'r', encoding='utf-8') as f:
            cls.soft_totals_dev = json.load(f)
        with open(HARD_TOTALS_DEV_JSON, 'r', encoding='utf-8') as f:
            cls.hard_totals_dev = json.load(f)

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
            self.base_bet = max(MIN_BET, MIN_BET * (3 ** (true_count // BET_SPREAD_RATIO)))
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
