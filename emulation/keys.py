"""CPC keyboard matrix: key name -> (row, bit)."""
_ROWS = [
    ['up', 'right', 'down', 'f9', 'f6', 'f3', 'enter', 'f.'],
    ['left', 'copy', 'f7', 'f8', 'f5', 'f1', 'f2', 'f0'],
    ['clr', '[', 'return', ']', 'f4', 'shift', '\\', 'ctrl'],
    ['^', '-', '@', 'p', ';', ':', '/', '.'],
    ['0', '9', 'o', 'i', 'l', 'k', 'm', ','],
    ['8', '7', 'u', 'y', 'h', 'j', 'n', 'space'],
    ['6', '5', 'r', 't', 'g', 'f', 'b', 'v'],
    ['4', '3', 'e', 'w', 's', 'd', 'c', 'x'],
    ['1', '2', 'esc', 'q', 'tab', 'a', 'caps', 'z'],
    ['joy_up', 'joy_down', 'joy_left', 'joy_right', 'fire2', 'fire', '-', 'del'],
]
KEY = {k: (r, b) for r, row in enumerate(_ROWS) for b, k in enumerate(row) if k != '-'}
