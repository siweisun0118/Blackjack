"""Objects classes used in Blackjack."""
import random

from blackjack_enums import CARDS_IN_DECK, DEALER_HAND_COUNT, Actions, \
    HandType, Ranks, Suits, StrategyType, TEN_RANKS, MIN_BET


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
        if len(self.cards) == 2:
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
            self.can_get_more = False
            return HandType.BUST

        self.hand_type = HandType.HARD
        return total

    def reset(self):
        """Clear out current hand."""
        self.cards = []
        self.hand_type = HandType.HARD
        self.total = 0
        self.can_get_more = True

    def hit(self, card):
        """Player hit on hand."""
        self.cards.append(card)
        self.total = self.get_best_total()

    def double(self, card):
        """Player doubles down on hand."""
        self.hit(card)
        self.can_get_more = False

    def stand(self):
        """Player stands on hand."""
        self.can_get_more = False

    def split(self):
        """Player splits on hand. Returns reference to new hand."""
        new_hand = Hand(self.cards[1:])
        self.cards = self.cards[0:1]
        return new_hand

    def dealer_stand(self):
        """Check if dealer should stand on this hand."""
        if self.total == HandType.BLACKJACK or self.total > 17:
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
    def __init__(self, name, strategy, num_hands = 1, hands = None, dealer = False):
        self.name = name
        self.strategy = strategy
        self.num_hands = num_hands
        self.hands = hands if hands else []
        self.dealer = dealer

        # All players start at min bets except for the dealer
        self.bet = MIN_BET if not dealer else 0

        for _ in range(num_hands):
            self.hands.append(Hand())

    def __str__(self):
        """String representation of a player."""
        print_string = "Player " + self.name + " has these hands:\n\t"
        for hand in self.hands:
            print_string += str(hand) + '\n\t'

        return print_string

    def apply_strategy(self, hand_index, dealer_upcard):
        """Apply player strategy to target hand.
           Return whether to hit, stand, double, or split."""
        # Dealer
        match self.strategy:
            case StrategyType.DEALER:
                return Actions.HIT if not self.hands[hand_index].dealer_stand() \
                    else Actions.STAND

            case StrategyType.BASIC:
                return
        return

class Game:
    """Class representing a blackjack game."""
    def __init__(self, players = None):
        self.players = players if players else []
        self.shoe = Shoe()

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

        return print_string

    def get_next_card(self):
        """Get next card from the shoe. Assumes that there is a card in the shoe."""
        return self.shoe.shoe.pop()

    def shuffle_shoe(self):
        """Shuffle the shoe."""
        self.shoe.shuffle()

    def game_loop(self):
        """Main blackjack gameplay loop."""
        self.deal()
        self.play_hands()

        # Shuffle after half the deck is done
        if len(self.shoe.shoe) < (0.5 * CARDS_IN_DECK * self.shoe.decks):
            self.shuffle_shoe()

    def deal(self):
        """Deal out cards to players. Returns the dealer upcard"""
        for _ in range(2):
            for player in self.players:
                for hand in player.hands:
                    hand.hit(self.get_next_card())

    def play_hands(self):
        """Play out hands and determine winners.
           Assumes that deal() has already occurred."""
        for player in self.players:
            for hand_index, hand in enumerate(player.hands):
                while hand.can_get_more:
                    action = player.apply_strategy(hand_index)

                    match action:
                        case Actions.HIT:
                            hand.hit(self.get_next_card())
                        case Actions.STAND:
                            hand.stand()
                            continue
                        case _:
                            continue
