import sys, time
from Xlib import X, display
from Xlib.ext import xinput
d = display.Display()
root = d.screen().root
w = root.create_window(0, 0, 1280, 720, 0, d.screen().root_depth, event_mask=X.KeyPressMask | X.KeyReleaseMask | X.PointerMotionMask | X.ButtonPressMask)
w.map(); d.sync()
w.set_input_focus(X.RevertToParent, X.CurrentTime)
root.xinput_select_events([(xinput.AllMasterDevices, xinput.RawMotionMask | xinput.RawKeyPressMask | xinput.RawButtonPressMask)])
d.sync()
print("LISTENING", flush=True)
end = time.time() + 20
while time.time() < end:
    while d.pending_events():
        e = d.next_event()
        if e.type == 35:
            print("XI2", e.evtype, getattr(e.data, "raw_valuators", None) or getattr(e.data, "detail", None), flush=True)
        else:
            print("core", e.type, getattr(e, "detail", None), getattr(e, "event_x", None), flush=True)
    time.sleep(0.02)
