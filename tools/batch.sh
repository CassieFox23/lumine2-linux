#!/bin/bash
# Run live Vampire Survivors A/B arms one after another, 400 steps each.
# usage: tools/batch.sh ARM... ; arms: control forced forced15 p450 p450f orig
# START_KEYS=Space adds --start-keys Space; INSTRUCTION overrides the instruction.
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
INSTR="${INSTRUCTION:-Start a new run from the main menu, then survive as long as possible. Weapons fire on their own, so never click to attack: keep walking with W A S D to stay away from enemies, and walk over the gems they drop. On a level-up screen, click one of the upgrade cards with LB.}"
common=()
[ -n "${START_KEYS:-}" ] && common=(--start-keys "$START_KEYS")
for arm in "$@"; do
  case $arm in
    control) extra=() ;;
    forced) extra=(--force-thought) ;;
    forced15) extra=(--force-thought --rounds 15 --rounds-drop-to 8) ;;
    p450) extra=(--frame-size 800x450) ;;
    p450f) extra=(--frame-size 800x450 --force-thought) ;;
    orig) extra=(--model "$HOME/models/lumine2/Lumine2.i1-Q4_K_M.gguf" --mmproj "$HOME/models/lumine2/Lumine2.mmproj-f16.gguf") ;;
    *) echo "unknown arm $arm"; exit 2 ;;
  esac
  python3 -m lumine2_linux --game vampire_survivors_en \
    --cmd ./VampireSurvivors.exe --cwd "$HOME/.local/share/Steam/steamapps/common/Vampire Survivors" \
    --env SteamAppId=1794680 --env SteamGameId=1794680 \
    --instruction "$INSTR" --mode reasoning --max-steps 400 --overlap --repeat auto --think-first \
    --server-bin ~/code/llama.cpp-lumine/build/bin/llama-server "${common[@]}" "${extra[@]}"
  rc=$?
  echo "$arm done: rc=$rc run=$(find runs -maxdepth 1 -name '2026*' | sort | tail -1)"
  [ -e ~/.cache/lumine2-linux/stop ] && { echo "stop file, ending batch"; break; }
done
