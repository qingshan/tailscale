#!/bin/sh
# Disconnects from the tailnet and stops tailscaled, keeping the node identity.

BIN=/mnt/us/tailscale/bin
VAR=/mnt/us/tailscale/var
LOG=$VAR/stop_log.txt

. "$(dirname "$0")/log.sh"

mkdir -p "$VAR"
# waf-status.sh reads `stopped` to tell a deliberate stop from a failed start.
# `maintenance` held off the watchdog of older packages during an upgrade.
if [ "${1:-}" = "--upgrade" ]; then
    touch "$VAR/maintenance"
else
    touch "$VAR/stopped"
fi

echo "[$(date)] Stopping Tailscale..." >"$LOG"
eips_log "Stopping Tailscale..."

# `tailscale down` is a state change: the daemon rewrites tailscaled.state.
# Killing it immediately after (as an upgrade's stop.sh does) can truncate
# that write on the FAT user store, corrupting the node identity and forcing
# a NeedsLogin on the next start. Give the state write time to flush first.
"$BIN/tailscale" down >>"$LOG" 2>&1
sleep 2

eips_log "Stopping tailscaled..."

# pkill returns non-zero if nothing was running, which is fine here.
pkill tailscaled >>"$LOG" 2>&1
sleep 3
rm -f /var/run/tailscale/tailscaled.sock

"$BIN/tailscaled" --statedir="$VAR" -cleanup >>"$LOG" 2>&1
rm -f /var/run/tailscale/tailscaled.sock

eips_log "Tailscale stopped"
