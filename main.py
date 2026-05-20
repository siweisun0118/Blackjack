"""Driver module for Blackjack functionality."""

from sys import argv


def main(args):
    """Runs either calcs or simulations.

    Configuration runs first and writes the chosen rules/factors onto the
    ``blackjack_enums`` globals. The heavy gameplay modules are imported only
    afterwards so they bind the configured values (see ``shared/config.py``).
    """
    if len(args) != 2 or args[1] not in {'CALCS', 'SIMULATE', 'CALCS_HISTORY'}:
        print('Usage: python main.py CALCS | SIMULATE | CALCS_HISTORY')
        return

    # CALCS_HISTORY just reports on previously completed runs; no config needed.
    if args[1] == 'CALCS_HISTORY':
        from calcs.history import print_history
        print_history()
        return

    # Configure rules/factors via the terminal UI BEFORE importing heavy modules.
    # Only the options relevant to the chosen workflow are prompted.
    from shared.config import run_config
    choices = run_config(mode=args[1])

    if args[1] == 'CALCS':
        from calcs.calcs import main as calcs_main
        calcs_main(choices)
    else:
        from simulate.run import main as simulate_main
        simulate_main(choices)

if __name__ == '__main__':
    main(argv)
