#!/bin/sh
# Connects tailscale (the daemon must already be running) and snapshots the
# node state on success. start.sh and manual SSH both connect through here, so
# every successful connect refreshes the backup that start.sh restores from.
#
# The auth key handles first login and NeedsLogin/LoggedOut recovery. A
# reusable key is required after the node is removed from the admin console.

SCRIPTS=$(dirname "$0")
BIN=/mnt/us/tailscale/bin
VAR=/mnt/us/tailscale/var
AUTH_KEY=$VAR/auth.key
LOG=$VAR/start_log.txt

. "$SCRIPTS/tailscale-args.sh"
. "$SCRIPTS/log.sh"

# The hostname configured in up.args (default --hostname=kindle). Applied
# after every successful connect so a node the control plane deduped (e.g.
# a fresh registration) is renamed back to the stable name.
TS_HOST=$(echo "$UP_ARGS" | grep -o -- '--hostname=[^ ]*' | head -1 | cut -d= -f2)

# Run `tailscale up`. The timeout matters on a node that needs a login, where
# `up` prints a URL and waits forever.
ts_up() {
    timeout 30 "$BIN/tailscale" up $UP_ARGS "$@" >>"$LOG" 2>&1
}

# Log in with the saved key. It is passed as file:<path> to stay off the
# process list, from a private copy with whitespace stripped. The copy is
# removed afterwards. Returns 2 when the key is only whitespace.
ts_up_with_key() {
    keyfile=/var/local/tailscale/auth.key
    mkdir -p "$(dirname "$keyfile")"
    rm -f "$keyfile"
    (umask 077 && tr -d '[:space:]' <"$AUTH_KEY" >"$keyfile")
    if [ -s "$keyfile" ]; then
        ts_up --auth-key="file:$keyfile"
        rc=$?
        [ "$rc" = 0 ] || rc=1
    else
        rc=2
    fi
    rm -f "$keyfile"
    return "$rc"
}

ts_connected() {
    eips_log "Tailscale connected!"
    [ -n "$TS_HOST" ] && "$BIN/tailscale" set --hostname="$TS_HOST" >>"$LOG" 2>&1
    [ -s "$VAR/tailscaled.state" ] && cp -a "$VAR/tailscaled.state" "$VAR/tailscaled.state.bak" 2>/dev/null
    exit 0
}

# A node that has connected before normally reconnects without a key.
HAD_STATE=false
if [ -s "$VAR/tailscaled.state" ] || [ -s "$VAR/tailscaled.state.bak" ]; then
    HAD_STATE=true
    ts_up && ts_connected
fi

# A failed `up` does not always mean the node must log in again: while Wi-Fi
# settles it can simply time out. Use the key only when status asks for a login.
if ! "$BIN/tailscale" status --json 2>/dev/null | grep -qE '"BackendState": *"(NeedsLogin|LoggedOut)"'; then
    eips_log "Reconnect failed (node is registered - not re-authenticating, retry next start) - check $VAR/tailscaled.log"
    exit 1
fi

if [ -s "$AUTH_KEY" ]; then
    eips_log "Login required - authenticating with auth key..."
    ts_up_with_key
    case $? in
    0) ts_connected ;;
    2) eips_log "Auth key login failed - $AUTH_KEY is empty" ;;
    *) eips_log "Auth key login failed - check $VAR/tailscaled.log" ;;
    esac
else
    eips_log "Login failed - no auth key saved, add one to $AUTH_KEY and retry"
fi

# Without a prior identity, the state file is only this run's pending login.
# Remove it so the next start goes straight to the auth key.
[ "$HAD_STATE" = true ] || rm -f "$VAR/tailscaled.state"
exit 1
