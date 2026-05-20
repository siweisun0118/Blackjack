"""Unit tests for calcs/history.py (CALCS_HISTORY mode)."""
import os

from calcs import history


def _make_run(base, name, settings_text=None):
    """Create a run directory, optionally writing a settings.txt into it."""
    run_dir = os.path.join(base, name)
    os.makedirs(run_dir, exist_ok=True)
    if settings_text is not None:
        with open(os.path.join(run_dir, 'settings.txt'), 'w', encoding='utf-8') as f:
            f.write(settings_text)
    return run_dir


def test_collect_history_empty_for_missing_dir(tmp_path):
    """collect_history returns an empty list when the base dir does not exist."""
    assert history.collect_history(str(tmp_path / 'does_not_exist')) == []


def test_collect_history_reads_settings(tmp_path):
    """collect_history returns each run's settings text, sorted by run name."""
    base = str(tmp_path / 'completed_calculations')
    _make_run(base, 'run_a', 'SETTINGS A\nNUM_DECKS = 8\n')
    _make_run(base, 'run_b', 'SETTINGS B\nNUM_DECKS = 2\n')
    entries = history.collect_history(base)
    names = [n for n, _ in entries]
    assert names == ['run_a', 'run_b']           # sorted
    assert 'SETTINGS A' in dict(entries)['run_a']
    assert 'NUM_DECKS = 2' in dict(entries)['run_b']


def test_collect_history_handles_missing_settings(tmp_path):
    """A run directory without settings.txt yields a placeholder note."""
    base = str(tmp_path / 'completed_calculations')
    _make_run(base, 'run_x', settings_text=None)   # no settings.txt
    entries = history.collect_history(base)
    assert entries[0][0] == 'run_x'
    assert 'no settings.txt' in entries[0][1]


def test_collect_history_ignores_non_directories(tmp_path):
    """Stray files (e.g. leftover zips) at the top level are ignored."""
    base = str(tmp_path / 'completed_calculations')
    os.makedirs(base, exist_ok=True)
    # a stray file (e.g. a zip) at the top level should be ignored
    with open(os.path.join(base, 'run_a.zip'), 'wb') as f:
        f.write(b'PK')
    _make_run(base, 'run_a', 'SETTINGS\n')
    entries = history.collect_history(base)
    assert [n for n, _ in entries] == ['run_a']


def test_print_history_outputs_each_run(tmp_path):
    """print_history prints the run name and its settings for each run."""
    base = str(tmp_path / 'completed_calculations')
    _make_run(base, 'run_a', 'Number of decks:\n    NUM_DECKS = 8\n')
    lines = []
    history.print_history(base, output_fn=lines.append)
    blob = '\n'.join(lines)
    assert 'run_a' in blob
    assert 'NUM_DECKS = 8' in blob


def test_print_history_reports_when_empty(tmp_path):
    """print_history reports clearly when there are no completed runs."""
    lines = []
    history.print_history(str(tmp_path / 'nope'), output_fn=lines.append)
    assert any('No completed calculations' in line for line in lines)
