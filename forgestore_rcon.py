#!/usr/bin/env python3
"""
ForgeStore RCON Adapter v1.0.0
Universal adapter for games using Source RCON protocol.
Compatible with: ARK, Conan Exiles, 7 Days to Die, Valheim, Space Engineers, etc.

Usage:
    pip install requests mcrcon
    python forgestore_rcon.py --secret KEY --rcon-host HOST --rcon-port PORT --rcon-password PASS

Or with a .env file:
    FORGESTORE_SECRET=xxx RCON_HOST=xxx RCON_PORT=27020 RCON_PASSWORD=xxx python forgestore_rcon.py
"""

import argparse
import json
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

# ── API ─────────────────────────────────────────────────────────
def poll_queue(cfg):
    try:
        r = requests.get(
            f"{cfg.url}/api/plugin/queue",
            params={"secret": cfg.secret},
            timeout=10,
            headers={"User-Agent": "ForgeStore-RCON/1.0.0"}
        )
        if r.status_code != 200:
            log.warning(f"API returned {r.status_code}")
            return []
        return r.json()
    except Exception as e:
        log.warning(f"Poll error: {e}")
        return []

def mark_done(cfg, cmd_id):
    try:
        requests.delete(
            f"{cfg.url}/api/plugin/queue",
            json={"id": cmd_id, "secret": cfg.secret},
            timeout=5,
            headers={"Content-Type": "application/json"}
        )
    except Exception as e:
        log.warning(f"markDone error: {e}")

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
def run(cfg):
    if not cfg.secret:
        log.error("No secret key! Set --secret or FORGESTORE_SECRET env var")
        sys.exit(1)

    log.info(f"ForgeStore RCON Adapter started")
    log.info(f"API: {cfg.url} | RCON: {cfg.rcon_host}:{cfg.rcon_port} | Interval: {cfg.interval}s")

    running = True
    def stop(sig, frame):
        nonlocal running
        log.info("Stopping...")
        running = False
    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)

    while running:
        commands = poll_queue(cfg)
        if commands:
            log.info(f"Executing {len(commands)} command(s)")
            for cmd in commands:
                command = cmd.get("command", "")
                player  = cmd.get("player", "")
                uuid    = cmd.get("uuid", "")
                amount  = cmd.get("amount", "")
                cmd_id  = cmd.get("id", 0)

                # Replace variables
                command = command.replace("{player}", player)\
                                 .replace("{name}",   player)\
                                 .replace("{uuid}",   uuid)\
                                 .replace("{amount}", amount)

                if send_rcon(cfg, command):
                    mark_done(cfg, cmd_id)

        time.sleep(cfg.interval)

if __name__ == "__main__":
    run(get_config())
