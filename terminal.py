import curses


class Terminal:
    """Class for convenience functions for working with the terminal display"""
    def __init__(self):
        self.__stdscr = curses.initscr()
        curses.noecho()
        curses.cbreak()
        curses.curs_set(0)
        self.__stdscr.keypad(True)
        self.__pad = curses.newpad(256, 132)
        self.__pad.keypad(True)
        self.__pad.scrollok(True)
        self.__footer: curses.window | None = None
        self.__max_yx = (0, 0)

    def cleanup(self):
        self.__stdscr.keypad(False)
        curses.nocbreak()
        curses.echo()
        curses.endwin()

    def print(self, content: str, skip_lines = 0, indent = 0):
        current_position = self.__pad.getyx()
        self.__pad.addstr(current_position[0] + 1 + skip_lines, indent, content)

    def refresh(self):
        scrSize = self.__stdscr.getmaxyx()
        self.__pad.refresh(self.__max_yx[0], self.__max_yx[1], 0, 0, scrSize[0] - 1, scrSize[1] - 1)

    def clear(self):
        self.__pad.erase()

    def getkey(self):
        return self.__pad.getkey()
    
    def handle_key_fallthrough(self, key: str):
        match key:
            case "KEY_RESIZE":
                pass
            case "KEY_DOWN":
                self.__max_yx = (self.__max_yx[0] + 1, self.__max_yx[1])
            case "KEY_UP":
                if self.__max_yx[0] > 0:
                    self.__max_yx = (self.__max_yx[0] - 1, self.__max_yx[1])
                else:
                    curses.beep()
            case _:
                curses.beep()
    
    def set_footer(self, content: str):
        max_pos = self.__stdscr.getmaxyx()
        start_pos = max_pos[1] // 2 - len(content) // 2
        if self.__footer is not None: self.__footer.erase()
        self.__footer = curses.newwin(3, max_pos[1], max_pos[0] - 3, 0)
        self.__footer.border()
        self.__footer.addstr(1, start_pos, content)
        self.__footer.refresh()
    
    def clear_footer(self):
        self.__footer.clear()
        self.__footer.refresh()
        self.__footer = None

    def show_dialog(self, prompt: str):
        scrSize = self.__stdscr.getmaxyx()
        dialog = curses.newwin(3, len(prompt) + 4, scrSize[0] // 2 - 2, scrSize[1] // 2 - (len(prompt) + 2) // 2)
        dialog.border()
        dialog.addstr(1, 2, prompt)
        dialog.refresh()
        return dialog
    
    @staticmethod
    def hide_dialog(dialog: curses.window):
        dialog.clear()

    def prompt_int(self, prompt: str):
        scrSize = self.__stdscr.getmaxyx()
        dialog = curses.newwin(4, len(prompt) + 4, scrSize[0] // 2 - 2, scrSize[1] // 2 - (len(prompt) + 2) // 2)
        dialog.border()
        input_loop = True
        input_str = ""
        output = None
        while input_loop:
            dialog.addstr(1, 2, prompt)
            dialog.addstr(2, 2, input_str)
            dialog.refresh()
            char = dialog.getkey()
            if char.isdigit(): input_str += char
            elif char == "\n":
                if input_str != "": output = int(input_str)
                input_loop = False
            elif char == "\x7f":
                if input_str != "": input_str = input_str[:-2]
            elif char == "\x1b":
                input_loop = False
            else:
                curses.beep()
        dialog.clear()
        return output
