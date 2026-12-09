"""Constants for Enbrighten Cafe Lights Color Designer."""

DOMAIN = "enbrightencafelights_color_designer"

# How values reach the string: LocalTuya's set_dp action, or tuya-local's
# Scene value text entity. Entries made before 2026.12.9 have no backend: LocalTuya.
CONF_BACKEND = "backend"
BACKEND_LOCALTUYA = "localtuya"
BACKEND_TUYA_LOCAL = "tuya_local"
# LocalTuya: the device id and scene datapoint to send to, and optionally its
# scene select (whose raw_state attribute is read for Current value).
CONF_SOURCE_ENTITY = "source_entity"
CONF_TUYA_DEVICE_ID = "tuya_device_id"
CONF_DP = "dp"
# tuya-local: the string's Scene value text entity (datapoint 106).
CONF_TUYA_LOCAL_ENTITY = "tuya_local_entity"
# The scene datapoint on these lights.
DEFAULT_DP = 106
CONF_LED_COUNT = "led_count"
CONF_PATTERNS = "patterns"
# Set once the default white patterns have been added, so deleted ones stay deleted.
CONF_DEFAULTS_ADDED = "default_patterns_added"
# Set once this string's patterns have been merged into the list shared by every
# string with the same number of LEDs.
CONF_PATTERNS_SHARED = "patterns_shared"

# Keys inside one stored pattern
P_NAME = "name"
P_EFFECT = "effect"
P_HEADER = "header"
P_SPEED = "speed"
P_BRIGHTNESS = "brightness"  # percent, 1-100
P_COLORS = "colors"  # list of 8-hex tokens

COLOR_NONE = "none"
COLOR_RGB = "rgb"
