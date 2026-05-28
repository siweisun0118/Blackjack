"""Unit tests for calcs/output.py."""
import json
import os
import zipfile

from calcs import output
from shared.blackjack_classes import ActionExpectations
from shared.blackjack_enums import Ranks, TableType


def _sample_memo_table():
    """A tiny memo table (one count/upcard/table) for serialization tests."""
    return {0: {Ranks.TEN: {TableType.HARD: {
        20: ActionExpectations(hit=-0.5, stand=0.6, double=-0.9, split=None),
        16: ActionExpectations(hit=-0.4, stand=-0.45, double=-0.8, split=None),
    }}}}


# --------------------------------------------------------------------------- #
# serialization
# --------------------------------------------------------------------------- #
def test_serialize_action_expectations_with_data():
    """A populated ActionExpectations serializes its EVs and best action."""
    ae = ActionExpectations(hit=0.1, stand=0.6, double=-0.2, split=None)
    data = output.serialize_action_expectations(ae)
    assert data['hit'] == 0.1
    assert data['stand'] == 0.6
    assert data['best_action'] == 'S'
    assert data['best_ev'] == 0.6


def test_serialize_action_expectations_empty():
    """An empty ActionExpectations serializes with null best action/EV."""
    data = output.serialize_action_expectations(ActionExpectations())
    assert data['best_action'] is None
    assert data['best_ev'] is None


def test_serialize_memo_table_is_json_safe():
    """The serialized memo table uses string/enum-name keys and dumps to JSON."""
    serialized = output.serialize_memo_table(_sample_memo_table())
    # Enum keys are converted to names and counts/totals to strings.
    assert set(serialized.keys()) == {'0'}
    assert set(serialized['0'].keys()) == {'TEN'}
    assert set(serialized['0']['TEN'].keys()) == {'HARD'}
    assert serialized['0']['TEN']['HARD']['20']['best_action'] == 'S'
    json.dumps(serialized)   # must not raise


# --------------------------------------------------------------------------- #
# save_run
# --------------------------------------------------------------------------- #
def test_save_run_writes_settings_and_json(tmp_path):
    """save_run writes a settings.txt (no CHARLIE) and a valid strategies.json."""
    run_dir = str(tmp_path / 'run_x')
    output.save_run(run_dir, None, _sample_memo_table())
    assert os.path.exists(os.path.join(run_dir, 'settings.txt'))
    json_path = os.path.join(run_dir, 'strategies.json')
    assert os.path.exists(json_path)
    with open(json_path, encoding='utf-8') as f:
        json.load(f)
    settings = open(os.path.join(run_dir, 'settings.txt'), encoding='utf-8').read()
    assert 'CHARLIE' not in settings


# --------------------------------------------------------------------------- #
# zip_run
# --------------------------------------------------------------------------- #
def test_zip_run_creates_archive(tmp_path):
    """zip_run produces a .zip containing the run directory's files."""
    run_dir = str(tmp_path / 'run_y')
    output.save_run(run_dir, None, _sample_memo_table())
    zip_path = output.zip_run(run_dir)
    assert zip_path.endswith('.zip')
    assert os.path.exists(zip_path)
    with zipfile.ZipFile(zip_path) as zf:
        names = zf.namelist()
    # The archive contains the run folder's files.
    assert any('settings.txt' in n for n in names)
    assert any('strategies.json' in n for n in names)
