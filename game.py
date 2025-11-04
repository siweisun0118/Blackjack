"""Module for primary Game class."""

from blackjack_classes import Hand, Shoe, Card
from blackjack_enums import CARDS_IN_DECK, DEALER_HAND_COUNT, \
    INSURANCE_COST, NEGATIVE_COUNTS, POSITIVE_COUNTS, ROUNDS, SHUFFLE_AFTER, STARTING_MONEY, TEN_RANKS, Actions, \
    HandType, PlayerStatus, Ranks, Results, StrategyType
from player import Player
from visualize import plot_player_totals


class Game:
    """Class representing a blackjack game."""
    def __init__(self, players = None, iteration = 1, num_decks = 8):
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

    def shuffle_shoe(self):
        """Shuffle the shoe and reset the count."""
        self.count = 0
        self.shoe.shuffle()

    def game_loop(self) -> dict:
        """Main blackjack gameplay loop."""
        player: Player

        overall_results = {}
        while self.check_active_players() and self.rounds_played < ROUNDS:
            self.deal()
            self.play_hands()
            self.determine_winners()
            self.payout_players()

            if len(self.shoe.shoe) <= ((1 - SHUFFLE_AFTER) * CARDS_IN_DECK * self.shoe.num_decks):
                self.shuffle_shoe()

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

                # Insurance calculations
                if player.take_insurance(self.count / self.shoe.num_decks):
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
                    if dealer_blackjack and player.take_insurance(self.count / self.shoe.num_decks):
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
            if player.status == PlayerStatus.INACTIVE:
                continue

            for hand_index, hand in enumerate(player.hands):
                while hand.can_get_more:
                    assert len(self.shoe) > 0
                    action = player.apply_strategy(hand_index, self.dealer_upcard, \
                        self.count / (len(self.shoe) / CARDS_IN_DECK))

                    match action:
                        case Actions.HIT:
                            hand.hit(self.get_next_card())
                        case Actions.STAND:
                            hand.stand()
                        case Actions.DOUBLE:
                            hand.double(self.get_next_card())
                        case Actions.SPLIT:
                            new_hand = hand.split()
                            hand.hit(self.get_next_card())
                            new_hand.hit(self.get_next_card())
                            player.hands.append(new_hand)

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

            # Update player bets if necessary
            player.update_bets(self.count / self.shoe.num_decks)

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

    def visualize_player_totals(self):
        """Visualize players' money over rounds."""
        player: Player
        for player in self.players:
            if player.strategy == StrategyType.DEALER:
                continue
            plot_player_totals(self.iteration, player.name, player.strategy.name, player.totals)
