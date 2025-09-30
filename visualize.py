"""Visualize players' money totals over time."""
import os
import matplotlib.pyplot as plt

from blackjack_enums import TARGET_DIRECTORY


def make_plot_directory():
    """Make directory to store plots if it doesn't exist."""
    os.makedirs(TARGET_DIRECTORY, exist_ok=True)

def plot_player_totals(iteration: int, player_name: str, player_strategy: str, totals: list[int]):
    """Plot player totals over time and save to file."""
    make_plot_directory()
    plt.plot(list(range(len(totals))), totals)
    plt.xlabel('Hands Played')
    plt.ylabel('Player Money')
    # if player_strategy == 'Martingale':
    #     plt.yscale('log')
    plt.title(player_name + ' Total Money Over Hands Played')
    plt.savefig(TARGET_DIRECTORY + player_name + '_' +
                player_strategy + '_' + str(iteration) + '.png')
    plt.close()
