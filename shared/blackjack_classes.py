"""Objects classes used in Blackjack, with the exception of the main Game object."""
import random
import json

from shared.blackjack_enums import MAX_TOTAL, VAL_TO_RANK, Actions, HandType, Ranks, \
    Results, Suits, TEN_RANKS, MIN_BET, DEALER_STAND, HIT_SOFT_17, \
    ONE_CARD_AFTER_ACE_SPLIT, RESPLIT_ACES, MAX_SPLIT
from shared.strategy_parser import SPLITTING_JSON, HARD_TOTALS_JSON, SOFT_TOTALS_JSON, \
    SPLITTING_DEV_JSON, HARD_TOTALS_DEV_JSON, SOFT_TOTALS_DEV_JSON

class Card:
    """Class representing a single card."""
    def __init__(self, rank, suit = Suits.NONE):
        self.suit = suit
        self.rank = rank

    def __eq__(self, other):
        """Check card rank equality."""
        return self.rank == other.rank # or (self.rank in TEN_RANKS and other.rank in TEN_RANKS)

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
        self.dealer = dealer
        self.can_get_more = True
        self.result = None
        self.bet = bet
        self.split_hand = False
        self.doubled_hand = False
        self.total = self.get_best_total()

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

    def __len__(self):
        return len(self.cards)

    def get_best_total(self):
        """Get best total score for current hand.
           Returns best total and updates hand statuses."""
        # Check for blackjack
        hand = {card.get_card_value() for card in self.cards}
        if len(self.cards) == 2 and not self.split_hand:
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

    def get_best_hard_total(self) -> int:
        """Get best total without regard for aces, blackjack, or bust."""
        return sum([card.get_card_value() if isinstance(card.get_card_value(), int)
                    else 1 for card in self.cards])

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
        assert self.can_split()

        new_hand = Hand([self.cards[1]])
        new_hand.total = new_hand.get_best_total()
        new_hand.split_hand = True
        new_hand.bet = self.bet

        self.cards = [self.cards[0]]
        self.total = self.get_best_total()
        self.split_hand = True

        # Only allowed one more card after splitting aces (rule-dependent)
        if self.cards[0].rank == Ranks.ACE and ONE_CARD_AFTER_ACE_SPLIT:
            new_hand.can_get_more = False
            self.can_get_more = False

        return new_hand

    def can_split(self):
        """Check whether current hand can be split."""
        return len(self.cards) == 2 and self.cards[0] == self.cards[1] \
            and not self.doubled_hand and self.can_get_more

    def can_double(self):
        """Check whether current hand can be doubled."""
        return len(self.cards) == 2 and not self.doubled_hand and self.can_get_more

    def dealer_stand(self):
        """Check if dealer should stand on this hand.

        References DEALER_STAND (the stand threshold) and HIT_SOFT_17 instead of
        assuming a hard-coded 17 / always hitting soft 17.
        """
        assert self.total not in (HandType.HARD, HandType.SOFT)

        self.total = self.get_best_total()
        if self.total == HandType.BLACKJACK or self.total == HandType.BUST \
            or self.total > DEALER_STAND:
            return True
        if self.total == DEALER_STAND:
            # On a soft total at the stand threshold (e.g. soft 17), stand only
            # if the rules say the dealer should NOT hit soft 17.
            if self.hand_type == HandType.SOFT:
                return not HIT_SOFT_17
            return True
        return False

    @staticmethod
    def generate_simulated_hard_hand(value: int):
        """Generate hand that has the specific soft value. Requires 4 <= Value <= 21."""
        assert value <= 21
        assert value >= 4

        simulated_hand = Hand()
        if value % 2:
            value -= 3
            simulated_hand.hit(Card(Ranks.THREE))
        while value:
            value -= 2
            simulated_hand.hit(Card(Ranks.TWO))

        assert not value
        return simulated_hand

    @staticmethod
    def generate_simulated_soft_hand(value: int):
        """Generate hand that has the specific hard value. Requires 12 <= Value <= 21."""
        assert value <= 21
        assert value >= 12

        if value == 12:
            return Hand(cards=[Card(Ranks.ACE), Card(Ranks.ACE)])

        value -= 11
        simulated_hand = Hand(cards=[Card(Ranks.ACE)])
        if value % 2:
            value -= 3
            simulated_hand.hit(Card(Ranks.THREE))
        while value:
            value -= 2
            simulated_hand.hit(Card(Ranks.TWO))

        assert not value
        return simulated_hand

    @staticmethod
    def generate_simulated_split_hand(value: int | str):
        """Generate hand that has the specific hard value. Requires A <= Value <= 10."""
        if isinstance(value, str):
            assert value == 'A'
            return Hand(cards=[Card(Ranks.ACE), Card(Ranks.ACE)])
        assert value <= 10
        return Hand(cards=[Card(VAL_TO_RANK[value]), Card(VAL_TO_RANK[value])])

    @staticmethod
    def split_until_cannot_split(hands, shoe):
        """Continue splitting until not allowed to split anymore.
           Will also hit on the generated hands.

           Respects MAX_SPLIT (maximum number of hands) and RESPLIT_ACES
           instead of splitting without limit."""
        assert len(hands) == 1
        done_splitting = False
        while not done_splitting:
            done_splitting = True
            for hand in hands:
                # Respect the maximum number of hands allowed from splitting.
                if len(hands) >= MAX_SPLIT:
                    break
                if not hand.can_split():
                    continue
                # Aces may only be re-split if the rules allow it. A hand that is
                # itself the product of a previous split and shows a pair of aces
                # is a re-split candidate.
                if hand.split_hand and hand.cards[0].rank == Ranks.ACE \
                    and not RESPLIT_ACES:
                    continue
                new_hand = hand.split()
                new_hand.hit(shoe.deal_one())
                hand.hit(shoe.deal_one())
                hands.append(new_hand)
                done_splitting = False

        return hands

class Shoe:
    """Class representing the entire shoe."""
    def __init__(self, num_decks = 8):
        self.num_decks = num_decks
        self.shoe = []

        self.build_and_shuffle()

    def __str__(self):
        string_to_print = "Current Remaining Shoe:\n"
        for card in reversed(self.shoe):
            string_to_print += (str(card) + '\n')

        return string_to_print

    def __len__(self):
        return len(self.shoe)

    def build_deck(self):
        """Reset and build current shoe."""
        self.shoe = []

        for _ in range(self.num_decks):
            for suit in Suits:
                if suit == Suits.NONE:
                    continue
                for rank in Ranks:
                    self.shoe.append(Card(rank, suit))

    def shuffle(self):
        """Shuffle the shoe without rebuilding it."""
        random.shuffle(self.shoe)

    def build_and_shuffle(self):
        """Reset and reshuffle the current shoe."""
        self.build_deck()
        random.shuffle(self.shoe)

    def deal_one(self) -> Card:
        """Deal out a single card from the top (back) of the shoe."""
        return self.shoe.pop()

class Strategies:
    """Class representing available strategies."""
    split_strategy = {}
    soft_totals_strategy = {}
    hard_totals_strategy = {}
    split_dev = {}
    soft_totals_dev = {}
    hard_totals_dev = {}

    def __init__(self):
        self.read_in_strategies()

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

class ActionExpectations:
    """Object representing expected values of each action for a given hand."""
    def __init__(self, hit = None, stand = None, double = None, split = None):
        self.hit = hit
        self.stand = stand
        self.double = double
        self.split = split

    def __str__(self):
        if self.hit is None or self.stand is None:
            return "No data available"

        print_string = 'HIT: ' + str(self.hit) + ', '
        print_string += 'STAND: ' + str(self.stand) + ', '
        print_string += 'DOUBLE: ' + (str(self.double) if self.double else 'N/A') + ', '
        print_string += 'SPLIT: ' + (str(self.split) if self.split else 'N/A')

        return print_string

    def __repr__(self) -> str:
        return self.__str__()

    def __bool__(self) -> bool:
        return self.hit is not None and self.stand is not None

    def get_max(self, can_double, can_split):
        """Get maximum EV action, and the EV for that action."""
        maximum = (Actions.HIT, self.hit)
        if self.stand and self.stand > maximum[1]:
            maximum = (Actions.STAND, self.stand)
        if self.double and can_double and self.double > maximum[1]:
            maximum = (Actions.DOUBLE, self.double)
        if self.split and can_split and self.split > maximum[1]:
            maximum = (Actions.SPLIT, self.split)
        return maximum
