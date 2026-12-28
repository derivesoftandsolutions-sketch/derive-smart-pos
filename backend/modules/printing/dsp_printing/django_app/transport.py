"""Sending bytes to the printer. Four ways, like the old POS but without shell strings:
usb      write straight to the printer's device file (/dev/usb/lp0)
cups     hand the job to the system print queue as raw data (`lp -d NAME -o raw`)
network  a printer with an Ethernet or Wi-Fi port, raw on port 9100
auto     the first USB printer found, else the CUPS queue named in the settings
Windows (print spooler) is added later with the desktop app."""
import glob
import os
import re
import shutil
import socket
import subprocess
import tempfile
from pathlib import Path

USB_PATTERN = re.compile(r"^/dev/(usb/lp|usblp)\d+$")
QUEUE_PATTERN = re.compile(r"^[A-Za-z0-9._-]{1,100}$")
HOST_PATTERN = re.compile(r"^[A-Za-z0-9.-]{1,100}$")
TIMEOUT = 8


class PrintError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code, self.message = code, message


def usb_devices() -> list[str]:
    return sorted(glob.glob("/dev/usb/lp*") + glob.glob("/dev/usblp*"))


def cups_printers() -> list[str]:
    """Names of the print queues the system knows. Empty when CUPS is not installed."""
    if not shutil.which("lpstat"):
        return []
    try:
        out = subprocess.run(["lpstat", "-e"], capture_output=True, text=True, timeout=4, check=False).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    return [line.strip() for line in out.splitlines() if QUEUE_PATTERN.match(line.strip())]


def _write_device(path: str, data: bytes) -> None:
    try:
        with open(path, "wb", buffering=0) as dev:
            dev.write(data)
    except PermissionError:
        raise PrintError("NO_PERMISSION", f"This computer does not let the app use {path}. Run: sudo chmod 666 {path}  (or add your user to the 'lp' group and sign in again).") from None
    except FileNotFoundError:
        raise PrintError("NO_PRINTER", f"No printer found at {path}. Check the USB cable and that the printer is on.") from None
    except OSError as exc:
        raise PrintError("PRINT_FAILED", f"Could not write to {path}: {exc.strerror or exc}") from None


def _send_cups(name: str, data: bytes) -> None:
    if not shutil.which("lp"):
        raise PrintError("NO_CUPS", "The system print service (CUPS) is not installed on this computer.")
    with tempfile.NamedTemporaryFile(suffix=".bin") as tmp:
        tmp.write(data)
        tmp.flush()
        try:
            r = subprocess.run(["lp", "-d", name, "-o", "raw", tmp.name], capture_output=True, text=True, timeout=TIMEOUT, check=False)
        except (OSError, subprocess.SubprocessError) as exc:
            raise PrintError("PRINT_FAILED", f"The print service did not answer: {exc}") from None
    if r.returncode != 0:
        raise PrintError("PRINT_FAILED", f"The print queue '{name}' refused the job: {(r.stderr or r.stdout).strip()[:200] or 'unknown error'}")


def _send_network(host: str, port: int, data: bytes) -> None:
    try:
        with socket.create_connection((host, port), timeout=TIMEOUT) as s:
            s.sendall(data)
    except OSError as exc:
        raise PrintError("PRINT_FAILED", f"Could not reach the printer at {host}:{port} ({exc.strerror or exc}).") from None


def send(settings: dict, data: bytes) -> str:
    """Send `data` the way the settings say. Returns a short line for the person ("USB printer /dev/usb/lp0"). Raises PrintError."""
    kind = settings["transport"]
    if kind == "network":
        if not settings["net_host"]:
            raise PrintError("NOT_SET_UP", "Type the printer's address in Printer Settings.")
        _send_network(settings["net_host"], settings["net_port"], data)
        return f"network printer {settings['net_host']}"
    if kind == "cups":
        if not settings["cups_name"]:
            raise PrintError("NOT_SET_UP", "Choose the print queue in Printer Settings.")
        _send_cups(settings["cups_name"], data)
        return f"print queue {settings['cups_name']}"
    if kind == "usb" and settings["usb_path"]:
        _write_device(settings["usb_path"], data)
        return f"USB printer {settings['usb_path']}"
    # auto (or usb without a path): the first USB printer, else the CUPS queue from the settings
    found = usb_devices()
    if found:
        _write_device(found[0], data)
        return f"USB printer {found[0]}"
    if settings["cups_name"]:
        _send_cups(settings["cups_name"], data)
        return f"print queue {settings['cups_name']}"
    raise PrintError("NO_PRINTER", "No printer found. Connect the USB printer, or choose a print queue or network address in Printer Settings.")


# ---- finding the printer by itself ----
SYS_USB = Path("/sys/bus/usb/devices")
HEX4 = re.compile(r"^[0-9a-f]{4}$")


def _read(path: Path) -> str:
    try:
        return path.read_text().strip()
    except OSError:
        return ""


def usb_printers(root: Path = SYS_USB) -> list[dict]:
    """USB devices that call themselves a printer (interface class 7), from the system's own list. No driver or helper program is needed to ask."""
    found, seen = [], set()
    if not root.is_dir():
        return found
    for iface in sorted(root.glob("*:*")):
        if _read(iface / "bInterfaceClass") != "07":
            continue
        dev = root / iface.name.split(":")[0]
        vid, pid = _read(dev / "idVendor").lower(), _read(dev / "idProduct").lower()
        if not (HEX4.match(vid) and HEX4.match(pid)) or (vid, pid) in seen:
            continue
        seen.add((vid, pid))
        name = " ".join(x for x in (_read(dev / "manufacturer"), _read(dev / "product")) if x) or "USB printer"
        found.append({"vendor_id": vid, "product_id": pid, "name": name[:80]})
    return found


def detect(root: Path = SYS_USB) -> dict:
    """What is plugged in and whether this computer will let the app use it.
    ready | no_permission | no_driver (printer seen but the system made no device file for it) | none"""
    printers = usb_printers(root)
    files = usb_devices()
    if files:
        status = "ready" if any(os.access(f, os.W_OK) for f in files) else "no_permission"
    else:
        status = "no_driver" if printers else "none"
    return {"detected": printers, "status": status}


def linux_setup_script(root: Path = SYS_USB) -> str:
    """A small script the shop owner runs once (needs the computer's password): loads the USB printer module and lets the app use the printer."""
    rules = ['SUBSYSTEM=="usbmisc", KERNEL=="lp[0-9]*", MODE="0666"']
    rules += [f'SUBSYSTEM=="usb", ATTR{{idVendor}}=="{p["vendor_id"]}", ATTR{{idProduct}}=="{p["product_id"]}", MODE="0666"' for p in usb_printers(root)]
    body = "\n".join(rules)
    return f"""#!/bin/sh
# One-time receipt printer set-up. Run:  sudo sh printer-setup.sh
set -e
echo "Allowing the POS to use the USB receipt printer..."
cat > /etc/udev/rules.d/99-pos-printer.rules <<'RULES'
{body}
RULES
modprobe usblp 2>/dev/null || true
echo usblp > /etc/modules-load.d/pos-printer.conf 2>/dev/null || true
udevadm control --reload-rules
udevadm trigger
echo "Done. Unplug the printer, plug it in again, then press Print a test page."
"""
