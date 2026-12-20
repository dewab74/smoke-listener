#include "alarm_listener.h"

#include "esphome/core/hal.h"
#include "esphome/core/log.h"

namespace esphome::alarm_listener {

static const char* const TAG = "alarm_listener";
static constexpr uint32_t SILENT_MIC_MS = 15000;

void AlarmListener::setup() {
  smoke_->publish_initial_state(false);
  co_->publish_initial_state(false);
  live_ms_ = millis();
  mic_->add_data_callback([this](const microphone::AudioCapture& capture) { this->on_audio_(capture.data); });
  mic_->start();
}

void AlarmListener::on_audio_(std::span<const uint8_t> data) {
  const auto* pcm = reinterpret_cast<const int16_t*>(data.data());
  const size_t count = data.size() / sizeof(int16_t);
  // A working microphone always has some hiss. Unchanging samples mean a
  // loose wire or dead part, even though audio still seems to arrive.
  for (size_t i = 1; i < count; i++) {
    if (pcm[i] != pcm[0]) {
      live_ms_ = millis();
      break;
    }
  }
  detector_.feed(pcm, count);
  smoke_now_ = detector_.smoke();
  co_now_ = detector_.co();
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
  const bool problem = millis() - live > SILENT_MIC_MS;
  if (!problem_->has_state() || problem_->state != problem) {
    if (problem) ESP_LOGE(TAG, "No live audio from the microphone; check its wiring");
    problem_->publish_state(problem);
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
  ESP_LOGCONFIG(TAG, "Alarm listener: smoke after %d patterns, CO after %d, tones above %.0f dB",
                detector_.smoke_groups, detector_.co_groups, detector_.min_level_db);
  LOG_BINARY_SENSOR("  ", "Smoke", smoke_);
  LOG_BINARY_SENSOR("  ", "CO", co_);
  LOG_BINARY_SENSOR("  ", "Microphone problem", problem_);
}

}  // namespace esphome::alarm_listener
