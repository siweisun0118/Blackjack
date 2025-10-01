import curses


class Terminal:
    """Class for convenience functions for working with the terminal display"""
    def __init__(self):
        self.__stdscr = curses.initscr()
        curses.noecho()
        curses.cbreak()
        curses.curs_set(0)
        self.__stdscr.keypad(True)
        self.__footer = curses.newwin(3, curses.COLS, curses.LINES - 4, 0)

    def cleanup(self):
        self.__stdscr.keypad(False)
        curses.nocbreak()
        curses.echo()
        curses.endwin()

    def print(self, content: str, skip_lines = 0, indent = 0):
        current_position = self.__stdscr.getyx()
        self.__stdscr.addstr(current_position[0] + 1 + skip_lines, indent, content)

    def refresh(self):
        self.__stdscr.refresh()

    def clear(self):
        self.__stdscr.clear()

    def getkey(self):
        return self.__stdscr.getkey()
    
    def set_footer(self, content: str):
        start_pos = curses.COLS // 2 - len(content) // 2
        self.__footer.erase()
        self.__footer.border()
        self.__footer.addstr(1, start_pos, content)
        self.__footer.refresh()
    
    def clear_footer(self):
        self.__footer.clear()
        self.__footer.refresh()

    @staticmethod
    def show_dialog(prompt: str):
        dialog = curses.newwin(3, len(prompt) + 4, curses.LINES // 2 - 2, curses.COLS // 2 - (len(prompt) + 2) // 2)
        dialog.border()
        dialog.addstr(1, 2, prompt)
        dialog.refresh()
        return dialog
    
    @staticmethod
    def hide_dialog(dialog: curses.window):
        dialog.clear()

    def prompt_int(self, prompt: str):
        dialog = curses.newwin(4, len(prompt) + 4, curses.LINES // 2 - 2, curses.COLS // 2 - (len(prompt) + 2) // 2)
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
