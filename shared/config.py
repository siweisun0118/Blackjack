"""Terminal configuration UI for Blackjack game rules and factors.

This module lets a user pick game rules (hit soft 17, double after split, ...)
and game factors (starting money, bet limits, ...) through a numbered terminal
menu. The chosen values are written back onto the ``blackjack_enums`` module's
globals *in memory* (see :func:`apply_config`).

For the chosen values to take effect, configuration MUST run before the heavy
gameplay modules (``calcs``/``simulate``/``game``/...) are imported, because
those modules bind the globals by name at import time. ``main.py`` is structured
so that :func:`run_config` runs first and the heavy modules are imported only
afterwards.

The committed values in ``blackjack_enums`` are always used as the defaults, so
defaults never drift between runs (nothing is written back to the source file).

Note: the ``CHARLIE`` rule is intentionally NOT exposed here. It is kept around
in ``blackjack_enums`` as a potential future feature but is not referenced.
"""
import os

from shared import blackjack_enums


class Option:
    """A single selectable option for a configuration item."""
    def __init__(self, label: str, value):
        self.label = label
        self.value = value

    def __repr__(self):
        return f'Option({self.label!r}, {self.value!r})'


class ConfigItem:
    """A configurable rule/factor: maps to a global in ``blackjack_enums``.

    ``modes`` is the set of workflows the item applies to: 'CALCS', 'SIMULATE',
    or both. Options that are meaningless for a workflow (e.g. starting money in
    CALCS) are tagged so they are not prompted for in that workflow.
    """
    def __init__(self, key: str, description: str, options: list,
                 modes=('CALCS', 'SIMULATE')):
        self.key = key
        self.description = description
        self.options = options
        self.modes = set(modes)

    def default_index(self, module=blackjack_enums) -> int:
        """Index of the option matching the current global value (0 if none)."""
        current = getattr(module, self.key, None)
        for i, option in enumerate(self.options):
            if option.value == current and type(option.value) is type(current):
                return i
        # Fall back to value-only comparison (handles bool/int edge cases)
        for i, option in enumerate(self.options):
            if option.value == current:
                return i
        return 0


# Workflow tags for each configurable item.
_BOTH = ('CALCS', 'SIMULATE')   # rules that affect both EV calcs and live play
_SIM = ('SIMULATE',)            # bankroll / betting / table factors (live play)
_CALC = ('CALCS',)              # things that only matter to the EV calculation


# Ordered list of configurable items. The current committed values in
# blackjack_enums must appear among each item's options so they can be the
# default selection. CHARLIE is deliberately excluded. Each item is tagged with
# the workflow(s) it applies to so CALCS and SIMULATE prompt only relevant items.
CONFIG_ITEMS = [
    # --- Game rules (affect both CALCS expected values and live SIMULATE) ---
    ConfigItem('HIT_SOFT_17', 'Whether the dealer hits a soft 17', [
        Option('Dealer stands on all 17s (S17)', False),
        Option('Dealer hits soft 17 (H17)', True),
    ]),
    ConfigItem('DEALER_STAND', 'Total at which the dealer stands', [
        Option('Dealer stands on 16+', 16),
        Option('Dealer stands on 17+', 17),
        Option('Dealer stands on 18+', 18),
    ]),
    ConfigItem('DOUBLE_AFTER_SPLIT', 'Whether doubling after a split is allowed', [
        Option('Double after split NOT allowed', False),
        Option('Double after split allowed', True),
    ]),
    ConfigItem('ONE_CARD_AFTER_ACE_SPLIT', 'Cards drawn after splitting aces', [
        Option('Draw freely after splitting aces', False),
        Option('Only one card after splitting aces', True),
    ]),
    ConfigItem('RESPLIT_ACES', 'Whether split aces may be re-split', [
        Option('Cannot resplit aces', False),
        Option('Can resplit aces', True),
    ]),
    ConfigItem('MAX_SPLIT', 'Maximum number of hands from splitting', [
        Option('No splitting (1 hand)', 1),
        Option('Up to 2 hands', 2),
        Option('Up to 3 hands', 3),
        Option('Up to 4 hands', 4),
    ]),
    ConfigItem('NUM_DECKS', 'Number of decks in the shoe', [
        Option('1 deck', 1),
        Option('2 decks', 2),
        Option('4 decks', 4),
        Option('6 decks', 6),
        Option('8 decks', 8),
    ]),
    ConfigItem('BLACKJACK_PAYOUT', 'Payout multiplier for a blackjack', [
        Option('6:5 (1.2x)', 1.2),
        Option('3:2 (1.5x)', 1.5),
        Option('1:1 (1.0x)', 1.0),
        Option('2:1 (2.0x)', 2.0),
    ]),
    # --- SIMULATE-only factors (bankroll, betting, table, live play) ---
    ConfigItem('SHUFFLE_AFTER', 'Shoe penetration before reshuffling', [
        Option('Reshuffle after 50% penetration', 0.5),
        Option('Reshuffle after 75% penetration', 0.75),
        Option('Reshuffle after 92% penetration', 0.92),
        Option('Reshuffle after 100% penetration', 1.0),
    ], modes=_SIM),
    ConfigItem('STARTING_MONEY', 'Money each player starts with', [
        Option('500', 500),
        Option('1000', 1000),
        Option('2000', 2000),
        Option('5000', 5000),
        Option('10000', 10000),
    ], modes=_SIM),
    ConfigItem('MIN_BET', 'Minimum bet at the table', [
        Option('10', 10),
        Option('15', 15),
        Option('25', 25),
        Option('50', 50),
        Option('100', 100),
    ], modes=_SIM),
    ConfigItem('MAX_BET', 'Maximum bet at the table', [
        Option('100', 100),
        Option('500', 500),
        Option('1000', 1000),
        Option('5000', 5000),
    ], modes=_SIM),
    ConfigItem('ROUNDS', 'Rounds played per game', [
        Option('10', 10),
        Option('25', 25),
        Option('50', 50),
        Option('100', 100),
        Option('1000', 1000),
    ], modes=_SIM),
    ConfigItem('GAMES', 'Number of games to simulate', [
        Option('10', 10),
        Option('50', 50),
        Option('100', 100),
        Option('500', 500),
        Option('1000', 1000),
    ], modes=_SIM),
    ConfigItem('BET_SPREAD_RATIO', 'Bet spread ratio for the counting strategy', [
        Option('1.5', 1.5),
        Option('2.0', 2.0),
        Option('2.5', 2.5),
        Option('3.0', 3.0),
    ], modes=_SIM),
    ConfigItem('COUNT_RATIO', 'Count intervals before bets become more aggressive', [
        Option('1', 1),
        Option('2', 2),
        Option('3', 3),
    ], modes=_SIM),
    ConfigItem('INSURANCE_LIMIT', 'True count at/above which insurance is taken', [
        Option('2', 2),
        Option('3', 3),
        Option('4', 4),
        Option('5', 5),
    ], modes=_SIM),
    ConfigItem('INSURANCE_COST', 'Insurance cost as a fraction of the bet', [
        Option('0.25 (quarter bet)', 0.25),
        Option('0.5 (half bet)', 0.5),
    ], modes=_SIM),
    # --- CALCS-only ---
    ConfigItem('HANDS_TO_SIMULATE', 'Hands simulated per situation', [
        Option('100', 100),
        Option('1000', 1000),
        Option('10000', 10000),
        Option('100000', 100000),
    ], modes=_CALC),
]


def items_for_mode(mode):
    """Return the config items applicable to a workflow.

    ``mode`` is 'CALCS', 'SIMULATE', or None (None returns every item).
    """
    if mode is None:
        return list(CONFIG_ITEMS)
    return [item for item in CONFIG_ITEMS if mode in item.modes]


def _items_for(choices, mode):
    """Items relevant to a choices dict (if non-empty) or a mode, in order."""
    if choices:
        present = set(choices)
        return [item for item in CONFIG_ITEMS if item.key in present]
    return items_for_mode(mode)


def clear_screen() -> None:
    """Clear the terminal."""
    os.system('cls' if os.name == 'nt' else 'clear')


def _format_item(item: ConfigItem, position: str, default_idx: int) -> str:
    """Build the menu text for a single configuration item."""
    lines = [f'[{position}] {item.key} - {item.description}']
    current_label = item.options[default_idx].label
    lines.append(f'    Current: {current_label}')
    for i, option in enumerate(item.options):
        marker = '  (current)' if i == default_idx else ''
        lines.append(f'    {i}) {option.label}{marker}')
    return '\n'.join(lines)


def _prompt_item(item: ConfigItem, default_idx: int, position: str,
                 input_fn, output_fn) -> dict:
    """Prompt for a single item, returning its ``{index, value, label}`` choice.

    Blank input keeps ``default_idx``; invalid input re-prompts.
    """
    output_fn(_format_item(item, position, default_idx))
    chosen_idx = default_idx
    while True:
        raw = (input_fn('Select option [Enter to keep current]: ') or '').strip()
        if raw == '':
            chosen_idx = default_idx
            break
        if raw.isdigit() and 0 <= int(raw) < len(item.options):
            chosen_idx = int(raw)
            break
        output_fn(f'    Invalid choice "{raw}". Enter 0-{len(item.options) - 1} '
                  'or press Enter.')

    option = item.options[chosen_idx]
    output_fn(f'    -> {option.label}')
    return {'index': chosen_idx, 'value': option.value, 'label': option.label}


def prompt_config(input_fn=input, output_fn=print, module=blackjack_enums,
                  clear_fn=clear_screen, mode=None) -> dict:
    """Interactively prompt for the configuration items for ``mode``.

    Only items applicable to ``mode`` ('CALCS'/'SIMULATE', or None for all) are
    prompted. Returns ``{key: {'index': int, 'value': Any, 'label': str}}``.
    Blank input keeps the current default for that item. The terminal is cleared
    after each option is answered.
    """
    items = items_for_mode(mode)
    choices = {}
    total = len(items)
    for position, item in enumerate(items, start=1):
        output_fn('=' * 60)
        output_fn('Blackjack configuration  '
                  '(press Enter to keep the current value)')
        output_fn('=' * 60)
        default_idx = item.default_index(module)
        choices[item.key] = _prompt_item(item, default_idx, f'{position}/{total}',
                                          input_fn, output_fn)
        clear_fn()   # clear the terminal after asking each option
    return choices


def _summary_text(choices: dict, mode=None) -> str:
    """Numbered summary of the current selections (used at the confirm step)."""
    lines = ['Please review your configuration selections:', '']
    for position, item in enumerate(_items_for(choices, mode), start=1):
        choice = choices[item.key]
        lines.append(f'  {position}) {item.description}: {choice["label"]}')
    return '\n'.join(lines)


def _parse_change_numbers(raw: str, total: int) -> list:
    """Parse a user list like '1, 3 5' into valid 1-based option numbers."""
    numbers = []
    for part in (raw or '').replace(',', ' ').split():
        if part.isdigit():
            value = int(part)
            if 1 <= value <= total and value not in numbers:
                numbers.append(value)
    return numbers


def apply_config(choices: dict, module=blackjack_enums) -> None:
    """Write the chosen values onto the target module's globals (in memory)."""
    for key, choice in choices.items():
        setattr(module, key, choice['value'])


def run_config(input_fn=input, output_fn=print, module=blackjack_enums,
               apply: bool = True, clear_fn=clear_screen, mode=None) -> dict:
    """Run the full configuration flow for ``mode`` and (by default) apply it.

    Only the options relevant to ``mode`` ('CALCS'/'SIMULATE') are prompted.
    After every option is answered the selections are summarised and the user is
    asked to confirm. If they decline, they choose which option numbers to change,
    those options are re-prompted, and the summary/confirm repeats until accepted.

    Returns the ``choices`` dict so callers can name output directories and build
    the results email body from the selected configuration.
    """
    items = items_for_mode(mode)
    choices = prompt_config(input_fn=input_fn, output_fn=output_fn, module=module,
                            clear_fn=clear_fn, mode=mode)

    total = len(items)
    while True:
        clear_fn()
        output_fn(_summary_text(choices, mode))
        output_fn('')
        answer = (input_fn('Confirm these settings? [Y/n]: ') or '').strip().lower()
        if answer in ('', 'y', 'yes'):
            break

        raw = input_fn('Enter the numbers of the options to change (e.g. 1,3,5): ')
        for number in _parse_change_numbers(raw, total):
            item = items[number - 1]
            current_idx = choices[item.key]['index']
            clear_fn()
            choices[item.key] = _prompt_item(item, current_idx, f'{number}/{total}',
                                             input_fn, output_fn)

    if apply:
        apply_config(choices, module=module)
    output_fn('Configuration applied.\n')
    return choices


def _resolve_choices(choices: dict | None, module=blackjack_enums, mode=None) -> dict:
    """Return a choices dict for the relevant items, filling gaps from globals."""
    items = _items_for(choices, mode)
    resolved = {}
    for item in items:
        if choices and item.key in choices:
            resolved[item.key] = choices[item.key]
        else:
            idx = item.default_index(module)
            option = item.options[idx]
            resolved[item.key] = {'index': idx, 'value': option.value,
                                  'label': option.label}
    return resolved


def settings_to_text(choices: dict | None = None, module=blackjack_enums,
                     mode=None) -> str:
    """Verbose human-readable description of the settings used."""
    resolved = _resolve_choices(choices, module, mode)
    lines = ['Blackjack settings used for this run:', '']
    for item in _items_for(choices, mode):
        choice = resolved[item.key]
        lines.append(f'{item.description}:')
        lines.append(f'    {item.key} = {choice["value"]}  ({choice["label"]})')
    return '\n'.join(lines) + '\n'


def build_email_body(choices: dict | None = None, time_taken: int = 0,
                     module=blackjack_enums, mode=None) -> str:
    """Build the results email body from the selected configuration."""
    body = 'Calculations completed with the following parameters:\n\n'
    body += settings_to_text(choices, module, mode)
    body += f'\nTotal time taken: {time_taken} seconds.\n'
    return body


def run_directory_name(choices: dict | None = None, module=blackjack_enums,
                       mode=None) -> str:
    """Deterministic directory name representing the settings (option indices)."""
    resolved = _resolve_choices(choices, module, mode)
    indices = '-'.join(str(resolved[item.key]['index'])
                       for item in _items_for(choices, mode))
    return f'run_{indices}'
