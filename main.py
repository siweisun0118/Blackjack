"""Driver method for blackjack."""
import random
from configuration import Configuration
from game import Game
from terminal import Terminal


def main():
    """Main method for simulating blackjack."""

    terminal = Terminal()
    try:
        configuration = Configuration(terminal)
        terminal.clear()
        terminal.clear_footer()
        terminal.refresh()
        terminal.show_dialog("Running simulation...")
        for i in range(configuration.game_count):
            terminal.set_footer(f"Game {i + 1} of {configuration.game_count}")
            random.seed(100 + i)
            game = Game(configuration, i + 1)
            game.game_loop()
            game.visualize_player_totals()
        terminal.show_dialog("Done! Press any key to continue.")
        terminal.refresh()
        terminal.getkey()
    finally:
        terminal.cleanup()

if __name__ == '__main__':
    main()
