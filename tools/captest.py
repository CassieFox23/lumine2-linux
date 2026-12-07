import sys, time
sys.path.insert(0, sys.argv[1])
from PIL import ImageStat
from lumine2_linux.gamescope import Gamescope
from lumine2_linux.capture import Capture
G = sys.argv[2]
gs = Gamescope(["./VampireSurvivors.exe"], G, 1280, 720, sys.argv[3], {"SteamAppId": "1794680", "SteamGameId": "1794680"})
try:
    gs.wait_ready(60)
    for _ in range(20):
        gs.mute_game_audio(); time.sleep(0.2)
    cap = Capture(gs.node_serial, 960, 540)
    cap.wait_first()
    for t in range(8):
        time.sleep(4)
        gs.mute_game_audio()
        im = cap.latest_image()
        print(f"t+{4*(t+1)+4}s frames={cap.count} mean={ImageStat.Stat(im.convert('L')).mean[0]:.1f}", flush=True)
        im.save(f"{sys.argv[4]}/cap_{t}.jpg")
    cap.stop()
finally:
    gs.stop()
