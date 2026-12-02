# Type stubs

Type information for mypy (`make check`) of modules that don't have any: the MicroPython
modules the ESP32 code uses and luma.oled on the Pi. They only describe what this project
uses (see the MicroPython and luma.oled documentation for the rest).

`json_types.pyi` holds the project's own types of the JSON data (usage response,
credentials) as `TypedDict`s. The code imports it as `json_types` in an
`if TYPE_CHECKING:` block; at runtime the data are plain dicts.
