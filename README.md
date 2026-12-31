# Smoke listener

An ESP32-S3 and an INMP441 microphone that listen for the smoke and CO alarms
already in the house (First Alert, X-Sense, Kidde) and tell Home Assistant.

**Status: working, still being tested.** Two listeners are running, one on each
floor, and have heard four real alarms (see [Tested so far](#tested-so-far)). They
are a backup to the alarms and never a replacement for them.

## How it decides

It follows tones from about 2.1 to 4 kHz and checks the rhythm, not the brand:

| Alarm | Pattern | Reported after | Clears after |
| --- | --- | --- | --- |
| Smoke | 3 half-second beeps, 1.5 s of quiet | 2 patterns, about 7 s | 30 s |
| CO | 4 quick beeps, about 5 s of quiet | 2 patterns, about 7 s; faint (below -55 dB) 4 patterns, 19 s or more | 90 s |

What the makers document, and what was measured here:

| Brand | Tone | Source |
| --- | --- | --- |
| First Alert | About 3,100 Hz; some models sweep 2,200 to 3,400 Hz | BRK support page; SC7010B manual |
| First Alert, measured here | Onelink 1042136: 2,475 Hz; SMCO210V: 2,625 Hz | [Recordings](tests/audio/README.md) |
| X-Sense | 3.2 kHz, give or take 0.3 | XS01-WR and SC06-W manuals |
| Kidde | Not published; about 3,100 Hz measured by others | electrical-forensics.com |

The sweep speed is not published, so the tests try 1 to 120 sweeps a second.
Smoke timing is 0.5 s on, 0.5 s off, 1.5 s pause, within 10% (Kidde RF-SM-ACDC
data sheet). CO timing is 100 ms on, 100 ms off, 5 s pause (UL 2034). After at
least 4 minutes the CO pause may grow to a minute.

It will not hear low-tone (520 Hz) alarms. Audio is analysed on the board; none
is recorded or sent. "Microphone" turns to a problem if the microphone goes dead or
sends nothing but static.

## Build one

| Front | Back | Board in the back plate |
| --- | --- | --- |
| ![Front of the case](case/renders/front.png) | ![Back](case/renders/back.png) | ![Board in the plate](case/renders/plate.png) |

The USB ports sit right at the back, so the cable hangs flat against the wall.

These are renders. The case has been printed twice in PLA and both are in use. Boards
and microphones differ between sellers, so print the fit test first.

### Parts

- ESP32-S3 N16R8 board with 44 pins and two USB-C ports, pins pointing down
- INMP441 microphone, the round 14 mm board
- Six female-to-female Dupont wires, 20 cm (10 cm is too short for the L/R wire)
- Two M3 x 10 countersunk screws
- Two M3 heat-set brass inserts, 4.2 mm wide and 4 mm long (sold as M3x4x4.2)
- One wall screw with a head up to 7.5 mm wide
- USB-C cable and a phone charger
- Soldering iron and hot glue

Drawn from photos of the parts used here:

| ESP32-S3 board, parts side | INMP441, blank side |
| --- | --- |
| ![ESP32-S3 board](case/renders/board.png) | ![INMP441 microphone](case/renders/mic.png) |

### 1. Print the case and fit the inserts

Print `case/stl/fit-test.stl` first. It takes 17 minutes, checks the two sizes
that matter and has a post for practising a brass insert. Then print `shell.stl`
and `plate.stl`. Settings, times and how to change the sizes are in
[case/README.md](case/README.md).

Then melt the two brass inserts into the shell's screw posts, as described in
[Brass inserts](case/README.md#brass-inserts).

### 2. Solder the microphone

![Pins on the same side as the metal can, solder on the blank side](docs/solder.svg)

The microphone hears through a tiny hole in the blank side of its board.

1. Cover the hole with tape.
2. Push the pins in from the **metal can's side** and solder them on the blank
   side, a couple of seconds each.
3. Take the tape off and check that the hole is clear.

### 3. Wire it on a desk

Do this with USB unplugged.

![Wiring on a desk](docs/wiring-desk.svg)

| INMP441 | ESP32-S3 | Wire in the diagrams |
| --- | --- | --- |
| VDD | 3V3, **never 5V** | red |
| GND | GND | black |
| L/R | another GND | brown |
| SCK | GPIO4 | yellow |
| WS | GPIO5 | blue |
| SD | GPIO6 | green |

Pin positions follow Espressif's DevKitC-1 and match the board pictured above.
Copies can differ, so go by the labels printed on both boards. Your wire colours will differ too.

### 4. Install the software

Needs [uv](https://docs.astral.sh/uv/). Create `secrets.yaml` beside the config.
Git ignores it; never commit it. It needs these four entries:

| Entry | Value |
| --- | --- |
| `wifi_ssid` | Your 2.4 GHz Wi-Fi name |
| `wifi_password` | Its password |
| `smoke_listener_api_key` | Output of `openssl rand -base64 32` |
| `smoke_listener_ota_password` | Any long password you make up |

Each listener has its own small config that sets its name:

| Config | Where it hangs |
| --- | --- |
| `smoke-listener-upstairs.yaml` | Upstairs hall, near the middle |
| `smoke-listener-downstairs.yaml` | Downstairs hall, between the family and living rooms |

Everything else is shared in `common/smoke-listener-base.yaml`. For another listener, copy
one of the two and change both names. Two boards must never share a name.

Plug in one board at a time, run its command, and label it:

```bash
uvx esphome run smoke-listener-upstairs.yaml
```

```bash
uvx esphome run smoke-listener-downstairs.yaml
```

Plug into the port marked COM on the back of the board, and pick it when it asks.
If it can't connect, hold BOOT, tap RST, let go of BOOT and try again, or use the
other USB port. Later updates go over Wi-Fi.

#### Looking after them in ESPHome Device Builder

After the first install over USB, the ESPHome Device Builder add-on in Home
Assistant can update the listeners and show their logs. This repo stays the master
copy: change things here, where the alarm tests run, then copy them over.

```bash
./copy-to-builder.sh
```

That only shows what would change. Add `--apply` to copy. It never copies
`secrets.yaml`: add `smoke_listener_api_key` and `smoke_listener_ota_password` to
the Builder's own secrets, with the same values.

Update one listener at a time, not with "Update all", then hold an alarm's test
button. An update could change how well it hears.

### 5. Add it to Home Assistant

Each one should appear under Settings > Devices & services as a discovered ESPHome
device. Add it and enter the API key if asked.

Then press an alarm's test button nearby. "Last beep pitch" should change and
"Microphone" should show no problem. Fix any trouble now, while it is still open.

"Wi-Fi signal", "Uptime" and "Last restart reason" help explain a listener that
drops out. They don't show that it can hear; only "Microphone" and a real alarm
test do.

"Status light" turns the board's colour LED on or off. It starts off and remembers your
choice. Green is listening, red is a microphone problem and blue is an alarm heard.
After a restart it is red, and "Microphone" shows Unknown, for about 15 seconds while
the microphone is checked. The small power and USB LEDs are wired directly, so they
can't be turned off. If the colour LED never lights, try `led_pin: GPIO38` under
`substitutions` in that listener's config.

### 6. Put it in the case

![The parts pulled apart](case/renders/exploded.png)

Unplug USB and take the wires off the board. The board now lies with its **pins
toward you**, so left and right swap:

![Wiring with the pins facing you](docs/wiring-case.svg)

1. Lay the shell face down. Press the microphone into the round cup with its
   blank side toward the front. Hold it with a dab of hot glue on the edge, away
   from the middle.
2. Lay the board in the back plate with its pins toward you and its USB ports at
   the end with the two small tongues.
3. Plug in the six wires and check each one against the diagram.
4. Fold the plate over onto the shell, with the spare wire in the open space in
   front of the board.
5. Drop the plate in flat, then slide it 1.5 mm toward the USB end so the tongues
   lock. Nothing should need force.
6. Fit the two screws.

Closed, cut down the middle. The front is at the top and the wall at the bottom:

![Cut down the middle](case/renders/cutaway.png)

### 7. Hang it

Leave the wall screw standing out about 3 mm. Hang the case with the microphone
at the top and the USB cable coming out of the bottom, and don't cover the hole.
Then work through [Before relying on it](#before-relying-on-it).

## Development setup

After cloning, install the hooks (they are not cloned with the repo):

```bash
pre-commit install
```

They lint, scan for secrets and run the simulated alarm tests before a commit. To
run the tests alone:

```bash
uv run --with numpy --with scipy tests/test_detector.py
```

After changing the wiring, run `python3 docs/wiring.py` to redraw the diagrams.

## Tested so far

Real alarms, using their test buttons, up to December 24, 2026:

| Alarm | Smoke | CO | Heard by |
| --- | --- | --- | --- |
| X-Sense SC07 | Yes | Yes | Upstairs |
| Kidde i9040 | Yes | Not tested | Upstairs |
| First Alert Onelink 1042136 | Yes | Yes | Both floors |
| First Alert SMCO210V | Yes | Not tested | Both floors |

The X-Sense and Kidde were also heard through a closed door. Known limits:

- A quick press on the Kidde plays one pattern, which is not enough to be reported.
  Hold the button.
- Music can look like a CO alarm. On December 30, 2026 "Spiderwebs" by No Doubt, playing
  in the house, was reported as CO downstairs. Its notes were -56 to -72 dB, so faint CO
  now needs 4 patterns. Loud music that repeats the pattern can still be reported. The
  song was replayed once after the change and was not reported, but it reached the
  listener a little fainter, so that is not proof. No real alarm has been tested since.
- "Microphone" reports a problem when there is no signal, or when 10 minutes pass
  without a quiet moment. The second check was added after a failing microphone sent
  loud static for six days and still said OK. It has only been tried on simulated
  static. Ten minutes of nonstop loud noise nearby can also set it off. A blocked
  microphone hole is still not noticed. If "Last beep level" stays empty while music
  plays nearby, check the wires and the hole.
- Because of that, a quick press of a far-off alarm's test button (2 CO patterns) may not
  be reported as CO. Hold the button, or test from nearer the listener.
- Faint CO beeps in a room with a lot of echo can be missed. In simulated rooms the
  Onelink's were missed in 2 of 8.
- Not tested yet: the X-Sense and Kidde from downstairs, and the Kidde held down on
  the current software.

## Before relying on it

1. Hold the test button on every alarm, with doors closed. Combination alarms
   should turn on "Smoke alarm sounding" and then "CO alarm sounding". An
   X-Sense XS01-WR needs the button held, since one press gives only 3 beeps.
2. Check "Last beep pitch" is between 2,200 and 3,900 Hz (it jumps around on sweeping horns).
3. Before closing the case, unplug the microphone's SD wire and confirm "Microphone"
   shows a problem.
4. Run the microwave, dryer and TV for a few days and confirm no false alarms.
