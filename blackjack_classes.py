"""Objects classes used in Blackjack."""
import json
import random

from blackjack_enums import BLACKJACK_PAYOUT, CARDS_IN_DECK, DEALER_HAND_COUNT, INSURANCE_COST,\
    RANK_TO_STRING, Actions, HandType, PlayerStatus, Ranks, Results, Suits, StrategyType, \
    TEN_RANKS, MIN_BET, STRING_TO_ACTION
from strategy_parser import SPLITTING_JSON, HARD_TOTALS_JSON, SOFT_TOTALS_JSON, \
    SPLITTING_DEV_JSON, HARD_TOTALS_DEV_JSON, SOFT_TOTALS_DEV_JSON


random.seed(100)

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
    def __init__(self, cards = None, dealer = False):
        self.cards = cards if cards else []
        self.hand_type = HandType.HARD
        self.total = self.get_best_total()
        self.dealer = dealer
        self.can_get_more = True
        self.result = None
        self.bet = MIN_BET
        self.split_hand = False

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
                total += card.get_card_value()

        # Aces can be 1 or 11
        if self.hand_type == HandType.SOFT and total <= 11:
            return total + 10

        # Too many
        if total > 21:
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

    def stand(self):
        """Player stands on hand."""
        self.can_get_more = False

    def split(self):
        """Player splits on hand. Returns reference to new hand."""
        new_hand = Hand(self.cards[1:])
        new_hand.total = new_hand.get_best_total()
        new_hand.split_hand = True
        self.cards = self.cards[0:1]
        self.total = self.get_best_total()
        self.split_hand = True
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
    def __init__(self, decks = 8):
        self.decks = decks
        self.shoe = []

        self.shuffle()

    def __str__(self):
        string_to_print = "Current Remaining Shoe:\n"
        for card in reversed(self.shoe):
            string_to_print += (str(card) + '\n')

        return string_to_print

    def shuffle(self):
        """Reset and reshuffle the current shoe."""
        for _ in range(self.decks):
            for suit in Suits:
                if suit == Suits.NONE:
                    continue
                for rank in Ranks:
                    self.shoe.append(Card(rank, suit))

        random.shuffle(self.shoe)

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
        self.total_money = 100
        self.status = PlayerStatus.ACTIVE

        # All players start at min bets except for the dealer
        self.base_bet = MIN_BET if not dealer else 0

        # Initialize hands
        for _ in range(num_hands):
            self.hands.append(Hand())

        # Read in strategies
        self.read_in_strategies()

    def __str__(self):
        """String representation of a player."""
        print_string = 'Player ' + self.name + ' has these hands:\n\t'
        for hand in self.hands:
            print_string += str(hand) + '\n\t'

        if self.strategy != StrategyType.DEALER:
            print_string += 'Player ' + self.name + ' has this much money: $' + \
                str(self.total_money) + '\n\n\t'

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

    def apply_strategy(self, hand_index: int, dealer_upcard: Card):
        """Apply player strategy to target hand.
           Return whether to hit, stand, double, or split."""
        hand_value = str(self.hands[hand_index].total)
        dealer_card_val = RANK_TO_STRING[dealer_upcard.rank]
        match self.strategy:
            # Dealer
            case StrategyType.DEALER:
                return Actions.HIT if not self.hands[hand_index].dealer_stand() \
                    else Actions.STAND

            # Basic
            case StrategyType.BASIC:
                # Check if we should split first
                current_hand = self.hands[hand_index]
                if len(current_hand.cards) == 2:
                    if current_hand.cards[0] == current_hand.cards[1]:
                        # Get value into a usable format
                        player_card_val = RANK_TO_STRING[current_hand.cards[0].rank]

                        if Player.split_strategy[player_card_val][dealer_card_val] == 'Y':
                            return Actions.SPLIT

                # Check soft totals
                if current_hand.hand_type == HandType.SOFT:
                    if int(hand_value) == 21:
                        return Actions.STAND

                    action_to_do = Player.soft_totals_strategy[hand_value][dealer_card_val]
                    return STRING_TO_ACTION[action_to_do]

                # Check hard totals
                if int(hand_value) < 8:
                    return Actions.HIT
                if int(hand_value) > 17:
                    return Actions.STAND

                action_to_do = Player.hard_totals_strategy[hand_value][dealer_card_val]
                return STRING_TO_ACTION[action_to_do]

            # Default
            case _:
                return Actions.STAND

    def take_insurance(self):
        """Whether player will take insurance."""
        if self.total_money < INSURANCE_COST * self.base_bet:
            return False
        return False

    def payout(self, result, bet):
        """Payout players based on game results."""
        match result:
            case Results.LOSE:
                self.total_money -= bet
            case Results.WIN:
                self.total_money += bet
            case Results.BLACKJACK:
                self.total_money += (BLACKJACK_PAYOUT * bet)
            case Results.PUSH:
                pass

        # Mark player as inactive if they run out of money
        if self.total_money < self.num_hands * bet:
            self.status = PlayerStatus.INACTIVE
            self.hands.clear()

    def reset_hands(self):
        """Reset hands for the player."""
        self.hands.clear()
        for _ in range(self.num_hands):
            self.hands.append(Hand())

class Game:
    """Class representing a blackjack game."""
    def __init__(self, players = None):
        self.players = players if players else []
        self.shoe = Shoe()
        self.dealer_upcard = None

        # Add dealer as a player
        # Dealer only ever plays one hand and has no bet
        self.players.append(Player("Dealer",
                                   StrategyType.DEALER,
                                   DEALER_HAND_COUNT,
                                   None,
                                   True))

    def __str__(self):
        """String representation of the current state of the game."""
        print_string = 'CURRENT STATE:\n\t'
        for player in self.players:
            print_string += str(player)

        print_string += '\n=================================================='
        return print_string

    def get_next_card(self):
        """Get next card from the shoe. Assumes that there is a card in the shoe."""
        return self.shoe.shoe.pop()

    def shuffle_shoe(self):
        """Shuffle the shoe."""
        self.shoe.shuffle()

    def game_loop(self):
        """Main blackjack gameplay loop."""
        count = 0
        while self.check_active_players() and count < 10:
            self.deal()
            self.play_hands()
            self.determine_winners()
            self.payout_players()


            # Shuffle after half the deck is done
            if len(self.shoe.shoe) < (0.5 * CARDS_IN_DECK * self.shoe.decks):
                self.shuffle_shoe()
                print("SHUFFLED")

            # Update count and print status
            count += 1
            print(self)
            self.reset_hands()

    def deal(self):
        """Deal out cards to players and check for blackjacks."""
        player: Player
        hand: Hand
        for _ in range(2):
            for player in self.players:
                if player.status == PlayerStatus.INACTIVE:
                    continue

                for hand in player.hands:
                    next_card = self.get_next_card()
                    hand.hit(next_card)

                    # Dealer upcard is always the last card
                    self.dealer_upcard = next_card

        assert self.dealer_upcard is not None
        # If dealer is showing an ace, check for blackjack and ask for insurance
        dealer_hand: Hand = self.players[-1].hands[0]
        dealer_blackjack = dealer_hand.total == HandType.BLACKJACK
        if self.dealer_upcard.rank == Ranks.ACE:
            for player in self.players[:-1]:
                if player.status == PlayerStatus.INACTIVE:
                    continue

                # Insurance calculations
                if player.take_insurance():
                    if dealer_blackjack:
                        for hand in player.hands:
                            hand.result = Results.LOSE
                            hand.can_get_more = False
                    else:
                        for hand in player.hands:
                            player.total_money -= INSURANCE_COST * player.base_bet
                else:
                    if dealer_blackjack:
                        for hand in player.hands:
                            hand.result = Results.LOSE
                            hand.can_get_more = False

        # If dealer shows a ten, they still check for blackjack
        if self.dealer_upcard.rank in TEN_RANKS:
            if dealer_blackjack:
                for player in self.players[:-1]:
                    if player.status == PlayerStatus.INACTIVE:
                        continue

                    for hand in player.hands:
                        if hand.total == HandType.BLACKJACK:
                            continue
                        hand.result = Results.LOSE
                        hand.can_get_more = False

        # Handle player blackjacks
        for player in self.players:
            if player.status == PlayerStatus.INACTIVE:
                continue

            for hand in player.hands:
                if hand.total == HandType.BLACKJACK:
                    if dealer_blackjack:
                        hand.result = Results.PUSH
                    else:
                        hand.result = Results.BLACKJACK

    def play_hands(self):
        """Play out hands and determine winners. Assumes that deal() has already occurred."""
        player: Player
        hand: Hand
        assert self.dealer_upcard is not None
        for player in self.players:
            if player.status == PlayerStatus.INACTIVE:
                continue

            for hand_index, hand in enumerate(player.hands):
                while hand.can_get_more:
                    action = player.apply_strategy(hand_index, self.dealer_upcard)

                    match action:
                        case Actions.HIT:
                            hand.hit(self.get_next_card())
                        case Actions.STAND:
                            hand.stand()
                        case Actions.DOUBLE:
                            hand.double(self.get_next_card())
                        case Actions.SPLIT:
                            new_hand = hand.split()
                            hand.hit(self.get_next_card())
                            new_hand.hit(self.get_next_card())

    def determine_winners(self):
        """Determine winners and payouts after hand is played."""
        player: Player
        hand: Hand
        dealer_hand: Hand = self.players[-1].hands[0]

        # At this point, blackjacks should already be paid out
        # If dealer busts, any player that did not bust or hit blackjack wins
        if dealer_hand.hand_type == HandType.BUST:
            for player in self.players[:-1]:
                for hand in player.hands:
                    if hand.result is None:
                        hand.result = Results.WIN

            return

        # Otherwise, highest number wins
        dealer_total = dealer_hand.total
        assert isinstance(dealer_total , int) and dealer_total >= 17, dealer_total
        for player in self.players[:-1]:
            if player.status == PlayerStatus.INACTIVE:
                continue

            for hand in player.hands:
                if hand.result is not None:
                    continue

                hand_total = hand.total
                assert isinstance(hand_total, int), hand_total
                if hand_total > dealer_total:
                    hand.result = Results.WIN
                elif hand_total == dealer_total:
                    hand.result = Results.PUSH
                else:
                    hand.result = Results.LOSE

    def payout_players(self):
        """Manage paying out players according to the results."""
        player: Player
        hand: Hand

        for player in self.players[:-1]:
            if player.status == PlayerStatus.INACTIVE:
                continue

            for hand in player.hands:
                assert hand.result is not None, "HAND RESULT WAS NONE????"
                player.payout(hand.result, hand.bet)

    def reset_hands(self):
        """Reset hands for a new round."""
        player: Player
        for player in self.players:
            player.reset_hands()

    def check_active_players(self):
        """Check number of remaining players.
           Returns True if at least one non-dealer player is active."""
        player: Player
        for player in self.players[:-1]:
            if player.status == PlayerStatus.ACTIVE:
                return True
        return False
