# Smoke listener

An ESP32-S3 and an INMP441 microphone that listen for the smoke and CO alarms
already in the house (First Alert, X-Sense, Kidde) and tell Home Assistant.

**Status: not yet run on hardware.** Tested on simulated alarms and on real horn
sounds replayed in the standard patterns, never on a real alarm's own pattern. It is
a backup to the alarms and never a replacement for them.

## How it decides

It follows tones from about 2.1 to 4 kHz and checks the rhythm, not the brand:

| Alarm | Pattern | Reported after | Clears after |
| --- | --- | --- | --- |
| Smoke | 3 half-second beeps, 1.5 s of quiet | 2 patterns, about 7 s | 30 s |
| CO | 4 quick beeps, about 5 s of quiet | 2 patterns, about 7 s | 90 s |

What the makers document:

| Brand | Tone | Source |
| --- | --- | --- |
| First Alert | About 3,100 Hz; some models sweep 2,200 to 3,400 Hz | BRK support page; SC7010B manual |
| X-Sense | 3.2 kHz, give or take 0.3 | XS01-WR and SC06-W manuals |
| Kidde | Not published; about 3,100 Hz measured by others | electrical-forensics.com |

The sweep speed is not published, so the tests try 1 to 120 sweeps a second.
Smoke timing is 0.5 s on, 0.5 s off, 1.5 s pause, within 10% (Kidde RF-SM-ACDC
data sheet). CO timing is 100 ms on, 100 ms off, 5 s pause (UL 2034). After at
least 4 minutes the CO pause may grow to a minute.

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

The microphone hears through the tiny hole on the blank side of its board, so fit
its pins on the same side as the metal can.

## Case

![The printed case](case/renders/front.png)

Print files, pictures and assembly steps are in [case/](case/README.md).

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

1. Hold the test button on every alarm, with doors closed. Combination alarms
   should turn on "Smoke alarm sounding" and then "CO alarm sounding". An
   X-Sense XS01-WR needs the button held, since one press gives only 3 beeps.
2. Check "Last beep pitch" is between 2,200 and 3,900 Hz (it jumps around on sweeping horns).
3. Unplug the microphone's SD wire and confirm "Microphone" shows a problem.
4. Run the microwave, dryer and TV for a few days and confirm no false alarms.
