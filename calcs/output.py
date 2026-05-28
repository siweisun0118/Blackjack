"""Persist completed CALCS runs to the completed_calculations/ archive.

A completed run directory contains:
  - settings.txt      : a verbose description of the settings used
  - strategies.json   : every situation (count/upcard/table/total) and the
                        expected value of each action
  - <count>_<TABLE>.csv : the per-count best-action tables (21 counts x 3
                        tables = 63 files), written by calcs.memo_table_to_csv

zip_run() bundles the directory for emailing.
"""
import json
import os
import shutil

from shared.blackjack_enums import ACTION_TO_STRING
from shared.config import settings_to_text


COMPLETED_CALCULATIONS_DIR = 'completed_calculations'


def serialize_action_expectations(action_expectations) -> dict:
    """Convert an ActionExpectations into a JSON-serializable dict."""
    data = {
        'hit': action_expectations.hit,
        'stand': action_expectations.stand,
        'double': action_expectations.double,
        'split': action_expectations.split,
    }
    # Only compute a best action when both hit and stand have data.
    if action_expectations:
        best_action, best_ev = action_expectations.get_max(True, True)
        data['best_action'] = ACTION_TO_STRING.get(best_action)
        data['best_ev'] = best_ev
    else:
        data['best_action'] = None
        data['best_ev'] = None
    return data


def serialize_memo_table(memo_table) -> dict:
    """Convert the nested memo table into a JSON-serializable structure.

    Enum keys (upcard rank, table type) become their ``.name`` and the
    count / hand-total keys become strings so the result round-trips as JSON.
    """
    serialized = {}
    for count, by_upcard in memo_table.items():
        count_node = serialized[str(count)] = {}
        for upcard, by_table in by_upcard.items():
            upcard_key = getattr(upcard, 'name', str(upcard))
            upcard_node = count_node[upcard_key] = {}
            for table_type, by_total in by_table.items():
                table_key = getattr(table_type, 'name', str(table_type))
                table_node = upcard_node[table_key] = {}
                for hand_total, action_expectations in by_total.items():
                    table_node[str(hand_total)] = \
                        serialize_action_expectations(action_expectations)
    return serialized


def save_run(run_dir: str, choices, memo_table) -> None:
    """Write settings.txt and strategies.json into ``run_dir``.

    The per-count CSV files are produced separately by
    ``calcs.memo_table_to_csv`` (written into the same directory).
    """
    os.makedirs(run_dir, exist_ok=True)

    with open(os.path.join(run_dir, 'settings.txt'), 'w', encoding='utf-8') as f:
        f.write(settings_to_text(choices))

    with open(os.path.join(run_dir, 'strategies.json'), 'w', encoding='utf-8') as f:
        json.dump(serialize_memo_table(memo_table), f, indent=2)


def zip_run(run_dir: str) -> str:
    """Zip ``run_dir`` (including its folder) and return the .zip path."""
    run_dir = run_dir.rstrip(os.sep)
    parent = os.path.dirname(run_dir) or '.'
    base_name = os.path.basename(run_dir)
    archive_path = shutil.make_archive(run_dir, 'zip',
                                       root_dir=parent, base_dir=base_name)
    return archive_path
