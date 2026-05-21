"""Unit tests for shared/blackjack_classes.py."""
from shared import blackjack_enums
from shared.blackjack_classes import (
    ActionExpectations,
    Card,
    Hand,
    Shoe,
    Strategies,
)
from shared.blackjack_enums import (
    Actions,
    HandType,
    Ranks,
    Results,
    Suits,
)


# ---------------------------------------------------------------------------
# Card
# ---------------------------------------------------------------------------

class TestCard:
    def test_card_value_face_cards_are_ten(self):
        """Tens and face cards (J/Q/K) all evaluate to 10."""
        assert Card(Ranks.KING).get_card_value() == 10
        assert Card(Ranks.QUEEN).get_card_value() == 10
        assert Card(Ranks.JACK).get_card_value() == 10
        assert Card(Ranks.TEN).get_card_value() == 10

    def test_card_value_ace_returns_rank(self):
        """Ace returns the Ranks.ACE sentinel rather than an int."""
        assert Card(Ranks.ACE).get_card_value() == Ranks.ACE

    def test_card_value_numeric(self):
        """Numeric ranks return their pip count."""
        assert Card(Ranks.TWO).get_card_value() == 2
        assert Card(Ranks.NINE).get_card_value() == 9

    def test_card_equality(self):
        """Cards compare by rank only (suit is ignored)."""
        assert Card(Ranks.FIVE, Suits.HEARTS) == Card(Ranks.FIVE, Suits.SPADES)
        assert Card(Ranks.FIVE) != Card(Ranks.SIX)

    def test_card_str_includes_rank_and_suit(self):
        """Card __str__ contains both the rank and suit names."""
        s = str(Card(Ranks.ACE, Suits.HEARTS))
        assert 'ACE' in s and 'HEARTS' in s


# ---------------------------------------------------------------------------
# Hand
# ---------------------------------------------------------------------------

class TestHandTotals:
    def test_hard_total(self):
        """A 7+5 hand computes to hard 12."""
        hand = Hand([Card(Ranks.SEVEN), Card(Ranks.FIVE)])
        assert hand.get_best_total() == 12
        assert hand.hand_type == HandType.HARD

    def test_soft_total(self):
        """A+6 evaluates as soft 17 (ace promoted to 11)."""
        hand = Hand([Card(Ranks.ACE), Card(Ranks.SIX)])
        assert hand.get_best_total() == 17
        assert hand.hand_type == HandType.SOFT

    def test_blackjack_detected(self):
        """Two-card A+K is flagged as natural blackjack and locked."""
        hand = Hand([Card(Ranks.ACE), Card(Ranks.KING)])
        result = hand.get_best_total()
        assert result == HandType.BLACKJACK
        assert hand.hand_type == HandType.BLACKJACK
        assert hand.can_get_more is False

    def test_bust_detected(self):
        """A 22+ hand is marked BUST, loss-flagged, and locked."""
        hand = Hand([Card(Ranks.KING), Card(Ranks.QUEEN), Card(Ranks.FIVE)])
        result = hand.get_best_total()
        assert result == HandType.BUST
        assert hand.hand_type == HandType.BUST
        assert hand.result == Results.LOSE
        assert hand.can_get_more is False

    def test_soft_becomes_hard_when_over_21(self):
        """An ace that would push the soft total past 21 demotes to 1."""
        hand = Hand([Card(Ranks.ACE), Card(Ranks.NINE), Card(Ranks.FIVE)])
        assert hand.get_best_total() == 15
        assert hand.hand_type == HandType.HARD

    def test_double_ace_is_soft_12(self):
        """A+A is soft 12 (one ace as 11, the other as 1)."""
        hand = Hand([Card(Ranks.ACE), Card(Ranks.ACE)])
        assert hand.get_best_total() == 12
        assert hand.hand_type == HandType.SOFT


class TestHandActions:
    def test_hit_appends_card(self):
        """Hand.hit() appends the card and updates the cached total."""
        hand = Hand([Card(Ranks.FIVE), Card(Ranks.FIVE)])
        hand.hit(Card(Ranks.SIX))
        assert len(hand.cards) == 3
        assert hand.total == 16

    def test_double_locks_hand_and_doubles_bet(self):
        """Hand.double() doubles the bet, takes a card, then locks the hand."""
        hand = Hand([Card(Ranks.FIVE), Card(Ranks.FIVE)], bet=15)
        hand.double(Card(Ranks.TEN))
        assert hand.doubled_hand is True
        assert hand.bet == 30
        assert hand.can_get_more is False

    def test_stand(self):
        """Hand.stand() clears can_get_more so no further action is taken."""
        hand = Hand([Card(Ranks.TEN), Card(Ranks.SEVEN)])
        hand.stand()
        assert hand.can_get_more is False

    def test_can_split_only_on_matching_pair(self):
        """Hand.can_split() is True only when the two cards share a rank."""
        assert Hand([Card(Ranks.FIVE), Card(Ranks.FIVE)]).can_split()
        assert not Hand([Card(Ranks.FIVE), Card(Ranks.SIX)]).can_split()

    def test_can_double_default_true_on_two_cards(self):
        """A fresh two-card hand can be doubled under default rules."""
        hand = Hand([Card(Ranks.FIVE), Card(Ranks.SIX)])
        assert hand.can_double()

    def test_can_double_respects_DAS_off_for_split_hands(self):
        """With DAS disabled, post-split hands return False for can_double()."""
        blackjack_enums.DOUBLE_AFTER_SPLIT = False
        hand = Hand([Card(Ranks.FIVE), Card(Ranks.SIX)])
        hand.split_hand = True
        assert hand.can_double() is False

    def test_split_creates_new_hand(self):
        """Hand.split() returns a new Hand and leaves each side with one card."""
        hand = Hand([Card(Ranks.EIGHT), Card(Ranks.EIGHT)])
        new_hand = hand.split()
        assert len(hand.cards) == 1
        assert len(new_hand.cards) == 1
        assert hand.split_hand
        assert new_hand.split_hand

    def test_split_aces_one_card_only_default(self):
        """Default rule (ONE_CARD on) locks both halves after splitting aces."""
        blackjack_enums.ONE_CARD_AFTER_ACE_SPLIT = True
        hand = Hand([Card(Ranks.ACE), Card(Ranks.ACE)])
        new_hand = hand.split()
        assert hand.can_get_more is False
        assert new_hand.can_get_more is False

    def test_split_aces_can_keep_playing_when_rule_off(self):
        """With ONE_CARD disabled, split-ace hands remain actionable."""
        blackjack_enums.ONE_CARD_AFTER_ACE_SPLIT = False
        hand = Hand([Card(Ranks.ACE), Card(Ranks.ACE)])
        new_hand = hand.split()
        assert hand.can_get_more is True
        assert new_hand.can_get_more is True

    def test_resplit_aces_blocked_when_disabled(self):
        """With RESPLIT_ACES disabled, an A+A born of a split cannot split again."""
        blackjack_enums.RESPLIT_ACES = False
        blackjack_enums.ONE_CARD_AFTER_ACE_SPLIT = False
        hand = Hand([Card(Ranks.ACE), Card(Ranks.ACE)])
        new_hand = hand.split()
        hand.hit(Card(Ranks.ACE))
        h2 = Hand([Card(Ranks.ACE), Card(Ranks.ACE)])
        h2.split_hand = True
        assert h2.can_split() is False


class TestDealerStand:
    def test_stand_on_hard_17(self):
        """Dealer stands on hard 17 under any ruleset."""
        hand = Hand([Card(Ranks.TEN), Card(Ranks.SEVEN)])
        hand.dealer = True
        assert hand.dealer_stand() is True

    def test_hit_soft_17_h17(self):
        """With H17, the dealer must hit soft 17 (dealer_stand returns False)."""
        blackjack_enums.HIT_SOFT_17 = True
        hand = Hand([Card(Ranks.ACE), Card(Ranks.SIX)])
        hand.dealer = True
        assert hand.dealer_stand() is False

    def test_stand_soft_17_s17(self):
        """With S17, the dealer stands on soft 17 (dealer_stand returns True)."""
        blackjack_enums.HIT_SOFT_17 = False
        hand = Hand([Card(Ranks.ACE), Card(Ranks.SIX)])
        hand.dealer = True
        assert hand.dealer_stand() is True

    def test_stand_on_high_totals(self):
        """Dealer always stands on hard 18+."""
        hand = Hand([Card(Ranks.TEN), Card(Ranks.EIGHT)])
        hand.dealer = True
        assert hand.dealer_stand() is True


class TestSimulatedHands:
    def test_generate_hard_hand_exact_total(self):
        """generate_simulated_hard_hand(v) returns a hand summing to v."""
        for v in range(4, 22):
            h = Hand.generate_simulated_hard_hand(v)
            assert h.get_best_hard_total() == v

    def test_generate_soft_hand_exact_total(self):
        """generate_simulated_soft_hand(v) returns a hand with soft total v."""
        for v in range(12, 22):
            h = Hand.generate_simulated_soft_hand(v)
            assert h.get_best_total() == v

    def test_generate_split_hand_pair(self):
        """generate_simulated_split_hand(n) returns a matching pair of n's."""
        h = Hand.generate_simulated_split_hand(8)
        assert len(h.cards) == 2
        assert h.cards[0].rank == h.cards[1].rank

    def test_generate_split_hand_aces(self):
        """generate_simulated_split_hand('A') yields an A+A hand."""
        h = Hand.generate_simulated_split_hand('A')
        assert h.cards[0].rank == Ranks.ACE


class TestSplitUntilCannotSplit:
    def test_respects_max_split(self):
        """split_until_cannot_split never produces more than MAX_SPLIT hands."""
        blackjack_enums.MAX_SPLIT = 2
        blackjack_enums.ONE_CARD_AFTER_ACE_SPLIT = False
        blackjack_enums.RESPLIT_ACES = True
        shoe = Shoe(num_decks=4)
        hand = Hand([Card(Ranks.EIGHT), Card(Ranks.EIGHT)])
        hands = Hand.split_until_cannot_split([hand], shoe)
        assert len(hands) <= 2


# ---------------------------------------------------------------------------
# Shoe
# ---------------------------------------------------------------------------

class TestShoe:
    def test_default_size(self):
        """Shoe() with no args reads NUM_DECKS from blackjack_enums."""
        blackjack_enums.NUM_DECKS = 6
        shoe = Shoe()
        assert shoe.num_decks == 6
        assert len(shoe) == 52 * 6

    def test_explicit_size_wins(self):
        """An explicit num_decks argument overrides the global default."""
        shoe = Shoe(num_decks=2)
        assert shoe.num_decks == 2
        assert len(shoe) == 52 * 2

    def test_deal_one_removes_card(self):
        """Shoe.deal_one() returns a Card and shrinks the shoe by one."""
        shoe = Shoe(num_decks=1)
        original = len(shoe)
        card = shoe.deal_one()
        assert isinstance(card, Card)
        assert len(shoe) == original - 1

    def test_build_and_shuffle_rebuilds_full_deck(self):
        """build_and_shuffle() restores the shoe to its starting size."""
        shoe = Shoe(num_decks=1)
        shoe.deal_one()
        assert len(shoe) == 51
        shoe.build_and_shuffle()
        assert len(shoe) == 52


# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------

class TestStrategies:
    def test_strategies_loaded(self):
        """read_in_strategies() populates split/hard/soft strategy dictionaries."""
        Strategies.read_in_strategies()
        assert Strategies.split_strategy
        assert Strategies.hard_totals_strategy
        assert Strategies.soft_totals_strategy

    def test_split_strategy_contains_player_keys(self):
        """The split strategy table is keyed by player card label (e.g. 'A')."""
        Strategies.read_in_strategies()
        assert 'A' in Strategies.split_strategy


# ---------------------------------------------------------------------------
# ActionExpectations
# ---------------------------------------------------------------------------

class TestActionExpectations:
    def test_empty_is_falsy(self):
        """A fresh ActionExpectations with no EVs assigned is falsy."""
        a = ActionExpectations()
        assert not bool(a)

    def test_get_max_picks_highest(self):
        """get_max() returns the action with the highest EV."""
        a = ActionExpectations(hit=-0.1, stand=0.2, double=0.3, split=0.5)
        action, ev = a.get_max(can_double=True, can_split=True)
        assert action == Actions.SPLIT
        assert ev == 0.5

    def test_get_max_respects_can_double(self):
        """When can_double=False, DOUBLE is excluded from get_max's selection."""
        a = ActionExpectations(hit=0.0, stand=0.1, double=0.9, split=0.2)
        action, ev = a.get_max(can_double=False, can_split=True)
        assert action != Actions.DOUBLE
        assert ev == 0.2

    def test_get_max_respects_can_split(self):
        """When can_split=False, SPLIT is excluded from get_max's selection."""
        a = ActionExpectations(hit=0.0, stand=0.1, double=0.2, split=0.9)
        action, ev = a.get_max(can_double=True, can_split=False)
        assert action != Actions.SPLIT
        assert ev == 0.2

    def test_str_with_no_data(self):
        """An empty ActionExpectations stringifies to a 'No data' message."""
        assert 'No data' in str(ActionExpectations())
