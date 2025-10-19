"""Specific denonyms, constants, and definitions used for Blackjack."""
from enum import Enum


MAX_TOTAL = 21
MIN_BET = 5
DEALER_HAND_COUNT = 1
DEALER_STAND = 17
CARDS_IN_DECK = 52
INSURANCE_LIMIT = 3 # Count before insurance should be taken
BLACKJACK_PAYOUT = 1.5
INSURANCE_COST = 0.5 # Percentage of bet required to take insurance
STARTING_MONEY = 100000
ROUNDS = 100000
GAMES = 1
BET_SPREAD_RATIO = 3 # Bet spread ratio for counting strategy
COUNT_RATIO = 0.9 # Counting intervals before bets become more aggresive
SHUFFLE_AFTER = 0.75

class HandType(Enum):
    """Types of hands."""
    HARD = 1
    SOFT = 2
    BLACKJACK = 3
    BUST = 4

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

TARGET_DIRECTORY = './out/plots/'
