"""Visualize players' money totals over time."""
import os
import matplotlib.pyplot as plt

from shared.blackjack_enums import STARTING_MONEY, TARGET_DIRECTORY


def make_plot_directory():
    """Make directory to store plots if it doesn't exist."""
    os.makedirs(TARGET_DIRECTORY + 'plots', exist_ok=True)

def plot_player_totals(iteration: int, player_name: str, player_strategy: str, totals: list[int]):
    """Plot player totals over time and save to file."""
    make_plot_directory()
    plt.plot(list(range(len(totals))), totals)
    plt.xlabel('Hands Played')
    plt.ylabel('Player Money')
    plt.axhline(y=STARTING_MONEY, color='r', linestyle='--', linewidth=2, label='Starting Money')
    plt.title(player_name + ' Total Money Over Hands Played')
    plt.savefig(TARGET_DIRECTORY + player_name + '_' +
                player_strategy + '_' + str(iteration) + '.png')
    plt.close()
