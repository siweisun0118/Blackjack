"""Driver module for Blackjack functionality."""

from sys import argv

from calcs.calcs import main as calcs_main
from simulate.run import main as simulate_main


def main(args):
    """Runs either calcs or simulations."""
    if len(args) != 2 or args[1] not in {'CALCS', 'SIMULATE'}:
        print('Usage: python main.py CALCS or python main.py SIMULATE')
        return
    if args[1] == 'CALCS':
        calcs_main()
    else:
        simulate_main()

if __name__ == '__main__':
    main(argv)
