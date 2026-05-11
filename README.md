# ForgeStore — RCON Adapter

Universal Python adapter for any game using the Source RCON protocol.

## Compatible Games
- ARK: Survival Evolved / Ascended
- Conan Exiles
- 7 Days to Die
- Valheim (with RCON mod)
- Space Engineers
- And any Source RCON compatible game

## Installation
```bash
pip install requests mcrcon
python forgestore_rcon.py \
    --secret YOUR_KEY \
    --rcon-host YOUR_SERVER_IP \
    --rcon-port 27020 \
    --rcon-password YOUR_RCON_PASS
```

## Environment Variables
```env
FORGESTORE_SECRET=your-secret-key
FORGESTORE_URL=https://forgestore.net
RCON_HOST=localhost
RCON_PORT=27020
RCON_PASSWORD=your-rcon-password
POLL_INTERVAL=30
```

## Run as Service (Linux)
```ini
[Unit]
Description=ForgeStore RCON Adapter

[Service]
ExecStart=/usr/bin/python3 /opt/forgestore/forgestore_rcon.py
EnvironmentFile=/opt/forgestore/.env
Restart=always

[Install]
WantedBy=multi-user.target
```
