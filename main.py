"""Driver method for blackjack."""
import random

from blackjack_classes import Player
from blackjack_enums import StrategyType
# from strategy_parser import parse_files
from game import Game


def main():
    """Main method for simulating blackjack."""
    # parse_files()

    random.seed(116)
    player_list = [Player('Basic', StrategyType.BASIC, 2)]
    player_list.append(Player('Basic Counting', StrategyType.BASIC_COUNTING, 2))
    player_list.append(Player('No Bust', StrategyType.NO_BUST, 2))
    game = Game(players=player_list)
    game.game_loop()
    # random.seed(103)
    # result = []
    # for _ in range(10):
    #     player_list= [Player('TEST', StrategyType.BASIC_COUNTING, 4)]
    #     game = Game(players=player_list)
    #     result += game.game_loop()

    # print(result, sum(result))

if __name__ == '__main__':
    main()
