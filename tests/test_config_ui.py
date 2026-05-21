"""Unit tests for shared/config_ui.py."""
import io

import pytest

from shared import blackjack_enums
from shared import config_ui


class TestConfigOption:
    def test_label_for_uses_explicit_label(self):
        """label_for returns the supplied option_labels entry when present."""
        opt = config_ui.ConfigOption(
            global_name='X',
            description='x',
            options=[1, 2, 3],
            option_labels=['one', 'two', 'three'],
        )
        assert opt.label_for(1) == 'two'

    def test_label_for_falls_back_to_str(self):
        """label_for falls back to str(options[i]) when no labels are configured."""
        opt = config_ui.ConfigOption(
            global_name='X',
            description='x',
            options=[1, 2, 3],
        )
        assert opt.label_for(1) == '2'

    def test_current_default_index_picks_existing_value(self):
        """current_default_index finds the option whose value matches the live global."""
        opt = config_ui.ConfigOption(
            global_name='NUM_DECKS',
            description='x',
            options=[1, 2, 4, 6, 8],
            default_index=0,
        )
        assert opt.current_default_index() == 4

    def test_current_default_index_falls_back_when_not_found(self):
        """current_default_index falls back to default_index when no match exists."""
        opt = config_ui.ConfigOption(
            global_name='NUM_DECKS',
            description='x',
            options=[100, 200, 300],
            default_index=2,
        )
        assert opt.current_default_index() == 2


def _silent_kwargs():
    """Common kwargs for non-noisy interactive runs in tests."""
    return dict(
        output_fn=lambda *a, **kw: None,
        clear_fn=lambda *a, **kw: None,
    )


class TestNonInteractiveRun:
    def test_run_config_non_interactive_keeps_defaults(self):
        """interactive=False applies the current defaults without prompting."""
        original_decks = blackjack_enums.NUM_DECKS
        indices = config_ui.run_config(interactive=False, **_silent_kwargs())
        assert len(indices) == len(config_ui.CONFIG_OPTIONS)
        assert blackjack_enums.NUM_DECKS == original_decks
        assert config_ui.has_run() is True

    def test_get_selected_indices_returns_a_copy(self):
        """get_selected_indices returns an independent list, not a live reference."""
        config_ui.run_config(interactive=False, **_silent_kwargs())
        a = config_ui.get_selected_indices()
        b = config_ui.get_selected_indices()
        assert a == b
        a.append(99)
        assert b != a

    def test_get_run_dir_name_includes_run_token(self):
        """The encoded run-dir name carries a 'run_' marker after the mode."""
        config_ui.run_config(interactive=False, **_silent_kwargs())
        assert 'run_' in config_ui.get_run_dir_name()


class TestModeFiltering:
    def test_calcs_mode_excludes_simulate_only_options(self):
        """CALCS mode drops bankroll / round / game pacing options."""
        opts = [o.global_name for o in config_ui.options_for_mode('CALCS')]
        for sim_only in ('STARTING_MONEY', 'ROUNDS', 'GAMES', 'MIN_BET',
                          'MAX_BET', 'INSURANCE_LIMIT', 'INSURANCE_COST',
                          'SHUFFLE_AFTER'):
            assert sim_only not in opts

    def test_simulate_mode_excludes_calcs_only_options(self):
        """SIMULATE mode drops the CALCS-only HANDS_TO_SIMULATE option."""
        opts = [o.global_name for o in config_ui.options_for_mode('SIMULATE')]
        assert 'HANDS_TO_SIMULATE' not in opts

    def test_both_modes_share_rule_options(self):
        """Rule-related options appear in both modes."""
        calcs_opts = {o.global_name for o in config_ui.options_for_mode('CALCS')}
        sim_opts = {o.global_name for o in config_ui.options_for_mode('SIMULATE')}
        for shared_opt in ('NUM_DECKS', 'HIT_SOFT_17', 'BLACKJACK_PAYOUT',
                           'DOUBLE_AFTER_SPLIT', 'RESPLIT_ACES',
                           'ONE_CARD_AFTER_ACE_SPLIT', 'MAX_SPLIT'):
            assert shared_opt in calcs_opts
            assert shared_opt in sim_opts


class TestInteractiveRun:
    def test_run_config_applies_selection_and_confirms(self):
        """Interactive run applies the supplied indices and accepts on 'y'."""
        responses = []
        expected = []
        for opt in config_ui.CONFIG_OPTIONS:
            pick = '1' if len(opt.options) > 1 else '0'
            responses.append(pick)
            expected.append(int(pick))
        responses.append('y')  # confirm
        it = iter(responses)

        def fake_input(prompt=''):
            return next(it)

        indices = config_ui.run_config(
            interactive=True,
            input_fn=fake_input,
            **_silent_kwargs(),
        )
        assert indices == expected

    def test_run_config_invalid_then_blank_uses_default(self):
        """An invalid input followed by Enter falls back to the current default."""
        responses = []
        for opt in config_ui.CONFIG_OPTIONS:
            responses.extend(['xyz', ''])
        responses.append('y')  # confirm
        it = iter(responses)

        def fake_input(prompt=''):
            return next(it)

        indices = config_ui.run_config(
            interactive=True,
            input_fn=fake_input,
            **_silent_kwargs(),
        )
        for i, idx in enumerate(indices):
            assert idx == config_ui.CONFIG_OPTIONS[i].current_default_index()

    def test_decline_then_edit_one_option_succeeds(self):
        """Declining the confirm prompt drops the user into an edit loop."""
        responses = []
        for _ in config_ui.CONFIG_OPTIONS:
            responses.append('')
        responses.append('n')  # decline confirm
        responses.append('0')  # which index to change
        responses.append('0')  # new selection for option 0
        responses.append('y')  # final confirm
        it = iter(responses)

        def fake_input(prompt=''):
            return next(it)

        indices = config_ui.run_config(
            interactive=True,
            input_fn=fake_input,
            **_silent_kwargs(),
        )
        assert indices[0] == 0


class TestSummary:
    def test_format_config_summary_does_not_leak_variable_names(self):
        """The user-facing summary never includes internal global names."""
        config_ui.run_config(interactive=False, **_silent_kwargs())
        text = config_ui.format_config_summary()
        for opt in config_ui.CONFIG_OPTIONS:
            assert opt.global_name not in text

    def test_format_config_summary_uses_descriptions(self):
        """The user-facing summary uses the option descriptions."""
        config_ui.run_config(interactive=False, **_silent_kwargs())
        text = config_ui.format_config_summary()
        for opt in config_ui.CONFIG_OPTIONS:
            assert opt.description in text

    def test_get_config_summary_has_required_keys(self):
        """Each entry in get_config_summary exposes description/value/label/index."""
        config_ui.run_config(interactive=False, **_silent_kwargs())
        summary = config_ui.get_config_summary()
        for entry in summary:
            for k in ('description', 'value', 'label', 'index'):
                assert k in entry
            assert 'name' not in entry

    def test_internal_summary_still_has_name(self):
        """get_internal_summary additionally exposes the internal global name."""
        config_ui.run_config(interactive=False, **_silent_kwargs())
        for entry in config_ui.get_internal_summary():
            assert 'name' in entry
