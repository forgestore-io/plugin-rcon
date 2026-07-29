#!/usr/bin/env python3
"""
ForgeStore RCON Adapter v1.1.0
Universal adapter for games using Source RCON protocol.
Compatible with: ARK, Conan Exiles, 7 Days to Die, Valheim, Space Engineers, etc.

Usage:
    pip install requests mcrcon
    python forgestore_rcon.py --secret KEY --rcon-host HOST --rcon-port PORT --rcon-password PASS

Or with env vars:
    FORGESTORE_SECRET=xxx RCON_HOST=xxx RCON_PORT=27020 RCON_PASSWORD=xxx python forgestore_rcon.py

API contract (real):
    GET  /api/plugin/queue            -> {"meta":{"execute_offline":bool}, "players":[...]}
    GET  /api/plugin/queue/offline    -> {"commands":[{id,command,player:{name,uuid},conditions:{delay}}]}
    GET  /api/plugin/queue/online/{p} -> {"commands":[...]}
    DELETE /api/plugin/queue          -> {"ids":[...]} to acknowledge delivery
Auth: X-ForgeStore-Secret header.

Note: an RCON bridge cannot reliably know who is online, so "online" commands
for listed players are fetched and executed immediately as well — for RCON
games this is normally what you want (server-side commands work offline).
"""

import argparse
import os
import sys
import time
import signal
import logging

try:
    import requests
except ImportError:
    print("[ForgeStore] Missing: pip install requests")
    sys.exit(1)

try:
    from mcrcon import MCRcon
except ImportError:
    print("[ForgeStore] Missing: pip install mcrcon")
    sys.exit(1)

logging.basicConfig(
    level=logging.INFO,
    format="[ForgeStore] %(asctime)s %(levelname)s: %(message)s",
    datefmt="%H:%M:%S"
)
log = logging.getLogger("forgestore")

# ── Config ──────────────────────────────────────────────────────
def get_config():
    parser = argparse.ArgumentParser(description="ForgeStore RCON Adapter")
    parser.add_argument("--secret",        default=os.getenv("FORGESTORE_SECRET", ""))
    parser.add_argument("--url",           default=os.getenv("FORGESTORE_URL", "https://forgestore.net"))
    parser.add_argument("--rcon-host",     default=os.getenv("RCON_HOST", "localhost"))
    parser.add_argument("--rcon-port",     type=int, default=int(os.getenv("RCON_PORT", "27020")))
    parser.add_argument("--rcon-password", default=os.getenv("RCON_PASSWORD", ""))
    parser.add_argument("--interval",      type=int, default=int(os.getenv("POLL_INTERVAL", "30")))
    return parser.parse_args()

def headers(cfg):
    return {
        "X-ForgeStore-Secret": cfg.secret,
        "User-Agent": "ForgeStore-RCON/1.1.0",
        "Content-Type": "application/json",
    }

API = "/api/plugin"

# ── API ─────────────────────────────────────────────────────────
def api_get(cfg, path):
    try:
        r = requests.get(f"{cfg.url}{API}{path}", timeout=10, headers=headers(cfg))
        if r.status_code != 200:
            log.warning(f"API {path} returned {r.status_code}")
            return None
        return r.json()
    except Exception as e:
        log.warning(f"API error on {path}: {e}")
        return None

def mark_done(cfg, ids):
    if not ids:
        return
    try:
        requests.delete(
            f"{cfg.url}{API}/queue",
            json={"ids": ids},
            timeout=5,
            headers=headers(cfg),
        )
    except Exception as e:
        log.warning(f"markDone error: {e}")

def collect_commands(cfg):
    """Suit le vrai flux: /queue -> offline + online/{player}."""
    q = api_get(cfg, "/queue")
    if not isinstance(q, dict):
        return []

    commands = []
    meta = q.get("meta") or {}
    if meta.get("execute_offline"):
        off = api_get(cfg, "/queue/offline")
        if isinstance(off, dict):
            commands.extend(off.get("commands") or [])

    for p in (q.get("players") or []):
        name = (p or {}).get("name")
        if not name:
            continue
        on = api_get(cfg, f"/queue/online/{name}")
        if isinstance(on, dict):
            for c in (on.get("commands") or []):
                c.setdefault("player", {})
                c["player"].setdefault("name", name)
                commands.append(c)
    return commands

# ── RCON ────────────────────────────────────────────────────────
def send_rcon(cfg, command):
    try:
        with MCRcon(cfg.rcon_host, cfg.rcon_password, port=cfg.rcon_port) as rcon:
            response = rcon.command(command)
            log.info(f"RCON -> {command} | Response: {response[:80] if response else 'ok'}")
            return True
    except Exception as e:
        log.error(f"RCON error: {e}")
        return False

# ── Main loop ───────────────────────────────────────────────────
def main():
    cfg = get_config()
    if not cfg.secret:
        log.error("No secret key! Set --secret or FORGESTORE_SECRET env var")
        sys.exit(1)

    log.info("ForgeStore RCON Adapter v1.1.0 started")
    log.info(f"API: {cfg.url} | RCON: {cfg.rcon_host}:{cfg.rcon_port} | Interval: {cfg.interval}s")

    running = True
    def stop(sig, frame):
        nonlocal running
        log.info("Stopping...")
        running = False
    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)

    while running:
        commands = collect_commands(cfg)
        if commands:
            log.info(f"Executing {len(commands)} command(s)")
            done = []
            for cmd in commands:
                raw     = cmd.get("command", "")
                player  = (cmd.get("player") or {}).get("name", "") or ""
                uuid    = (cmd.get("player") or {}).get("uuid", "") or ""
                delay   = int((cmd.get("conditions") or {}).get("delay", 0) or 0)
                cmd_id  = int(cmd.get("id", 0) or 0)
                if not raw:
                    continue

                command = (raw.replace("{player}", player)
                              .replace("{name}",   player)
                              .replace("{uuid}",   uuid))

                if delay > 0:
                    time.sleep(min(delay, 30))
                if send_rcon(cfg, command) and cmd_id:
                    done.append(cmd_id)
            # On ne confirme QUE ce qui a réellement été livré: un échec RCON
            # reste en file et sera retenté au prochain poll.
            mark_done(cfg, done)

        for _ in range(cfg.interval):
            if not running:
                break
            time.sleep(1)

if __name__ == "__main__":
    main()