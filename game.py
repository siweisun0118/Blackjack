"""Module for primary Game class."""

from blackjack_classes import Hand, Player, Shoe
from blackjack_enums import CARDS_IN_DECK, DEALER_HAND_COUNT, GAME_COUNT, \
    INSURANCE_COST, TEN_RANKS, Actions, \
    HandType, PlayerStatus, Ranks, Results, StrategyType


class Game:
    """Class representing a blackjack game."""
    def __init__(self, players = None):
        self.players = players if players else []
        self.shoe = Shoe()
        self.dealer_upcard = None

        # Add dealer as a player
        # Dealer only ever plays one hand and has no bet
        self.players.append(Player("Dealer - Jake",
                                   StrategyType.DEALER,
                                   DEALER_HAND_COUNT,
                                   None,
                                   True))

    def __str__(self):
        """String representation of the current state of the game."""
        print_string = '\t'
        for player in self.players:
            print_string += str(player)

        print_string += '\n=================================================='
        return print_string

    def get_next_card(self):
        """Get next card from the shoe. Assumes that there is a card in the shoe."""
        return self.shoe.shoe.pop()

    def shuffle_shoe(self):
        """Shuffle the shoe."""
        self.shoe.shuffle()

    def game_loop(self):
        """Main blackjack gameplay loop."""
        count = 0
        while self.check_active_players() and count < GAME_COUNT:
            self.deal()
            self.play_hands()
            self.determine_winners()
            self.payout_players()

            # Shuffle after half the deck is done
            if len(self.shoe.shoe) < (0.5 * CARDS_IN_DECK * self.shoe.decks):
                self.shuffle_shoe()

            # Update count and print status
            count += 1
            print(self)
            self.reset_hands()

    def deal(self):
        """Deal out cards to players and check for blackjacks."""
        player: Player
        hand: Hand
        for _ in range(2):
            for player in self.players:
                if player.status == PlayerStatus.INACTIVE:
                    continue

                for hand in player.hands:
                    next_card = self.get_next_card()
                    hand.hit(next_card)

                    # Dealer upcard is always the last card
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
                if player.take_insurance():
                    if dealer_blackjack:
                        for hand in player.hands:
                            hand.result = Results.LOSE
                            hand.can_get_more = False
                    else:
                        for hand in player.hands:
                            player.total_money -= INSURANCE_COST * player.base_bet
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
                    if dealer_blackjack:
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
                    action = player.apply_strategy(hand_index, self.dealer_upcard)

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
        """Manage paying out players according to the results."""
        player: Player
        hand: Hand

        for player in self.players[:-1]:
            if player.status == PlayerStatus.INACTIVE:
                continue

            for hand in player.hands:
                assert hand.result is not None, "HAND RESULT WAS NONE????"
                player.payout(hand.result, hand.bet)

    def reset_hands(self):
        """Reset hands for a new round."""
        player: Player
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
