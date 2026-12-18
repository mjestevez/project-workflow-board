"""Authenticated Web Push for the HTTPS portal, independent of browser event streams."""
from contextlib import closing
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import threading
import time

# Only browser delivery services. No user-supplied hosts, ports, credentials or redirects.
ENDPOINT = re.compile(
    r"https://(?:fcm\.googleapis\.com|(?:[a-z0-9-]+\.)*push\.apple\.com|"
    r"updates\.push\.services\.mozilla\.com|[a-z0-9.-]+\.notify\.windows\.com)/[!-~]{1,2048}")
SENDER = Path(__file__).with_name("web-push.mjs")


def subscription(value):
    keys = value.get("keys") if isinstance(value, dict) else None
    if not isinstance(keys, dict):
        raise ValueError
    endpoint, point, auth = value.get("endpoint"), keys.get("p256dh"), keys.get("auth")
    if not (isinstance(endpoint, str) and ENDPOINT.fullmatch(endpoint)
            and isinstance(point, str) and re.fullmatch(r"B[A-Za-z0-9_-]{86}", point)
            and isinstance(auth, str) and re.fullmatch(r"[A-Za-z0-9_-]{22}", auth)):
        raise ValueError
    return {"endpoint": endpoint, "keys": {"p256dh": point, "auth": auth}}


def attention(project, cards):
    result = {}
    for card in cards:
        status = card["status"]
        if card.get("queue_position"):
            continue
        if status == "approval":
            reason = "Aprobación pendiente"
        elif status == "blocked":
            reason = "Permiso pendiente" if card.get("command") else "Respuesta pendiente"
        elif status == "error":
            reason = "Error en la tarea"
        elif status == "paused" and not card.get("paused_by_user") and not card.get("paused_until"):
            reason = "Tarea en pausa"
        else:
            continue
        # A new question on the same card matters, a clock tick or a feed update does not.
        signature = [reason, card.get("stage"), card.get("transition_at"), card.get("detail"),
                     card.get("command"), card.get("options")]
        digest = hashlib.sha256(json.dumps(signature, sort_keys=True).encode()).hexdigest()
        ident = card["id"]
        result[ident] = (digest, dict(project=project, id=ident, title=(card.get("title") or ident)[:120], reason=reason))
    return result


def node(payload):
    output = subprocess.run(["node", str(SENDER)], input=json.dumps(payload), text=True, capture_output=True,
                            timeout=16, check=True, env={"PATH": os.environ["PATH"]})
    return json.loads(output.stdout)


class Notifications:
    def __init__(self, sessions, subject):
        self.sessions = sessions
        self.subject = subject
        self.stamps = {}
        with closing(sqlite3.connect(sessions.path)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS vapid (id INTEGER PRIMARY KEY, identity TEXT)")
            db.execute("CREATE TABLE IF NOT EXISTS devices (endpoint TEXT PRIMARY KEY, session BLOB, data TEXT)")
            db.execute("CREATE TABLE IF NOT EXISTS alerts (project TEXT PRIMARY KEY, seen TEXT)")

    def identity(self):
        with closing(sqlite3.connect(self.sessions.path)) as db, db:
            row = db.execute("SELECT identity FROM vapid WHERE id=1").fetchone()
            if not row:
                db.execute("INSERT OR IGNORE INTO vapid VALUES (1, ?)", (json.dumps(node({"generate": True})),))
                row = db.execute("SELECT identity FROM vapid WHERE id=1").fetchone()
            return json.loads(row[0])

    def configure(self, token, action, value):
        device = subscription(value)
        endpoint = device["endpoint"]
        session = self.sessions.digest(token)
        with closing(sqlite3.connect(self.sessions.path)) as db, db:
            if action == "subscribe":
                db.execute("REPLACE INTO devices VALUES (?, ?, ?)", (endpoint, session, json.dumps(device)))
            elif action == "unsubscribe":
                db.execute("DELETE FROM devices WHERE endpoint=? AND session=?", (endpoint, session))
            elif action not in ("status", "test"):
                raise ValueError
            active = db.execute("SELECT 1 FROM devices WHERE endpoint=? AND session=? AND data=?",
                                (endpoint, session, json.dumps(device))).fetchone() is not None
        if action == "test":
            if not active:
                raise ValueError
            message = dict(project="", id="", title="Los avisos están activos en este dispositivo.", reason="Workflow Board")
            return {"sent": self.deliver([device], message)}
        return {"active": active}

    def devices(self):
        with closing(sqlite3.connect(self.sessions.path)) as db, db:
            db.execute("DELETE FROM devices WHERE session NOT IN (SELECT digest FROM sessions WHERE expires>?)",
                       (self.sessions.clock(),))
            return [json.loads(row[0]) for row in db.execute("SELECT data FROM devices")]

    def deliver(self, devices, message):
        jobs = [dict(subscription=device, message=message) for device in devices]
        results = node(dict(identity=self.identity(), subject=self.subject, jobs=jobs))
        with closing(sqlite3.connect(self.sessions.path)) as db, db:
            for device, status in zip(devices, results):
                if status in (404, 410):
                    db.execute("DELETE FROM devices WHERE data=?", (json.dumps(device),))
                elif not 200 <= status < 300:
                    print(f"Web Push: error de entrega ({status})", file=sys.stderr, flush=True)
        return all(200 <= status < 300 for status in results)

    def check(self, name, info, devices):
        folder = Path(info["root"]) / ".git/project-workflow-board"
        # StateStore atomically replaces snapshots. Avoid rebuilding every board on a timer.
        stamp = (info["port"], folder.stat().st_mtime_ns)
        if self.stamps.get(name) == stamp:
            return
        with closing(http.client.HTTPConnection("127.0.0.1", info["port"], timeout=10)) as conn:
            conn.request("GET", "/api/state", headers={"X-Board-Token": info["token"]})
            response = conn.getresponse()
            if response.status != 200:
                return
            current = attention(name, json.load(response)["features"])
        scope = name + "/" + info.get("base", "")
        with closing(sqlite3.connect(self.sessions.path)) as db, db:
            row = db.execute("SELECT seen FROM alerts WHERE project=?", (scope,)).fetchone()
            previous = json.loads(row[0]) if row else {}
            seen = {key: value[0] for key, value in current.items()}
            if seen != previous:
                db.execute("REPLACE INTO alerts VALUES (?, ?)", (scope, json.dumps(seen)))
        self.stamps[name] = stamp
        for key, (digest, message) in current.items():
            if previous.get(key) != digest:
                self.deliver(devices, message)

    def run(self, catalog):
        while True:
            time.sleep(4)
            try:
                devices = self.devices()
                if not devices:
                    continue
                for name, _ in catalog.projects():
                    try:
                        info = catalog.active(name)
                        if info:
                            self.check(name, info, devices)
                    except (OSError, ValueError, http.client.HTTPException, subprocess.SubprocessError):
                        self.stamps.pop(name, None)
            except Exception as error:
                # The portal must remain usable even if a delivery service is unavailable.
                print(f"Web Push: {type(error).__name__}", file=sys.stderr, flush=True)

    def start(self, catalog):
        threading.Thread(target=self.run, args=(catalog,), daemon=True).start()
