# Working in this repo

- `components/alarm_listener/detector.h` holds all the detection logic and must
  stay free of ESPHome includes, so `tests/` can compile it on a computer.
- Any change to it needs a simulated case in `tests/test_detector.py`, both for
  what it should catch and what it should ignore.
- Simulation is not proof. Say so until real alarms have been tested.
- A missed alarm must never look like a quiet house: keep the microphone
  problem sensor required.
- Never commit `secrets.yaml`. Never record or send audio.
- After changing `case/case.scad`, run `case/build.sh` so the print files and
  pictures match it.
- Conventional Commits.
