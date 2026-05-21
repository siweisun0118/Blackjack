"""Module for primary Game class."""

# Some rule-related globals are looked up via the module rather than imported
# by name so that updates from the configuration UI are picked up at call time.
from shared import blackjack_enums
from shared.blackjack_classes import Hand, Shoe, Card
from shared.blackjack_enums import BLACKJACK_PAYOUT, CARDS_IN_DECK, DEALER_HAND_COUNT, \
    INSURANCE_COST, MAX_TOTAL, NEGATIVE_COUNTS, POSITIVE_COUNTS, ROUNDS, SHUFFLE_AFTER, \
        STARTING_MONEY, TEN_RANKS, Actions, HandType, PlayerStatus, Ranks, Results, \
            StrategyType, TableType
from shared.player import Player
from shared.visualize import plot_player_totals


def _true_count(running_count: int, shoe: Shoe) -> float:
    """Compute the *true* count = running count / decks remaining.

    Used everywhere the strategy/betting code needs a normalised count.  The
    previous implementation divided by total decks instead of decks remaining,
    which produced an artificially low count and broke insurance / bet
    spreading at high penetration.  See issues.txt.
    """
    cards_left = max(1, len(shoe))
    decks_left = cards_left / CARDS_IN_DECK
    if decks_left <= 0:
        decks_left = 1
    return running_count / decks_left


class Game:
    """Class representing a blackjack game."""
    def __init__(self, players=None, iteration=1, num_decks=None):
        if num_decks is None:
            num_decks = getattr(blackjack_enums, 'NUM_DECKS', 8)
        self.players = players if players else []
        self.shoe = Shoe(num_decks)
        self.dealer_upcard = None
        self.count = 0
        self.rounds_played = 0
        self.iteration = iteration # Not used by actual game object

        # Add dealer as a player
        # Dealer only ever plays one hand and has no bet
        self.players.append(Player("Dealer - Jake",
                                   StrategyType.DEALER,
                                   DEALER_HAND_COUNT,
                                   None,
                                   True))

    def __str__(self):
        """String representation of the current state of the game."""
        print_string = 'Round Number: ' + str(self.rounds_played) + '\n'
        print_string += 'Current true count after this round: ' + \
            str(self.count / self.shoe.num_decks) + '\n\t'
        for player in self.players:
            print_string += str(player)

        print_string += '\n=================================================='
        return print_string

    def get_next_card(self, dealer_facedown = False):
        """Get next card from the shoe. Assumes that there is a card in the shoe."""
        next_card = self.shoe.deal_one()

        # Adjust count if necessary
        # First dealer card is face-down and should not be included yet
        if not dealer_facedown:
            if next_card.rank in NEGATIVE_COUNTS:
                self.count -= 1
            elif next_card.rank in POSITIVE_COUNTS:
                self.count += 1
        return next_card

    def rebuild_and_shuffle_shoe(self):
        """Rebuild and shuffle the shoe, and reset the count."""
        self.count = 0
        self.shoe.build_and_shuffle()

    def game_loop(self) -> dict:
        """Main blackjack gameplay loop."""
        player: Player

        # Re-read these globals on each game_loop invocation so that mutations
        # from the configuration UI are visible.
        rounds = getattr(blackjack_enums, 'ROUNDS', ROUNDS)
        shuffle_after = getattr(blackjack_enums, 'SHUFFLE_AFTER', SHUFFLE_AFTER)

        overall_results = {}
        while self.check_active_players() and self.rounds_played < rounds:
            self.deal()
            self.play_hands()
            self.determine_winners()
            self.payout_players()

            if len(self.shoe) <= ((1 - shuffle_after) * CARDS_IN_DECK * self.shoe.num_decks)\
                or len(self.shoe) <= 6 * self.get_total_hands():
                self.rebuild_and_shuffle_shoe()

            # Update count and print status
            self.rounds_played += 1
            # print(self)
            self.reset_hands()

        for player in self.players:
            if player.strategy == StrategyType.DEALER:
                continue
            overall_results[player.name] = player.total_money - STARTING_MONEY

        return overall_results

    def deal(self):
        """Deal out cards to players and check for blackjacks."""
        player: Player
        hand: Hand
        next_card: Card
        for i in range(2):
            for player in self.players:
                if player.status == PlayerStatus.INACTIVE:
                    continue

                for hand in player.hands:
                    next_card = self.get_next_card(i == 0 and
                                                   player.strategy == StrategyType.DEALER)
                    hand.hit(next_card)

                    # Dealer upcard is always the last card
                    if i == 1 and player.strategy == StrategyType.DEALER:
                        self.dealer_upcard = next_card

        assert self.dealer_upcard is not None

        # If dealer is showing an ace, check for blackjack and ask for insurance
        dealer_hand: Hand = self.players[-1].hands[0]
        dealer_blackjack = dealer_hand.total == HandType.BLACKJACK
        if self.dealer_upcard.rank == Ranks.ACE:
            for player in self.players[:-1]:
                if player.status == PlayerStatus.INACTIVE:
                    continue

                # Insurance calculations (true count = running / decks remaining)
                if player.take_insurance(_true_count(self.count, self.shoe)):
                    if dealer_blackjack:
                        for hand in player.hands:
                            hand.result = Results.INSURED
                            hand.can_get_more = False
                    else:
                        for hand in player.hands:
                            player.total_money -= INSURANCE_COST * hand.bet
                else:
                    if dealer_blackjack:
                        for hand in player.hands:
                            hand.result = Results.LOSE
                            hand.can_get_more = False

        # If dealer shows a ten, they still check for blackjack
        if self.dealer_upcard.rank in TEN_RANKS:
            if dealer_blackjack:
                for player in self.players[:-1]:
                    if player.status == PlayerStatus.INACTIVE:
                        continue

                    for hand in player.hands:
                        if hand.total == HandType.BLACKJACK:
                            continue
                        hand.result = Results.LOSE
                        hand.can_get_more = False

        # Handle player blackjacks
        for player in self.players:
            if player.status == PlayerStatus.INACTIVE:
                continue

            for hand in player.hands:
                if hand.total == HandType.BLACKJACK:
                    if dealer_blackjack and player.take_insurance(
                            _true_count(self.count, self.shoe)):
                        player.total_money += hand.bet
                        hand.result = Results.EVEN_MONEY
                    elif dealer_blackjack:
                        hand.result = Results.PUSH
                    else:
                        hand.result = Results.BLACKJACK

    def play_hands(self):
        """Play out hands and determine winners. Assumes that deal() has already occurred."""
        player: Player
        hand: Hand
        assert self.dealer_upcard is not None
        for player in self.players:
            if player.status == PlayerStatus.INACTIVE or player.strategy == StrategyType.MANUAL:
                continue

            for hand_index, hand in enumerate(player.hands):
                while hand.can_get_more:
                    assert len(self.shoe) > 0
                    action = player.apply_strategy(hand_index, self.dealer_upcard,
                                                   _true_count(self.count, self.shoe))

                    # Respect MAX_SPLIT
                    max_split = getattr(blackjack_enums, 'MAX_SPLIT', 4)
                    if action == Actions.SPLIT and len(player.hands) >= max_split:
                        # Cannot split further; fall back to a non-split action.
                        action = Actions.HIT if hand.total != 21 else Actions.STAND

                    # Respect DOUBLE_AFTER_SPLIT
                    if action == Actions.DOUBLE and hand.split_hand and \
                            not getattr(blackjack_enums, 'DOUBLE_AFTER_SPLIT', True):
                        action = Actions.HIT

                    match action:
                        case Actions.HIT:
                            hand.hit(self.get_next_card())
                        case Actions.STAND:
                            hand.stand()
                        case Actions.DOUBLE:
                            hand.double(self.get_next_card())
                        case Actions.SPLIT:
                            new_hand = hand.split()
                            # Per ONE_CARD_AFTER_ACE_SPLIT / RESPLIT_ACES, the
                            # split() method may have flagged hands not to take
                            # additional cards; respect that here.
                            if hand.can_get_more:
                                hand.hit(self.get_next_card())
                            if new_hand.can_get_more:
                                new_hand.hit(self.get_next_card())
                            player.hands.append(new_hand)

    @staticmethod
    def play_hands_static(initial_action: Actions, initial_table: TableType,
                          shoe: Shoe, memo_table,
                          upcard: Card, count: int, player_initial_hand_total: int | str,
                          dealer_hand: Hand) -> float:
        """Play out hands depending on pre-calculated game states."""
        assert upcard is not None
        if isinstance(player_initial_hand_total, str):
            assert player_initial_hand_total == 'A'
        else:
            assert player_initial_hand_total <= 21

        # Generate initial hand
        if initial_table ==  TableType.SOFT:
            player_initial_hand = Hand.generate_simulated_soft_hand(int(player_initial_hand_total))
        elif initial_table == TableType.HARD:
            player_initial_hand = Hand.generate_simulated_hard_hand(int(player_initial_hand_total))
        else:
            player_initial_hand = Hand.generate_simulated_split_hand(player_initial_hand_total)

        # assert len(player_initial_hand) == 2, player_initial_hand

        # Perform initial action
        player_hands = [player_initial_hand]
        match initial_action:
            case Actions.HIT:
                player_initial_hand.hit(shoe.deal_one())
            case Actions.STAND:
                player_initial_hand.stand()
            case Actions.DOUBLE:
                player_initial_hand.double(shoe.deal_one())
            case Actions.SPLIT:
                player_hands = Hand.split_until_cannot_split(player_hands, shoe)

                for hand in player_hands:
                    if hand.cards[0].rank == Ranks.ACE:
                        assert not hand.can_get_more

        dealer_total = Game.dealer_hand_static(shoe, dealer_hand)
        if isinstance(dealer_total, int):
            assert dealer_total >= 17, dealer_hand
        else:
            assert dealer_total in (HandType.BLACKJACK, HandType.BUST)

        # Player Blackjack.
        # NOTE: the strategy tables only catalogue *two-card* starting hands.
        # ``generate_simulated_soft_hand`` builds the requested total by
        # padding with small (2/3) cards purely as a construction trick - the
        # tables themselves treat the entry as the canonical 2-card soft 21
        # (Ace + Ten), which IS a natural blackjack.  We therefore pay the
        # blackjack payout regardless of how the helper assembled the hand.
        if player_initial_hand_total == 21 and initial_table == TableType.SOFT \
                and initial_action == Actions.STAND:
            if isinstance(dealer_total, int) or dealer_total != HandType.BLACKJACK:
                return BLACKJACK_PAYOUT

            # Player BJ vs dealer BJ -> push.  (Insurance / even-money not
            # modelled in the calc engine.)
            return 0.0

        # Dealer Blackjack
        if dealer_total == HandType.BLACKJACK:
            return -1 # Will not let players double or split on dealer blackjack

        # After initial action, for each actionable hand, consult the memo table
        net_wins = 0.0
        for hand in player_hands:
            hand_worth = 1 if not hand.doubled_hand else 2
            hand_total = hand.get_best_total()

            # Dirty 21: any mid-play 21 (not a natural BJ - that case was
            # already paid out above).  Without this, the memo lookup for
            # SOFT 21 STAND would return BLACKJACK_PAYOUT because that cell
            # encodes the canonical 2-card natural blackjack.
            if hand_total == MAX_TOTAL:
                hand.can_get_more = False

            if hand.doubled_hand or initial_action == Actions.DOUBLE:
                assert not hand.can_get_more

            if hand_total == HandType.BUST:
                net_wins -= hand_worth
                assert not hand.can_get_more

            else:
                if hand.hand_type == HandType.SOFT:
                    table_type = TableType.SOFT
                else:
                    table_type = TableType.HARD

                # If hand can get more (i.e. didn't stand), check memo table for best outcomes
                if hand.can_get_more:
                    # After splitting, doubling is only available if DAS is
                    # configured on.  For non-split lines (HIT etc.) the
                    # ``hand.can_get_more`` path will still have 2+ cards so
                    # doubling is generally not legal there either, but the
                    # memo table's caller restricts that via the explicit flag.
                    can_double = (initial_action == Actions.SPLIT and
                                  getattr(blackjack_enums, 'DOUBLE_AFTER_SPLIT', True))
                    expected_value = memo_table[count][upcard.rank][table_type][hand_total].get_max(
                        can_double, False)[1]

                    # Defensive fallback: with the HARD/SOFT interleaved
                    # walk in simulate_per_count, all required SOFT cells
                    # are filled by the time we look them up.  This branch
                    # is kept only for the legacy iteration order and for
                    # standalone callers of play_hands_static in tests.
                    if expected_value is None and table_type == TableType.SOFT:
                        expected_value = memo_table[count][upcard.rank][TableType.HARD] \
                            [hand_total].get_max(can_double, False)[1]
                    assert expected_value is not None, str(player_initial_hand) + str(hand)
                    net_wins += expected_value
                    continue

                # Otherwise, see if we beat the dealer
                if dealer_total == HandType.BUST:
                    net_wins += hand_worth
                else:
                    assert isinstance(hand_total, int) and isinstance(dealer_total, int)
                    assert hand_total <= 21 and dealer_total <= 21
                    if hand_total > dealer_total:
                        net_wins += hand_worth
                    elif hand_total == dealer_total:
                        pass
                    else:
                        net_wins -= hand_worth

            if initial_action == Actions.HIT:
                assert not hand.doubled_hand
                assert net_wins <= 1, hand_worth

            # print(net_wins, initial_action, player_hand_total, hand_total, dealer_total)
        return net_wins

    @staticmethod
    def dealer_hand_static(shoe: Shoe, dealer_hand: Hand) -> int | HandType:
        """Play dealer hand based on current gamestate."""
        # Let dealer play as normal
        while not dealer_hand.dealer_stand():
            dealer_hand.hit(shoe.deal_one())
        return dealer_hand.total

    def determine_winners(self):
        """Determine winners and payouts after hand is played."""
        player: Player
        hand: Hand
        dealer_hand: Hand = self.players[-1].hands[0]

        if dealer_hand.hand_type == HandType.BLACKJACK:
            return

        # At this point, blackjacks should already be paid out
        # If dealer busts, any player that did not bust or hit blackjack wins
        if dealer_hand.hand_type == HandType.BUST:
            for player in self.players[:-1]:
                for hand in player.hands:
                    if hand.result is None:
                        hand.result = Results.WIN
            return

        # Otherwise, highest number wins
        dealer_total = dealer_hand.total
        assert isinstance(dealer_total , int) and dealer_total >= 17, dealer_total
        for player in self.players[:-1]:
            if player.status == PlayerStatus.INACTIVE:
                continue

            for hand in player.hands:
                if hand.result is not None:
                    continue

                hand_total = hand.total
                assert isinstance(hand_total, int), hand_total
                if hand_total > dealer_total:
                    hand.result = Results.WIN
                elif hand_total == dealer_total:
                    hand.result = Results.PUSH
                else:
                    hand.result = Results.LOSE

    def payout_players(self):
        """Manage paying out players according to the results and update their bets."""
        player: Player
        hand: Hand

        for player in self.players[:-1]:
            if player.status == PlayerStatus.INACTIVE:
                continue

            for hand in player.hands:
                assert hand.result is not None, "HAND RESULT WAS NONE????"
                player.payout(hand.result, hand.bet)

            # Update player bets if necessary (use true count: running / decks remaining)
            player.update_bets(_true_count(self.count, self.shoe))

        # Update card count
        assert self.dealer_upcard
        if self.dealer_upcard.rank in NEGATIVE_COUNTS:
            self.count -= 1
        elif self.dealer_upcard.rank in POSITIVE_COUNTS:
            self.count += 1

    def reset_hands(self):
        """Reset hands for a new round."""
        player: Player

        # Reset hands
        for player in self.players:
            player.reset_hands()

    def check_active_players(self):
        """Check number of remaining players.
           Returns True if at least one non-dealer player is active."""
        player: Player
        for player in self.players[:-1]:
            if player.status == PlayerStatus.ACTIVE:
                return True
        return False

    def get_total_hands(self):
        """Get total number of hands in the game."""
        return sum([len(player.hands) for player in self.players])

    def visualize_player_totals(self):
        """Visualize players' money over rounds."""
        player: Player
        for player in self.players:
            if player.strategy == StrategyType.DEALER:
                continue
            plot_player_totals(self.iteration, player.name, player.strategy.name, player.totals)
