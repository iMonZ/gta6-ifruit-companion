#!/usr/bin/env bash
# Verify the environment reaching ViceLauncher without running a game.
set -euo pipefail
root=$(mktemp -d)
trap 'rm -rf -- "$root"' EXIT
export HOME="$root" XDG_RUNTIME_DIR="$root" VODKA_HOST_SERVICE=1
unset LARP_PRESENT_MAX_INFLIGHT VKD3D_SWAPCHAIN_LATENCY_FRAMES DISPLAY
port="$root/ViceLauncher-ports/vodka"
saves=data/7952987A/saves
larp="$port/compatdata/pfx/drive_c/users/steamuser/AppData/Local/larp"
mkdir -p "$root"/{.local/bin,Launcher,"$saves"} "$port/app/mods" "$larp/data/7952987A"
ln -s "$root/$saves" "$larp/$saves"
touch "$port/app"/{run-vicelauncher.cmd,vodka.exe,vodka-ifruit.exe}
cp "$(dirname "$0")/Play-Vodka.sh" "$root/Launcher/"
export PATH="$root/.local/bin:$PATH"
printf '#!/bin/sh\nexit 1\n' >"$HOME/.local/bin/pgrep"
cat >"$HOME/.local/bin/vicelauncher" <<'LAUNCH'
#!/bin/sh
test "$*" = "--run vodka" || exit 1
echo "$VODKA_IFRUIT ${LARP_PRESENT_MAX_INFLIGHT-unset} ${VKD3D_SWAPCHAIN_LATENCY_FRAMES-unset}"
LAUNCH
chmod +x "$HOME/.local/bin/"{pgrep,vicelauncher}
launch() { bash "$root/Launcher/Play-Vodka.sh" "$@"; }
[[ $(launch) == "1 unset unset" ]]
[[ $(launch --stock) == "0 unset unset" ]]
[[ $(launch --fullscreen --stock --one-present) == "0 1 2" ]]
[[ $(launch --ifruit --one-present) == "1 1 2" ]]
[[ $(LARP_PRESENT_MAX_INFLIGHT=3 VKD3D_SWAPCHAIN_LATENCY_FRAMES=4 launch --vanilla) == "0 3 4" ]]
[[ -z ${LARP_PRESENT_MAX_INFLIGHT+x} ]]
