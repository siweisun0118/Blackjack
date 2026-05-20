"""Shared pytest setup for the Blackjack test suite.

Tests must run from the repository root so the relative strategy-JSON paths in
shared/strategy_parser.py resolve (Strategies() reads './Basic Strategy/...').
This conftest guarantees the repo root is on sys.path and is the working
directory, and forces a headless matplotlib backend before pyplot is imported.
"""
import os
import sys

import matplotlib

# Headless backend so visualize.py / pyplot never needs a display.
matplotlib.use('Agg')

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

# Relative data paths in the project assume the repo root as the CWD.
os.chdir(ROOT)
