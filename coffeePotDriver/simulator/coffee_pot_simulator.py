#!/usr/bin/env python3
"""
Fake coffee pot field bus for the Niagara Developer Series.

Run it, leave the window open, and point the coffee pot driver at
http://localhost:8787. No pip packages: Python 3.7+ standard library only.

  python coffee_pot_simulator.py
  python coffee_pot_simulator.py --teapot-pot trainersDesk

Three pots share this one process. The driver uses pot id to tell them apart.
Values move on their own so a station poll has something to show.

Rates at the top of this file are sped up on purpose. A real pot does not
drop a degree every couple of seconds. Change the constants if you want the
camera to see slower motion.
"""

from __future__ import annotations

import argparse
import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# Keep this matched with BCoffeePotDevice.DEFAULT_PORT in the driver.
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8787

# How fast the numbers move. See the file comment above.
FULL_CUPS = 10.0
BREW_SECONDS = 45.0
ROOM_TEMP_F = 72.0
BREW_TEMP_F = 200.0
# Fraction of the remaining temperature gap closed each second.
BREW_TEMP_FRACTION = 0.15
# Idle pots ease toward room temperature or the warmer setpoint. Slow enough
# that the three pots still look different after a few minutes of setup,
# fast enough that a refreshed page shows the number move.
IDLE_TEMP_FRACTION = 0.008
# About one cup every three minutes. A two-second page refresh shows it.
DRAIN_CUPS_PER_SECOND = 0.005
DEFAULT_WARMER_F = 175.0
DEFAULT_STALE_MINUTES = 30.0
MIN_SETPOINT_F = 60.0
MAX_SETPOINT_F = 210.0

POTS = (
    # id, display name, temp F, cups, minutes since last brew, warmer on
    ("breakRoom", "Break Room", 185.0, 8.0, 4.0, True),
    ("engineering", "Engineering", 150.0, 4.0, 40.0, False),
    ("trainersDesk", "Trainer's Desk", 96.0, 1.0, 180.0, False),
)


def approach(current, target, fraction, dt):
    """Move current toward target. fraction is the share of the gap closed in one second."""
    if dt <= 0:
        return current
    # Cap the step so a long pause (a laptop sleep) cannot fling the value past the target.
    step = min(1.0, fraction * dt)
    return current + (target - current) * step


class Pot:
    def __init__(self, pot_id, name, temperature_f, level_cups, minutes_old, warmer_on):
        self.pot_id = pot_id
        self.name = name
        self.temperature_f = float(temperature_f)
        self.level_cups = float(level_cups)
        self.brewing = False
        self.warmer_on = bool(warmer_on)
        self.warmer_setpoint_f = DEFAULT_WARMER_F
        self.last_brew = time.time() - (minutes_old * 60.0)

    def minutes_since_last_brew(self):
        return max(0.0, (time.time() - self.last_brew) / 60.0)

    def stale(self, stale_minutes):
        return self.minutes_since_last_brew() >= stale_minutes

    def tick(self, dt):
        if self.brewing:
            self.level_cups += (FULL_CUPS / BREW_SECONDS) * dt
            self.temperature_f = approach(
                self.temperature_f, BREW_TEMP_F, BREW_TEMP_FRACTION, dt
            )
            if self.level_cups >= FULL_CUPS:
                self.level_cups = FULL_CUPS
                self.brewing = False
                self.last_brew = time.time()
        else:
            self.level_cups -= DRAIN_CUPS_PER_SECOND * dt
            if self.level_cups < 0:
                self.level_cups = 0.0
            target = self.warmer_setpoint_f if self.warmer_on else ROOM_TEMP_F
            self.temperature_f = approach(
                self.temperature_f, target, IDLE_TEMP_FRACTION, dt
            )

    def to_dict(self, stale_minutes, teapot):
        return {
            "id": self.pot_id,
            "name": self.name,
            "temperatureF": round(self.temperature_f, 1),
            "levelCups": round(self.level_cups, 2),
            "brewing": self.brewing,
            "minutesSinceLastBrew": round(self.minutes_since_last_brew(), 1),
            "stale": self.stale(stale_minutes),
            "warmerOn": self.warmer_on,
            "warmerSetpointF": round(self.warmer_setpoint_f, 1),
            "teapot": teapot,
        }


class Simulator:
    def __init__(self, stale_minutes, teapot_pot):
        self.stale_minutes = stale_minutes
        self.teapot_pot = teapot_pot
        self.lock = threading.Lock()
        self.pots = {}
        for pot_id, name, temp, cups, minutes_old, warmer_on in POTS:
            self.pots[pot_id] = Pot(pot_id, name, temp, cups, minutes_old, warmer_on)
        self._stop = False
        self._thread = threading.Thread(target=self._loop, name="pot-tick", daemon=True)
        self._thread.start()

    def _loop(self):
        last = time.monotonic()
        while not self._stop:
            time.sleep(0.25)
            now = time.monotonic()
            dt = now - last
            last = now
            with self.lock:
                for pot in self.pots.values():
                    pot.tick(dt)

    def stop(self):
        self._stop = True

    def snapshot_all(self):
        with self.lock:
            return [
                pot.to_dict(self.stale_minutes, pot.pot_id == self.teapot_pot)
                for pot in self.pots.values()
            ]

    def snapshot_one(self, pot_id):
        with self.lock:
            pot = self.pots.get(pot_id)
            if pot is None:
                return None
            return pot.to_dict(self.stale_minutes, pot.pot_id == self.teapot_pot)

    def is_teapot(self, pot_id):
        return pot_id == self.teapot_pot and pot_id in self.pots

    def start_brew(self, pot_id):
        with self.lock:
            pot = self.pots.get(pot_id)
            if pot is None:
                return None, "missing"
            if pot.level_cups >= FULL_CUPS - 0.05:
                body = pot.to_dict(self.stale_minutes, False)
                body["started"] = False
                body["reason"] = "Pot is already full."
                return body, "full"
            pot.brewing = True
            # A brew that just started is a fresh pot. Episode 5 can argue
            # about whether "stale" should clear at the start or at the end.
            pot.last_brew = time.time()
            body = pot.to_dict(self.stale_minutes, False)
            body["started"] = True
            return body, "started"

    def set_warmer(self, pot_id, payload):
        with self.lock:
            pot = self.pots.get(pot_id)
            if pot is None:
                return None, "missing"
            if "setpointF" in payload:
                try:
                    setpoint = float(payload["setpointF"])
                except (TypeError, ValueError):
                    return {"error": "setpointF must be a number."}, "bad"
                if setpoint < MIN_SETPOINT_F or setpoint > MAX_SETPOINT_F:
                    return {
                        "error": "setpointF must be between %d and %d."
                        % (int(MIN_SETPOINT_F), int(MAX_SETPOINT_F))
                    }, "bad"
                pot.warmer_setpoint_f = setpoint
                # Sending a setpoint means "hold the pot at this temperature".
                if "on" not in payload:
                    pot.warmer_on = True
            if "on" in payload:
                pot.warmer_on = bool(payload["on"])
            if "setpointF" not in payload and "on" not in payload:
                return {
                    "error": "Send setpointF, on, or both. Example: {\"setpointF\": 165}"
                }, "bad"
            body = pot.to_dict(self.stale_minutes, False)
            return body, "ok"


SIMULATOR = None  # set in main() before the server starts


class Handler(BaseHTTPRequestHandler):
    server_version = "CoffeePotSimulator/1.0"

    def log_message(self, fmt, *args):
        # The HTML page refreshes every two seconds. Skip successful GETs so
        # the window stays readable on video. POSTs and errors still print.
        if self.command == "GET" and args and str(args[1]).startswith("2"):
            return
        sys.stdout.write("%s %s\n" % (self.address_string(), fmt % args))
        sys.stdout.flush()

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/favicon.ico":
            self._send(204, b"", "text/plain")
            return
        if path == "/":
            self._send(200, render_page(SIMULATOR).encode("utf-8"), "text/html; charset=utf-8")
            return
        if path == "/health":
            body = {
                "ok": True,
                "service": "coffee-pot-simulator",
                "pots": len(POTS),
            }
            self._send_json(200, body)
            return
        if path == "/pots":
            self._send_json(200, {"pots": SIMULATOR.snapshot_all()})
            return
        pot_id = pot_id_from_path(path)
        if pot_id is not None and path == "/pots/" + pot_id:
            self._send_pot(pot_id)
            return
        self._send_json(404, {"error": "No such page. Try /, /health, or /pots."})

    def do_POST(self):
        path = self.path.split("?", 1)[0]
        pot_id, action = post_target(path)
        if pot_id is None:
            self._send_json(
                404,
                {"error": "POST to /pots/{id}/brew or /pots/{id}/warmer."},
            )
            return
        if SIMULATOR.is_teapot(pot_id):
            self._send_teapot(pot_id)
            return
        if pot_id not in SIMULATOR.pots:
            self._send_json(404, unknown_pot(pot_id))
            return

        payload, error = read_json_body(self)
        if error is not None:
            self._send_json(400, {"error": error})
            return

        if action == "brew":
            body, status = SIMULATOR.start_brew(pot_id)
            if status == "missing":
                self._send_json(404, unknown_pot(pot_id))
                return
            self._send_json(200, body)
            return

        body, status = SIMULATOR.set_warmer(pot_id, payload or {})
        if status == "missing":
            self._send_json(404, unknown_pot(pot_id))
            return
        if status == "bad":
            self._send_json(400, body)
            return
        self._send_json(200, body)

    def _send_pot(self, pot_id):
        if SIMULATOR.is_teapot(pot_id):
            self._send_teapot(pot_id)
            return
        body = SIMULATOR.snapshot_one(pot_id)
        if body is None:
            self._send_json(404, unknown_pot(pot_id))
            return
        self._send_json(200, body)

    def _send_teapot(self, pot_id):
        # RFC 2324. The reason phrase is part of the status line so a packet
        # capture on video shows "418 I'm a teapot", not just the number.
        body = {
            "error": "I'm a teapot",
            "rfc": 2324,
            "pot": pot_id,
        }
        raw = json.dumps(body).encode("utf-8")
        self.send_response(418, "I'm a teapot")
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(raw)

    def _send_json(self, code, body):
        raw = json.dumps(body).encode("utf-8")
        self._send(code, raw, "application/json; charset=utf-8")

    def _send(self, code, raw, content_type):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Connection", "close")
        self.end_headers()
        if raw:
            self.wfile.write(raw)


def pot_id_from_path(path):
    parts = [p for p in path.split("/") if p]
    if len(parts) >= 2 and parts[0] == "pots":
        return parts[1]
    return None


def post_target(path):
    parts = [p for p in path.split("/") if p]
    if len(parts) == 3 and parts[0] == "pots" and parts[2] in ("brew", "warmer"):
        return parts[1], parts[2]
    return None, None


def unknown_pot(pot_id):
    known = ", ".join(pot[0] for pot in POTS)
    return {"error": "Unknown pot '%s'. Known pots: %s." % (pot_id, known)}


def read_json_body(handler):
    length = int(handler.headers.get("Content-Length", "0") or "0")
    if length <= 0:
        return {}, None
    if length > 100000:
        return None, "Request body is too large."
    raw = handler.rfile.read(length)
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return None, "Body must be UTF-8 JSON."
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return None, "Body is not valid JSON."
    if data is None:
        return {}, None
    if not isinstance(data, dict):
        return None, "JSON body must be an object."
    return data, None


def render_page(simulator):
    pots = simulator.snapshot_all()
    cards = "\n".join(render_card(pot) for pot in pots)
    teapot_note = ""
    if simulator.teapot_pot:
        teapot_note = (
            "<p class='note'>Pot <strong>%s</strong> is answering "
            "HTTP 418 I'm a teapot. The driver should show fault on that "
            "device and ok on the others.</p>" % escape(simulator.teapot_pot)
        )
    return """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Coffee pot simulator</title>
<meta http-equiv="refresh" content="2">
<style>
  body { font-family: Georgia, "Times New Roman", serif; margin: 32px; background: #f6f1ea; color: #2b2118; }
  h1 { margin-bottom: 0; }
  .sub { color: #6b5344; margin-top: 6px; }
  .cards { display: flex; flex-wrap: wrap; gap: 16px; margin-top: 24px; }
  .card { background: #fffdf8; border: 1px solid #e0d2c3; border-radius: 12px; padding: 16px 18px; width: 260px; }
  .card h2 { margin: 0 0 8px; font-size: 22px; }
  .id { color: #8a7060; font-family: Consolas, monospace; font-size: 14px; }
  .temp { font-size: 42px; margin: 8px 0; }
  .row { margin: 4px 0; }
  .bad { color: #8d2d2d; font-weight: bold; }
  .ok { color: #2d6a3e; font-weight: bold; }
  .note { background: #fff3cd; border: 1px solid #e6d39a; padding: 10px 12px; border-radius: 8px; }
  a { color: #6b3e26; }
  footer { margin-top: 28px; color: #6b5344; font-size: 14px; }
</style>
</head>
<body>
<h1>Coffee pot simulator</h1>
<p class="sub">This page is what the driver is talking to. It refreshes every two seconds.</p>
%(teapot)s
<div class="cards">
%(cards)s
</div>
<footer>
  <p>JSON: <a href="/health">/health</a> &middot; <a href="/pots">/pots</a>
     &middot; <a href="/pots/breakRoom">/pots/breakRoom</a>
     &middot; <a href="/pots/engineering">/pots/engineering</a>
     &middot; <a href="/pots/trainersDesk">/pots/trainersDesk</a></p>
  <p>HTTP 418 is the joke status from RFC 2324 (Hyper Text Coffee Pot Control Protocol).
     Start with <span style="font-family: Consolas, monospace">--teapot-pot trainersDesk</span>
     when you want one device to fault.</p>
</footer>
</body>
</html>
""" % {"teapot": teapot_note, "cards": cards}


def render_card(pot):
    if pot["teapot"]:
        state = "<div class='bad'>HTTP 418 I'm a teapot</div>"
    elif pot["brewing"]:
        state = "<div class='ok'>Brewing</div>"
    else:
        state = "<div>Sitting</div>"
    stale = "<span class='bad'>stale</span>" if pot["stale"] else "<span class='ok'>fresh</span>"
    warmer = "on at %s F" % pot["warmerSetpointF"] if pot["warmerOn"] else "off"
    return """<div class="card">
  <h2>%s</h2>
  <div class="id">%s</div>
  %s
  <div class="temp">%s F</div>
  <div class="row">%s cups</div>
  <div class="row">%s minutes since last brew &middot; %s</div>
  <div class="row">Warmer %s</div>
</div>""" % (
        escape(pot["name"]),
        escape(pot["id"]),
        state,
        pot["temperatureF"],
        pot["levelCups"],
        pot["minutesSinceLastBrew"],
        stale,
        warmer,
    )


def escape(text):
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def parse_args(argv):
    parser = argparse.ArgumentParser(description="Fake coffee pot network for the Niagara driver series.")
    parser.add_argument("--host", default=DEFAULT_HOST, help="Bind address. Default 127.0.0.1 (this PC only).")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="TCP port. Default %d." % DEFAULT_PORT)
    parser.add_argument(
        "--stale-minutes",
        type=float,
        default=DEFAULT_STALE_MINUTES,
        help="Coffee is stale after this many minutes since the last brew. Default 30.",
    )
    parser.add_argument(
        "--teapot-pot",
        default="",
        help="Pot id that answers HTTP 418 I'm a teapot. Example: trainersDesk",
    )
    return parser.parse_args(argv)


def main(argv):
    global SIMULATOR
    args = parse_args(argv)
    if args.port < 1 or args.port > 65535:
        print("Port must be from 1 to 65535.")
        return 1
    teapot = args.teapot_pot.strip()
    known = [pot[0] for pot in POTS]
    if teapot and teapot not in known:
        print("Unknown --teapot-pot '%s'. Known pots: %s." % (teapot, ", ".join(known)))
        return 1

    SIMULATOR = Simulator(args.stale_minutes, teapot)
    try:
        server = ThreadingHTTPServer((args.host, args.port), Handler)
    except OSError as error:
        print("Could not listen on %s:%s." % (args.host, args.port))
        print(error)
        text = str(error).lower()
        if "address already in use" in text or "only one usage" in text or getattr(error, "winerror", None) == 10048:
            print("Port %s is already in use. Close the other simulator window, or run with --port %s." % (args.port, args.port + 1))
        return 1

    shown_host = "localhost" if args.host in ("127.0.0.1", "localhost") else args.host
    print("Coffee pot simulator")
    print("  Page:   http://%s:%s" % (shown_host, args.port))
    print("  Health: http://%s:%s/health" % (shown_host, args.port))
    print("  Pots:   http://%s:%s/pots" % (shown_host, args.port))
    if teapot:
        print("  Teapot: %s answers HTTP 418" % teapot)
    print("Press Ctrl+C to stop.")
    sys.stdout.flush()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        SIMULATOR.stop()
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
