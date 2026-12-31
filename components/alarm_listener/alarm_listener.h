#pragma once
#include <atomic>
#include <span>

#include "detector.h"
#include "esphome/components/binary_sensor/binary_sensor.h"
#include "esphome/components/microphone/microphone_source.h"
#include "esphome/components/sensor/sensor.h"
#include "esphome/core/component.h"

namespace esphome::alarm_listener {

class AlarmListener : public Component {
 public:
  void set_microphone_source(microphone::MicrophoneSource* mic) { mic_ = mic; }
  void set_data_pin(int pin) { data_pin_ = pin; }
  void set_smoke(binary_sensor::BinarySensor* s) { smoke_ = s; }
  void set_co(binary_sensor::BinarySensor* s) { co_ = s; }
  void set_problem(binary_sensor::BinarySensor* s) { problem_ = s; }
  void set_frequency(sensor::Sensor* s) { frequency_ = s; }
  void set_level(sensor::Sensor* s) { level_ = s; }

  void setup() override;
  void loop() override;
  void dump_config() override;
  float get_setup_priority() const override { return setup_priority::AFTER_CONNECTION; }

 protected:
  void on_audio_(std::span<const uint8_t> data);

  microphone::MicrophoneSource* mic_{nullptr};
  int data_pin_{-1};
  binary_sensor::BinarySensor *smoke_{nullptr}, *co_{nullptr}, *problem_{nullptr};
  sensor::Sensor *frequency_{nullptr}, *level_{nullptr};

  Detector detector_;                  // touched only by the microphone task
  uint32_t flat_ms_{0}, heard_ms_{0};  // likewise, once it is running
  // Written by the microphone task, read by loop().
  std::atomic<bool> smoke_now_{false}, co_now_{false};
  std::atomic<float> hz_{0}, db_{0}, hiss_{0};
  std::atomic<bool> had_quiet_{false};
  std::atomic<uint32_t> loud_seconds_{0};
  std::atomic<uint32_t> live_ms_{0}, last_beep_ms_{0};
  uint32_t started_ms_{0}, seen_beeps_{0}, checked_ms_{0}, reported_beep_ms_{0}, logged_hiss_ms_{0};
  float quietest_{0};
};

}  // namespace esphome::alarm_listener
