"""Unit tests for shared/visualize.py.

The matplotlib Agg backend is forced in conftest.py so these run headless.
"""
import os

from shared import visualize


def test_make_plot_directory(tmp_path, monkeypatch):
    """make_plot_directory creates a 'plots' folder under the target directory."""
    monkeypatch.setattr(visualize, 'TARGET_DIRECTORY', str(tmp_path) + os.sep)
    visualize.make_plot_directory()
    assert os.path.isdir(os.path.join(str(tmp_path), 'plots'))


def test_plot_player_totals_writes_png(tmp_path, monkeypatch):
    """plot_player_totals saves a non-empty PNG named for the player/strategy/run."""
    monkeypatch.setattr(visualize, 'TARGET_DIRECTORY', str(tmp_path) + os.sep)
    visualize.plot_player_totals(1, 'Tester', 'BASIC', [2000, 2100, 1950, 2200])
    expected = os.path.join(str(tmp_path), 'Tester_BASIC_1.png')
    assert os.path.exists(expected)
    assert os.path.getsize(expected) > 0
