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
  // Faint CO needs more proof: a song playing in another room once matched two
  // patterns, at -56 dB and below. Real alarms here were heard at -36 dB or louder.
  float co_faint_db = -55.0f;
  int co_faint_groups = 4;
  uint32_t smoke_hold_ms = 30000;
  uint32_t co_hold_ms = 90000;  // some alarms drop to one CO pattern a minute

  // A failing microphone can put out loud static that drowns every alarm. Real
  // rooms have quiet moments, static does not. Measured around 6 kHz, where rooms
  // are quietest: a bad INMP441 never fell below -47 dB, a good one rested at -69.
  float static_db = -58.0f;

  Detector() {
    const float w = 2.0f * PI_F * 6000.0f / RATE, a = sinf(w) / 2.0f;
    hiss_gain_ = a / (1.0f + a);
    hiss_a1_ = -2.0f * cosf(w) / (1.0f + a);
    hiss_a2_ = (1.0f - a) / (1.0f + a);
    for (int i = 0; i < FRAME; i++) window_[i] = 0.5f - 0.5f * cosf(2.0f * PI_F * i / (FRAME - 1));
    for (int b = 0; b < BINS; b++) coeff_[b] = 2.0f * cosf(2.0f * PI_F * bin_hz_(b) / RATE);
    for (int r = 0; r < REFS; r++) ref_coeff_[r] = 2.0f * cosf(2.0f * PI_F * (1000.0f + 100.0f * r) / RATE);
  }

  void feed(const int16_t* pcm, size_t count) {
    for (size_t i = 0; i < count; i++) {
      frame_[fill_++] = pcm[i] / 32768.0f;
      follow_hiss_(pcm[i] / 32768.0f);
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
  // The hiss in the last quarter second, and how many seconds since one was quiet.
  float hiss() const { return hiss_db_; }
  uint32_t seconds_without_quiet() const { return loud_ / 4; }
  bool had_quiet() const { return had_quiet_; }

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

  // Finding each beep's edges fails when echo or noise blurs them. So a second
  // method compares average loudness during the beeps with the pauses, over the
  // whole pattern. It keeps the last few seconds of loudness, in half dB steps,
  // for each pitch, the loudest pitch, the whole band, and the pitches below it.
  static constexpr int PAST = 320;  // frames, 5.1 s
  static constexpr int LOUDEST = BINS - 2 * SIDE, BAND = LOUDEST + 1, BELOW = LOUDEST + 2, CHANNELS = LOUDEST + 3;
  struct Shape {
    int n;                         // beeps in the pattern
    float on, step;                // beep length, and time between beep starts, ms
    float before, settle, after;   // quiet before; time for echo to fade; quiet after, ms
    float rise_db, dip_db, share;  // beeps above the quiet, and above the gaps; how much of a beep must be loud
  };
  // CO patterns that follow each other at the right interval.
  struct CoRun {
    int loud = 0;  // in a row, none of them faint
    int all = 0;   // of any loudness; up to two may be missed between two that are heard
    double last = -1e9;
  };
  struct Runs {
    int smoke = 0;
    double smoke_last = -1e9;
    CoRun co;
  };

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
    int smoke_run = 0;
    double smoke_last = -1e9;
    CoRun co;
  };

  void follow_hiss_(float x) {
    // The same filter three times over, or voices and music leak in from below.
    for (auto& s : hiss_state_) {
      const float y = hiss_gain_ * (x - s[1]) - hiss_a1_ * s[2] - hiss_a2_ * s[3];
      s[1] = s[0];
      s[0] = x;
      s[3] = s[2];
      s[2] = y;
      x = y;
    }
    hiss_sum_ += x * x;
    if (++hiss_count_ < QUIET) return;
    hiss_db_ = 10.0f * log10f(hiss_sum_ / QUIET + 1e-12f);
    hiss_sum_ = 0;
    hiss_count_ = 0;
    if (hiss_db_ < static_db) {
      loud_ = 0;
      had_quiet_ = true;
    } else if (!smoke_ && !co_) {  // a real alarm is loud, not a fault
      loud_++;
    }
  }

  float hiss_gain_, hiss_a1_, hiss_a2_;
  static constexpr int QUIET = RATE / 4;  // a pause this long counts as quiet
  float hiss_state_[3][4]{}, hiss_sum_{0}, hiss_db_{0};
  int hiss_count_{0};
  uint32_t loud_{0};
  bool had_quiet_{false};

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
      past_[b - SIDE][head_] = half_db_(near);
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
    float band = 0, below = 0, ref[REFS];
    for (int b = 0; b < BINS; b++) band += power[b] / BINS;
    for (int r = 0; r < REFS; r++) {
      ref[r] = power_at_(ref_coeff_[r]);
      below += ref[r] / REFS;
    }
    std::nth_element(ref, ref + REFS / 2, ref + REFS);
    const float top_db = db_(std::max(power[top], last_top_));
    const float band_db = db_(std::max(band, last_band_));
    for (int d = 0; d < DROPS; d++) {
      update_(loudest_[d], top, false, top_db, median_db, DROP_DB[d]);
      update_(band_[d], top, false, band_db, db_(ref[REFS / 2]), DROP_DB[d]);
    }
    last_top_ = power[top];
    last_band_ = band;

    past_[LOUDEST][head_] = half_db_(power[top]);
    past_[BAND][head_] = half_db_(band);
    past_[BELOW][head_] = half_db_(below);
    head_ = (head_ + 1) % PAST;
    if (++frames_ > uint32_t(PAST) && frames_ % 2 == 0) match_shapes_();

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

  static uint8_t half_db_(float power) { return std::clamp(2.0f * (db_(power) + 120.0f), 0.0f, 255.0f); }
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
      co_pattern_(t.co, start, t.peak_db, 4500, 7000);
    }
    t.count = 0;
  }

  void co_pattern_(CoRun& r, double at, float db, double min_ms, double max_ms) {
    const double since = at - r.last;
    const bool next = since > min_ms && since < max_ms;
    const bool missed = (since > 2 * min_ms && since < 2 * max_ms) || (since > 3 * min_ms && since < 3 * max_ms);
    r.loud = db < co_faint_db ? 0 : next ? r.loud + 1 : 1;
    r.all = next || missed ? r.all + 1 : 1;
    r.last = at;
    // Once reported, a single pattern a minute is enough to keep it on.
    if (r.loud >= co_groups || r.all >= co_faint_groups || co_) {
      co_ = true;
      co_seen_ = now_;
    }
  }

  // Average level of one channel between two times, given as ms before now.
  float mean_(int ch, float from, float to) const {
    const int a = from / FRAME_MS + 0.5f;
    const int b = std::min(a - 1, int(to / FRAME_MS + 0.5f));
    int sum = 0;
    for (int i = a; i > b; i--) sum += past_[ch][(head_ + PAST - i) % PAST];
    return 0.5f * sum / (a - b);
  }

  // Share of that time spent above a level.
  float above_(int ch, float from, float to, float level) const {
    const int a = from / FRAME_MS + 0.5f;
    const int b = std::min(a - 1, int(to / FRAME_MS + 0.5f));
    int n = 0;
    for (int i = a; i > b; i--) n += 0.5f * past_[ch][(head_ + PAST - i) % PAST] > level;
    return float(n) / (a - b);
  }

  // Loudest short piece of that time, in overlapping pieces.
  float peak_(int ch, float from, float to, float piece) const {
    float top = 0;
    for (float t = from; t - piece >= to - 1; t -= piece / 2) top = std::max(top, mean_(ch, t, t - piece));
    return top;
  }

  float quiet_(int ch, const Shape& s, float start) const {
    return std::max(mean_(ch, start + s.before, start + 20), mean_(ch, s.after, 0));
  }

  // How closely a stretch follows itself a little later: 1 is an exact repeat.
  // Steady sound is always alike, so it counts as 0.
  float repeat_(int ch, float from, float span, float lag) const {
    const int first = from / FRAME_MS + 0.5f, n = (span - lag) / FRAME_MS;
    const int whole = lag / FRAME_MS;
    const float part = lag / FRAME_MS - whole;
    float sx = 0, sy = 0, sxx = 0, syy = 0, sxy = 0;
    for (int i = 0; i < n; i++) {
      const int at = head_ + PAST - first + i;
      const float x = 0.5f * past_[ch][at % PAST];
      const float y = 0.5f * ((1 - part) * past_[ch][(at + whole) % PAST] + part * past_[ch][(at + whole + 1) % PAST]);
      sx += x;
      sy += y;
      sxx += x * x;
      syy += y * y;
      sxy += x * y;
    }
    const float vx = sxx - sx * sx / n, vy = syy - sy * sy / n;
    if (vx / n < 1.5f * 1.5f || vy <= 0) return 0;
    return (sxy - sx * sy / n) / sqrtf(vx * vy);
  }

  // Do the last few seconds hold exactly this pattern, with quiet on both sides?
  // If so, level is set to how loud the beeps are.
  bool matches_(int ch, const Shape& s, float& level) const {
    const float start = (s.n - 1) * s.step + s.on + s.settle + s.after;
    const float quiet = quiet_(ch, s, start);
    // Echo can fill the short gaps between CO beeps, even right beside the alarm.
    // But it sounds the same after every beep, so the rhythm still shows: the
    // sound matches itself one beep later, and not half a beep later.
    bool rhythm = false;
    if (s.n == 4) {
      const float span = (s.n - 1) * s.step + s.on - 32;
      const float same = repeat_(ch, start - 32, span, s.step);
      rhythm = same > 0.5f && same - repeat_(ch, start - 32, span, s.step / 2) > 0.3f;
    }
    float beeps = 0, gaps = 0, early = 0, late = 0, loudest = 0, below = 0, faintest = 1e9, last_gap = -1e9;
    for (int i = 0; i < s.n; i++) {
      const float t = start - i * s.step, from = t - 0.1f * s.on, to = t - s.on;
      const float beep = mean_(ch, from, to);
      if (beep < quiet + s.rise_db || (!rhythm && beep < last_gap + s.dip_db / 2)) return false;
      faintest = std::min(faintest, beep);
      beeps += beep / s.n;
      early += mean_(ch, from, t - 0.4f * s.on) / s.n;
      late += mean_(ch, t - 0.7f * s.on, to) / s.n;
      loudest += mean_(LOUDEST, from, to) / s.n;
      below += mean_(BELOW, from, to) / s.n;
      if (i == s.n - 1) break;
      // Only the end of the gap, once most of the echo has gone.
      last_gap = mean_(ch, to - 0.4f * (s.step - s.on), t - s.step);
      if (!rhythm && beep < last_gap + s.dip_db / 2) return false;
      gaps += last_gap / (s.n - 1);
    }
    if (!rhythm && beeps - gaps < s.dip_db) return false;
    // The echo of a short beep fades, but a real beep holds its level.
    if (early - late > 3.5f) return false;
    // Beeps in a pattern are about equally loud.
    if (beeps - faintest > 5.0f) return false;
    // No extra beeps before or after.
    const float piece = std::max(0.3f * s.on, 96.0f);
    if (std::max(peak_(ch, start + s.before, start + 20, piece), peak_(ch, s.after, 0, piece)) > beeps - 2.5f)
      return false;
    const float extra = start - s.n * s.step;  // where one more beep would be
    if (mean_(ch, extra - 0.1f * s.on, extra - s.on) > beeps - 2.0f) return false;
    if (ch < LOUDEST) {
      // The click at each end of a loud beep reaches every pitch, but faintly.
      if (loudest - beeps > 10.0f) return false;
      // Something as loud in the pauses means this is one note of a tune. A wider
      // margin than this missed a real CO test heard faintly through a door.
      if (quiet_(LOUDEST, s, start) > beeps - 3.0f) return false;
    }
    const float middle = (beeps + std::max(gaps, quiet)) / 2;
    for (int i = 0; i < s.n && !rhythm; i++) {
      const float t = start - i * s.step, end = t - s.on;
      if (above_(ch, t - 0.1f * s.on, end, middle) < s.share) return false;
      if (i < s.n - 1 && above_(ch, end - 0.4f * (s.step - s.on), t - s.step, middle) > 1 - s.share) return false;
    }
    // Voices and thumps are as strong below the alarm band as in it.
    level = beeps - 120.0f;  // half_db_ stores levels 120 dB up
    return (beeps - quiet) - (below - quiet_(BELOW, s, start)) > 3.0f;
  }

  // Counts smoke patterns that follow each other at the right interval.
  bool repeats_(int& run, double& last, double min_ms, double max_ms) {
    const double since = now_ - last;
    if (since < 1000) return false;  // the same pattern, still matching
    run = since > min_ms && since < max_ms ? run + 1 : 1;
    last = now_;
    return true;
  }

  void match_shapes_() {
    for (int ch = 0; ch < BELOW; ch++) {
      Runs& r = runs_[ch];
      float level = -120;
      for (float k : {0.84f, 0.9f, 0.96f, 1.02f, 1.08f}) {
        if (!matches_(ch, {3, 500 * k, 1000 * k, 1000 * k, 350 * k, 850 * k, 7.0f, 7.0f, 0.8f}, level)) continue;
        if (repeats_(r.smoke, r.smoke_last, 3200, 4600) && r.smoke >= smoke_groups) {
          smoke_ = true;
          smoke_seen_ = now_;
        }
        break;
      }
      for (float k : {0.9f, 1.0f, 1.1f}) {
        // The quiet after is short because the X-Sense SC07 ends its test with one
        // more beep, 1.1 s after the last CO beep.
        if (!matches_(ch, {4, 100 * k, 200 * k, 1500, 350, 600, 6.0f, 1.5f, 0.5f}, level)) continue;
        // Less than a second apart is the same pattern, still matching.
        if (now_ - r.co.last >= 1000) co_pattern_(r.co, now_, level, 4800, 6700);
        break;
      }
    }
  }

  uint8_t past_[CHANNELS][PAST] = {};
  Runs runs_[CHANNELS];
  int head_ = 0;
  uint32_t frames_ = 0;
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
