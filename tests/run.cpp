// Reads 16 kHz mono 16-bit raw audio on stdin; prints when each alarm is reported.
#include <cstdio>

#include "../components/alarm_listener/detector.h"
int main() {
  esphome::alarm_listener::Detector d;
  int16_t buf[160];
  size_t n;
  double t = 0, smoke = -1, co = -1;
  while ((n = fread(buf, 2, 160, stdin)) > 0) {
    d.feed(buf, n);
    t += n / 16000.0;
    if (d.smoke() && smoke < 0) smoke = t;
    if (d.co() && co < 0) co = t;
  }
  printf("smoke=%.1f co=%.1f beeps=%u hz=%.0f\n", smoke, co, (unsigned)d.beeps(), d.frequency());
}
