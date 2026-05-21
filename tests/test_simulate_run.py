"""Light tests for simulate/run.py.

The real simulator runs many games and would be too slow as a unit test;
we patch the globals to keep it small and exercise the loop end-to-end.
"""
import random

from shared import blackjack_enums
from simulate import run as simulate_run


class TestSimulateMainSmoke:
    def test_one_game_one_round(self, monkeypatch, capsys):
        """A 1-game 1-round simulate run completes and reports per-player results."""
        blackjack_enums.GAMES = 1
        blackjack_enums.ROUNDS = 1
        blackjack_enums.NUM_DECKS = 1
        # Suppress matplotlib visualisation so the test doesn't write files.
        from shared import game as game_mod

        def no_op_visualize(self):
            return

        monkeypatch.setattr(game_mod.Game, 'visualize_player_totals', no_op_visualize)

        random.seed(42)
        simulate_run.main()
        out = capsys.readouterr().out
        # Output should mention something about each player.
        assert 'Player' in out
