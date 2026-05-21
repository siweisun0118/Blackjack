"""Perform simulations to calculate correct actions for each hand."""
import csv
import json
import os
import random
import shutil
import sys
import time
from multiprocessing import Process, Queue, cpu_count
from pprint import pprint
from typing import Tuple

import pandas as pd
from progress.bar import ChargingBar

from shared import blackjack_enums
from shared.blackjack_classes import ActionExpectations, Card, Shoe, Hand
from shared.blackjack_enums import ACTION_TO_STRING, CALCULATIONS_DIRECTORY, \
    COUNTS, HANDS_TO_SIMULATE, \
    NEGATIVE_COUNTS, NUM_DECKS, ORDERED_RANKS, POSITIVE_COUNTS, \
    TABLE_TYPE_TO_HAND_TOTAL, TARGET_DIRECTORY, Actions, HandType, TableType
from shared.game import Game
from shared import config_ui
from calcs.email_results import send_email


# Base directory under which a per-run subdirectory is created.
COMPLETED_CALCULATIONS_ROOT = './completed_calculations'


def get_run_output_directory(run_name: str | None = None) -> str:
    """Return the absolute-ish path of the per-run output directory."""
    if run_name is None:
        run_name = config_ui.get_run_dir_name()
    return os.path.join(COMPLETED_CALCULATIONS_ROOT, run_name)


def prepare_output_directory(run_dir: str,
                             input_fn=input,
                             output_fn=print) -> bool:
    """Create ``run_dir`` (asking for confirmation if it exists).

    Returns True if the directory should be (re)used, False if the user
    declined.  When ``run_dir`` exists and the user confirms, the existing
    contents are removed.

    Special case: if the directory exists but is empty (e.g. a previous
    run was Ctrl+C'd before producing any output), silently reuse it
    without prompting - there's nothing to overwrite.
    """
    if os.path.isdir(run_dir):
        # Empty directory (e.g. aborted previous run) -> just reuse it.
        try:
            existing_entries = os.listdir(run_dir)
        except OSError:
            existing_entries = []
        if not existing_entries:
            return True

        output_fn(f'A previous run already exists at {run_dir!r}.')
        try:
            response = input_fn('Overwrite? [y/N]: ')
        except EOFError:
            response = ''
        if (response or '').strip().lower() not in {'y', 'yes'}:
            return False
        shutil.rmtree(run_dir)
    os.makedirs(run_dir, exist_ok=True)
    return True


# ---------------------------------------------------------------------------
# Pre-built deck cache (issues.txt Issue 8)
#
# For every true count from -10..+10 we pre-build ``SHOES_PER_COUNT`` variant
# shoes whose true count is exactly that value, then copy one of them
# whenever a calc needs a starting shoe at that count.  Each shoe is sized
# according to the active ``NUM_DECKS`` config.
#
# Construction algorithm (for a target true count ``c`` over ``N`` decks):
#   1. Start with a fresh ``N``-deck shoe (running count = 0).
#   2. To raise the running count by 1, remove one low card (2-6); to lower
#      it by 1, remove one high card (10/J/Q/K/A).  Repeat |c| * N times so
#      that the *running count* becomes ``c * N``.
#   3. The TRUE count is now ``c * N / decks_remaining`` which is larger in
#      magnitude than the target (because the deck is now smaller).  Restore
#      the deck size by appending |c| * N neutral cards (7/8/9).  Since
#      neutrals do not move the running count, the running count stays at
#      ``c * N`` and the true count drops back to exactly ``c``.
#   4. Shuffle.
#
# The reason for keeping multiple shoes per count: a single biased shoe can
# happen to hold extreme card distributions (e.g. a -3 shoe could end up
# missing all four aces of one suit).  Pre-building several independent
# variants and randomly sampling between them blunts that variance.
# ---------------------------------------------------------------------------

# Number of variant shoes pre-built at each count.
SHOES_PER_COUNT = 4

# Default shoe size (number of 52-card decks per shoe) used only when no
# ``NUM_DECKS`` global is available.  At runtime ``build_count_deck_cache``
# reads ``blackjack_enums.NUM_DECKS``, so this fallback is only relevant to
# standalone test paths.
DEFAULT_DECKS_PER_SHOE = 8

# Module-level cache, populated by ``build_count_deck_cache``.
_COUNT_DECK_CACHE: dict = {}


def _build_count_deck(true_count: int, decks: int) -> Shoe:
    """Build a single ``decks``-deck shoe whose true count == ``true_count``."""
    shoe = Shoe(num_decks=decks)
    target_rc = true_count * decks  # running count we want to reach

    if target_rc > 0:
        # Positive count -> remove low cards (each +1 to running count).
        cards_to_remove = target_rc
        for i in range(len(shoe.shoe) - 1, -1, -1):
            if cards_to_remove == 0:
                break
            if shoe.shoe[i].rank in POSITIVE_COUNTS:
                del shoe.shoe[i]
                cards_to_remove -= 1
    elif target_rc < 0:
        # Negative count -> remove high cards.
        cards_to_remove = -target_rc
        for i in range(len(shoe.shoe) - 1, -1, -1):
            if cards_to_remove == 0:
                break
            if shoe.shoe[i].rank in NEGATIVE_COUNTS:
                del shoe.shoe[i]
                cards_to_remove -= 1

    # Add |target_rc| neutral 7/8/9 cards to restore deck size so that the
    # TRUE count matches exactly ``true_count``.
    from shared.blackjack_enums import Ranks  # local import to avoid cycles
    neutrals = [Ranks.SEVEN, Ranks.EIGHT, Ranks.NINE]
    for i in range(abs(target_rc)):
        shoe.shoe.append(Card(neutrals[i % 3]))

    shoe.shuffle()
    return shoe


def build_count_deck_cache(shoes_per_count: int = SHOES_PER_COUNT,
                           decks_per_shoe: int | None = None) -> dict:
    """Build the 21 x ``shoes_per_count`` deck cache and return it.

    ``decks_per_shoe`` defaults to ``blackjack_enums.NUM_DECKS`` (the active
    table configuration), so the cached shoes match the size of the real
    shoe the simulator would use.
    """
    if decks_per_shoe is None:
        decks_per_shoe = getattr(blackjack_enums, 'NUM_DECKS',
                                  DEFAULT_DECKS_PER_SHOE)
    cache: dict = {}
    for true_count in COUNTS:
        cache[true_count] = [
            _build_count_deck(true_count, decks=decks_per_shoe)
            for _ in range(shoes_per_count)
        ]
    return cache


def _ensure_cache(cache: dict | None) -> dict:
    """Return ``cache`` if non-empty, falling back to a small on-demand cache."""
    if cache:
        return cache
    global _COUNT_DECK_CACHE
    if not _COUNT_DECK_CACHE:
        _COUNT_DECK_CACHE = build_count_deck_cache()
    return _COUNT_DECK_CACHE


def build_deck_with_count_and_hand(true_count=0, num_decks=8, cache: dict | None = None):
    """Return a fresh deck biased toward the given true count.

    ``num_decks`` is used only when the cache cannot satisfy the request
    (e.g. out-of-range counts in adversarial tests).  Cached shoes were
    built by ``build_count_deck_cache`` and inherit its ``decks_per_shoe``
    (defaults to ``NUM_DECKS``).

    Performance note: previously ``copy.deepcopy`` was used here, which
    recursively cloned every Card in the 208-card shoe.  ``Card`` is
    effectively immutable (``rank`` / ``suit`` are only assigned in
    ``__init__``), so we can share the Card objects safely and only need
    a fresh list for the shoe (since ``deal_one`` pops from it).
    """
    bank = _ensure_cache(cache).get(true_count)
    if not bank:
        # Fallback: build a single one-off deck (used when count is outside
        # COUNTS, e.g. in adversarial unit tests).
        return _build_count_deck(true_count, decks=num_decks)
    chosen = random.choice(bank)
    # Construct a new Shoe without re-running build_and_shuffle().
    new_shoe = Shoe.__new__(Shoe)
    new_shoe.num_decks = chosen.num_decks
    new_shoe.shoe = chosen.shoe.copy()  # new list, shared Card refs
    return new_shoe


def simulate_hands(memo_table, table_type: TableType, state: Tuple[Hand, int], true_count: int,
                   num_decks=8, num_hands=None, cache: dict | None = None) -> None:
    """Simulate hands from the current state.

    Note on dealer-blackjack handling: when the dealer reveals a blackjack
    after dealing, the player has no actionable choice (we are not modelling
    insurance inside the calcs engine).  Including those iterations in the
    average would unfairly punish every action equally, since the outcome
    is the same regardless of what the player would have done.  We therefore
    *skip* dealer-BJ iterations and do NOT increment ``num_iterations`` -
    the averages are over the subset of trials where the player's action
    actually matters.
    """
    if num_hands is None:
        num_hands = getattr(blackjack_enums, 'HANDS_TO_SIMULATE', HANDS_TO_SIMULATE)

    dealer_hand, current_hand_total = state
    dealer_upcard = dealer_hand.cards[0]
    assert len(dealer_hand.cards) == 1

    possible_actions = [Actions.HIT, Actions.STAND, Actions.DOUBLE]
    if table_type == TableType.SPLIT:
        possible_actions.append(Actions.SPLIT)
    assert current_hand_total == 'A' or current_hand_total <= 21

    if memo_table[true_count][dealer_upcard.rank][table_type][current_hand_total]:
        return

    results = []
    for action in possible_actions:
        num_iterations = 0
        expected_value = 0.0
        while num_iterations < num_hands:
            # Regenerate hands and deck
            current_deck = build_deck_with_count_and_hand(true_count, num_decks, cache=cache)

            # Build a fresh dealer hand from the upcard.  The input
            # ``dealer_hand`` is always a single-card hand holding the
            # upcard, and Card is effectively immutable, so we can share
            # the Card object and skip ``copy.deepcopy`` entirely.
            dealer_hand_copy = Hand([dealer_upcard])
            dealer_hand_copy.cards.append(current_deck.deal_one())
            dealer_total = dealer_hand_copy.get_best_total()

            # Skip iterations where the dealer immediately reveals a blackjack
            # (no insurance modelled).  Iteration is NOT incremented so the
            # average is computed only over actionable trials.
            if dealer_total == HandType.BLACKJACK:
                continue

            # Calculate expected value and update memo_table
            expected_value += Game.play_hands_static(action, table_type, current_deck, memo_table,
                                                    dealer_upcard, true_count, current_hand_total,
                                                    dealer_hand_copy)

            num_iterations += 1

        results.append(expected_value / num_hands)

    memo_table[true_count][dealer_upcard.rank][table_type][current_hand_total] = \
        ActionExpectations(results[0], results[1], results[2],
                           results[3] if len(results) == 4 else None)


def build_base_memo_table(memo_table: dict, count: int):
    """Build base strategy tables."""
    assert count not in memo_table

    memo_table[count] = {}
    for upcard in ORDERED_RANKS:
        memo_table[count][upcard] = {}

        for table_type in TableType:
            if table_type == TableType.SURRENDER:
                continue

            memo_table[count][upcard][table_type] = {}

            for hand in TABLE_TYPE_TO_HAND_TOTAL[table_type]:
                memo_table[count][upcard][table_type][hand] = ActionExpectations()


def memo_table_to_csv(memo_table, count, out_dir):
    """Convert memo table to csv files (one per table_type), saved into ``out_dir``."""
    os.makedirs(out_dir, exist_ok=True)
    for table_type in TableType:
        if table_type == TableType.SURRENDER:
            continue

        # Header row
        data_to_write = [[table_type.name] + list(TABLE_TYPE_TO_HAND_TOTAL[table_type])]

        # Data
        for upcard in memo_table[count]:
            actions_to_do = [upcard.name]
            for hand_total in memo_table[count][upcard][table_type]:
                result = memo_table[count][upcard][table_type][hand_total].get_max(True, True)
                action = ACTION_TO_STRING[result[0]]
                actions_to_do.append(action + ':' + str(round(result[1], 3)))

            data_to_write.append(actions_to_do)

        # Transpose table so that it's easier to read
        df = pd.DataFrame(data_to_write)
        df = df.transpose()
        data_to_write = df.values.tolist()

        file_path = os.path.join(out_dir, str(count) + '_' + table_type.name + '.csv')
        with open(file_path, 'w', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerows(data_to_write)


def simulate_per_count(return_queue: Queue, memo_table, count, out_dir, num_decks, num_hands,
                       cache: dict | None = None):
    """Simulate hands for each count.

    Cell-evaluation order matters (issues.txt Issue B).  The dependency
    structure is:

      - HARD T for T >= 11: HIT outcomes always stay HARD (hitting an Ace
        cannot promote because T+11 > 21).  Depends only on higher HARD cells.
      - SOFT T (12..21): HIT can stay SOFT (and go to a HIGHER soft total)
        or demote to HARD same-or-lower-total (when the new card is large).
        So SOFT cells depend on higher SOFT cells AND on HARD 11-21.
      - HARD T for T <= 10: HIT-an-Ace produces SOFT (T+11) in 16..21, plus
        normal HARD outcomes at higher totals.  Depends on the now-filled
        SOFT cells AND on higher HARD cells.
      - SPLIT: every outcome routes through a HARD or SOFT cell after the
        auto-hit, so it must come last.

    With that, the correct walk is:
      1. HARD 21 -> HARD 11
      2. SOFT 21 -> SOFT 12
      3. HARD 10 -> HARD 4
      4. SPLIT
    """
    hard_high = sorted([t for t in TABLE_TYPE_TO_HAND_TOTAL[TableType.HARD] if t >= 11],
                       reverse=True)
    hard_low  = sorted([t for t in TABLE_TYPE_TO_HAND_TOTAL[TableType.HARD] if t < 11],
                       reverse=True)
    soft_totals = sorted(TABLE_TYPE_TO_HAND_TOTAL[TableType.SOFT], reverse=True)

    def _run(table_type, totals):
        for player_hand_total in totals:
            for dealer_upcard in ORDERED_RANKS:
                dealer_hand = Hand([Card(dealer_upcard)])
                simulate_hands(memo_table, table_type,
                               (dealer_hand, player_hand_total), count,
                               num_decks, num_hands, cache=cache)

    # 1. Upper HARD cells (no SOFT dependency).
    _run(TableType.HARD, hard_high)
    # 2. SOFT cells (need HARD 11-21, which is done).
    _run(TableType.SOFT, soft_totals)
    # 3. Lower HARD cells (need SOFT 16-21, which is done).
    _run(TableType.HARD, hard_low)
    # 4. SPLIT (needs HARD + SOFT all done).
    for dealer_upcard in ORDERED_RANKS:
        dealer_hand = Hand([Card(dealer_upcard)])
        for player_hand_total in reversed(TABLE_TYPE_TO_HAND_TOTAL[TableType.SPLIT]):
            simulate_hands(memo_table, TableType.SPLIT,
                           (dealer_hand, player_hand_total), count,
                           num_decks, num_hands, cache=cache)

    memo_table_to_csv(memo_table, count, out_dir)
    return_queue.put((count, memo_table))


def build_memo_table(memo_table, out_dir, num_decks, num_hands, cache: dict | None = None,
                     progress_bar=None):
    """Create and completely fill out memo table.  Spawns child processes for performance.

    ``progress_bar`` (optional) is ticked once per completed (count) thread.
    """
    # Table structure: count -> table type -> dealer upcard -> hand total -> action
    # Build base tables
    for count in COUNTS:
        build_base_memo_table(memo_table, count)

    return_queue = Queue(maxsize=len(COUNTS))
    max_cores = cpu_count()
    processes_count = 0
    processes = []
    for count in COUNTS:
        p = Process(target=simulate_per_count,
                    args=(return_queue, memo_table, count, out_dir,
                          num_decks, num_hands, cache))
        processes.append(p)
        p.start()
        processes_count += 1

        if processes_count == max_cores:
            # Process will not end if there's something in the queue, so we have to
            # grab the result of each process before we continue
            for _ in range(processes_count):
                result = return_queue.get()
                count = result[0]
                memo_table[count] = result[1][count]
                if progress_bar is not None:
                    progress_bar.next()

            processes_count = 0

    for _ in range(processes_count):
        result = return_queue.get()
        count = result[0]
        memo_table[count] = result[1][count]
        if progress_bar is not None:
            progress_bar.next()

    for process in processes:
        process.join()

    # Save memo table as pretty-printed Python literal (legacy format).
    with open(os.path.join(out_dir, 'calculations.txt'), 'w', encoding='utf-8') as f:
        pprint(memo_table, stream=f)

    # Save as JSON for downstream consumers.
    write_memo_table_json(memo_table, os.path.join(out_dir, 'situations.json'))


def write_memo_table_json(memo_table, json_path: str) -> None:
    """Serialise the memo table to JSON with stringified composite keys."""
    serialisable = {}
    for count, by_upcard in memo_table.items():
        count_key = str(count)
        serialisable[count_key] = {}
        for upcard, by_table in by_upcard.items():
            up_key = upcard.name
            serialisable[count_key][up_key] = {}
            for table_type, by_total in by_table.items():
                tt_key = table_type.name
                serialisable[count_key][up_key][tt_key] = {}
                for total, action_exp in by_total.items():
                    serialisable[count_key][up_key][tt_key][str(total)] = {
                        'hit': action_exp.hit,
                        'stand': action_exp.stand,
                        'double': action_exp.double,
                        'split': action_exp.split,
                    }
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(serialisable, f, indent=2)


def simulate_dealer_per_count(return_queue: Queue, count, num_decks, num_hands,
                              cache: dict | None = None):
    """Simulate dealer bust probability based on the count.

    Progress is no longer printed; the parent process drives a progress bar
    that ticks when this worker finishes (the queue ``put`` below).
    """
    bust_table = {}
    for dealer_upcard_rank in ORDERED_RANKS:
        bust_table[dealer_upcard_rank] = 0
        for _ in range(num_hands):
            shoe = build_deck_with_count_and_hand(count, num_decks, cache=cache)
            dealer_total = Game.dealer_hand_static(shoe, Hand([Card(dealer_upcard_rank)]))

            if isinstance(dealer_total, HandType) and dealer_total == HandType.BUST:
                bust_table[dealer_upcard_rank] += 1

        bust_table[dealer_upcard_rank] /= num_hands

    return_queue.put((count, bust_table))


def simulate_dealer_hands(out_dir, num_decks, num_hands, cache: dict | None = None,
                          progress_bar=None):
    """Simulate dealer hands and count the number of dealer busts.

    ``progress_bar`` (optional) is ticked once per completed (count) thread.
    """
    bust_odds = {}

    return_queue = Queue(maxsize=len(COUNTS))
    max_cores = cpu_count()
    processes_count = 0
    processes = []
    for count in COUNTS:
        p = Process(target=simulate_dealer_per_count,
                    args=(return_queue, count, num_decks, num_hands, cache))
        processes.append(p)
        p.start()
        processes_count += 1

        if processes_count == max_cores:
            for _ in range(processes_count):
                result = return_queue.get()
                count = result[0]
                bust_odds[count] = result[1]
                if progress_bar is not None:
                    progress_bar.next()

            processes_count = 0

    for _ in range(processes_count):
        result = return_queue.get()
        count = result[0]
        bust_odds[count] = result[1]
        if progress_bar is not None:
            progress_bar.next()

    for process in processes:
        process.join()

    with open(os.path.join(out_dir, 'dealer_bust.txt'), 'w', encoding='utf-8') as f:
        pprint(bust_odds, stream=f)


def write_settings_file(out_dir: str) -> None:
    """Write a verbose settings.txt file describing the active configuration."""
    settings_text = config_ui.format_config_summary()
    with open(os.path.join(out_dir, 'settings.txt'), 'w', encoding='utf-8') as f:
        f.write(settings_text)


def zip_run_directory(out_dir: str) -> str:
    """Zip ``out_dir`` and return the resulting archive path."""
    archive_base = out_dir.rstrip('/\\')
    archive_path = shutil.make_archive(archive_base, 'zip',
                                       root_dir=os.path.dirname(out_dir) or '.',
                                       base_dir=os.path.basename(out_dir))
    return archive_path


def main(basic_strategy=True, dealer_bust=True):
    """Driver method for building strategy tables."""
    random.seed()

    # Read runtime-config-driven globals
    num_decks = getattr(blackjack_enums, 'NUM_DECKS', NUM_DECKS)
    num_hands = getattr(blackjack_enums, 'HANDS_TO_SIMULATE', HANDS_TO_SIMULATE)

    # Resolve output directory and ask before overwriting.
    run_dir = get_run_output_directory()
    if not prepare_output_directory(run_dir):
        print('Run cancelled; existing results preserved.')
        sys.exit(0)

    # Also mirror legacy output path used by some downstream tools.
    legacy_dir = TARGET_DIRECTORY + CALCULATIONS_DIRECTORY
    os.makedirs(legacy_dir, exist_ok=True)

    start_time = time.time()

    # Build the pre-shuffled deck cache once up front (issues.txt Issue 8).
    print('Pre-building deck cache for true counts {}..{}...'.format(
        min(COUNTS), max(COUNTS)))
    cache = build_count_deck_cache()

    # Table 1: basic strategy tables
    if basic_strategy:
        basic_strategy_table = {}
        bar = ChargingBar('Basic strategy', max=len(COUNTS))
        bar.start()
        build_memo_table(basic_strategy_table, run_dir, num_decks, num_hands,
                         cache=cache, progress_bar=bar)
        bar.finish()

    # Table 2: dealer bust odds
    if dealer_bust:
        bar = ChargingBar('Dealer bust  ', max=len(COUNTS))
        bar.start()
        simulate_dealer_hands(run_dir, num_decks, num_hands, cache=cache,
                              progress_bar=bar)
        bar.finish()

    time_taken = int(time.time() - start_time)

    # Persist a verbose settings file with the active configuration.
    write_settings_file(run_dir)

    # Zip the output directory and send an email with the archive.
    archive_path = zip_run_directory(run_dir)
    print('Created archive:', archive_path)
    try:
        send_email(time_taken=time_taken, archive_path=archive_path, run_dir=run_dir)
    except Exception as e:  # pragma: no cover - email failures shouldn't crash run
        print(f'Email step failed (continuing): {e}')
    finally:
        # Remove the .zip so it doesn't clog up the repo.  The unzipped
        # output stays in run_dir for later inspection.
        try:
            if os.path.isfile(archive_path):
                os.remove(archive_path)
        except OSError as e:
            print(f'Could not remove archive {archive_path}: {e}')


if __name__ == '__main__':
    overall_start = time.time()
    main()
    overall_elapsed = int(time.time() - overall_start)
    print('Time Taken:', overall_elapsed, 'seconds')
    print('Hands simulated per iteration:',
          getattr(blackjack_enums, 'HANDS_TO_SIMULATE', HANDS_TO_SIMULATE))
