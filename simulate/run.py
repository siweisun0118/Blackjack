"""Driver method for blackjack."""
import random
from progress.bar import ChargingBar

from shared import blackjack_enums
from shared.player import Player
from shared.blackjack_enums import StrategyType
from shared.game import Game


def main():
    """Main method for simulating blackjack."""
    # Read config-driven globals at run time so the configuration UI's
    # mutations are observed.
    games = getattr(blackjack_enums, 'GAMES', 100)
    num_decks = getattr(blackjack_enums, 'NUM_DECKS', 8)

    prog_bar = ChargingBar('Processing', max=games)
    prog_bar.start()

    results = {}
    for i in range(games):
        random.seed()
        player_list = [Player('Basic', StrategyType.BASIC, 2)]
        # player_list.append(Player('No Bust', StrategyType.NO_BUST, 2))
        # player_list.append(Player('Martingale', StrategyType.MARTINGALE, 2))
        # player_list.append(Player('Zach', StrategyType.ZACH, 2))
        # player_list.append(Player('No Bust Low', StrategyType.NO_BUST_LOW, 2))
        # player_list.append(Player('Random', StrategyType.RANDOM, 2))
        player_list.append(Player('Basic Counting', StrategyType.BASIC_COUNTING, 1))
        game = Game(players=player_list, iteration=i + 1, num_decks=num_decks)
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
        print('Player', key, 'made', sum(value), 'after', games, 'games.')


if __name__ == '__main__':
    main()
