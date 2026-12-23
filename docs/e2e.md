# End-to-end testing

`tests/e2e/tailscale_e2e.py` is the only entry point.

```sh
just test  # Rust unit tests and the host E2E scenarios
just e2e   # host E2E scenarios only; no Kindle
just demo  # host scenarios, Kindle tour, and media rendering
```

## Host scenarios

These need Node, Python 3, and a POSIX shell.

| Scenario | Checks |
| --- | --- |
| `waf_e2e.js` | Runs the shipped WAF scripts in Node: the Stopped, Unavailable, Connected, Login required, Logged out, and Starting screens, error escaping, and the commands sent by Refresh, Start, and Stop. Opening the app and polling must only run `waf-status.sh`. |
| `tests/json_escape_test.sh` | The `status.json` string encoder. |
| `status_suite` | Runs `waf-status.sh` against a stub `tailscale`: a pretty-printed `BackendState`, login required, a quiet stop, a failed start, a stop after a failed start, and missing binaries. |

To add a `status.json` case, use `status_page` with the stub's shell body:

```python
with status_page("""printf '%s\\n' '{"BackendState": "NeedsLogin"}'""") as page:
    page.expect(True, "NeedsLogin")
```

## Kindle tour

`just demo` needs:

- SSH to the Kindle as `kindle` (override with `KINDLE_E2E_HOST`), already
  connected to the tailnet;
- the shared `kindle_e2e` package from
  [qingshan/kindle](https://github.com/qingshan/kindle), either installed or
  checked out beside this repository as `../kindle`;
- the kindlehf toolchain (`just toolchain`), to build `kindle_xinput`;
- ffmpeg and Pillow.

`kindle_e2e` supplies SSH, taps, framebuffer captures, and cleanup.
`kindle_lib.py` adds the Tailscale screen checks, and `kindle_demo.py` is the
tour:

```python
with KindleE2E() as test:
    test.device.foreground()
    test.page.expect(lambda state: state.get("backendState") == "Running")
    test.page.tap(*REFRESH)
    test.page.screenshot("refresh", "Refresh status")
```

The tour:

- starts only from the Library or one of the apps `kindle_e2e` knows, and
  returns to it, with the original sleep setting, when it ends;
- launches through the Library shell integration and fails on an Application
  Error dialog;
- requires `backendState` `Running`, and keeps a frame only when the
  connection card and black Connected badge are visible. A rejected frame is
  saved in `target/demo/debug/`;
- taps Refresh and requires a newer `status.json`. The page also polls every
  six seconds, so this does not prove that the tap landed;
- never taps Start or Stop, because Stop would drop the tailnet session that
  drives the device.

Raw frames and `frames.json` go to `target/demo/`. `tools/demo_build.py` renders
the MP4, GIF, wide MP4, and poster under `dist/demo/`, and copies the GIF to
`docs/tailscale-demo.gif`.

Tap coordinates are framebuffer pixels on the 1264×1680 Oasis. After a WAF
layout change, re-measure `REFRESH` and the rows checked by `waf_clean` in
`tests/e2e/kindle_lib.py`.
