"""Terminal UI for configuring Blackjack simulation parameters.

The UI walks the user through every configurable rule / parameter, displays
the current value plus a list of options, and applies the user's selections
by mutating the corresponding globals on :mod:`shared.blackjack_enums`.

Highlights:
- Options are tagged with the modes they apply to (CALCS, SIMULATE, or both).
  ``run_config(mode='CALCS')`` skips bankroll/round options that the calc
  engine ignores, and ``run_config(mode='SIMULATE')`` skips the calc-only
  ``HANDS_TO_SIMULATE`` setting.
- The terminal is cleared between options so the user sees only the question
  in front of them.
- Each prompt shows progress as "Option N / M".
- At the end the UI prints a numbered summary and asks for confirmation.
  If the user declines they may type the indices of the options to
  re-prompt; the loop continues until the user accepts the configuration.
- The internal ``GLOBAL_NAME`` is never shown to the user.
- The CHARLIE rule is intentionally not surfaced.  It remains as a global
  for a potential future feature.

Other modules read the resulting globals via
``from shared.blackjack_enums import X``; those imports must therefore
happen *after* :func:`run_config` is called.  ``main.py`` defers
``calcs.calcs`` / ``simulate.run`` imports until after configuration runs.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any, Callable, FrozenSet, List, Optional

from shared import blackjack_enums


# Mode names used by ``modes`` on each ConfigOption.
MODE_CALCS = 'CALCS'
MODE_SIMULATE = 'SIMULATE'
ALL_MODES: FrozenSet[str] = frozenset({MODE_CALCS, MODE_SIMULATE})


# ---------------------------------------------------------------------------
# Configuration option definition
# ---------------------------------------------------------------------------

@dataclass
class ConfigOption:
    """A single configurable parameter shown in the terminal UI."""

    global_name: str  # internal only; never shown to user
    description: str
    options: List[Any]
    option_labels: Optional[List[str]] = None
    default_index: int = 0
    converter: Callable[[Any], Any] = field(default=lambda v: v)
    # Which modes this option applies to.  Default: both.  An option that
    # doesn't appear for a given mode is simply skipped during the UI; its
    # global retains whatever value it has at the moment.
    modes: FrozenSet[str] = field(default_factory=lambda: ALL_MODES)

    def label_for(self, idx: int) -> str:
        """Return the human-readable label for option ``idx``."""
        if self.option_labels and 0 <= idx < len(self.option_labels):
            return self.option_labels[idx]
        return str(self.options[idx])

    def current_default_index(self) -> int:
        """Index of the current global value in ``options`` (best effort)."""
        current_value = getattr(blackjack_enums, self.global_name, None)
        for i, opt in enumerate(self.options):
            if self.converter(opt) == current_value:
                return i
        return self.default_index


# ---------------------------------------------------------------------------
# The list of options surfaced in the UI.  CHARLIE is omitted.  Vestigial
# globals (BET_SPREAD_RATIO, COUNT_RATIO) that are no longer read anywhere
# in the codebase are also omitted.
# ---------------------------------------------------------------------------

CONFIG_OPTIONS: List[ConfigOption] = [
    # --- Rule-related: appear in both modes ---
    ConfigOption(
        global_name='NUM_DECKS',
        description='Number of decks in the shoe',
        options=[1, 2, 4, 6, 8],
        default_index=4,
        modes=ALL_MODES,
    ),
    ConfigOption(
        global_name='HIT_SOFT_17',
        description='Should the dealer hit on soft 17?',
        options=[True, False],
        option_labels=['Hit (H17)', 'Stand (S17)'],
        default_index=0,
        modes=ALL_MODES,
    ),
    ConfigOption(
        global_name='BLACKJACK_PAYOUT',
        description='Payout multiplier for a natural blackjack',
        options=[1.5, 1.2, 2.0, 1.0],
        option_labels=['3:2 (1.5x)', '6:5 (1.2x)', '2:1 (2.0x)', 'Even money (1.0x)'],
        default_index=0,
        modes=ALL_MODES,
    ),
    ConfigOption(
        global_name='DOUBLE_AFTER_SPLIT',
        description='May the player double down after a split?',
        options=[True, False],
        option_labels=['Allowed', 'Not allowed'],
        default_index=0,
        modes=ALL_MODES,
    ),
    ConfigOption(
        global_name='RESPLIT_ACES',
        description='May the player split aces more than once?',
        options=[True, False],
        option_labels=['Allowed', 'Not allowed'],
        default_index=0,
        modes=ALL_MODES,
    ),
    ConfigOption(
        global_name='ONE_CARD_AFTER_ACE_SPLIT',
        description='Only one card may be taken after splitting aces',
        options=[True, False],
        option_labels=['One card only', 'Play out aces normally'],
        default_index=0,
        modes=ALL_MODES,
    ),
    ConfigOption(
        global_name='MAX_SPLIT',
        description='Maximum number of hands the player may split to',
        options=[2, 3, 4],
        default_index=2,
        modes=ALL_MODES,
    ),

    # --- SIMULATE-only: gameplay / bankroll / pacing ---
    ConfigOption(
        global_name='SHUFFLE_AFTER',
        description='Fraction of shoe dealt before shuffling (penetration)',
        options=[0.5, 0.65, 0.75, 0.85, 0.92],
        option_labels=['50%', '65%', '75%', '85%', '92%'],
        default_index=4,
        modes=frozenset({MODE_SIMULATE}),
    ),
    ConfigOption(
        global_name='STARTING_MONEY',
        description='Player starting bankroll',
        options=[500, 1000, 2000, 5000, 10000],
        default_index=2,
        modes=frozenset({MODE_SIMULATE}),
    ),
    ConfigOption(
        global_name='MIN_BET',
        description='Minimum bet per hand',
        options=[5, 10, 15, 25, 50, 100],
        default_index=2,
        modes=frozenset({MODE_SIMULATE}),
    ),
    ConfigOption(
        global_name='MAX_BET',
        description='Maximum bet per hand',
        options=[100, 500, 1000, 5000, 10000],
        default_index=2,
        modes=frozenset({MODE_SIMULATE}),
    ),
    ConfigOption(
        global_name='INSURANCE_LIMIT',
        description='True count at or above which insurance is taken',
        options=[2, 3, 4, 5],
        default_index=1,
        modes=frozenset({MODE_SIMULATE}),
    ),
    ConfigOption(
        global_name='INSURANCE_COST',
        description='Fraction of bet required to take insurance',
        options=[0.5],
        option_labels=['50% of bet'],
        default_index=0,
        modes=frozenset({MODE_SIMULATE}),
    ),
    ConfigOption(
        global_name='ROUNDS',
        description='Number of rounds per simulated game',
        options=[10, 50, 100, 250, 500, 1000],
        default_index=0,
        modes=frozenset({MODE_SIMULATE}),
    ),
    ConfigOption(
        global_name='GAMES',
        description='Number of games to simulate',
        options=[1, 10, 100, 1000],
        default_index=2,
        modes=frozenset({MODE_SIMULATE}),
    ),

    # --- CALCS-only ---
    ConfigOption(
        global_name='HANDS_TO_SIMULATE',
        description='Hands simulated per situation combo',
        options=[10, 100, 1000, 10000],
        default_index=1,
        modes=frozenset({MODE_CALCS}),
    ),
]


# ---------------------------------------------------------------------------
# Helpers for mode-aware option selection.
# ---------------------------------------------------------------------------

def options_for_mode(mode: Optional[str]) -> List[ConfigOption]:
    """Return the subset of ``CONFIG_OPTIONS`` applicable to ``mode``.

    Passing ``None`` returns every option (used for legacy / testing flows).
    """
    if mode is None:
        return list(CONFIG_OPTIONS)
    return [opt for opt in CONFIG_OPTIONS if mode in opt.modes]


# ---------------------------------------------------------------------------
# Recorded state from the most recent run.
# ---------------------------------------------------------------------------

# Mapping global_name -> chosen index for the most recent run.  Includes only
# the options that were actually surfaced in that mode.
_SELECTED: dict = {}
_SELECTED_MODE: Optional[str] = None
_HAS_RUN: bool = False


def get_selected_indices() -> List[int]:
    """Return the chosen indices for the options used in the last run."""
    if not _HAS_RUN:
        return []
    return [_SELECTED[opt.global_name]
            for opt in options_for_mode(_SELECTED_MODE)
            if opt.global_name in _SELECTED]


def get_run_dir_name() -> str:
    """Return a directory name that encodes the last run's selections."""
    if not _HAS_RUN:
        return 'defaults'
    mode = (_SELECTED_MODE or 'all').lower()
    indices = get_selected_indices()
    return f"{mode}_run_" + '-'.join(str(i) for i in indices)


def get_config_summary() -> List[dict]:
    """Return ``{description, value, label, index}`` for each configured item.

    Only the options that were actually surfaced in the last run are
    included.  No ``GLOBAL_NAME`` field is exposed.
    """
    summary = []
    options = options_for_mode(_SELECTED_MODE) if _HAS_RUN else CONFIG_OPTIONS
    for opt in options:
        if _HAS_RUN and opt.global_name in _SELECTED:
            idx = _SELECTED[opt.global_name]
        else:
            idx = opt.current_default_index()
        summary.append({
            'description': opt.description,
            'label': opt.label_for(idx),
            'value': opt.converter(opt.options[idx]),
            'index': idx,
        })
    return summary


def get_internal_summary() -> List[dict]:
    """Like ``get_config_summary`` but also includes the internal global name."""
    out = []
    options = options_for_mode(_SELECTED_MODE) if _HAS_RUN else CONFIG_OPTIONS
    for opt, entry in zip(options, get_config_summary()):
        entry = dict(entry)
        entry['name'] = opt.global_name
        out.append(entry)
    return out


def format_config_summary() -> str:
    """Render the active configuration without internal variable names."""
    lines = ['Blackjack simulation configuration:', '']
    for entry in get_config_summary():
        lines.append(f"  - {entry['description']}: {entry['label']}")
    return '\n'.join(lines) + '\n'


def has_run() -> bool:
    """Whether the configuration UI has been run in this session."""
    return _HAS_RUN


def get_mode() -> Optional[str]:
    """Mode of the last run (``'CALCS'``, ``'SIMULATE'``, or ``None``)."""
    return _SELECTED_MODE


# ---------------------------------------------------------------------------
# Terminal helpers
# ---------------------------------------------------------------------------

def _clear_terminal(output_fn=print) -> None:
    """Best-effort terminal clear.  ``output_fn`` lets tests suppress side effects."""
    if output_fn is print:
        if os.environ.get('NO_CLEAR'):
            return
        try:
            print('\033[2J\033[H', end='', flush=True)
        except Exception:
            pass


def _prompt_for_option(opt: ConfigOption,
                       option_num: int,
                       total: int,
                       input_fn=input,
                       output_fn=print,
                       clear_fn=_clear_terminal) -> int:
    """Prompt the user for one option.  Returns the chosen index."""
    default_idx = opt.current_default_index()
    clear_fn(output_fn=output_fn)
    output_fn('================ Blackjack Configuration ================')
    output_fn(f'Option {option_num} of {total}')
    output_fn('')
    output_fn(f'  {opt.description}')
    output_fn(f'  Current value: {opt.label_for(default_idx)}')
    output_fn('')
    output_fn('  Choices:')
    for i, _ in enumerate(opt.options):
        marker = '  (current)' if i == default_idx else ''
        output_fn(f'    [{i}] {opt.label_for(i)}{marker}')
    output_fn('')

    while True:
        try:
            raw = input_fn(
                f'Select [0-{len(opt.options) - 1}], or press Enter to keep current: '
            )
        except EOFError:
            return default_idx

        raw = (raw or '').strip()
        if raw == '':
            return default_idx
        if raw.isdigit() and 0 <= int(raw) < len(opt.options):
            return int(raw)
        output_fn(f'Invalid input "{raw}".  Please enter 0..{len(opt.options) - 1}.')


def _apply_selections(selections: dict, mode: Optional[str]) -> None:
    """Apply a ``{global_name: index}`` mapping to blackjack_enums."""
    global _SELECTED, _SELECTED_MODE, _HAS_RUN
    for opt in CONFIG_OPTIONS:
        if opt.global_name in selections:
            idx = selections[opt.global_name]
            value = opt.converter(opt.options[idx])
            setattr(blackjack_enums, opt.global_name, value)
    _SELECTED = dict(selections)
    _SELECTED_MODE = mode
    _HAS_RUN = True


def _print_summary(options: List[ConfigOption], indices: List[int], output_fn=print) -> None:
    """Print a numbered summary of the indices that will be applied."""
    output_fn('')
    output_fn('=================== Configuration Summary ===================')
    output_fn(f'Total options: {len(options)}')
    output_fn('')
    for i, (opt, idx) in enumerate(zip(options, indices)):
        output_fn(f'  [{i}] {opt.description}')
        output_fn(f'        -> {opt.label_for(idx)}')
    output_fn('=============================================================')


def _parse_indices_to_change(raw: str) -> List[int]:
    """Parse a comma/space separated list of option indices."""
    if not raw:
        return []
    bits = raw.replace(',', ' ').split()
    return [int(b) for b in bits if b.isdigit()]


def _confirm_and_edit(options: List[ConfigOption], indices: List[int],
                      input_fn=input,
                      output_fn=print,
                      clear_fn=_clear_terminal) -> List[int]:
    """Show the summary and either accept or loop over edits until accepted."""
    while True:
        clear_fn(output_fn=output_fn)
        _print_summary(options, indices, output_fn=output_fn)
        try:
            raw = input_fn('Confirm these selections? [Y/n]: ')
        except EOFError:
            raw = ''
        if (raw or '').strip().lower() in ('', 'y', 'yes'):
            return indices

        try:
            picks_raw = input_fn(
                f'Enter the indices to change (0-{len(options) - 1}, '
                'space or comma separated): '
            )
        except EOFError:
            picks_raw = ''
        to_change = [i for i in _parse_indices_to_change(picks_raw)
                     if 0 <= i < len(options)]
        if not to_change:
            output_fn('No valid indices supplied; please try again.')
            continue

        for option_num in to_change:
            new_idx = _prompt_for_option(
                options[option_num],
                option_num=option_num + 1,
                total=len(options),
                input_fn=input_fn,
                output_fn=output_fn,
                clear_fn=clear_fn,
            )
            indices[option_num] = new_idx


# ---------------------------------------------------------------------------
# Public entrypoints
# ---------------------------------------------------------------------------

def run_config(mode: Optional[str] = None,
               interactive: bool = True,
               input_fn=input,
               output_fn=print,
               clear_fn=_clear_terminal) -> List[int]:
    """Run the configuration UI and apply the user's selections.

    ``mode`` filters which options are surfaced.  Pass ``MODE_CALCS`` or
    ``MODE_SIMULATE``; ``None`` surfaces every option.  When
    ``interactive`` is ``False`` the current defaults are applied without
    prompting.  Returns the list of selected indices (positional in the
    mode's filtered option subset).
    """
    options = options_for_mode(mode)

    if not interactive:
        indices = [opt.current_default_index() for opt in options]
        selections = {opt.global_name: idx for opt, idx in zip(options, indices)}
        _apply_selections(selections, mode)
        return indices

    total = len(options)
    indices: List[int] = []
    for i, opt in enumerate(options):
        idx = _prompt_for_option(
            opt,
            option_num=i + 1,
            total=total,
            input_fn=input_fn,
            output_fn=output_fn,
            clear_fn=clear_fn,
        )
        indices.append(idx)

    indices = _confirm_and_edit(options, indices, input_fn=input_fn,
                                 output_fn=output_fn, clear_fn=clear_fn)

    selections = {opt.global_name: idx for opt, idx in zip(options, indices)}
    _apply_selections(selections, mode)

    clear_fn(output_fn=output_fn)
    output_fn('Configuration accepted.')
    output_fn(format_config_summary())
    return indices


def apply_indices_for_testing(indices: List[int],
                              mode: Optional[str] = None) -> None:
    """Test helper: apply a specific set of indices without prompting.

    When ``mode`` is ``None`` (the default) ``indices`` is positional over
    every CONFIG_OPTIONS entry.  When ``mode`` is provided, ``indices`` is
    positional over the mode's filtered subset.
    """
    options = options_for_mode(mode)
    selections = {opt.global_name: idx for opt, idx in zip(options, indices)}
    _apply_selections(selections, mode)


def reset_for_testing() -> None:
    """Test helper: clear recorded selection state."""
    global _SELECTED, _SELECTED_MODE, _HAS_RUN
    _SELECTED = {}
    _SELECTED_MODE = None
    _HAS_RUN = False
