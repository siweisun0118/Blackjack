"""Specific denonyms, constants, and definitions used for Blackjack."""
from enum import Enum
from ordered_set import OrderedSet


MAX_TOTAL = 21
MIN_BET = 15
MAX_BET = 1000
DEALER_HAND_COUNT = 1
DEALER_STAND = 17
CARDS_IN_DECK = 52
INSURANCE_LIMIT = 3 # Count before insurance should be taken
INSURANCE_COST = 0.5 # Percentage of bet required to take insurance
STARTING_MONEY = 2000
ROUNDS = 10
GAMES = 100
BET_SPREAD_RATIO = 2.5 # Bet spread ratio for counting strategy
COUNT_RATIO = 1 # Counting intervals before bets become more aggresive


HANDS_TO_SIMULATE = 100

# region Blackjack rules
ONE_CARD_AFTER_ACE_SPLIT = True
RESPLIT_ACES = True
MAX_SPLIT = 4
SHUFFLE_AFTER = 0.92
BLACKJACK_PAYOUT = 1.5
DOUBLE_AFTER_SPLIT = True
HIT_SOFT_17 = True
NUM_DECKS = 8
CHARLIE = 100 # Number of cards at which player auto-wins
# endregion


class HandType(Enum):
    """Types of hands."""
    HARD = 1
    SOFT = 2
    BLACKJACK = 3
    BUST = 4

class TableType(Enum):
    """Table types for soft, hard, and split hands."""
    HARD = 1
    SOFT = 2
    SPLIT = 3
    SURRENDER = 4

class Results(Enum):
    """Results of played rounds."""
    WIN = 1
    LOSE = 2
    PUSH = 3
    BLACKJACK = 4
    INSURED = 5
    EVEN_MONEY = 6

class PlayerStatus(Enum):
    """Whether player is still actively playing."""
    ACTIVE = 1
    INACTIVE = 2

class StrategyType(Enum):
    """Types of strategies."""
    DEALER = 0 # Dealer follows a set script
    BASIC = 1
    BASIC_COUNTING = 2
    NO_BUST = 3
    NO_BUST_LOW = 4 # Never hit if possible to bust, except when dealer has high card
    RANDOM = 5
    ZACH = 6 # Zach never hits on 15 or 16
    MARTINGALE = 7 # Plays optimally without card counting, but doubles bet after losses
    MANUAL = 8 # Manual inputs

class Suits(Enum):
    """Card suits."""
    SPADES = 1
    HEARTS = 2
    CLUBS = 3
    DIAMONDS = 4
    NONE = 5 # Debug only

class Ranks(Enum):
    """Card ranks."""
    ACE = 1
    TWO = 2
    THREE = 3
    FOUR = 4
    FIVE = 5
    SIX = 6
    SEVEN = 7
    EIGHT = 8
    NINE = 9
    TEN = 10
    JACK = 11
    QUEEN = 12
    KING = 13

class CardType(Enum):
    """Type of card in Blackjack."""
    ACE = 1
    TEN = 2
    NONE = 3

class Actions(Enum):
    """Types of actions in Blackjack."""
    HIT = 1
    STAND = 2
    DOUBLE = 3
    SPLIT = 4
    NOSPLIT = 5

TEN_RANKS = {Ranks.TEN, Ranks.JACK, Ranks.QUEEN, Ranks.KING}
NEGATIVE_COUNTS = {Ranks.TEN, Ranks.JACK, Ranks.QUEEN, Ranks.KING, Ranks.ACE}
POSITIVE_COUNTS = {Ranks.TWO, Ranks.THREE, Ranks.FOUR, Ranks.FIVE, Ranks.SIX}
ORDERED_RANKS = [Ranks.TWO, Ranks.THREE, Ranks.FOUR, Ranks.FIVE, Ranks.SIX,
                  Ranks.SEVEN, Ranks.EIGHT, Ranks.NINE, Ranks.TEN, Ranks.ACE]

RANK_TO_STRING = {
    Ranks.ACE: 'A',
    Ranks.TWO: '2',
    Ranks.THREE: '3',
    Ranks.FOUR: '4',
    Ranks.FIVE: '5',
    Ranks.SIX: '6',
    Ranks.SEVEN: '7',
    Ranks.EIGHT: '8',
    Ranks.NINE: '9',
    Ranks.TEN: 'T',
    Ranks.JACK: 'T',
    Ranks.QUEEN: 'T',
    Ranks.KING: 'T',
}

VAL_TO_RANK = {
    2: Ranks.TWO,
    3: Ranks.THREE,
    4: Ranks.FOUR,
    5: Ranks.FIVE,
    6: Ranks.SIX,
    7: Ranks.SEVEN,
    8: Ranks.EIGHT,
    9: Ranks.NINE,
    10: Ranks.TEN
}

STRING_TO_ACTION = {
    'Y': Actions.SPLIT,
    'H': Actions.HIT,
    'D': Actions.DOUBLE,
    'S': Actions.STAND,
    'N': Actions.NOSPLIT
}

ACTION_TO_STRING = {
    Actions.SPLIT: 'Y',
    Actions.NOSPLIT: 'N',
    Actions.HIT: 'H',
    Actions.STAND: 'S',
    Actions.DOUBLE: 'D'
}

TABLE_TYPE_TO_HAND_TOTAL = {
    TableType.HARD: OrderedSet([4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21]),
    TableType.SOFT: OrderedSet([12, 13, 14, 15, 16, 17, 18, 19, 20, 21]),
    TableType.SPLIT: OrderedSet(['A', 2, 3, 4, 5, 6, 7, 8, 9, 10])
}

TABLE_TYPE_TO_HAND_TYPE = {
    TableType.HARD: HandType.HARD,
    TableType.SOFT: HandType.SOFT
}

COUNTS = list(range(-10, 11))

TARGET_DIRECTORY = './out/'
CALCULATIONS_DIRECTORY = 'calculated_strategies/'
