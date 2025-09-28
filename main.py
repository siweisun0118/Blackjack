"""Driver method for blackjack."""
from blackjack_classes import Game
from strategy_parser import parse_files


def main():
    """Main method for simulating blackjack."""
    #game = Game()
    #game.game_loop()
    #print(game)
    parse_files()

if __name__ == '__main__':
    main()
