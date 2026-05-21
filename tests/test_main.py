"""Minimal tests for the main driver."""
import main


class TestMain:
    def test_usage_message_on_bad_args(self, capsys):
        """No args prints the Usage message."""
        main.main(['main.py'])
        out = capsys.readouterr().out
        assert 'Usage' in out

    def test_usage_message_on_invalid_mode(self, capsys):
        """An unknown mode prints the Usage message."""
        main.main(['main.py', 'BOGUS'])
        out = capsys.readouterr().out
        assert 'Usage' in out

    def test_usage_mentions_calcs_history(self, capsys):
        """The Usage line advertises the CALCS_HISTORY mode."""
        main.main(['main.py'])
        out = capsys.readouterr().out
        assert 'CALCS_HISTORY' in out

    def test_calcs_history_mode_runs(self, capsys, tmp_path, monkeypatch):
        """CALCS_HISTORY does not invoke the configuration UI."""
        from calcs import history
        monkeypatch.setattr(history, 'COMPLETED_CALCULATIONS_ROOT', str(tmp_path))
        main.main(['main.py', 'CALCS_HISTORY'])
        out = capsys.readouterr().out
        assert 'Blackjack Configuration' not in out
