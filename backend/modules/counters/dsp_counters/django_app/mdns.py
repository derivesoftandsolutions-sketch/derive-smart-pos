"""Gives this computer a name phones can type (derivepos.local) so links do not contain a network address that changes.

Uses the optional `zeroconf` package (multicast DNS, the same thing that makes printers and Macs find each other). It follows the computer's address: when the network
changes (a new Wi-Fi, a hotspot) it announces the new address, so the same link keeps working. Without the package the shop simply keeps using addresses."""
import logging
import socket
import threading

log = logging.getLogger("dsp_counters")
_state = {"running": False, "name": "", "ips": [], "error": ""}
_lock = threading.Lock()
_zc = None
_info = None


def status() -> dict:
    with _lock:
        s = dict(_state)
    return {"running": s["running"], "name": s["name"] + ".local" if s["name"] else "", "error": s["error"]}


def _stop() -> None:
    global _zc, _info
    try:
        if _zc is not None and _info is not None:
            _zc.unregister_service(_info)
    except Exception:
        log.exception("could not withdraw the name")
    _info = None
    _state.update(running=False, name="", ips=[])


def apply(enabled: bool, name: str, ips: list[str], port: int, factory=None) -> None:
    """Make the announcement match what is wanted: nothing, or `name`.local pointing at `ips`. Safe to call again and again; only a change does any work.
    `factory` gives (Zeroconf(), ServiceInfo) classes; tests pass fakes."""
    global _zc, _info
    with _lock:
        if not enabled or not ips:
            if _state["running"]:
                _stop()
            _state["error"] = "" if not enabled else "No network address found yet."
            return
        if _state["running"] and _state["name"] == name and _state["ips"] == ips:
            return
        try:
            if factory is None:
                from zeroconf import ServiceInfo, Zeroconf
            else:
                Zeroconf, ServiceInfo = factory
        except ImportError:
            _state["error"] = "Not installed. Run: pip install zeroconf"
            return
        try:
            if _state["running"]:
                _stop()
            if _zc is None:
                _zc = Zeroconf()
            _info = ServiceInfo("_http._tcp.local.", f"{name}._http._tcp.local.", addresses=[socket.inet_aton(ip) for ip in ips], port=port,
                                server=f"{name}.local.", properties={"app": "derive-pos"})
            _zc.register_service(_info)
            _state.update(running=True, name=name, ips=list(ips), error="")
            log.info("announced %s.local at %s", name, ips)
        except Exception as exc:   # a network without multicast, a name already taken ...
            log.warning("could not announce the name: %s", exc)
            _stop()
            _state["error"] = f"Could not start: {exc}"[:160]


def _loop(stop: threading.Event, port: int, every: int) -> None:
    from . import service
    from .models import Setting
    while not stop.wait(every):
        try:
            m = dict(Setting.objects.values_list("key", "value"))
            apply(m.get("use_name") == "1", m.get("host_name", "derivepos"), service.network_addresses(), port)
        except Exception:
            log.exception("name announcement check failed")


def start(port: int, every: int = 20) -> threading.Event:
    """Begin following the settings and the network in the background. Returns an event that stops it."""
    stop = threading.Event()
    threading.Thread(target=_loop, args=(stop, port, every), name="dsp-counters-name", daemon=True).start()
    return stop
