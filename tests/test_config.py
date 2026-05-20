"""Unit tests for shared/config.py."""
import types

import pytest

from shared import blackjack_enums
from shared import config
from shared.config import (
    CONFIG_ITEMS, apply_config, build_email_body, prompt_config,
    run_config, run_directory_name, settings_to_text,
)


def _dummy_module():
    """A throwaway namespace seeded from the real defaults, so tests never
    mutate the real blackjack_enums globals."""
    mod = types.SimpleNamespace()
    for item in CONFIG_ITEMS:
        setattr(mod, item.key, getattr(blackjack_enums, item.key))
    return mod


def _silent(*_args, **_kwargs):
    """No-op stand-in for output/clear callbacks during tests."""


def _input_sequence(values):
    """Return an input function that yields the given values in order."""
    it = iter(values)
    return lambda *_a, **_k: next(it)


# --------------------------------------------------------------------------- #
# Schema
# --------------------------------------------------------------------------- #
def test_charlie_not_configurable():
    """The CHARLIE rule is intentionally not exposed as a config item."""
    keys = {item.key for item in CONFIG_ITEMS}
    assert 'CHARLIE' not in keys


def test_config_items_cover_rules_and_factors():
    """The schema includes the expected rule and factor globals."""
    keys = {item.key for item in CONFIG_ITEMS}
    for expected in ('HIT_SOFT_17', 'DEALER_STAND', 'DOUBLE_AFTER_SPLIT',
                     'ONE_CARD_AFTER_ACE_SPLIT', 'RESPLIT_ACES', 'MAX_SPLIT',
                     'NUM_DECKS', 'BLACKJACK_PAYOUT', 'STARTING_MONEY',
                     'MIN_BET', 'MAX_BET', 'HANDS_TO_SIMULATE'):
        assert expected in keys


def test_default_index_matches_current_globals():
    """Each item's default option matches the current global value."""
    mod = _dummy_module()
    for item in CONFIG_ITEMS:
        idx = item.default_index(mod)
        assert item.options[idx].value == getattr(mod, item.key)


# --------------------------------------------------------------------------- #
# prompt_config
# --------------------------------------------------------------------------- #
def test_prompt_blank_keeps_defaults():
    """Blank input for every item keeps each global at its current value."""
    mod = _dummy_module()
    choices = prompt_config(input_fn=_input_sequence([''] * len(CONFIG_ITEMS)),
                            output_fn=_silent, module=mod, clear_fn=_silent)
    assert set(choices) == {item.key for item in CONFIG_ITEMS}
    for item in CONFIG_ITEMS:
        assert choices[item.key]['value'] == getattr(mod, item.key)


def test_prompt_numeric_selection():
    """Typing an option number selects that option for the item."""
    mod = _dummy_module()
    # Choose option 0 for HIT_SOFT_17 (first item), keep the rest as default.
    inputs = ['0'] + [''] * (len(CONFIG_ITEMS) - 1)
    choices = prompt_config(input_fn=_input_sequence(inputs),
                            output_fn=_silent, module=mod, clear_fn=_silent)
    first = CONFIG_ITEMS[0]
    assert choices[first.key]['index'] == 0
    assert choices[first.key]['value'] == first.options[0].value


def test_prompt_reprompts_on_invalid_input():
    """Invalid or out-of-range input re-prompts until a valid choice is given."""
    mod = _dummy_module()
    # First item: invalid ('bad'), out-of-range ('99'), then valid ('0').
    inputs = ['bad', '99', '0'] + [''] * (len(CONFIG_ITEMS) - 1)
    choices = prompt_config(input_fn=_input_sequence(inputs),
                            output_fn=_silent, module=mod, clear_fn=_silent)
    assert choices[CONFIG_ITEMS[0].key]['index'] == 0


def test_prompt_clears_after_each_option():
    """The terminal is cleared once after each option is answered."""
    mod = _dummy_module()
    clears = []
    prompt_config(input_fn=_input_sequence([''] * len(CONFIG_ITEMS)),
                  output_fn=_silent, module=mod,
                  clear_fn=lambda *a, **k: clears.append(1))
    assert len(clears) == len(CONFIG_ITEMS)


# --------------------------------------------------------------------------- #
# apply_config / run_config
# --------------------------------------------------------------------------- #
def test_apply_config_writes_to_module():
    """apply_config writes each chosen value onto the target module's globals."""
    mod = _dummy_module()
    choices = {'HIT_SOFT_17': {'index': 0, 'value': False, 'label': 'S17'}}
    apply_config(choices, module=mod)
    assert mod.HIT_SOFT_17 is False


def test_run_config_applies_and_returns_choices():
    """run_config applies the confirmed choices and returns them."""
    mod = _dummy_module()
    # All items, then a blank confirmation (blank == yes).
    inputs = ['0'] + [''] * (len(CONFIG_ITEMS) - 1) + ['']
    choices = run_config(input_fn=_input_sequence(inputs), output_fn=_silent,
                         module=mod, clear_fn=_silent)
    first = CONFIG_ITEMS[0]
    assert getattr(mod, first.key) == first.options[0].value
    assert choices[first.key]['value'] == first.options[0].value


def test_run_config_can_skip_apply():
    """With apply=False the globals are left unchanged."""
    mod = _dummy_module()
    original = mod.HIT_SOFT_17
    inputs = ['0'] + [''] * (len(CONFIG_ITEMS) - 1) + ['']   # + confirm
    run_config(input_fn=_input_sequence(inputs), output_fn=_silent,
               module=mod, apply=False, clear_fn=_silent)
    assert mod.HIT_SOFT_17 == original   # unchanged when apply=False


def test_run_config_confirmation_change_loop():
    """Declining confirmation lets the user change an option, then re-confirm."""
    mod = _dummy_module()
    first = CONFIG_ITEMS[0]   # HIT_SOFT_17
    # Keep all defaults, decline confirmation, change option 1 to index 0,
    # then confirm.
    inputs = [''] * len(CONFIG_ITEMS) + ['n', '1', '0', 'y']
    choices = run_config(input_fn=_input_sequence(inputs), output_fn=_silent,
                         module=mod, clear_fn=_silent)
    assert choices[first.key]['index'] == 0
    assert getattr(mod, first.key) == first.options[0].value


def test_run_config_change_multiple_options():
    """The change step can re-prompt several options at once before confirming."""
    mod = _dummy_module()
    first, second = CONFIG_ITEMS[0], CONFIG_ITEMS[1]
    # Defaults, decline, change options 1 and 2, then confirm.
    inputs = [''] * len(CONFIG_ITEMS) + ['n', '1,2', '0', '0', '']
    choices = run_config(input_fn=_input_sequence(inputs), output_fn=_silent,
                         module=mod, clear_fn=_silent)
    assert choices[first.key]['index'] == 0
    assert choices[second.key]['index'] == 0


# --------------------------------------------------------------------------- #
# Directory naming / settings text / email body
# --------------------------------------------------------------------------- #
def test_run_directory_name_deterministic_and_distinct():
    """The run name is stable for the same choices and differs when they change."""
    mod = _dummy_module()
    defaults = {item.key: {'index': item.default_index(mod),
                           'value': getattr(mod, item.key),
                           'label': ''} for item in CONFIG_ITEMS}
    name1 = run_directory_name(defaults, mod)
    name2 = run_directory_name(defaults, mod)
    assert name1 == name2
    assert name1.startswith('run_')

    changed = dict(defaults)
    changed[CONFIG_ITEMS[0].key] = {'index': 0, 'value': False, 'label': ''}
    assert run_directory_name(changed, mod) != name1


def test_run_directory_name_handles_partial_choices():
    """An empty choices dict falls back to all items resolved from globals."""
    mod = _dummy_module()
    # Missing keys are filled in from current globals -> still complete name.
    name = run_directory_name({}, mod)
    assert name.count('-') == len(CONFIG_ITEMS) - 1


def test_settings_to_text_excludes_charlie_and_lists_items():
    """settings_to_text lists every configurable item and never CHARLIE."""
    mod = _dummy_module()
    text = settings_to_text(None, mod)
    assert 'CHARLIE' not in text
    for item in CONFIG_ITEMS:
        assert item.key in text


def test_build_email_body_includes_time_and_settings():
    """The email body includes the elapsed time and the settings (no CHARLIE)."""
    mod = _dummy_module()
    body = build_email_body(None, 123, mod)
    assert '123 seconds' in body
    assert 'CHARLIE' not in body
    assert 'HIT_SOFT_17' in body


def test_parse_change_numbers():
    """The change-list parser keeps valid in-range numbers, dedups, drops junk."""
    assert config._parse_change_numbers('1,3 5', 10) == [1, 3, 5]
    assert config._parse_change_numbers('1, 1, 2', 10) == [1, 2]   # dedup
    assert config._parse_change_numbers('0, 99, abc, 4', 10) == [4]  # range/junk filtered
    assert config._parse_change_numbers('', 10) == []


# --------------------------------------------------------------------------- #
# CALCS vs SIMULATE option split
# --------------------------------------------------------------------------- #
def test_calcs_mode_excludes_simulate_only_factors():
    """CALCS prompts the rules + HANDS_TO_SIMULATE but not bankroll/bet factors."""
    keys = {item.key for item in config.items_for_mode('CALCS')}
    assert 'HANDS_TO_SIMULATE' in keys
    for rule in ('HIT_SOFT_17', 'DEALER_STAND', 'NUM_DECKS', 'BLACKJACK_PAYOUT'):
        assert rule in keys
    for sim_only in ('STARTING_MONEY', 'MIN_BET', 'MAX_BET', 'ROUNDS', 'GAMES',
                     'BET_SPREAD_RATIO', 'INSURANCE_LIMIT', 'SHUFFLE_AFTER'):
        assert sim_only not in keys


def test_simulate_mode_includes_factors_excludes_calcs_only():
    """SIMULATE prompts the rules + the live-play factors but not HANDS_TO_SIMULATE."""
    keys = {item.key for item in config.items_for_mode('SIMULATE')}
    assert 'HANDS_TO_SIMULATE' not in keys
    for sim_only in ('STARTING_MONEY', 'MIN_BET', 'ROUNDS', 'GAMES'):
        assert sim_only in keys


def test_items_for_mode_none_returns_all():
    """Passing mode=None yields the full list of configuration items."""
    assert config.items_for_mode(None) == list(config.CONFIG_ITEMS)


def test_run_config_calcs_only_prompts_calcs_items():
    """run_config(mode='CALCS') only collects choices for CALCS items."""
    mod = _dummy_module()
    calcs_items = config.items_for_mode('CALCS')
    inputs = [''] * len(calcs_items) + ['']   # keep defaults + confirm
    choices = run_config(input_fn=_input_sequence(inputs), output_fn=_silent,
                         module=mod, clear_fn=_silent, mode='CALCS')
    assert set(choices) == {item.key for item in calcs_items}


def test_calcs_run_directory_and_settings_scope_to_calcs():
    """Directory name and settings text built from CALCS choices omit SIM-only options."""
    mod = _dummy_module()
    calcs_items = config.items_for_mode('CALCS')
    inputs = [''] * len(calcs_items) + ['']
    choices = run_config(input_fn=_input_sequence(inputs), output_fn=_silent,
                         module=mod, clear_fn=_silent, mode='CALCS')
    text = settings_to_text(choices, mod)
    assert 'STARTING_MONEY' not in text
    assert 'HANDS_TO_SIMULATE' in text
    # One index per CALCS item in the directory name.
    name = run_directory_name(choices, mod)
    assert name.count('-') == len(calcs_items) - 1
