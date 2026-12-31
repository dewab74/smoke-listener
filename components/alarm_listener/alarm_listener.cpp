#include "alarm_listener.h"

#include <driver/gpio.h>

#include <algorithm>

#include "esphome/core/hal.h"
#include "esphome/core/log.h"

namespace esphome::alarm_listener {

static const char* const TAG = "alarm_listener";
static constexpr uint32_t SILENT_MIC_MS = 15000;
static constexpr uint32_t STEADY_MIC_MS = 3000;
static constexpr uint32_t STATIC_MIC_S = 600;  // long enough for a shower or a vacuum

void AlarmListener::setup() {
  smoke_->publish_initial_state(false);
  co_->publish_initial_state(false);
  started_ms_ = millis();
  live_ms_ = started_ms_;
  flat_ms_ = started_ms_;
  heard_ms_ = started_ms_;
  mic_->add_data_callback([this](const microphone::AudioCapture& capture) { this->on_audio_(capture.data); });
  mic_->start();
}

void AlarmListener::on_audio_(std::span<const uint8_t> data) {
  const auto* pcm = reinterpret_cast<const int16_t*>(data.data());
  const size_t count = data.size() / sizeof(int16_t);
  // A working microphone always has some hiss. Unchanging samples mean a
  // loose wire or dead part, even though audio still seems to arrive. The hiss
  // must also be steady, because a loose wire can pick up a flicker of noise.
  const uint32_t now = millis();
  bool hiss = false;
  for (size_t i = 1; i < count && !hiss; i++) hiss = pcm[i] != pcm[0];
  if (!hiss || now - heard_ms_ > 1000) flat_ms_ = now;
  heard_ms_ = now;
  if (now - flat_ms_ >= STEADY_MIC_MS) live_ms_ = now;
  detector_.feed(pcm, count);
  smoke_now_ = detector_.smoke();
  co_now_ = detector_.co();
  hiss_ = detector_.hiss();
  loud_seconds_ = detector_.seconds_without_quiet();
  had_quiet_ = detector_.had_quiet();
  if (detector_.beeps() != seen_beeps_) {
    seen_beeps_ = detector_.beeps();
    hz_ = detector_.frequency();
    db_ = detector_.level();
    last_beep_ms_ = millis();
  }
}

void AlarmListener::loop() {
  const uint32_t now = millis();
  if (now - checked_ms_ < 250) return;
  checked_ms_ = now;

  // Hold the data wire low when nothing drives it. Left floating, it picks up
  // enough noise to look like a live microphone. Seen on real hardware. Repeated
  // because the audio driver sets the pin up again whenever it restarts.
  gpio_set_pull_mode(static_cast<gpio_num_t>(data_pin_), GPIO_PULLDOWN_ONLY);

  if (smoke_->state != smoke_now_) {
    ESP_LOGW(TAG, "Smoke alarm pattern %s", smoke_now_ ? "HEARD" : "stopped");
    smoke_->publish_state(smoke_now_);
  }
  if (co_->state != co_now_) {
    ESP_LOGW(TAG, "CO alarm pattern %s", co_now_ ? "HEARD" : "stopped");
    co_->publish_state(co_now_);
  }
  // Read before taking the time, so a callback in between cannot look like the future.
  const uint32_t live = live_ms_;
  const uint32_t quiet = millis() - live;
  const bool drowned = loud_seconds_ > STATIC_MIC_S;
  const bool problem = quiet > SILENT_MIC_MS || drowned;
  // After a restart, say nothing until the microphone has been checked. Reporting
  // OK first would hide a dead one, and noise at power-on is not proof of life.
  const bool proven = now - started_ms_ > SILENT_MIC_MS && quiet < 1000 && had_quiet_;
  if (problem_->has_state() ? problem_->state != problem : problem || proven) {
    if (drowned) {
      ESP_LOGE(TAG, "Nothing but loud noise from the microphone for 10 minutes; check or replace it");
    } else if (problem) {
      ESP_LOGE(TAG, "No live audio from the microphone; check its wiring");
    }
    problem_->publish_state(problem);
  }
  quietest_ = std::min(quietest_, hiss_.load());
  if (now - logged_hiss_ms_ > 60000) {
    logged_hiss_ms_ = now;
    ESP_LOGD(TAG, "Quietest moment this minute: %.0f dB of hiss (static is above %.0f)", quietest_,
             detector_.static_db);
    quietest_ = 0;
  }
  // At most one reading every 5 s, so household sounds do not fill the history.
  const uint32_t beep = last_beep_ms_;
  if (beep != reported_beep_ms_ && beep - reported_beep_ms_ > 5000) {
    reported_beep_ms_ = beep;
    if (frequency_ != nullptr) frequency_->publish_state(hz_);
    if (level_ != nullptr) level_->publish_state(db_);
  }
}

void AlarmListener::dump_config() {
  ESP_LOGCONFIG(TAG, "Alarm listener: smoke after %d patterns, CO after %d (%d below %.0f dB), tones above %.0f dB",
                detector_.smoke_groups, detector_.co_groups, detector_.co_faint_groups, detector_.co_faint_db,
                detector_.min_level_db);
  LOG_BINARY_SENSOR("  ", "Smoke", smoke_);
  LOG_BINARY_SENSOR("  ", "CO", co_);
  LOG_BINARY_SENSOR("  ", "Microphone problem", problem_);
}

}  // namespace esphome::alarm_listener
