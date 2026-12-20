#pragma once
// Recognises smoke (T3) and CO (T4) alarm beeps by rhythm, at any pitch in
// 2.1-4.0 kHz, so one setup covers different brands. No ESPHome dependencies:
// tests/ compiles this same file on a computer.
//
// Smoke (T3): 3 beeps of 0.5 s, 0.5 s apart, then 1.5 s of quiet.
// CO (T4):    4 beeps of 0.1 s, 0.1 s apart, then about 5 s of quiet.

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>

namespace esphome::alarm_listener {

class Detector {
 public:
  static constexpr int RATE = 16000;
  static constexpr int FRAME = 256;  // 16 ms
  static constexpr int BINS = 31;    // 2125-4000 Hz in 62.5 Hz steps
  static constexpr int REFS = 10;    // 1000-1900 Hz, where alarms are quiet
  static constexpr float FRAME_MS = 1000.0f * FRAME / RATE;

  float min_level_db = -75.0f;   // quieter tones are ignored
  float tone_margin_db = 12.0f;  // how far a tone must stand above its neighbours
  // Two, because the test button on First Alert and Kidde combination alarms
  // plays only two smoke patterns (then two CO ones).
  int smoke_groups = 2;  // full patterns needed before reporting
  int co_groups = 2;
  uint32_t smoke_hold_ms = 30000;
  uint32_t co_hold_ms = 90000;  // some alarms drop to one CO pattern a minute

  Detector() {
    for (int i = 0; i < FRAME; i++) window_[i] = 0.5f - 0.5f * cosf(2.0f * PI_F * i / (FRAME - 1));
    for (int b = 0; b < BINS; b++) coeff_[b] = 2.0f * cosf(2.0f * PI_F * bin_hz_(b) / RATE);
    for (int r = 0; r < REFS; r++) ref_coeff_[r] = 2.0f * cosf(2.0f * PI_F * (1000.0f + 100.0f * r) / RATE);
  }

  void feed(const int16_t* pcm, size_t count) {
    for (size_t i = 0; i < count; i++) {
      frame_[fill_++] = pcm[i] / 32768.0f;
      if (fill_ == FRAME) {
        fill_ = 0;
        process_frame_();
      }
    }
  }

  bool smoke() const { return smoke_; }
  bool co() const { return co_; }
  float frequency() const { return last_hz_; }
  float level() const { return last_db_; }
  uint32_t beeps() const { return beeps_; }

 private:
  static constexpr float PI_F = 3.14159265f;
  static constexpr int MAX_BEEPS = 5;  // one more than any pattern needs
  // How far the sound must fall to count as the end of a beep. No single value
  // suits every room (echo fills gaps, reflections dent beeps), so try three.
  static constexpr int DROPS = 3;
  static constexpr float DROP_DB[DROPS] = {5.0f, 9.0f, 15.0f};
  static constexpr float LEAK = 4.0f;  // 6 dB
  // Pitches checked on each side for a louder one. Steady-pitch alarms are near
  // 3 kHz, so following 2.4-3.7 kHz is enough and leaves room for that check at
  // both ends. Without it, a 2.1 kHz cricket was once reported as CO.
  static constexpr int SIDE = 5;
  static float bin_hz_(int b) { return 2125.0f + 62.5f * b; }

  // Each pitch is followed on its own, so two alarms sounding out of step
  // (different brands are rarely the same pitch) do not scramble each other.
  struct Track {
    float peak_db = -120;
    bool sounding = false;
    uint8_t pending = 0;
    int loudest_frames = 0;  // frames in this beep where this was the loudest pitch
    int count = 0;
    double start[MAX_BEEPS], length[MAX_BEEPS];
    double on_since = 0, last_end = 0;
    int smoke_run = 0, co_run = 0;
    double smoke_last = -1e9, co_last = -1e9;
  };

  void process_frame_() {
    now_ += FRAME_MS;
    float power[BINS], sorted[BINS];
    for (int b = 0; b < BINS; b++) {
      power[b] = power_at_(coeff_[b]);
      sorted[b] = power[b];
    }
    std::nth_element(sorted, sorted + BINS / 2, sorted + BINS);
    const float median_db = db_(sorted[BINS / 2]);
    const int top = std::max_element(power, power + BINS) - power;

    for (int b = SIDE; b < BINS - SIDE; b++) {
      const float near = std::max(power[b], std::max(power[b - 1], power[b + 1]));
      // A loud beep leaks faintly into the pitches beside it. Followed on their
      // own, those come and go at random, and steady beeping can then look like
      // groups of three. So skip a pitch that has a much louder one close by.
      const bool leak = *std::max_element(power + b - SIDE, power + b + SIDE + 1) > near * LEAK;
      const float db = leak ? -120.0f : db_(near);
      for (int d = 0; d < DROPS; d++) update_(tracks_[d][b], b, b == top, db, median_db, DROP_DB[d]);
    }

    // Some horns sweep or warble instead of holding one pitch, so also follow
    // (a) the loudest tone wherever it goes, for slow sweeps, and (b) the whole
    // band against the pitches just below it, for sweeps too fast to look like a
    // tone. The median ignores a stray overtone below the band. Real warbling
    // horns flutter by 15 dB, so each level is the louder of two frames.
    float band = 0, ref[REFS];
    for (int b = 0; b < BINS; b++) band += power[b] / BINS;
    for (int r = 0; r < REFS; r++) ref[r] = power_at_(ref_coeff_[r]);
    std::nth_element(ref, ref + REFS / 2, ref + REFS);
    const float top_db = db_(std::max(power[top], last_top_));
    const float band_db = db_(std::max(band, last_band_));
    for (int d = 0; d < DROPS; d++) {
      update_(loudest_[d], top, false, top_db, median_db, DROP_DB[d]);
      update_(band_[d], top, false, band_db, db_(ref[REFS / 2]), DROP_DB[d]);
    }
    last_top_ = power[top];
    last_band_ = band;

    if (smoke_ && now_ - smoke_seen_ > smoke_hold_ms) smoke_ = false;
    if (co_ && now_ - co_seen_ > co_hold_ms) co_ = false;
  }

  // Power at one pitch, scaled so a full-scale sine reads about 0 dB.
  float power_at_(float coeff) const {
    float s1 = 0, s2 = 0;
    for (int i = 0; i < FRAME; i++) {
      const float s = coeff * s1 - s2 + frame_[i] * window_[i];
      s2 = s1;
      s1 = s;
    }
    return (s1 * s1 + s2 * s2 - coeff * s1 * s2) * (16.0f / (float(FRAME) * FRAME));
  }

  static float db_(float power) { return 10.0f * log10f(power + 1e-12f); }

  void update_(Track& t, int bin, bool loudest, float db, float median_db, float drop_db) {
    // Compare with this pitch's recent loudest level, so the echo after a beep
    // is not heard as part of it.
    t.peak_db -= 2.0f * FRAME_MS / 1000.0f;
    const bool tone = db > min_level_db && db - median_db > tone_margin_db;
    if (tone && db > t.peak_db) t.peak_db = db;
    const bool on = tone && db > t.peak_db - drop_db;

    // Two frames in a row must agree before the state changes.
    if (on == t.sounding) {
      t.pending = 0;
    } else if (++t.pending >= 2) {
      t.pending = 0;
      t.sounding = on;
      const double edge = now_ - 2 * FRAME_MS;
      if (on) {
        t.on_since = edge;
        t.loudest_frames = 0;
      } else {
        if (t.count < MAX_BEEPS) {
          t.start[t.count] = t.on_since;
          t.length[t.count] = edge - t.on_since;
          t.count++;
        }
        t.last_end = edge;
        // Neighbouring pitches hear the same beep; report only the true one.
        if (t.loudest_frames * FRAME_MS * 3 > edge - t.on_since) {
          beeps_++;
          last_hz_ = bin_hz_(bin);
          last_db_ = t.peak_db;
        }
      }
    }
    if (t.sounding && loudest) t.loudest_frames++;
    if (!t.sounding && t.count > 0 && now_ - t.last_end > 900.0f) end_group_(t);
  }

  // Beep-to-beep time is checked tightly and beep length loosely, because echo
  // stretches a beep's end but hardly moves its start.
  static bool matches_(const Track& t, int n, float on_min, float on_max, float step_min, float step_max) {
    if (t.count != n) return false;
    for (int i = 0; i < n; i++) {
      if (t.length[i] < on_min || t.length[i] > on_max) return false;
      if (i > 0) {
        const double step = t.start[i] - t.start[i - 1];
        if (step < step_min || step > step_max) return false;
      }
    }
    return true;
  }

  void end_group_(Track& t) {
    const double start = t.start[0];
    // Real alarms have been recorded running 15-18% fast, and a second alarm at
    // the same pitch can cut a beep to about half its length.
    if (matches_(t, 3, 250, 850, 780, 1170)) {
      t.smoke_run = (start - t.smoke_last > 3000 && start - t.smoke_last < 4900) ? t.smoke_run + 1 : 1;
      t.smoke_last = start;
      if (t.smoke_run >= smoke_groups) {
        smoke_ = true;
        smoke_seen_ = now_;
      }
    } else if (matches_(t, 4, 40, 190, 150, 250)) {
      t.co_run = (start - t.co_last > 4500 && start - t.co_last < 7000) ? t.co_run + 1 : 1;
      t.co_last = start;
      // Once reported, a single pattern a minute is enough to keep it on.
      if (t.co_run >= co_groups || co_) {
        co_ = true;
        co_seen_ = now_;
      }
    }
    t.count = 0;
  }

  float window_[FRAME], coeff_[BINS], ref_coeff_[REFS], frame_[FRAME];
  int fill_ = 0;
  double now_ = 0;
  Track tracks_[DROPS][BINS];
  Track loudest_[DROPS], band_[DROPS];
  float last_top_ = 0, last_band_ = 0;
  float last_db_ = -120, last_hz_ = 0;
  uint32_t beeps_ = 0;
  double smoke_seen_ = 0, co_seen_ = 0;
  bool smoke_ = false, co_ = false;
};

}  // namespace esphome::alarm_listener
