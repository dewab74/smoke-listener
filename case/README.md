# Case

Two printed pieces, 36 x 88 x 38 mm. It hangs on one wall screw with the
microphone at the top and the USB cable coming out of the bottom.

**Not printed yet.** It was checked on a computer: the parts don't overlap, it
closes without anything touching, and it slices for a Creality K2 with no
supports. The board sizes come from shop listings, so print the fit test first.

| Front | Back |
| --- | --- |
| ![Front](renders/front.png) | ![Back](renders/back.png) |

![Parts pulled apart](renders/exploded.png)

![Cut down the middle](renders/cutaway.png)

## Print

PETG or PLA, 0.4 mm nozzle, 0.20 mm Standard, no supports. The files are already
the right way up. Times are estimates with K2 settings in PETG.

| File | Time | Filament |
| --- | --- | --- |
| `stl/fit-test.stl` | 15 min | 4 g |
| `stl/shell.stl` | 1 h 20 min | 29 g |
| `stl/plate.stl` | 55 min | 14 g |

**Fit test:** the microphone should drop into the round cup. The board should
sit in the shallow tray with its header strips in the two grooves. If either is
off, measure it, change the numbers at the top of `case.scad` and run
`./build.sh`.

## Solder the microphone

The sound hole is the tiny hole in the blank side of the microphone board, the
side **without** the metal can. Fit the pins on the **same side as the metal
can** and solder them on the blank side. Keep solder and flux out of the hole;
cover it with tape while you work.

## Put it together

You also need two M3 x 10 countersunk screws and one wall screw with a head up to
7.5 mm wide.

1. Load the software over USB and check that it works before closing the case.
2. Lay the shell face down. Press the microphone into the cup with its blank side
   toward the front, then hold it with a dab of hot glue on the edge. Keep glue
   away from the middle.
3. Lower the board in, parts side down, with the USB ports at the opening.
4. Plug in the wires: six female-to-female Dupont wires, 10 cm if you have them.
   There is room behind the plugs for the wires to bend. Two of the six go to GND
   (the microphone's GND and L/R), so use two different GND pins on the board.
   Tuck any spare length through the windows in the plate's stand.
5. Hook the plate into the USB end, swing it shut, and fit the two screws.
6. Leave the wall screw standing out about 3 mm and hang the case on it.

To use the external antenna instead of the built-in one, set `antenna_hole = 6.5`
and rebuild. Some boards also need a tiny resistor moved, so check yours first.
