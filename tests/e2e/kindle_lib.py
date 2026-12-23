"""The Tailscale page on a physical Kindle, for the recorded tour.

SSH, `status.json`, XTEST taps, framebuffer captures, and cleanup come from the
`kindle_e2e` package in https://github.com/qingshan/kindle. It is used when
installed, else from a checkout beside this repository. Host scenarios do not
import this module, so they need neither the package nor a Kindle.

    with KindleE2E() as test:
        test.device.foreground()
        test.page.expect(lambda state: state.get("backendState") == "Running",
                         "Kindle is not connected")
        test.page.tap(*REFRESH)
        test.page.screenshot("refresh", "Refresh status")
"""
import io
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

try:
    import kindle_e2e
except ImportError:
    sys.path.insert(0, str(ROOT.parent / "kindle"))
    try:
        import kindle_e2e
    except ImportError:
        sys.exit("error: the kindle_e2e package is required; clone "
                 "https://github.com/qingshan/kindle to {}".format(ROOT.parent / "kindle"))

XINPUT_BINARY = ROOT / "target/kindlehf-x11/bin/kindle_xinput"
FRAMES = ROOT / "target/demo/frames"
# Center of Refresh on the 1264x1680 Oasis framebuffer. Re-measure it after a
# WAF layout change.
REFRESH = (1121, 321)


def _gray(png):
    from PIL import Image
    return Image.open(io.BytesIO(png)).convert("L")


def _dark_count(pixels, y, x0, x1, threshold=40):
    return sum(1 for x in range(x0, x1) if pixels[x, y] < threshold)


def application_error_visible(png):
    """Mesquite's Application Error dialog: a ~5px rule near y=576.

    The connection card's top border is much thicker and sits higher, so this
    does not match a clean Tailscale screen.
    """
    image = _gray(png)
    pixels, width = image.load(), image.size[0]
    hits = sum(1 for y in range(570, 590)
               if _dark_count(pixels, y, 100, min(width - 100, 1165), 32) > 800)
    return 3 <= hits <= 10


def waf_clean(png):
    """True when the connected card is showing and the error dialog is not.

    The card's top rule is about twenty rows near y=536. The Connected badge is
    the black block just under that rule. A dialog, the Library, or a page that
    has not painted yet fails this check.
    """
    if application_error_visible(png):
        return False
    image = _gray(png)
    pixels, width = image.load(), image.size[0]
    best = run = 0
    for y in range(520, 565):
        run = run + 1 if _dark_count(pixels, y, 60, width - 60) > 700 else 0
        best = max(best, run)
    if best < 12:
        return False
    # Interior of the Connected badge, above the letterforms.
    rows, left, right = range(608, 626), 120, 280
    dark = sum(_dark_count(pixels, y, left, right) for y in rows)
    return dark > len(rows) * (right - left) * 0.8


class Device(kindle_e2e.Device):
    """The Kindle under test, using this repository's kindle_xinput build."""

    def __init__(self, host=None):
        super().__init__("tailscale", host=host, input_binary=str(XINPUT_BINARY))

    def foreground(self, timeout=50):
        """Launch from the Library and require a clean connection screen."""
        self.open()
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            image = self.screenshot()
            if application_error_visible(image):
                raise RuntimeError("Application Error dialog during Library launch")
            if waf_clean(image):
                return image
            time.sleep(1)
        raise TimeoutError("Tailscale WAF did not reach the foreground")


class KindlePage(kindle_e2e.Page):
    """The physical WAF, captured as storyboard frames."""

    def __init__(self, device, directory=FRAMES):
        super().__init__(device)
        self.directory = Path(directory)

    def screenshot(self, label, caption, settle=2.5, **extra):
        """Save a PNG and return its storyboard entry.

        Refuses any screen that is not the connected WAF.
        """
        time.sleep(settle)
        png = self.device.screenshot()
        filename = label + ".png"
        if not waf_clean(png):
            debug = self.directory.parent / "debug"
            debug.mkdir(parents=True, exist_ok=True)
            (debug / filename).write_bytes(png)
            raise RuntimeError("refusing {} because the Tailscale screen is not showing; see {}"
                               .format(label, debug / filename))
        self.directory.mkdir(parents=True, exist_ok=True)
        (self.directory / filename).write_bytes(png)
        frame = {"label": label, "file": filename, "caption": caption, "dwell_ms": 1000}
        frame.update(extra)
        return frame


class KindleE2E:
    """A live session. Restores the foreground app and sleep setting on exit.

    It never taps Start or Stop: Stop drops the tailnet SSH session that drives
    the device.
    """

    def __init__(self):
        self.device = Device()
        self.page = KindlePage(self.device)
        self.fixture = kindle_e2e.KindleFixture(self.device)

    def __enter__(self):
        self.fixture.__enter__()
        return self

    def __exit__(self, *exc):
        return self.fixture.__exit__(*exc)
