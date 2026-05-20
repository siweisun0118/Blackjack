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
    pass


def _input_sequence(values):
    it = iter(values)
    return lambda *_a, **_k: next(it)


# --------------------------------------------------------------------------- #
# Schema
# --------------------------------------------------------------------------- #
def test_charlie_not_configurable():
    keys = {item.key for item in CONFIG_ITEMS}
    assert 'CHARLIE' not in keys


def test_config_items_cover_rules_and_factors():
    keys = {item.key for item in CONFIG_ITEMS}
    for expected in ('HIT_SOFT_17', 'DEALER_STAND', 'DOUBLE_AFTER_SPLIT',
                     'ONE_CARD_AFTER_ACE_SPLIT', 'RESPLIT_ACES', 'MAX_SPLIT',
                     'NUM_DECKS', 'BLACKJACK_PAYOUT', 'STARTING_MONEY',
                     'MIN_BET', 'MAX_BET', 'HANDS_TO_SIMULATE'):
        assert expected in keys


def test_default_index_matches_current_globals():
    mod = _dummy_module()
    for item in CONFIG_ITEMS:
        idx = item.default_index(mod)
        assert item.options[idx].value == getattr(mod, item.key)


# --------------------------------------------------------------------------- #
# prompt_config
# --------------------------------------------------------------------------- #
def test_prompt_blank_keeps_defaults():
    mod = _dummy_module()
    choices = prompt_config(input_fn=_input_sequence([''] * len(CONFIG_ITEMS)),
                            output_fn=_silent, module=mod, clear_fn=_silent)
    assert set(choices) == {item.key for item in CONFIG_ITEMS}
    for item in CONFIG_ITEMS:
        assert choices[item.key]['value'] == getattr(mod, item.key)


def test_prompt_numeric_selection():
    mod = _dummy_module()
    # Choose option 0 for HIT_SOFT_17 (first item), keep the rest as default.
    inputs = ['0'] + [''] * (len(CONFIG_ITEMS) - 1)
    choices = prompt_config(input_fn=_input_sequence(inputs),
                            output_fn=_silent, module=mod, clear_fn=_silent)
    first = CONFIG_ITEMS[0]
    assert choices[first.key]['index'] == 0
    assert choices[first.key]['value'] == first.options[0].value


def test_prompt_reprompts_on_invalid_input():
    mod = _dummy_module()
    # First item: invalid ('bad'), out-of-range ('99'), then valid ('0').
    inputs = ['bad', '99', '0'] + [''] * (len(CONFIG_ITEMS) - 1)
    choices = prompt_config(input_fn=_input_sequence(inputs),
                            output_fn=_silent, module=mod, clear_fn=_silent)
    assert choices[CONFIG_ITEMS[0].key]['index'] == 0


def test_prompt_clears_after_each_option():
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
    mod = _dummy_module()
    choices = {'HIT_SOFT_17': {'index': 0, 'value': False, 'label': 'S17'}}
    apply_config(choices, module=mod)
    assert mod.HIT_SOFT_17 is False


def test_run_config_applies_and_returns_choices():
    mod = _dummy_module()
    # All items, then a blank confirmation (blank == yes).
    inputs = ['0'] + [''] * (len(CONFIG_ITEMS) - 1) + ['']
    choices = run_config(input_fn=_input_sequence(inputs), output_fn=_silent,
                         module=mod, clear_fn=_silent)
    first = CONFIG_ITEMS[0]
    assert getattr(mod, first.key) == first.options[0].value
    assert choices[first.key]['value'] == first.options[0].value


def test_run_config_can_skip_apply():
    mod = _dummy_module()
    original = mod.HIT_SOFT_17
    inputs = ['0'] + [''] * (len(CONFIG_ITEMS) - 1) + ['']   # + confirm
    run_config(input_fn=_input_sequence(inputs), output_fn=_silent,
               module=mod, apply=False, clear_fn=_silent)
    assert mod.HIT_SOFT_17 == original   # unchanged when apply=False


def test_run_config_confirmation_change_loop():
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
    mod = _dummy_module()
    # Missing keys are filled in from current globals -> still complete name.
    name = run_directory_name({}, mod)
    assert name.count('-') == len(CONFIG_ITEMS) - 1


def test_settings_to_text_excludes_charlie_and_lists_items():
    mod = _dummy_module()
    text = settings_to_text(None, mod)
    assert 'CHARLIE' not in text
    for item in CONFIG_ITEMS:
        assert item.key in text


def test_build_email_body_includes_time_and_settings():
    mod = _dummy_module()
    body = build_email_body(None, 123, mod)
    assert '123 seconds' in body
    assert 'CHARLIE' not in body
    assert 'HIT_SOFT_17' in body


def test_parse_change_numbers():
    assert config._parse_change_numbers('1,3 5', 10) == [1, 3, 5]
    assert config._parse_change_numbers('1, 1, 2', 10) == [1, 2]   # dedup
    assert config._parse_change_numbers('0, 99, abc, 4', 10) == [4]  # range/junk filtered
    assert config._parse_change_numbers('', 10) == []
