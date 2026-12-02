.PHONY: help correct check tests coverage coverage-html devinstall mac mac-app mac-hooks esp32 esp32-install esp32-update esp32-copy esp32-settings esp32-credentials esp32-log clean

# The ESP32 tools from your PATH, otherwise the ones make devinstall put into .venv.
# Set MPREMOTE="mpremote connect /dev/cu.usbmodem1101" if more than one board is connected.
MPREMOTE ?= $(if $(shell command -v mpremote),mpremote,uv run mpremote)
MPY_CROSS ?= $(if $(shell command -v mpy-cross),mpy-cross,uv run mpy-cross)

MAC_APP = dist/AI Usage Monitor.app

# No __pycache__ folders in the project.
export PYTHONDONTWRITEBYTECODE = 1

help:
	@echo "Development:"
	@echo "  devinstall         - Install all packages required for development into .venv"
	@echo "  correct            - Format python code with ruff"
	@echo "  check              - Check code style and types (mypy) without changing files"
	@echo "  tests              - Run tests (ARGS=\"-k monitor\" passes options to pytest)"
	@echo "  coverage           - Run tests with coverage enabled"
	@echo "  coverage-html      - Run tests with coverage html export enabled"
	@echo "  clean              - Clean build related files"
	@echo ""
	@echo "macOS desktop app (see README.md):"
	@echo "  mac                - Start the desktop app"
	@echo "  mac-app            - Build $(MAC_APP), which starts the app from this folder"
	@echo "  mac-hooks          - Add the Claude Code hooks for the session dot to ~/.claude/settings.json"
	@echo ""
	@echo "ESP32 (see README_ESP32_C3.md):"
	@echo "  esp32              - Compile the ESP32 code to .mpy files in build/esp32"
	@echo "  esp32-install      - First install: driver, code, main.py, settings.py and credentials.json"
	@echo "  esp32-update       - Copy the current code and main.py (keeps settings and credentials)"
	@echo "  esp32-settings     - Copy settings.py (compiled)"
	@echo "  esp32-credentials  - Copy credentials.json (only fresh ones, see README_ESP32_C3.md)"
	@echo "  esp32-log          - Restart the board and show its log (Ctrl+] to exit)"


correct:
	uv run ruff check --fix .
	uv run ruff format .


check:
	uv run ruff format --check --diff .
	uv run ruff check .
	uv run mypy


tests:
	uv run py.test ${ARGS}


coverage:
	uv run py.test --cov ${ARGS}


coverage-html:
	uv run py.test --cov --cov-report=html ${ARGS}


devinstall:
	uv sync --locked --extra develop


mac:
	uv run --extra desktop python -m desktop.app


# The hooks tell the app whether a Claude Code session is thinking (desktop/sessions.py).
mac-hooks:
	uv run --extra desktop python -B -m desktop.sessions install


# A double-clickable app that starts desktop/app.py with this folder's .venv.
mac-app:
	uv sync --locked --inexact --extra desktop
	rm -fr "$(MAC_APP)"
	mkdir -p "$(MAC_APP)/Contents/MacOS"
	printf '%s\n' \
		'<?xml version="1.0" encoding="UTF-8"?>' \
		'<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">' \
		'<plist version="1.0"><dict>' \
		'<key>CFBundleName</key><string>AI Usage Monitor</string>' \
		'<key>CFBundleIdentifier</key><string>local.ai-usage-monitor</string>' \
		'<key>CFBundleExecutable</key><string>ai-usage-monitor</string>' \
		'<key>CFBundlePackageType</key><string>APPL</string>' \
		'<key>NSHighResolutionCapable</key><true/>' \
		'</dict></plist>' > "$(MAC_APP)/Contents/Info.plist"
	printf '#!/bin/sh\ncd "%s" && exec .venv/bin/python -B -m desktop.app\n' "$(CURDIR)" \
		> "$(MAC_APP)/Contents/MacOS/ai-usage-monitor"
	chmod +x "$(MAC_APP)/Contents/MacOS/ai-usage-monitor"


# The ESP32 gets precompiled .mpy files: compiling .py files on the board needs
# memory that MicroPython never gives back, and then TLS runs out of memory.
esp32:
	rm -fr build/esp32/
	for file in $$(find display_usage -name '*.py'); do \
		mkdir -p build/esp32/$$(dirname $$file) && \
		$(MPY_CROSS) -o build/esp32/$${file%.py}.mpy $$file || exit 1; \
	done


# Your own files (see README_ESP32_C3.md): stop with a hint if one is missing.
main.py:
	@echo "main.py is missing: create it with the code from README_ESP32_C3.md (step 7)" >&2
	@exit 1


settings.py:
	@echo "settings.py is missing: create it with your Wi-Fi as README_ESP32_C3.md shows (step 6)" >&2
	@exit 1


credentials.json:
	@echo "credentials.json is missing: save your Claude login credentials there (step 5)" >&2
	@exit 1


esp32-install: esp32 main.py settings.py credentials.json
	$(MPREMOTE) mip install ssd1306
	$(MAKE) esp32-copy
	$(MPY_CROSS) -o build/esp32/settings.mpy settings.py
	$(MPREMOTE) cp build/esp32/settings.mpy :settings.mpy + cp credentials.json :credentials.json + reset


esp32-update: esp32 main.py
	$(MAKE) esp32-copy
	$(MPREMOTE) reset


esp32-copy:
	-$(MPREMOTE) rm -r :display_usage
	$(MPREMOTE) cp -r build/esp32/display_usage : + cp main.py :main.py


esp32-settings: settings.py
	mkdir -p build/esp32
	$(MPY_CROSS) -o build/esp32/settings.mpy settings.py
	$(MPREMOTE) cp build/esp32/settings.mpy :settings.mpy + reset


esp32-credentials: credentials.json
	$(MPREMOTE) cp credentials.json :credentials.json + reset


esp32-log:
	$(MPREMOTE) reset + repl


clean:
	rm -fr build/
	rm -fr dist/
	rm -fr *.egg-info
	rm -fr htmlcov/
	rm -f .coverage coverage.xml
