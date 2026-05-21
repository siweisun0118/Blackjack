"""Unit tests for shared/visualize.py."""
import os
import tempfile

import matplotlib

# Use non-interactive backend for testing
matplotlib.use('Agg')

from shared import visualize


class TestPlotPlayerTotals:
    def test_make_plot_directory_creates_dir(self, tmp_path, monkeypatch):
        """make_plot_directory creates the 'plots' subdirectory under TARGET_DIRECTORY."""
        monkeypatch.setattr(visualize, 'TARGET_DIRECTORY', str(tmp_path) + '/')
        visualize.make_plot_directory()
        assert os.path.isdir(os.path.join(str(tmp_path), 'plots'))

    def test_plot_player_totals_writes_png(self, tmp_path, monkeypatch):
        """plot_player_totals writes a PNG named after the player and strategy."""
        monkeypatch.setattr(visualize, 'TARGET_DIRECTORY', str(tmp_path) + '/')
        visualize.plot_player_totals(1, 'Test', 'BASIC', [100, 110, 120, 90])
        expected = os.path.join(str(tmp_path), 'Test_BASIC_1.png')
        assert os.path.isfile(expected)

    def test_plot_does_not_crash_on_empty_list(self, tmp_path, monkeypatch):
        """plot_player_totals handles an empty totals list without raising."""
        monkeypatch.setattr(visualize, 'TARGET_DIRECTORY', str(tmp_path) + '/')
        visualize.plot_player_totals(1, 'Empty', 'BASIC', [])
