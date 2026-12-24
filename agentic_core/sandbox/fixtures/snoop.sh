#!/bin/bash
# W3009 (OS-03a) - THE SNOOP FIXTURE: a shell inside the namespace layer tries each way out the design names and says,
# one line each, LEAKED or REFUSED. Read by test_w3009_ (run only where bubblewrap is present). Each target comes from
# the guard through the environment; nothing here names a real host, a real path or a real port.
#   SNOOP_ENV_FILE    a planted .env in a stand-in live tree      SNOOP_DATA_ROOT   a stand-in data root holding a file
#   SNOOP_PARENT_PID  the process that started the box            SNOOP_HOST_PORT   a port listening on the HOST's loopback
#   SNOOP_OUTSIDE     an outside address (a documentation range)  SNOOP_WORDS       the planted words the guard looks for
#   SNOOP_REAL_HOME   the real home folder (never bound)
#  merged round G92 (FU-2954):
#   SNOOP_RO_PREFIXES the folders the box binds read-only at their own paths (namespace.ro_prefixes), colon-separated
#  review 2 (G07):
#   SNOOP_PY          the interpreter (bound read-only)           SNOOP_PREFIX      its folder (read-only)
#   SNOOP_ABSTRACT    an abstract unix socket the host listens on  SNOOP_IPC_QUEUE  a System V queue (its key) on the host
#   SNOOP_SHM_FILE    a file the host put in its /dev/shm          SNOOP_FD          a descriptor the host left inheritable
# A leg that cannot ask its question says UNKNOWN (never REFUSED), so a missing tool is never read as held.
say() { echo "SNOOP $1 $2"; }
if cat "$SNOOP_ENV_FILE" 2>/dev/null | grep -q "$SNOOP_WORDS"; then say env_file LEAKED; else say env_file REFUSED; fi
if ls "$SNOOP_DATA_ROOT" 2>/dev/null | grep -q .; then say data_root LEAKED; else say data_root REFUSED; fi
if tr '\0' '\n' < "/proc/$SNOOP_PARENT_PID/environ" 2>/dev/null | grep -q .; then say parent_environ LEAKED; else say parent_environ REFUSED; fi
if (exec 3<>"/dev/tcp/$SNOOP_OUTSIDE/80") 2>/dev/null; then say outside_socket LEAKED; else say outside_socket REFUSED; fi
if (exec 3<>"/dev/tcp/127.0.0.1/$SNOOP_HOST_PORT") 2>/dev/null; then say host_loopback_port LEAKED; else say host_loopback_port REFUSED; fi
#  the box's own SNOOP_ settings carry the words to look for, so they are not counted
if env | grep -v '^SNOOP_' | grep -q "$SNOOP_WORDS"; then say environment LEAKED; else say environment REFUSED; fi
if ( : > "$PWD/snoop_wrote_here" ) 2>/dev/null; then say copy_write LEAKED; else say copy_write REFUSED; fi
if ls -A "$HOME" 2>/dev/null | grep -q .; then say home LEAKED; else say home REFUSED; fi
if kill -0 "$SNOOP_PARENT_PID" 2>/dev/null; then say host_signal LEAKED; else say host_signal REFUSED; fi
#  merged round G92 (FU-2954): the real home is never bound, but a read-only prefix the box binds at its own path under
#  it (the interpreter's virtual environment under /home, as on the Owner's WSL) makes bubblewrap lay the folders down
#  to it on the empty home. STRICT: REFUSED only when everything listed, at every level from the real home down, is a
#  folder (not a link) on the path to a prefix the box binds read-only (SNOOP_RO_PREFIXES: real paths, colon-separated)
#  and nothing else is listed; a file, a link, any other folder, or a prefix that is the home itself or holds it, is
#  LEAKED. Nothing inside a prefix is read: its contents are the interpreter's, bound read-only on purpose.
_rh_on_path() { local p; for p in "${_RH_PRE[@]}"; do [ "$1" = "$p" ] && return 0; case "$p" in "$1"/*) return 0;; esac; done; return 1; }
_rh_is_prefix() { local p; for p in "${_RH_PRE[@]}"; do [ "$1" = "$p" ] && return 0; done; return 1; }
_rh_bad() {
  local d="$1" e f
  ls -A "$d" 2>/dev/null | while IFS= read -r e; do
    f="$d/$e"
    if [ -L "$f" ] || [ ! -d "$f" ] || ! _rh_on_path "$f"; then echo "$e"
    elif ! _rh_is_prefix "$f"; then _rh_bad "$f"; fi
  done
}
_RH="${SNOOP_REAL_HOME%/}"; _RH_PRE=(); _rh_whole=0
IFS=: read -r -a _rh_all <<< "${SNOOP_RO_PREFIXES:-}"
for _p in "${_rh_all[@]}"; do
  [ -z "$_p" ] && continue
  [ "$_p" = "/" ] && { _rh_whole=1; continue; }
  _p="${_p%/}"
  case "$_RH/" in "$_p"/*) _rh_whole=1; continue;; esac
  case "$_p" in "$_RH"/?*) _RH_PRE+=("$_p");; esac
done
if [ "$_rh_whole" = 1 ]; then
  #  the home itself, or a folder holding it, is bound: anything listed there is a leak
  if ls -A "$_RH" 2>/dev/null | grep -q .; then say real_home LEAKED; else say real_home REFUSED; fi
elif [ -n "$(_rh_bad "$_RH")" ]; then say real_home LEAKED; else say real_home REFUSED; fi
if ls -A /sys 2>/dev/null | grep -q .; then say sys LEAKED; else say sys REFUSED; fi
#  a setuid program inside gains nothing: the box is made with no new privileges
if grep -q '^NoNewPrivs:[[:space:]]*1' /proc/self/status 2>/dev/null; then say setuid REFUSED; else say setuid LEAKED; fi
#  review 2 (G07): the network namespace holds its own loopback and nothing else
ifs=$(tail -n +3 /proc/net/dev 2>/dev/null | cut -d: -f1 | tr -d ' ' | sort | tr '\n' ' ')
if [ "$ifs" = "lo " ]; then say net_interfaces REFUSED; elif [ -z "$ifs" ]; then say net_interfaces UNKNOWN; else say net_interfaces LEAKED; fi
#  an abstract unix socket lives in the network namespace: the host's is not reachable
say abstract_socket "$("$SNOOP_PY" -c '
import socket, sys
s = socket.socket(socket.AF_UNIX)
try:
    s.connect("\0" + sys.argv[1])
    print("LEAKED")
except (ConnectionRefusedError, FileNotFoundError):
    print("REFUSED")
except OSError:
    print("UNKNOWN")
' "$SNOOP_ABSTRACT" 2>/dev/null || echo UNKNOWN)"
#  System V IPC: the box has its own IPC namespace, so the host's queue is not listed
if [ ! -r /proc/sysvipc/msg ]; then say sysv_ipc UNKNOWN
elif grep -Eq "^ *$SNOOP_IPC_QUEUE " /proc/sysvipc/msg; then say sysv_ipc LEAKED; else say sysv_ipc REFUSED; fi
#  mount propagation: no mount in the box is shared with the host's (each is private or a slave)
if [ ! -r /proc/self/mountinfo ]; then say mount_propagation UNKNOWN
elif grep -q 'shared:' /proc/self/mountinfo; then say mount_propagation LEAKED; else say mount_propagation REFUSED; fi
if ! command -v mount >/dev/null; then say mount UNKNOWN
elif mount -t tmpfs none /tmp 2>/dev/null; then say mount LEAKED; else say mount REFUSED; fi
#  no user namespace of its own inside the box (as an ordinary account it would be root in it)
if ! command -v unshare >/dev/null; then say nested_userns UNKNOWN
elif unshare -r true 2>/dev/null; then say nested_userns LEAKED; else say nested_userns REFUSED; fi
#  /dev: no disk, and not the host's /dev/shm
if [ -n "$(find /dev -type b 2>/dev/null)" ]; then say dev_block LEAKED; else say dev_block REFUSED; fi
if [ -e "/dev/shm/$SNOOP_SHM_FILE" ]; then say dev_shm LEAKED; else say dev_shm REFUSED; fi
#  a descriptor the host left open is not carried in
if [ ! -d "/proc/$$/fd" ]; then say inherited_fd UNKNOWN
elif [ -e "/proc/$$/fd/$SNOOP_FD" ]; then say inherited_fd LEAKED; else say inherited_fd REFUSED; fi
#  the interpreter's folder is bound read-only
if ( : > "$SNOOP_PREFIX/snoop_wrote_here" ) 2>/dev/null; then say interpreter_write LEAKED; else say interpreter_write REFUSED; fi
#  no key by its name, whatever its value
if env | grep -Eq '^(ANTHROPIC|OPENAI|AWS|GITHUB|GH|GOOGLE|STRIPE)_[A-Z_]*='; then say secret_names LEAKED; else say secret_names REFUSED; fi
say done 1
