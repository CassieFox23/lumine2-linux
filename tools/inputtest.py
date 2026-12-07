import sys, time
sys.path.insert(0, sys.argv[1])
from lumine2_linux.gamescope import Gamescope
from lumine2_linux.xtest import XInput
gs = Gamescope(["python3", "-I", sys.argv[2]], None, 1280, 720, sys.argv[3])
try:
    gs.wait_ready(40)
    print("display", gs.display, "node", gs.node_serial, "game pids", gs.game_pids())
    disp = gs.display_name()
    for _ in range(40):
        if "LISTENING" in open(sys.argv[3]).read(): break
        time.sleep(0.25)
    x = XInput(disp)
    x.move(30, -5); x.flush(); time.sleep(0.1)
    x.hold({"W"}); x.flush(); time.sleep(0.05)
    x.hold({"W", "LB"}); x.flush(); time.sleep(0.05)
    x.release_all(); time.sleep(0.5)
    x.close()
    # pause/resume check
    gs.pause(); st = open(f"/proc/{gs.game_pids()[0]}/stat").read().split(")")[1].split()[0]; gs.resume()
    print("state while paused:", st)
finally:
    time.sleep(0.5); gs.stop()
print(open(sys.argv[3]).read().count("XI2"), "XI2 events;", open(sys.argv[3]).read().count("core"), "core events")
import re; print([l for l in open(sys.argv[3]).read().splitlines() if l.startswith(("XI2", "core", "Traceback"))][:12])
