# Coffee pot simulator

A fake field bus for the coffee pot driver. Three pots, one process, Python 3 standard library only.

Start it from this folder:

```bat
python coffee_pot_simulator.py
```

Or double-click `start-simulator.bat`.

Defaults:

| | |
| --- | --- |
| Bind address | `127.0.0.1` (this PC only) |
| Port | `8787` |
| Stale after | 30 minutes since the last brew |
| Teapot | none |

Open [http://localhost:8787](http://localhost:8787) for a page that refreshes every two seconds. That is the view to put on camera next to Workbench.

Leave the window open. Closing it stops the pots, and the driver's devices go **down** on the next ping.

## Pots

| Pot id | Name | Starts as |
| --- | --- | --- |
| `breakRoom` | Break Room | Hot, mostly full, warmer on, brewed a few minutes ago |
| `engineering` | Engineering | Cooling, half empty, warmer off, old enough to be stale |
| `trainersDesk` | Trainer's Desk | Nearly room temperature, almost empty, stale |

The driver property **Pot Id** uses the id column, not the display name.

## What changes over time

Once a second, roughly:

- **Brewing** raises the level toward 10 cups over about 45 seconds, and pulls the temperature toward 200 F. Brewing stops when the pot is full. Starting a brew marks the coffee fresh.
- **Not brewing**, the level drops about one cup every three minutes until it is empty.
- **Warmer off**, the temperature moves toward room temperature (72 F). A pot that starts hot is still warm a few minutes later.
- **Warmer on**, the temperature moves toward the warmer setpoint (175 F until you change it).
- **Stale** is true when minutes since the last brew is at least `--stale-minutes` (default 30).

The rates are sped up so a lesson can see them move. The constants are at the top of `coffee_pot_simulator.py`.

## Options

```bat
python coffee_pot_simulator.py --port 8788
python coffee_pot_simulator.py --stale-minutes 1
python coffee_pot_simulator.py --teapot-pot trainersDesk
python coffee_pot_simulator.py --host 0.0.0.0
```

`--host 0.0.0.0` is only for a station on another PC. The default bind is localhost, so Windows Firewall stays out of the way. See the driver README troubleshooting section before opening the port.

`--teapot-pot` makes that one pot answer **HTTP 418 I'm a teapot** on read, brew, and warmer. `/health` and the other pots still return 200. The HTML page marks the card. The driver should show **fault** on that device and **ok** on the others.

```bat
start-simulator.bat --teapot-pot trainersDesk
```

## Endpoints

### `GET /health`

Ping. Always 200 while this process is running, including when one pot is a teapot.

```json
{"ok": true, "service": "coffee-pot-simulator", "pots": 3}
```

### `GET /pots`

All three pots. Episode 4 discovery can start here.

```json
{"pots": [ { "id": "breakRoom", "name": "Break Room", "temperatureF": 185.0, "levelCups": 8.0, "brewing": false, "minutesSinceLastBrew": 4.0, "stale": false, "warmerOn": true, "warmerSetpointF": 175.0, "teapot": false } ]}
```

### `GET /pots/{id}`

One pot. `{id}` is `breakRoom`, `engineering`, or `trainersDesk`.

- 200 and the same fields as a list entry
- 404 unknown id
- 418 if that pot was passed to `--teapot-pot`

```json
{"error": "I'm a teapot", "rfc": 2324, "pot": "trainersDesk"}
```

The status line is `418 I'm a teapot`.

### `POST /pots/{id}/brew`

Starts a brew. No body required. 200 with the pot plus `"started": true`. If the pot is already full, 200 with `"started": false`.

### `POST /pots/{id}/warmer`

JSON body. Content type `application/json`.

```json
{"setpointF": 165}
```

```json
{"on": false}
```

```json
{"on": true, "setpointF": 180}
```

A setpoint without `on` turns the warmer on. `setpointF` must be from 60 to 210. A bad body is HTTP 400.

### `GET /`

The HTML page.

## Episode map

Episode 1 pings `/health` and then `/pots/{id}`, and only looks at the HTTP status. Episodes 2 and 3 use the JSON fields and the two POSTs. Episode 4 uses `GET /pots`.
