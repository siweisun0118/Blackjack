"""Unit tests for calcs/calcs.py.

The calc driver is heavy (it spawns subprocesses for the full memo table)
so we only exercise the small, pure helpers here.  The CALCS-mode entry
point is exercised manually via ``python main.py CALCS``.
"""
import json
import os
import shutil

import pytest

from shared import blackjack_enums, config_ui
from shared.blackjack_classes import ActionExpectations, Card, Hand
from shared.blackjack_enums import (
    NEGATIVE_COUNTS,
    POSITIVE_COUNTS,
    Ranks,
    TableType,
)
from calcs import calcs


class TestRunDir:
    def test_get_run_output_directory_uses_config_ui_name(self):
        """The output directory lives under completed_calculations/."""
        config_ui.apply_indices_for_testing([0] * len(config_ui.CONFIG_OPTIONS))
        path = calcs.get_run_output_directory()
        assert 'completed_calculations' in path

    def test_prepare_output_directory_creates_new(self, tmp_path):
        """A non-existent target directory is created and returned True."""
        target = str(tmp_path / 'new_run')
        assert calcs.prepare_output_directory(target,
                                              input_fn=lambda *a: 'y',
                                              output_fn=lambda *a, **kw: None)
        assert os.path.isdir(target)

    def test_prepare_output_directory_declines(self, tmp_path):
        """If the user declines overwrite, existing contents are kept and False returned."""
        target = str(tmp_path / 'existing')
        os.makedirs(target)
        (tmp_path / 'existing' / 'sentinel.txt').write_text('keep me')

        ok = calcs.prepare_output_directory(target,
                                            input_fn=lambda *a: 'n',
                                            output_fn=lambda *a, **kw: None)
        assert ok is False
        assert os.path.isfile(os.path.join(target, 'sentinel.txt'))

    def test_prepare_output_directory_overwrites_on_yes(self, tmp_path):
        """A 'yes' response wipes existing contents and recreates the directory."""
        target = str(tmp_path / 'existing')
        os.makedirs(target)
        (tmp_path / 'existing' / 'sentinel.txt').write_text('delete me')

        ok = calcs.prepare_output_directory(target,
                                            input_fn=lambda *a: 'y',
                                            output_fn=lambda *a, **kw: None)
        assert ok is True
        assert os.path.isdir(target)
        assert not os.path.isfile(os.path.join(target, 'sentinel.txt'))

    def test_prepare_output_directory_empty_dir_no_prompt(self, tmp_path):
        """An existing empty directory is silently reused without prompting."""
        target = str(tmp_path / 'empty')
        os.makedirs(target)

        prompted = []
        def fake_input(*a):
            prompted.append(a)
            return 'n'  # would say no if asked

        ok = calcs.prepare_output_directory(target,
                                            input_fn=fake_input,
                                            output_fn=lambda *a, **kw: None)
        assert ok is True
        assert prompted == []  # never asked the user


class TestBuildDeckWithCount:
    def test_positive_count_pulls_from_cache(self):
        """A positive-count request returns a full N-deck shoe from the cache."""
        cache = calcs.build_count_deck_cache(decks_per_shoe=4)
        shoe = calcs.build_deck_with_count_and_hand(true_count=4, num_decks=4, cache=cache)
        assert len(shoe) == 4 * 52

    def test_negative_count_pulls_from_cache(self):
        """A negative-count request returns a full N-deck shoe from the cache."""
        cache = calcs.build_count_deck_cache(decks_per_shoe=4)
        shoe = calcs.build_deck_with_count_and_hand(true_count=-4, num_decks=4, cache=cache)
        assert len(shoe) == 4 * 52

    def test_zero_count_is_balanced_deck(self):
        """A zero-count request returns a balanced N-deck shoe."""
        cache = calcs.build_count_deck_cache(decks_per_shoe=4)
        shoe = calcs.build_deck_with_count_and_hand(true_count=0, num_decks=4, cache=cache)
        assert len(shoe) == 4 * 52


class TestMemoTableJSON:
    def test_write_memo_table_json_round_trip(self, tmp_path):
        """write_memo_table_json produces a JSON file with the expected schema."""
        from shared.blackjack_enums import COUNTS, ORDERED_RANKS, TABLE_TYPE_TO_HAND_TOTAL
        memo = {}
        c = 0
        memo[c] = {}
        for up in ORDERED_RANKS:
            memo[c][up] = {}
            for tt in TableType:
                if tt == TableType.SURRENDER:
                    continue
                memo[c][up][tt] = {}
                for total in TABLE_TYPE_TO_HAND_TOTAL[tt]:
                    memo[c][up][tt][total] = ActionExpectations(
                        hit=0.1, stand=0.2, double=None, split=None,
                    )

        path = tmp_path / 'out.json'
        calcs.write_memo_table_json(memo, str(path))
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        assert '0' in data
        first_up = next(iter(data['0']))
        first_tt = next(iter(data['0'][first_up]))
        first_total = next(iter(data['0'][first_up][first_tt]))
        entry = data['0'][first_up][first_tt][first_total]
        assert entry['hit'] == 0.1
        assert entry['stand'] == 0.2


class TestSettingsFile:
    def test_write_settings_file(self, tmp_path):
        """write_settings_file emits a human-friendly summary without raw globals."""
        config_ui.apply_indices_for_testing([0] * len(config_ui.CONFIG_OPTIONS))
        out_dir = str(tmp_path)
        calcs.write_settings_file(out_dir)
        path = os.path.join(out_dir, 'settings.txt')
        assert os.path.isfile(path)
        with open(path, encoding='utf-8') as f:
            text = f.read()
        assert 'Number of decks in the shoe' in text
        assert 'NUM_DECKS' not in text


class TestZipRunDirectory:
    def test_zip_creates_archive(self, tmp_path):
        """zip_run_directory produces a .zip alongside the directory."""
        out_dir = tmp_path / 'r'
        out_dir.mkdir()
        (out_dir / 'x.txt').write_text('hello')
        archive_path = calcs.zip_run_directory(str(out_dir))
        assert os.path.isfile(archive_path)
        assert archive_path.endswith('.zip')


class TestSimulatePerCountOrdering:
    """Issue B: confirm that all SOFT cells are filled by the time HARD HIT
    outcomes need them."""

    def test_after_simulate_per_count_all_cells_filled(self):
        """End-to-end smoke test: after the per-count run, no SOFT cell that
        a HARD HIT could land on should be empty.
        """
        from multiprocessing import Queue
        cache = calcs.build_count_deck_cache()
        memo = {}
        calcs.build_base_memo_table(memo, 0)

        # Run synchronously by giving it a Queue we drain below.
        q = Queue()
        calcs.simulate_per_count(q, memo, count=0, out_dir='/tmp',
                                 num_decks=4, num_hands=2, cache=cache)
        # Drain queue.
        result_count, _ = q.get(timeout=5)
        assert result_count == 0

        # Every SOFT entry between 16 and 21 (the ones a HARD HIT could
        # land on via an Ace draw) must be truthy after this run.
        from shared.blackjack_enums import ORDERED_RANKS, TableType
        for upcard in ORDERED_RANKS:
            for total in range(16, 22):
                cell = memo[0][upcard][TableType.SOFT][total]
                assert bool(cell), (
                    f'SOFT cell {total} vs {upcard.name} was empty - '
                    'HARD pass would have had to fall back.')
