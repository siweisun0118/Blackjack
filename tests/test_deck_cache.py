"""Tests for the pre-built deck cache in calcs/calcs.py (issues.txt Issue 8)."""
import pytest

from shared import blackjack_enums
from shared.blackjack_enums import COUNTS, NEGATIVE_COUNTS, POSITIVE_COUNTS, Ranks
from calcs import calcs


def _running_count(deck) -> int:
    """Hi-Lo running count over the cards currently in the shoe."""
    rc = 0
    for card in deck.shoe:
        if card.rank in POSITIVE_COUNTS:
            rc += 1
        elif card.rank in NEGATIVE_COUNTS:
            rc -= 1
    return rc


class TestBuildCountDeck:
    @pytest.mark.parametrize('decks', [1, 2, 4, 6, 8])
    @pytest.mark.parametrize('target_tc', [-10, -5, -1, 0, 1, 5, 10])
    def test_deck_has_correct_true_count(self, target_tc, decks):
        """A built shoe keeps its full N*52 size and encodes the requested
        true count exactly, for any supported N."""
        deck = calcs._build_count_deck(target_tc, decks=decks)
        assert len(deck) == decks * 52
        remaining = _running_count(deck)
        assert remaining == -target_tc * decks

    @pytest.mark.parametrize('decks', [1, 2, 4, 6, 8])
    def test_count_zero_returns_full_shoe(self, decks):
        """At zero target count, the shoe is a balanced N-deck shoe (N*52 cards)."""
        deck = calcs._build_count_deck(0, decks=decks)
        assert len(deck) == decks * 52


class TestBuildCountDeckCache:
    def test_cache_has_one_entry_per_count(self):
        """build_count_deck_cache returns SHOES_PER_COUNT shoes per true count."""
        cache = calcs.build_count_deck_cache()
        for tc in COUNTS:
            assert tc in cache
            assert len(cache[tc]) == calcs.SHOES_PER_COUNT

    @pytest.mark.parametrize('decks_per_shoe', [1, 2, 4, 6, 8])
    def test_cache_decks_have_correct_size(self, decks_per_shoe):
        """Every cached shoe contains decks_per_shoe × 52 cards."""
        cache = calcs.build_count_deck_cache(decks_per_shoe=decks_per_shoe)
        for tc in COUNTS:
            for deck in cache[tc]:
                assert len(deck) == decks_per_shoe * 52

    def test_cache_defaults_to_num_decks(self):
        """With no explicit decks_per_shoe, the cache picks up NUM_DECKS."""
        blackjack_enums.NUM_DECKS = 2
        cache = calcs.build_count_deck_cache()
        for tc in COUNTS:
            for deck in cache[tc]:
                assert len(deck) == 2 * 52


class TestBuildDeckWithCountAndHandUsesCache:
    def test_uses_cache_when_supplied(self):
        """When given a cache, the helper returns a shoe with the right count and
        mutating it does not corrupt the cached originals."""
        decks_per_shoe = 4
        cache = calcs.build_count_deck_cache(decks_per_shoe=decks_per_shoe)
        bank = cache[3]
        for d in bank:
            assert _running_count(d) == -3 * decks_per_shoe

        d = calcs.build_deck_with_count_and_hand(true_count=3,
                                                  num_decks=decks_per_shoe,
                                                  cache=cache)
        assert _running_count(d) == -3 * decks_per_shoe
        d.shoe.clear()
        for d2 in bank:
            assert len(d2) == decks_per_shoe * 52

    def test_no_cache_falls_back_to_on_demand_build(self):
        """An empty cache lazily builds the module cache (sized by NUM_DECKS)."""
        blackjack_enums.NUM_DECKS = 4
        d = calcs.build_deck_with_count_and_hand(true_count=2, num_decks=4, cache={})
        # cache uses NUM_DECKS=4 -> running count = -2 * 4 = -8
        assert _running_count(d) == -8

    def test_out_of_range_count_falls_back(self):
        """An out-of-range count still returns a usable shoe (best-effort)."""
        d = calcs.build_deck_with_count_and_hand(true_count=99, num_decks=1, cache=None)
        assert len(d) > 0
