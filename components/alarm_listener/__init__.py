import esphome.codegen as cg
import esphome.config_validation as cv
from esphome.components import binary_sensor, microphone, sensor
from esphome.const import (
    CONF_FREQUENCY,
    CONF_ID,
    CONF_MICROPHONE,
    DEVICE_CLASS_CARBON_MONOXIDE,
    DEVICE_CLASS_PROBLEM,
    DEVICE_CLASS_SMOKE,
    ENTITY_CATEGORY_DIAGNOSTIC,
    UNIT_DECIBEL,
    UNIT_HERTZ,
)

DEPENDENCIES = ["microphone"]
AUTO_LOAD = ["binary_sensor", "sensor"]

CONF_SMOKE = "smoke"
CONF_CO = "carbon_monoxide"
CONF_MIC_PROBLEM = "microphone_problem"
CONF_LEVEL = "level"
CONF_DATA_PIN = "microphone_data_pin"

ns = cg.esphome_ns.namespace("alarm_listener")
AlarmListener = ns.class_("AlarmListener", cg.Component)


def _shared_pin(value):
    """A pin the microphone already owns. ESPHome's own check rejects a second use."""
    return cv.int_range(min=0, max=48)(str(value).upper().removeprefix("GPIO"))


CONFIG_SCHEMA = cv.All(
    cv.Schema(
        {
            cv.GenerateID(): cv.declare_id(AlarmListener),
            cv.Required(CONF_MICROPHONE): microphone.microphone_source_schema(),
            # Required on purpose: a loose data wire can otherwise look like a live microphone.
            cv.Required(CONF_DATA_PIN): _shared_pin,
            cv.Required(CONF_SMOKE): binary_sensor.binary_sensor_schema(
                device_class=DEVICE_CLASS_SMOKE
            ),
            cv.Required(CONF_CO): binary_sensor.binary_sensor_schema(
                device_class=DEVICE_CLASS_CARBON_MONOXIDE
            ),
            # Required on purpose: a dead microphone otherwise looks like "no alarm".
            cv.Required(CONF_MIC_PROBLEM): binary_sensor.binary_sensor_schema(
                device_class=DEVICE_CLASS_PROBLEM,
                entity_category=ENTITY_CATEGORY_DIAGNOSTIC,
            ),
            cv.Optional(CONF_FREQUENCY): sensor.sensor_schema(
                unit_of_measurement=UNIT_HERTZ,
                accuracy_decimals=0,
                entity_category=ENTITY_CATEGORY_DIAGNOSTIC,
            ),
            cv.Optional(CONF_LEVEL): sensor.sensor_schema(
                unit_of_measurement=UNIT_DECIBEL,
                accuracy_decimals=0,
                entity_category=ENTITY_CATEGORY_DIAGNOSTIC,
            ),
        }
    ).extend(cv.COMPONENT_SCHEMA),
    cv.only_on_esp32,
)


def _final_validate(config):
    microphone.final_validate_microphone_source_schema("alarm_listener", sample_rate=16000)(
        config[CONF_MICROPHONE]
    )
    return config


FINAL_VALIDATE_SCHEMA = _final_validate


async def to_code(config):
    var = cg.new_Pvariable(config[CONF_ID])
    await cg.register_component(var, config)
    cg.add(
        var.set_microphone_source(
            await microphone.microphone_source_to_code(config[CONF_MICROPHONE])
        )
    )
    cg.add(var.set_data_pin(config[CONF_DATA_PIN]))
    cg.add(var.set_smoke(await binary_sensor.new_binary_sensor(config[CONF_SMOKE])))
    cg.add(var.set_co(await binary_sensor.new_binary_sensor(config[CONF_CO])))
    cg.add(var.set_problem(await binary_sensor.new_binary_sensor(config[CONF_MIC_PROBLEM])))
    if CONF_FREQUENCY in config:
        cg.add(var.set_frequency(await sensor.new_sensor(config[CONF_FREQUENCY])))
    if CONF_LEVEL in config:
        cg.add(var.set_level(await sensor.new_sensor(config[CONF_LEVEL])))
