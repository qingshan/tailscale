#!/usr/bin/env python3
"""The single Tailscale end-to-end entry point.

``just e2e`` runs the host scenarios: the WAF in Node, the JSON encoder, and
waf-status.sh against a stub ``tailscale``. They need no Kindle.
``just demo`` adds ``--record``: the tour of a real Kindle (kindle_demo.py),
then its video and animation (tools/demo_build.py).
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
STATUS_SCRIPT = ROOT / "kpm/tailscale/scripts/waf-status.sh"


class StatusPage:
    """Runs waf-status.sh against an isolated bin/, var/, and status.json."""

    def __init__(self, root):
        root = Path(root)
        self.bin = root / "bin"
        self.var = root / "var"
        self.out = root / "status.json"
        self.bin.mkdir()
        self.var.mkdir()

    def install_tailscale(self, body):
        """Install a `tailscale` stub with this shell body, and an idle tailscaled."""
        for name, script in (("tailscale", body), ("tailscaled", "exit 0")):
            path = self.bin / name
            path.write_text("#!/bin/sh\n" + script + "\n")
            path.chmod(0o755)

    def start_log(self, text):
        (self.var / "start_log.txt").write_text(text)

    def mark_stopped(self):
        """Leave the marker that stop.sh writes."""
        (self.var / "stopped").touch()

    def snapshot(self):
        env = dict(os.environ, TS_E2E_BIN=str(self.bin), TS_E2E_VAR=str(self.var),
                   TS_E2E_STATUS=str(self.out))
        subprocess.run(["sh", str(STATUS_SCRIPT)], check=True, env=env)
        return json.loads(self.out.read_text())

    def expect(self, running, backend, error=""):
        """Check one snapshot. `error` is a required substring; "" means no error."""
        state = self.snapshot()
        assert state["running"] is running and state["backendState"] == backend, state
        assert error in state["error"] if error else state["error"] == "", state
        assert state["updatedAt"] > 0, state


@contextmanager
def status_page(stub=None):
    with tempfile.TemporaryDirectory(prefix="tailscale-e2e-") as root:
        page = StatusPage(root)
        if stub is not None:
            page.install_tailscale(stub)
        yield page


def scenario(name, fn):
    print("\n== {} ==".format(name), flush=True)
    fn()


def status_suite():
    # `tailscale status --json` pretty-prints its reply.
    with status_page("""
if [ "$1" = status ] && [ "$2" = --json ]; then
  printf '%s\\n' '{
  "BackendState": "Running"
}'
fi""") as page:
        page.expect(True, "Running")

    with status_page("""printf '%s\\n' '{"BackendState":   "NeedsLogin"}'""") as page:
        page.expect(True, "NeedsLogin")

    # No reply means the daemon is down.
    with status_page("exit 0") as page:
        page.expect(False, "Stopped")
        page.start_log('connect failed: bad "key"\n')
        page.expect(False, "Start failed", 'bad "key"')
        # Stop after a failed start is a normal stop.
        page.mark_stopped()
        page.expect(False, "Stopped")

    with status_page() as page:
        page.expect(False, "Binaries missing", "reinstall")


def host_suite():
    scenario("WAF status and controls", lambda: subprocess.run(
        ["node", str(HERE / "waf_e2e.js")], cwd=ROOT, check=True))
    scenario("JSON string escape", lambda: subprocess.run(
        ["sh", str(ROOT / "tests/json_escape_test.sh")], cwd=ROOT, check=True))
    scenario("status.json fixtures", status_suite)


def demo_suite():
    for name, script in (("Kindle WAF tour", HERE / "kindle_demo.py"),
                         ("demo video and animation", ROOT / "tools/demo_build.py")):
        scenario(name, lambda: subprocess.run([sys.executable, str(script)], cwd=ROOT, check=True))


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--record", action="store_true",
                        help="record the Kindle tour and encode the GIF and MP4s")
    args = parser.parse_args()
    host_suite()
    if args.record:
        demo_suite()
    print("\nTailscale E2E: all selected scenarios passed", flush=True)


if __name__ == "__main__":
    main()
