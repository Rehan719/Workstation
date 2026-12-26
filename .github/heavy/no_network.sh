#!/usr/bin/env bash
#  G44b (review 2; FU-2874, FU-2886): run one command, as this same account, in a network namespace that holds the
#  loopback alone: no name, no address and no container beyond this command's own processes can be reached from it.
#      bash .github/heavy/no_network.sh COMMAND [ARGUMENT ...]
#  Used only by the two SDK jobs of .github/workflows/heavy_tools_live.yml, once everything pinned is installed.
set -euo pipefail
exec sudo -n -E env "PATH=$PATH" "LD_LIBRARY_PATH=${LD_LIBRARY_PATH:-}" unshare --net -- bash -c '
  ip link set lo up
  [ "$(ip -o link | wc -l)" -eq 1 ] || { echo "no_network: another interface is here"; exit 1; }
  exec setpriv --reuid="$SUDO_UID" --regid="$SUDO_GID" --init-groups -- "$@"' no_network "$@"
