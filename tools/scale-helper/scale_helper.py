#!/usr/bin/env python3
"""Derive POS scale helper.

Run this on the PC the weighing scale is plugged into. It reads the scale's COM port (USB or RS-232) and sends every line to the POS server,
so a tablet or phone on the same Wi-Fi can use the scale too.

    pip install pyserial
    python scale_helper.py --list                                  # shows the COM ports
    python scale_helper.py --server http://127.0.0.1:8001 --token <token> --port COM3
    python scale_helper.py --server http://127.0.0.1:8001 --token <token> --simulate    # a pretend scale, to try everything without hardware

The port settings (baud rate and so on) come from the POS: Store Settings -> Scale. The token is made there too.
Only the Python standard library is needed, except pyserial for a real port.
"""
import argparse
import json
import random
import re
import sys
import time
import urllib.error
import urllib.request

PARITY = {"none": "N", "even": "E", "odd": "O"}


def unescape(text: str) -> str:
    """W\\r\\n typed in the settings box -> the real characters."""
    return re.sub(r"\\(x[0-9a-fA-F]{2}|r|n|t|\\)", lambda m: {"r": "\r", "n": "\n", "t": "\t", "\\": "\\"}.get(m.group(1)) or chr(int(m.group(1)[1:], 16)), text)


class LineSplitter:
    """Bytes in, whole lines out. A line ends with CR, LF or ETX (0x03); a scale that never ends its lines is flushed when the buffer grows."""

    def __init__(self):
        self.buf = ""

    def feed(self, data: bytes) -> list[str]:
        self.buf += data.decode("latin1")
        parts = re.split(r"[\r\n\x03]+", self.buf)
        self.buf = parts.pop()
        out = [p for p in parts if p.strip()]
        if len(self.buf) > 200:
            out.append(self.buf)
            self.buf = ""
        return out


class Server:
    def __init__(self, base: str, token: str):
        self.base, self.token = base.rstrip("/"), token

    def _call(self, method: str, path: str, body=None):
        req = urllib.request.Request(self.base + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                     headers={"Content-Type": "application/json", "X-Scale-Token": self.token, "X-DSP-Client": "web"})
        with urllib.request.urlopen(req, timeout=5) as r:
            return json.loads(r.read() or b"{}")

    def config(self) -> dict:
        return self._call("GET", "/api/scales/helper-config/")

    def send(self, lines: list[str], port: str):
        return self._call("POST", "/api/scales/live/", {"lines": lines, "port": port})


def run(server: Server, lines_source, port_name: str, interval: float = 0.2, log=print):
    """Collect lines from `lines_source()` (a function returning new lines) and send them in small batches. Returns only when interrupted."""
    pending: list[str] = []
    last = time.monotonic()
    warned = False
    while True:
        pending += lines_source()
        now = time.monotonic()
        if pending and now - last >= interval:
            try:
                server.send(pending[-50:], port_name)
                pending, last, warned = [], now, False
            except urllib.error.HTTPError as e:
                log(f"The POS refused the lines ({e.code}). {'Make a new token in Store Settings -> Scale.' if e.code == 401 else ''}")
                pending = []
                time.sleep(2)
            except (urllib.error.URLError, OSError):
                if not warned:
                    log("Cannot reach the POS server. Will keep trying.")
                    warned = True
                pending = pending[-50:]
                time.sleep(1)
        time.sleep(0.05)


def serial_source(port: str, cfg: dict):
    import serial  # pyserial
    ser = serial.Serial(port, baudrate=cfg["baud"], bytesize=cfg["data_bits"], parity=PARITY.get(cfg["parity"], "N"), stopbits=cfg["stop_bits"],
                        rtscts=cfg["flow"] == "hardware", timeout=0)
    splitter, cmd, every, last = LineSplitter(), unescape(cfg.get("poll_command", "")).encode("latin1"), cfg.get("poll_ms", 300) / 1000, 0.0

    def read() -> list[str]:
        nonlocal last
        if cmd and time.monotonic() - last >= every:
            ser.write(cmd)
            last = time.monotonic()
        return splitter.feed(ser.read(512))
    return read


def simulated_source():
    """A pretend scale: the weight steps up now and then, like items being added to the pan."""
    state = {"g": 0, "changed": 0.0, "next": time.monotonic() + 3, "last": 0.0}

    def read() -> list[str]:
        now = time.monotonic()
        if now >= state["next"]:
            state["g"] = 0 if state["g"] > 4000 else state["g"] + random.choice([250, 500, 1000])
            state["changed"], state["next"] = now, now + random.uniform(6, 10)
        if now - state["last"] < 0.25:
            return []
        state["last"] = now
        steady = now - state["changed"] > 0.7
        g = state["g"] if steady else max(0, state["g"] + random.randint(-30, 30))
        return [f"{'ST' if steady else 'US'},GS,{g // 1000}.{g % 1000:03d} kg".replace("GS,", "GS,  ")]
    return read


def main() -> int:
    ap = argparse.ArgumentParser(description="Send a weighing scale's readings to Derive POS.")
    ap.add_argument("--server", default="http://127.0.0.1:8001", help="the POS server (default %(default)s)")
    ap.add_argument("--token", help="made in Store Settings -> Scale")
    ap.add_argument("--port", help="COM port, like COM3 or /dev/ttyUSB0")
    ap.add_argument("--list", action="store_true", help="show the COM ports and stop")
    ap.add_argument("--simulate", action="store_true", help="send a pretend scale (no hardware)")
    a = ap.parse_args()
    if a.list:
        try:
            from serial.tools import list_ports
        except ImportError:
            print("Install pyserial first:  pip install pyserial")
            return 1
        for p in list_ports.comports():
            print(f"{p.device}\t{p.description}")
        return 0
    if not a.token:
        print("A token is needed: make one in Store Settings -> Scale, then pass --token.")
        return 1
    server = Server(a.server, a.token)
    try:
        cfg = server.config()
    except urllib.error.HTTPError as e:
        print("The POS did not accept the token." if e.code == 401 else f"The POS answered {e.code}.")
        return 1
    except (urllib.error.URLError, OSError):
        print(f"Cannot reach {a.server}. Is the POS server running?")
        return 1
    if a.simulate:
        source, name = simulated_source(), "simulator"
    else:
        if not a.port:
            print("Say which port: --port COM3 (use --list to see them), or try --simulate.")
            return 1
        try:
            source, name = serial_source(a.port, cfg), a.port
        except ImportError:
            print("Install pyserial first:  pip install pyserial")
            return 1
        except Exception as e:  # port busy, not found
            print(f"Could not open {a.port}: {e}")
            return 1
    print(f"Sending {name} to {a.server}. Press Ctrl+C to stop.")
    try:
        run(server, source, name)
    except KeyboardInterrupt:
        print("Stopped.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
