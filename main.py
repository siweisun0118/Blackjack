"""Driver module for Blackjack functionality.

Modes:
- ``CALCS``         — interactive configuration + full calc engine
- ``SIMULATE``      — interactive configuration + game-loop simulator
- ``CALCS_HISTORY`` — list configurations used in every previous calc run

The configuration UI (:mod:`shared.config_ui`) runs *before* the heavy
``calcs`` / ``simulate`` modules are imported so that any globals it sets on
``shared.blackjack_enums`` are picked up by those modules' top-level
``from shared.blackjack_enums import X`` statements.

``CALCS_HISTORY`` is read-only and does not run the configuration UI.
"""

from sys import argv

VALID_MODES = {'CALCS', 'SIMULATE', 'CALCS_HISTORY'}


def main(args):
    """Dispatch to the appropriate driver based on ``args``."""
    if len(args) != 2 or args[1] not in VALID_MODES:
        print('Usage: python main.py CALCS | SIMULATE | CALCS_HISTORY')
        return

    if args[1] == 'CALCS_HISTORY':
        from calcs.history import main as history_main
        history_main()
        return

    # Both CALCS and SIMULATE need the interactive configuration step first.
    # ``mode`` filters the UI to options actually used by that mode.
    from shared.config_ui import run_config
    run_config(mode=args[1])

    if args[1] == 'CALCS':
        from calcs.calcs import main as calcs_main
        calcs_main()
    else:
        from simulate.run import main as simulate_main
        simulate_main()


if __name__ == '__main__':
    main(argv)
