# Smoke listener

An ESP32-S3 and an INMP441 microphone that listen for the smoke and CO alarms
already in the house (First Alert, X-Sense, Kidde) and tell Home Assistant.

**Status: tested in simulation only.** It has not heard a real alarm yet. It is
a backup to the alarms and never a replacement for them.

## How it decides

It follows tones from about 2.5 to 4 kHz and checks the rhythm, not the brand:

| Alarm | Pattern | Reported after | Clears after |
| --- | --- | --- | --- |
| Smoke | 3 half-second beeps, 1.5 s of quiet | 3 patterns, about 11 s | 30 s |
| CO | 4 quick beeps, about 5 s of quiet | 2 patterns, about 7 s | 90 s |

It will not hear low-tone (520 Hz) alarms. Audio is analysed on the board; none
is recorded or sent. "Microphone" turns to a problem if the microphone goes dead.

## Wiring

| INMP441 | ESP32-S3 |
| --- | --- |
| VDD | 3V3 (not 5V) |
| GND | GND |
| L/R | GND |
| SCK | GPIO4 |
| WS | GPIO5 |
| SD | GPIO6 |

## Build

Needs `secrets.yaml` beside the config (never commit it): `wifi_ssid`,
`wifi_password`, `smoke_listener_api_key`, `smoke_listener_ota_password`.

```bash
uv run --with numpy --with scipy tests/test_detector.py  # simulated alarms
uvx esphome run smoke-listener-hallway.yaml              # compile and install
```

## Development setup

After cloning, install the hooks (they are not cloned with the repo):

```bash
pre-commit install
```

They lint, scan for secrets and run the simulated alarm tests before a commit.

## Before relying on it

1. Hold the test button on every alarm for at least 15 seconds, with doors
   closed, and confirm "Smoke alarm sounding" turns on each time.
2. Check "Last beep pitch" is between 2,600 and 3,900 Hz.
3. Unplug the microphone's SD wire and confirm "Microphone" shows a problem.
4. Run the microwave, dryer and TV for a few days and confirm no false alarms.
