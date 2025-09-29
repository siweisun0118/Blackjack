"""Driver method for blackjack."""
from blackjack_classes import Player
from blackjack_enums import StrategyType
from strategy_parser import parse_files
from game import Game


def main():
    """Main method for simulating blackjack."""
    parse_files()

    player_list = [Player('Basic', StrategyType.BASIC, 2)]
    player_list.append(Player('Basic 2', StrategyType.BASIC, 2))
    game = Game(players=player_list)
    game.game_loop()

if __name__ == '__main__':
    main()
