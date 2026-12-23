# Source this file after setting LOG.

# Append $1 to $LOG and show it at the bottom of the screen. eips prints a
# harmless "swipe feature is not supported" notice on some devices (e.g. the
# Oasis 10th gen), so its output is dropped.
eips_log() {
    echo "$1" >>"$LOG"
    eips 0 22 "$(printf '%-50s' "$1")" >/dev/null 2>&1
}
