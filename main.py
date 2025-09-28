"""Driver method for blackjack."""
from blackjack_classes import Game


def main():
    """Main method for simulating blackjack."""
    game = Game()
    game.game_loop()
    print(game)

if __name__ == '__main__':
    main()
