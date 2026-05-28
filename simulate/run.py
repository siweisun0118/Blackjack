"""Driver method for blackjack."""
import random
from progress.bar import ChargingBar

from shared.player import Player
from shared.blackjack_enums import GAMES, NUM_DECKS, StrategyType
from shared.game import Game


def main(choices=None):
    """Main method for simulating blackjack.

    ``choices`` is the configuration selected via ``shared/config.py``. The
    values have already been applied to the globals before this is called, so
    the argument is accepted only for a uniform driver signature.
    """
    _ = choices  # configuration already applied to globals before import
    prog_bar = ChargingBar('Processing', max=GAMES)
    prog_bar.start()

    results = {}
    for i in range(GAMES):
        random.seed()
        player_list = [Player('Basic', StrategyType.BASIC, 2)]
        # player_list.append(Player('No Bust', StrategyType.NO_BUST, 2))
        # player_list.append(Player('Martingale', StrategyType.MARTINGALE, 2))
        # player_list.append(Player('Zach', StrategyType.ZACH, 2))
        # player_list.append(Player('No Bust Low', StrategyType.NO_BUST_LOW, 2))
        # player_list.append(Player('Random', StrategyType.RANDOM, 2))
        player_list.append(Player('Basic Counting', StrategyType.BASIC_COUNTING, 1))
        game = Game(players=player_list, iteration=i+1, num_decks=NUM_DECKS)
        game_results = game.game_loop()
        game.visualize_player_totals()
        prog_bar.next()

        for key, value in game_results.items():
            if key in results:
                results[key].append(value)
            else:
                results[key] = [value]

    prog_bar.finish()
    for key, value in results.items():
        print('Player', key, 'made', sum(value), 'after', GAMES, 'games.')

if __name__ == '__main__':
    main()
