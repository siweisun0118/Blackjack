"""Driver method for blackjack."""
from blackjack_classes import Game, Player
from blackjack_enums import StrategyType
from strategy_parser import parse_files


def main():
    """Main method for simulating blackjack."""
    parse_files()

    player_list = [Player('Basic', StrategyType.BASIC)]
    game = Game(players=player_list)
    game.game_loop()

if __name__ == '__main__':
    main()
