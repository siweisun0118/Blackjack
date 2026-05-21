"""Tests for the CALCS_HISTORY mode."""
import os

import pytest

from calcs import history
from shared import config_ui


class TestDecodeRunDirName:
    def test_decode_calcs_run_name(self):
        """A 'calcs_run_<indices>' name decodes to (CALCS, indices)."""
        opts = config_ui.options_for_mode(config_ui.MODE_CALCS)
        name = 'calcs_run_' + '-'.join(['0'] * len(opts))
        result = history._decode_run_dir_name(name)
        assert result == (config_ui.MODE_CALCS, [0] * len(opts))

    def test_decode_simulate_run_name(self):
        """A 'simulate_run_<indices>' name decodes to (SIMULATE, indices)."""
        opts = config_ui.options_for_mode(config_ui.MODE_SIMULATE)
        name = 'simulate_run_' + '-'.join(['0'] * len(opts))
        result = history._decode_run_dir_name(name)
        assert result == (config_ui.MODE_SIMULATE, [0] * len(opts))

    def test_decode_legacy_run_name(self):
        """Legacy 'run_<indices>' (no mode prefix) decodes to (None, indices)."""
        n = len(config_ui.CONFIG_OPTIONS)
        name = 'run_' + '-'.join(['0'] * n)
        result = history._decode_run_dir_name(name)
        assert result == (None, [0] * n)

    def test_decode_invalid_prefix_returns_none(self):
        """Names without any 'run_' marker are rejected."""
        assert history._decode_run_dir_name('foo_0-0-0') is None

    def test_decode_wrong_length_returns_none(self):
        """A run name with the wrong index count is rejected."""
        assert history._decode_run_dir_name('calcs_run_0-1') is None

    def test_decode_non_numeric_returns_none(self):
        """A run name with non-numeric components is rejected."""
        opts = config_ui.options_for_mode(config_ui.MODE_CALCS)
        name = 'calcs_run_' + '-'.join(['a'] * len(opts))
        assert history._decode_run_dir_name(name) is None


class TestListHistory:
    def test_no_root_returns_zero(self, tmp_path, capsys):
        """An absent root directory yields a zero count."""
        count = history.list_history(root=str(tmp_path / 'absent'),
                                     output_fn=lambda *a, **kw: None)
        assert count == 0

    def test_empty_root_returns_zero(self, tmp_path):
        """An empty root directory yields a zero count."""
        count = history.list_history(root=str(tmp_path),
                                     output_fn=lambda *a, **kw: None)
        assert count == 0

    def test_reads_settings_txt_when_present(self, tmp_path):
        """When settings.txt exists, list_history reproduces its content."""
        run_dir = tmp_path / 'run_x'
        run_dir.mkdir()
        (run_dir / 'settings.txt').write_text('My settings content')
        captured = []
        n = history.list_history(root=str(tmp_path),
                                 output_fn=lambda *a, **kw: captured.append(a))
        assert n == 1
        joined = '\n'.join(str(a) for a in captured)
        assert 'My settings content' in joined

    def test_falls_back_to_decoded_name(self, tmp_path):
        """Without settings.txt, list_history reconstructs the summary from the dir name."""
        n_opts = len(config_ui.CONFIG_OPTIONS)
        dir_name = 'run_' + '-'.join(['0'] * n_opts)
        (tmp_path / dir_name).mkdir()

        captured = []
        n = history.list_history(root=str(tmp_path),
                                 output_fn=lambda *a, **kw: captured.append(a))
        assert n == 1
        joined = '\n'.join(str(a) for a in captured)
        assert 'Number of decks' in joined
