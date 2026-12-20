# Case

Two printed pieces, 38 x 88 x 36 mm. It hangs on one wall screw with the
microphone at the top. The USB ports are at the bottom, right at the back, so the
cable hangs flat against the wall. USB plugs up to about 10 mm thick fit.

**Not printed yet.** It was checked on a computer: the parts don't overlap, it
closes without anything catching, and it slices for a Creality K2 with no
supports. The board sizes come from shop listings, so print the fit test first.

| Front | Back |
| --- | --- |
| ![Front](renders/front.png) | ![Back](renders/back.png) |

![Board in the back plate](renders/plate.png)

![Parts pulled apart](renders/exploded.png)

![Cut down the middle](renders/cutaway.png)

## Print

PETG or PLA, 0.4 mm nozzle, 0.20 mm Standard, no supports. The files are already
the right way up. Times are estimates with K2 settings in PETG.

| File | Time | Filament |
| --- | --- | --- |
| `stl/fit-test.stl` | 15 min | 4 g |
| `stl/shell.stl` | 1 h 20 min | 30 g |
| `stl/plate.stl` | 20 min | 7 g |

**Fit test:** the microphone should drop into the round cup. The board should
sit in the shallow tray with its header strips in the two grooves. If either is
off, measure it, change the numbers at the top of `case.scad` and run
`./build.sh`.

## Put it together

Soldering, wiring and assembly are in the [main guide](../README.md#build-one).

## External antenna

To use the external antenna instead of the built-in one, set `antenna_hole = 6.5`
and rebuild. Some boards also need a tiny resistor moved, so check yours first.
