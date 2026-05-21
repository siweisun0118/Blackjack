"""Pytest configuration for the Blackjack test suite.

Adds the repo root to ``sys.path`` (so ``import shared.x`` works regardless
of the cwd) and provides fixtures that restore the rule-related globals on
``shared.blackjack_enums`` between tests, since several tests mutate them.
"""
import os
import sys

import pytest


# Add repo root to sys.path so tests can run from anywhere.
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)


@pytest.fixture(autouse=True)
def restore_blackjack_globals():
    """Snapshot mutable rule globals and restore them after each test."""
    from shared import blackjack_enums  # imported lazily so sys.path is set

    rule_names = [
        'HIT_SOFT_17', 'ONE_CARD_AFTER_ACE_SPLIT', 'RESPLIT_ACES', 'MAX_SPLIT',
        'DOUBLE_AFTER_SPLIT', 'NUM_DECKS', 'BLACKJACK_PAYOUT', 'SHUFFLE_AFTER',
        'STARTING_MONEY', 'MIN_BET', 'MAX_BET', 'BET_SPREAD_RATIO', 'COUNT_RATIO',
        'INSURANCE_LIMIT', 'INSURANCE_COST', 'ROUNDS', 'GAMES', 'HANDS_TO_SIMULATE',
        'CHARLIE',
    ]
    snapshot = {name: getattr(blackjack_enums, name) for name in rule_names}

    yield

    for name, value in snapshot.items():
        setattr(blackjack_enums, name, value)


@pytest.fixture(autouse=True)
def reset_count_deck_cache():
    """Wipe the module-level deck cache between tests.

    Tests can change ``NUM_DECKS``; if the lazily-built ``_COUNT_DECK_CACHE``
    captured the previous value, later tests would see stale shoe sizes.
    """
    yield
    from calcs import calcs as calcs_mod
    calcs_mod._COUNT_DECK_CACHE = {}
