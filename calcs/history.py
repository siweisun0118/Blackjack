"""CALCS_HISTORY mode: enumerate previous calculation runs.

Walks ``completed_calculations/`` and, for each subdirectory, prints a
verbose listing of the configuration used for that run.  The configuration
is read from ``settings.txt`` if present (the verbose summary written by
the CALCS engine); otherwise we fall back to decoding the run-dir name
("run_<idx>-<idx>-...") against the canonical option list.
"""
from __future__ import annotations

import os
from typing import List, Optional

from shared import config_ui


# Must match calcs.calcs.COMPLETED_CALCULATIONS_ROOT
COMPLETED_CALCULATIONS_ROOT = './completed_calculations'


def _decode_run_dir_name(dir_name: str) -> Optional[tuple]:
    """Decode ``<mode>_run_<i0>-<i1>-...`` (or legacy ``run_<...>``) into
    ``(mode_or_None, indices)``, or ``None`` if the format isn't recognised.
    """
    if dir_name.startswith('calcs_run_'):
        body = dir_name[len('calcs_run_'):]
        mode = config_ui.MODE_CALCS
    elif dir_name.startswith('simulate_run_'):
        body = dir_name[len('simulate_run_'):]
        mode = config_ui.MODE_SIMULATE
    elif dir_name.startswith('run_'):
        # Legacy single-mode layout (older runs).
        body = dir_name[len('run_'):]
        mode = None
    else:
        return None

    if not body:
        return None
    parts = body.split('-')
    try:
        indices = [int(p) for p in parts]
    except ValueError:
        return None

    options = config_ui.options_for_mode(mode)
    if len(indices) != len(options):
        return None
    return (mode, indices)


def _summary_from_indices(mode: Optional[str], indices: List[int]) -> str:
    """Render a verbose summary the same way CALCS does, from indices alone."""
    lines = ['Blackjack simulation configuration:', '']
    for opt, idx in zip(config_ui.options_for_mode(mode), indices):
        if not (0 <= idx < len(opt.options)):
            lines.append(f"  - {opt.description}: <invalid index {idx}>")
            continue
        lines.append(f"  - {opt.description}: {opt.label_for(idx)}")
    return '\n'.join(lines) + '\n'


def _describe_run(run_dir: str) -> str:
    """Return a description string for a single run directory."""
    settings_path = os.path.join(run_dir, 'settings.txt')
    if os.path.isfile(settings_path):
        with open(settings_path, encoding='utf-8') as f:
            return f.read().rstrip() + '\n'

    # Fallback: decode from dir name.
    name = os.path.basename(run_dir.rstrip(os.sep))
    decoded = _decode_run_dir_name(name)
    if decoded is None:
        return f'  (settings.txt missing and directory name not decodable: {name})\n'
    mode, indices = decoded
    return _summary_from_indices(mode, indices)


def list_history(root: str = COMPLETED_CALCULATIONS_ROOT,
                 output_fn=print) -> int:
    """List every run in ``root``.  Returns the number of runs found."""
    if not os.path.isdir(root):
        output_fn(f'No completed calculations found at {root!r}.')
        return 0

    entries = sorted(
        e for e in os.listdir(root)
        if os.path.isdir(os.path.join(root, e))
    )
    if not entries:
        output_fn(f'No completed calculations in {root!r}.')
        return 0

    output_fn('=================== CALCS History ===================')
    output_fn(f'Found {len(entries)} run(s) in {root}:')
    output_fn('')
    for i, name in enumerate(entries, 1):
        output_fn(f'--- Run {i}/{len(entries)}: {name} ---')
        output_fn(_describe_run(os.path.join(root, name)))
    output_fn('=====================================================')
    return len(entries)


def main():
    """Driver entry point used by ``main.py``."""
    list_history()
