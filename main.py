"""Driver module for Blackjack functionality."""

from sys import argv


def main(args):
    """Runs either calcs or simulations.

    Configuration runs first and writes the chosen rules/factors onto the
    ``blackjack_enums`` globals. The heavy gameplay modules are imported only
    afterwards so they bind the configured values (see ``shared/config.py``).
    """
    if len(args) != 2 or args[1] not in {'CALCS', 'SIMULATE'}:
        print('Usage: python main.py CALCS or python main.py SIMULATE')
        return

    # Configure rules/factors via the terminal UI BEFORE importing heavy modules.
    from shared.config import run_config
    choices = run_config()

    if args[1] == 'CALCS':
        from calcs.calcs import main as calcs_main
        calcs_main(choices)
    else:
        from simulate.run import main as simulate_main
        simulate_main(choices)

if __name__ == '__main__':
    main(argv)
