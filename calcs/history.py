"""Read previously completed CALCS runs and report the configurations used.

Each completed run lives in a directory under completed_calculations/ and
contains a verbose settings.txt describing the configuration used for that run
(written by calcs.output.save_run). CALCS_HISTORY mode reads them all and prints
a verbose summary.
"""
import os

from calcs.output import COMPLETED_CALCULATIONS_DIR


def collect_history(base_dir: str = COMPLETED_CALCULATIONS_DIR) -> list:
    """Return a sorted list of ``(run_name, settings_text)`` for each run.

    ``settings_text`` is the contents of the run's settings.txt, or a short
    placeholder if that file is missing.
    """
    if not os.path.isdir(base_dir):
        return []

    entries = []
    for name in sorted(os.listdir(base_dir)):
        run_dir = os.path.join(base_dir, name)
        if not os.path.isdir(run_dir):
            continue
        settings_path = os.path.join(run_dir, 'settings.txt')
        if os.path.isfile(settings_path):
            with open(settings_path, encoding='utf-8') as f:
                text = f.read()
        else:
            text = '(no settings.txt found for this run)\n'
        entries.append((name, text))
    return entries


def print_history(base_dir: str = COMPLETED_CALCULATIONS_DIR, output_fn=print) -> None:
    """Print a verbose list of the configurations used in each completed run."""
    entries = collect_history(base_dir)
    if not entries:
        output_fn(f'No completed calculations found in "{base_dir}".')
        return

    output_fn('=' * 60)
    output_fn(f'Completed calculation runs in "{base_dir}": {len(entries)}')
    output_fn('=' * 60)
    for name, text in entries:
        output_fn('')
        output_fn(f'### Run: {name}')
        output_fn('-' * 60)
        output_fn(text.rstrip('\n'))
        output_fn('-' * 60)
