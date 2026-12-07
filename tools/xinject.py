import time
from Xlib import X, display, XK
from Xlib.ext import xtest
d = display.Display()
for _ in range(3):
    xtest.fake_input(d, X.MotionNotify, detail=True, x=25, y=-6)   # relative move
    d.sync(); time.sleep(0.1)
kc = d.keysym_to_keycode(XK.string_to_keysym("w"))
xtest.fake_input(d, X.KeyPress, kc); d.sync(); time.sleep(0.05)
xtest.fake_input(d, X.KeyRelease, kc); d.sync()
xtest.fake_input(d, X.ButtonPress, 1); d.sync(); time.sleep(0.05)
xtest.fake_input(d, X.ButtonRelease, 1); d.sync()
print("INJECTED")
