# End-to-end tests

- `tailscale_e2e.py` — the entry point, and the `status.json` scenarios.
- `waf_e2e.js` — runs the shipped WAF scripts in Node.
- `kindle_lib.py` — the physical Kindle: screen checks, page, and session.
- `kindle_demo.py` — the recorded tour.

The last two are used only by `just demo` and need the shared `kindle_e2e`
package. Read [docs/e2e.md](../../docs/e2e.md) before adding a scenario.
