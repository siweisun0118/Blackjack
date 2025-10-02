import curses
from enum import Enum
from blackjack_enums import StrategyType
from terminal import Terminal

class PlayerConfig:
    def __init__(self, name: str, strategy: StrategyType, num_hands: int = 1):
        self.name = name
        self.strategy = strategy
        self.num_hands = num_hands

# Defaults
MIN_BET = 5
BLACKJACK_PAYOUT = 1.5
STARTING_MONEY = 10000
ROUNDS = 10000
GAMES = 30
PLAYER_LIST = [
            PlayerConfig("Basic", StrategyType.BASIC, 2),
            PlayerConfig("Basic Counting", StrategyType.BASIC_COUNTING, 2),
            PlayerConfig("No Bust", StrategyType.NO_BUST, 2),
            PlayerConfig("Martingale", StrategyType.MARTINGALE, 2),
            PlayerConfig("Zach", StrategyType.ZACH, 2),
            PlayerConfig("No Bust Low", StrategyType.NO_BUST_LOW, 2)
        ]

class ConfigurationStep(Enum):
    """Steps in the configuration process"""
    DONE = 0
    ROOT = 1
    GAMES = 2
    ROUNDS_PER_GAME = 3
    BLACKJACK_PAYOUT = 4
    STARTING_MONEY = 5
    INSURANCE_AVAILABLE = 6
    PLAYER_LIST = 7
    PLAYER_ENTRY = 8
    MINIMUM_BET = 9


class Configuration():
    """Configure the game."""

    def __init__(self, terminal: Terminal):
        self.minimum_bet = MIN_BET
        self.game_count = GAMES
        self.blackjack_payout = BLACKJACK_PAYOUT
        self.rounds = ROUNDS
        self.starting_money = STARTING_MONEY
        self.insurance_available = True
        self.player_list = PLAYER_LIST
        self.__config_step: ConfigurationStep = ConfigurationStep.ROOT
        self.__editing_player = -1
        self.terminal = terminal

        while self.__config_step != ConfigurationStep.DONE:
            self.__get_next_step()

    def __get_next_step(self):
        match self.__config_step:
            case ConfigurationStep.ROOT: self.__get_next_step_main()
            case ConfigurationStep.GAMES: self.__get_next_step_game()
            case ConfigurationStep.ROUNDS_PER_GAME: self.__get_next_step_rounds()
            case ConfigurationStep.STARTING_MONEY: self.__get_next_step_starting_money()
            case ConfigurationStep.MINIMUM_BET: self.__get_next_step_minimum_bet()
            case ConfigurationStep.PLAYER_LIST: self.__get_next_step_player_list()
            case ConfigurationStep.PLAYER_ENTRY: self.__get_next_step_player_entry()


    def __get_next_step_main(self):
        self.__print_status_main()
        result = self.terminal.getkey()
        match result.upper():
            case "T":
                self.__config_step = ConfigurationStep.GAMES
            case "R":
                self.__config_step = ConfigurationStep.ROUNDS_PER_GAME
            case "B":
                self.__toggle_blackjack_payout()
            case "S":
                self.__config_step = ConfigurationStep.STARTING_MONEY
            case "M":
                self.__config_step = ConfigurationStep.MINIMUM_BET
            case "I":
                self.insurance_available = not self.insurance_available
            case "P":
                self.__config_step = ConfigurationStep.PLAYER_LIST
            case "\n":
                self.__config_step = ConfigurationStep.DONE
            case _:
                self.terminal.handle_key_fallthrough(result)

    def __print_status_main(self):
        self.terminal.clear()
        self.terminal.print(f"[T]otal game count: {self.game_count}")
        self.terminal.print(f"[R]ounds per game: {self.rounds}")
        self.terminal.print(f"[B]lackjack pays out: {self.__get_blackjack_payout_string()}")
        self.terminal.print(f"[S]tarting money: {self.starting_money}")
        self.terminal.print(f"[M]inimum bet: {self.minimum_bet}")
        self.terminal.print(f"[I]nsurance available: {self.insurance_available}")
        self.terminal.print("[P]layers:")
        self.__print_all_players(2)
        self.terminal.refresh()
        self.terminal.set_footer("Press ENTER to begin the simulation")

    def __print_all_players(self, indent = 0):
        for i in range(len(self.player_list)): self.__print_player(i, indent)

    def __print_player(self, index: int, indent = 0):
        player = self.player_list[index]
        self.terminal.print(f"Player {index + 1}:", indent = indent)
        self.terminal.print(f"Name: {player.name}", indent = indent + 2)
        self.terminal.print(f"Strategy: {player.strategy.name}", indent = indent + 2)
        self.terminal.print(f"Hands: {player.num_hands}", indent = indent + 2)

    def __get_next_step_game(self):
        num_games = self.terminal.prompt_int("Total game count:")
        if num_games != None: self.game_count = num_games
        self.__config_step = ConfigurationStep.ROOT

    def __get_next_step_rounds(self):
        rounds = self.terminal.prompt_int("Rounds per game:")
        if rounds != None: self.rounds = rounds
        self.__config_step = ConfigurationStep.ROOT

    def __get_next_step_starting_money(self):
        starting_money = self.terminal.prompt_int("Starting money:")
        if starting_money != None: self.starting_money = starting_money
        self.__config_step = ConfigurationStep.ROOT

    def __get_next_step_minimum_bet(self):
        minimum_bet = self.terminal.prompt_int("Minimum bet:")
        if minimum_bet != None: self.minimum_bet = minimum_bet
        self.__config_step = ConfigurationStep.ROOT

    def __toggle_blackjack_payout(self):
        if self.blackjack_payout != 1.5:
            self.blackjack_payout = 1.5
        else:
            self.blackjack_payout = 1.2

    def __get_blackjack_payout_string(self):
        if self.blackjack_payout == 1.5:
            return "3 to 2"
        elif self.blackjack_payout == 1.2:
            return "6 to 5"
        else:
            return str(self.blackjack_payout)
        
    def __get_next_step_player_list(self):
        self.terminal.clear()
        self.__print_all_players()
        self.terminal.refresh()
        self.terminal.set_footer("[A]dd a new player, or use a number to modify. ENTER to return.")
        result = self.terminal.getkey().upper()
        if result == "\n": self.__config_step = ConfigurationStep.ROOT
        elif result.isdigit() and int(result) > 0 and int(result) <= len(self.player_list):
            self.__editing_player = int(result) - 1
            self.__config_step = ConfigurationStep.PLAYER_ENTRY
        elif result == "A":
            self.player_list.append(PlayerConfig(
                f"Player {len(self.player_list) + 1}",
                StrategyType.BASIC
            ))
        else:
            self.terminal.handle_key_fallthrough(result)
    
    def __get_next_step_player_entry(self):
        self.terminal.clear()
        self.__print_player(self.__editing_player)
        self.terminal.refresh()
        self.terminal.set_footer("[D]elete, [N]ame, [S]trategy, [H]ands, or ENTER to return.")
        player = self.player_list[self.__editing_player]
        result = self.terminal.getkey().upper()
        if result == "\n":
            self.__config_step = ConfigurationStep.PLAYER_LIST
            self.__editing_player = -1
        elif result == "D":
            self.__config_step = ConfigurationStep.PLAYER_LIST
            self.player_list.remove(player)
            self.__editing_player = -1
        elif result == "S":
            player.strategy = StrategyType((player.strategy.value + 1) % len(StrategyType))
        elif result == "H":
            player.num_hands = self.terminal.prompt_int(f"Enter the number of hands for {player.name}:")
        else:
            self.terminal.handle_key_fallthrough(result)
