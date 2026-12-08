"""Keyboard and mouse input through XTest, aimed at one X display only.

The display must be the nested Xwayland that our own gamescope started, never
the desktop's. Gamescope.display_name() enforces that before this is used.
"""
import ctypes
import ctypes.util

_X11 = ctypes.CDLL(ctypes.util.find_library("X11"))
_XTST = ctypes.CDLL(ctypes.util.find_library("Xtst"))

_X11.XOpenDisplay.restype = ctypes.c_void_p
_X11.XOpenDisplay.argtypes = [ctypes.c_char_p]
_X11.XCloseDisplay.argtypes = [ctypes.c_void_p]
_X11.XFlush.argtypes = [ctypes.c_void_p]
_X11.XSync.argtypes = [ctypes.c_void_p, ctypes.c_int]
_X11.XStringToKeysym.restype = ctypes.c_ulong
_X11.XStringToKeysym.argtypes = [ctypes.c_char_p]
_X11.XKeysymToKeycode.restype = ctypes.c_ubyte
_X11.XKeysymToKeycode.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
_XTST.XTestFakeKeyEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_ulong]
_XTST.XTestFakeButtonEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_ulong]
_XTST.XTestFakeRelativeMotionEvent.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_ulong]
_XTST.XTestQueryExtension.argtypes = [ctypes.c_void_p] + [ctypes.POINTER(ctypes.c_int)] * 4
_X11.XDefaultRootWindow.restype = ctypes.c_ulong
_X11.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
_X11.XQueryPointer.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_ulong),
                               ctypes.POINTER(ctypes.c_ulong)] + [ctypes.POINTER(ctypes.c_int)] * 4 + [
                               ctypes.POINTER(ctypes.c_uint)]

_IO_HANDLER = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p)
_X11.XSetIOErrorHandler.restype = ctypes.c_void_p
_X11.XSetIOErrorHandler.argtypes = [_IO_HANDLER]

BUTTONS = {"LB": 1, "MB": 2, "RB": 3}
WHEEL_UP, WHEEL_DOWN = 4, 5

_KEYSYMS = {
    **{c: c.lower() for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"},
    **{name: str(i) for i, name in enumerate(
        ["Zero", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine"])},
    **{f"F{i}": f"F{i}" for i in range(1, 13)},
    "Caps": "Caps_Lock", "Esc": "Escape", "Alt": "Alt_L", "Ctrl": "Control_L", "Shift": "Shift_L",
    "RAlt": "Alt_R", "RCtrl": "Control_R", "RShift": "Shift_R", "Space": "space", "Tab": "Tab",
    "Backspace": "BackSpace", "Enter": "Return", "PrintScreen": "Print", "Insert": "Insert",
    "Delete": "Delete", "Home": "Home", "End": "End", "PageUp": "Prior", "PageDown": "Next",
    "Left": "Left", "Up": "Up", "Right": "Right", "Down": "Down",
    ";": "semicolon", "=": "equal", ",": "comma", "-": "minus", ".": "period", "/": "slash",
    "`": "grave", "[": "bracketleft", "\\": "backslash", "]": "bracketright", "'": "apostrophe",
}
VALID_KEYS = set(_KEYSYMS) | set(BUTTONS)


class XInput:
    def __init__(self, display_name: str, on_lost=None):
        """on_lost runs if the display dies; Xlib exits the process right after it returns."""
        self.dpy = _X11.XOpenDisplay(display_name.encode())
        if not self.dpy:
            raise RuntimeError(f"cannot open X display {display_name}")
        ints = [ctypes.c_int() for _ in range(4)]
        if not _XTST.XTestQueryExtension(self.dpy, *[ctypes.byref(i) for i in ints]):
            raise RuntimeError(f"XTest is missing on {display_name}")
        self._codes = {}
        self.held = set()
        self._io_handler = None
        if on_lost:
            def handler(_dpy):
                on_lost()
                return 0
            self._io_handler = _IO_HANDLER(handler)
            _X11.XSetIOErrorHandler(self._io_handler)

    def _code(self, key):
        if key not in self._codes:
            sym = _X11.XStringToKeysym(_KEYSYMS[key].encode())
            code = _X11.XKeysymToKeycode(self.dpy, sym)
            if not code:
                raise RuntimeError(f"no keycode for {key}")
            self._codes[key] = code
        return self._codes[key]

    def _set(self, key, down):
        if key in BUTTONS:
            _XTST.XTestFakeButtonEvent(self.dpy, BUTTONS[key], int(down), 0)
        else:
            _XTST.XTestFakeKeyEvent(self.dpy, self._code(key), int(down), 0)

    def hold(self, keys):
        """Make exactly `keys` held: release what's gone, press what's new."""
        keys = {k for k in keys if k in VALID_KEYS}
        for k in sorted(self.held - keys):
            self._set(k, False)
        for k in sorted(keys - self.held):
            self._set(k, True)
        self.held = keys

    def move(self, dx, dy):
        if dx or dy:
            _XTST.XTestFakeRelativeMotionEvent(self.dpy, int(dx), int(dy), 0)

    def wheel(self, notches):
        button = WHEEL_UP if notches > 0 else WHEEL_DOWN
        for _ in range(abs(notches)):
            _XTST.XTestFakeButtonEvent(self.dpy, button, 1, 0)
            _XTST.XTestFakeButtonEvent(self.dpy, button, 0, 0)

    def pointer(self):
        """Where the pointer sits on this display's root window."""
        root, child = ctypes.c_ulong(), ctypes.c_ulong()
        rx, ry, wx, wy = (ctypes.c_int() for _ in range(4))
        mask = ctypes.c_uint()
        _X11.XQueryPointer(self.dpy, _X11.XDefaultRootWindow(self.dpy), ctypes.byref(root), ctypes.byref(child),
                           ctypes.byref(rx), ctypes.byref(ry), ctypes.byref(wx), ctypes.byref(wy), ctypes.byref(mask))
        return rx.value, ry.value

    def flush(self):
        _X11.XFlush(self.dpy)

    def release_all(self):
        self.hold(set())
        _X11.XSync(self.dpy, 0)

    def close(self):
        if self.dpy:
            _X11.XCloseDisplay(self.dpy)
            self.dpy = None
