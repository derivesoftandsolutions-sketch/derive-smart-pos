"""The helper program's own logic (line splitting, command escapes) and a full round trip to the server code."""
import importlib.util
import json
import pathlib

from django.test import SimpleTestCase, TestCase, override_settings

PATH = pathlib.Path(__file__).resolve().parents[5] / "tools" / "scale-helper" / "scale_helper.py"
spec = importlib.util.spec_from_file_location("scale_helper", PATH)
helper = importlib.util.module_from_spec(spec)
spec.loader.exec_module(helper)


class SplitterTests(SimpleTestCase):
    def test_lines_end_on_cr_lf_or_etx_and_partial_lines_wait(self):
        s = helper.LineSplitter()
        self.assertEqual(s.feed(b"ST,GS,  1.2"), [])
        self.assertEqual(s.feed(b"50 kg\r\nST,GS,  1.300 kg\x03US"), ["ST,GS,  1.250 kg", "ST,GS,  1.300 kg"])
        self.assertEqual(s.feed(b",GS,  0.0 kg\r"), ["US,GS,  0.0 kg"])

    def test_a_scale_that_never_ends_lines_is_flushed(self):
        s = helper.LineSplitter()
        self.assertEqual(len(s.feed(b"1" * 250)), 1)

    def test_command_escapes(self):
        self.assertEqual(helper.unescape("W\\r\\n"), "W\r\n")
        self.assertEqual(helper.unescape("\\x05"), "\x05")

    def test_the_pretend_scale_sends_lines_a_browser_understands(self):
        import time
        src = helper.simulated_source()
        time.sleep(0.3)
        line = src()[0]
        self.assertRegex(line, r"^(ST|US),GS,\s+\d+\.\d{3} kg$")


@override_settings(ROOT_URLCONF="dsp_scales.tests.urls", SCALES_AUDIT_SINK="")
class RoundTripTests(TestCase):
    def test_what_the_helper_sends_is_what_a_screen_reads(self):
        token = self.client.post("/api/scales/helper-token/").json()["token"]

        class Fake(helper.Server):                     # the helper's own request code, pointed at the test client
            def _call(self, method, path, body=None):
                r = getattr(self_.client, method.lower())(path, **({"data": json.dumps(body), "content_type": "application/json"} if body is not None else {}), HTTP_X_SCALE_TOKEN=self.token)
                return r.json()
        self_ = self
        server = Fake("http://x", token)
        self.assertEqual(server.config()["baud"], 9600)
        self.assertEqual(server.send(["ST,GS,  2.500 kg"], "COM3")["kept"], 1)
        self.assertEqual(self.client.get("/api/scales/live/").json()["lines"][0]["text"], "ST,GS,  2.500 kg")
