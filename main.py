"""Driver method for blackjack."""
import random
from progress.bar import ChargingBar

from blackjack_classes import Player
from blackjack_enums import GAMES, StrategyType
from game import Game


def main():
    """Main method for simulating blackjack."""
    prog_bar = ChargingBar('Processing', max=GAMES)
    prog_bar.start()

    results = {}
    for i in range(GAMES):
        random.seed(1000 + i)
        player_list = [Player('Basic', StrategyType.BASIC, 2)]
        player_list.append(Player('Basic Counting', StrategyType.BASIC_COUNTING, 2))
        player_list.append(Player('No Bust', StrategyType.NO_BUST, 2))
        player_list.append(Player('Martingale', StrategyType.MARTINGALE, 2))
        player_list.append(Player('Zach', StrategyType.ZACH, 2))
        player_list.append(Player('No Bust Low', StrategyType.NO_BUST_LOW, 2))
        player_list.append(Player('Random', StrategyType.RANDOM, 2))
        game = Game(players=player_list, iteration=i+1, num_decks=8)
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
