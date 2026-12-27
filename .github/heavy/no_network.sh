#!/usr/bin/env bash
#  G44b (review 2; FU-2874, FU-2886): run one command, as this same account, in a network namespace that holds the
#  loopback alone: no name, no address and no container beyond this command's own processes can be reached from it.
#      bash .github/heavy/no_network.sh COMMAND [ARGUMENT ...]
#  Used only by the two SDK jobs of .github/workflows/heavy_tools_live.yml, once everything pinned is installed.
set -euo pipefail
#  sudo hands no environment on (the runner's sudo refuses -E), so each name the command needs is given, and no other
held=()
for name in PATH HOME LD_LIBRARY_PATH DATA_DIR WORKSTATION_DATA_DIR WORKSTATION_UEG_PATH LISTINGS_DIR PROJECTS_DIR \
    AI_DISABLE_LOCAL SDK_A2A_PYTHON SDK_A2A_SAMPLE SDK_AP2_PYTHON SDK_AP2_SOURCE; do
  if [ -n "${!name:-}" ]; then held+=("$name=${!name}"); fi
done
exec sudo -n env "${held[@]}" unshare --net -- bash -c '
  ip link set lo up
  [ "$(ip -o link | wc -l)" -eq 1 ] || { echo "no_network: another interface is here"; exit 1; }
  exec setpriv --reuid="$SUDO_UID" --regid="$SUDO_GID" --init-groups -- "$@"' no_network "$@"
