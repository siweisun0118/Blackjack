"""Unit tests for the pure helpers in calcs/calcs.py (deck pre-building)."""
import calcs.calcs as calcs
from shared.blackjack_classes import Shoe
from shared.blackjack_enums import COUNTS, NEGATIVE_COUNTS, POSITIVE_COUNTS


def _seen_count(shoe, num_decks):
    """The count the deck represents = cards removed relative to a full shoe.

    Equals -(balance over remaining cards) because a full shoe is balanced.
    """
    balance = 0
    for card in shoe.shoe:
        if card.rank in NEGATIVE_COUNTS:
            balance -= 1
        elif card.rank in POSITIVE_COUNTS:
            balance += 1
    return -balance


def test_adjust_shoe_to_count_positive_removes_low_cards():
    """A positive count strips low cards so the deck represents that count."""
    shoe = Shoe(num_decks=2)
    calcs.adjust_shoe_to_count(shoe, 3, 2)
    assert _seen_count(shoe, 2) == 6        # round(3 * 2)


def test_adjust_shoe_to_count_negative_removes_high_cards():
    """A negative count strips high cards so the deck represents that count."""
    shoe = Shoe(num_decks=2)
    calcs.adjust_shoe_to_count(shoe, -3, 2)
    assert _seen_count(shoe, 2) == -6


def test_adjust_shoe_to_count_zero_is_noop():
    """A count of zero removes no cards and leaves a balanced deck."""
    shoe = Shoe(num_decks=1)
    before = len(shoe.shoe)
    calcs.adjust_shoe_to_count(shoe, 0, 1)
    assert len(shoe.shoe) == before
    assert _seen_count(shoe, 1) == 0


def test_build_count_decks_shape_and_counts():
    """build_count_decks returns the right number of decks per count, each adjusted."""
    count_decks = calcs.build_count_decks(num_decks=2, copies=4)
    assert set(count_decks) == set(COUNTS)
    assert all(len(decks) == 4 for decks in count_decks.values())
    for count, decks in count_decks.items():
        for shoe in decks:
            assert _seen_count(shoe, 2) == count * 2


def test_draw_deck_returns_independent_copy():
    """draw_deck yields a copy whose dealing does not deplete the pre-built decks."""
    count_decks = calcs.build_count_decks(num_decks=1, copies=2)
    source_lengths = [len(d.shoe) for d in count_decks[0]]
    drawn = calcs.draw_deck(count_decks[0])
    drawn.deal_one()
    drawn.deal_one()
    # Drawing/dealing from the copy must not deplete the pre-built decks.
    assert [len(d.shoe) for d in count_decks[0]] == source_lengths


def test_draw_deck_preserves_composition():
    """A drawn deck keeps the same count composition as its source."""
    count_decks = calcs.build_count_decks(num_decks=2, copies=2)
    drawn = calcs.draw_deck(count_decks[3])
    assert _seen_count(drawn, 2) == 6


# --------------------------------------------------------------------------- #
# Shallow-copy behaviour of draw_deck
# --------------------------------------------------------------------------- #
def test_draw_deck_copies_list_but_shares_cards():
    """draw_deck makes a new list object but shares the underlying Card objects."""
    count_decks = calcs.build_count_decks(num_decks=1, copies=1)
    source = count_decks[0][0]
    drawn = calcs.draw_deck(count_decks[0])
    # The list is a new object (independent spine)...
    assert drawn.shoe is not source.shoe
    # ...but it holds the very same Card objects (shared immutable leaves).
    assert {id(c) for c in drawn.shoe} == {id(c) for c in source.shoe}


def test_draw_deck_dealing_does_not_affect_source():
    """Dealing from a shallow copy leaves the source deck's cards untouched."""
    count_decks = calcs.build_count_decks(num_decks=1, copies=1)
    source = count_decks[0][0]
    before_len = len(source.shoe)
    before_ids = sorted(id(c) for c in source.shoe)

    drawn = calcs.draw_deck(count_decks[0])
    for _ in range(10):
        drawn.deal_one()

    # Dealing from the shallow copy must not shorten or alter the source deck.
    assert len(source.shoe) == before_len
    assert sorted(id(c) for c in source.shoe) == before_ids


def test_two_draws_are_independent():
    """Two copies drawn from the same source can be consumed independently."""
    count_decks = calcs.build_count_decks(num_decks=1, copies=1)
    first = calcs.draw_deck(count_decks[0])
    second = calcs.draw_deck(count_decks[0])
    assert first.shoe is not second.shoe
    first_len = len(first.shoe)
    second.deal_one()
    second.deal_one()
    # Consuming one copy leaves the other untouched.
    assert len(first.shoe) == first_len


def test_draw_deck_cards_are_never_mutated():
    """Dealing never mutates Card rank/suit -- the invariant shallow copy relies on."""
    count_decks = calcs.build_count_decks(num_decks=1, copies=1)
    source = count_decks[0][0]
    snapshot = [(c.rank, c.suit) for c in source.shoe]
    drawn = calcs.draw_deck(count_decks[0])
    while drawn.shoe:
        drawn.deal_one()
    assert [(c.rank, c.suit) for c in source.shoe] == snapshot


class _CollectingQueue:
    """Minimal stand-in for a multiprocessing queue that records puts."""
    def __init__(self):
        self.messages = []

    def put(self, item):
        """Record a message that would have been put on the queue."""
        self.messages.append(item)


def test_simulate_per_count_emits_one_tick_per_table(tmp_path, monkeypatch):
    """simulate_per_count emits a progress tick per table plus a final result."""
    # Keep the simulation tiny so this runs quickly in-process.
    monkeypatch.setattr(calcs, 'HANDS_TO_SIMULATE', 1)
    count = 0
    memo_table = {}
    calcs.build_base_memo_table(memo_table, count)
    decks = calcs.build_count_decks(num_decks=2, copies=2)[count]

    queue = _CollectingQueue()
    calcs.simulate_per_count(queue, memo_table, count, decks, str(tmp_path) + '/')

    ticks = [m for m in queue.messages if m[0] == 'tick']
    results = [m for m in queue.messages if m[0] == 'result']
    # One tick per table (HARD/SOFT/SPLIT) and one final result.
    assert len(ticks) == len(calcs.SIM_TABLES)
    assert len(results) == 1
    assert results[0][1] == count
    # The result carries a filled memo table for this count.
    assert results[0][2][count] is memo_table[count]


def test_simulate_dealer_per_count_emits_result(monkeypatch):
    """simulate_dealer_per_count emits one result with valid bust probabilities."""
    monkeypatch.setattr(calcs, 'HANDS_TO_SIMULATE', 1)
    count = 0
    decks = calcs.build_count_decks(num_decks=2, copies=2)[count]
    queue = _CollectingQueue()
    calcs.simulate_dealer_per_count(queue, count, decks)
    assert len(queue.messages) == 1
    tag, c, bust_table = queue.messages[0]
    assert tag == 'result' and c == count
    # Bust probabilities are fractions in [0, 1] for every dealer upcard.
    assert all(0.0 <= v <= 1.0 for v in bust_table.values())
