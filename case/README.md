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
| `stl/fit-test.stl` | 17 min | 5 g |
| `stl/shell.stl` | 1 h 20 min | 30 g |
| `stl/plate.stl` | 20 min | 7 g |

**Fit test:** press a brass insert into the small round post (see below). The
microphone should drop into the round cup. The board should sit in the shallow
tray with its header strips in the two grooves. If either is off, measure it,
change the numbers at the top of `case.scad` and run `./build.sh`.

## Brass inserts

The two screw posts take M3 heat-set inserts, so the case can be opened many times.
The holes are 4.0 mm wide, the size the maker gives for M3x4x4.2 inserts (4 mm long,
4.2 mm wide), and 9 mm deep, which fits inserts up to 6 mm long. Makers differ, so
check yours and change `insert_hole` if they give another size. If the practice insert
pulls out or turns, try 3.9. Without inserts, set it to 2.6 and drive the screws
straight into the plastic.

1. Practise on the fit test.
2. Set the iron to about 220 C for PLA or 245 C for PETG, with an insert tip if
   you have one.
3. Stand the insert in the hole, narrow end first. Let the heat sink it; don't push hard.
4. Stop just below flush, press it flat with something metal, and let it cool.

Fit them before the microphone and board go in.

## Put it together

Soldering, wiring and assembly are in the [main guide](../README.md#build-one).

## External antenna

To use the external antenna instead of the built-in one, set `antenna_hole = 6.5`
and rebuild. Some boards also need a tiny resistor moved, so check yours first.
