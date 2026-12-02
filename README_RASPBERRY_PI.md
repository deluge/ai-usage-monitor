# AI Usage Monitor on a Raspberry Pi Zero W

This guide covers the Raspberry Pi specific steps. Everything both boards have in common (what the display shows, the credentials, sharing the login, common settings) is in the main [README](README.md).

## Hardware

- Raspberry Pi Zero W or Zero 2 W (the plain Zero has no Wi-Fi)
- The 1.54" OLED display ([details](README.md#the-display))
- microSD card, power supply, 7 female-to-female jumper wires (or soldered header)

For the case (optional):

- 3D printer
- 4× M2 screws or 4× M2.5 self-tapping screws (Pi)

## Case

The [`3Dprint`](3Dprint/) folder contains a 3D-printable desk case. It's a wedge: the display sits in the front face, which leans back 35° like a small monitor. The Pi lies flat on the bottom plate behind it, with its power port in the back wall. With the default settings the case is about 74 × 60 × 46 mm (W × D × H).

![Printed case on a desk, display off](docs/cases/pizero/case1_printed.jpg)

![Printed case under a monitor, showing current and weekly usage](docs/cases/pizero/case2_printed.jpg)

*The printed case, switched off and in use.*

The display drops into a frame behind the window from the inside and rests on two ledges (add a drop of hot glue at the corners if it sits loose). The bottom plate is pressed on until the two snap clips on its left and right click into the body. To open the case, pull the plate off firmly: the hooks are angled so they let go.

![Case body with display window and bottom plate with vents and snap clips](docs/cases/pizero/case1.png)

![Inside of the case body: display mount with support ledges, power port opening and clip grooves](docs/cases/pizero/case2.png)

## Setup

### 1. Set up the Raspberry Pi

Your Raspberry Pi must already be set up, and you need an SSH connection to it.

### 2. Wire the display

Pin 1 of the Pi header is the corner pin on the SD-card end of the board. Odd pins are on the inner row, even pins on the outer edge.

![Wiring diagram: OLED pins to the 40-pin Raspberry Pi header](docs/wiring.svg)

Pins 25–40 stay free. The pin order on the display itself can differ between sellers, so go by the labels printed on your board.

### 3. Install the software

```bash
sudo raspi-config nonint do_spi 0
sudo apt update
sudo apt install -y git fonts-dejavu-core python3-luma.core python3-luma.oled python3-requests

git clone https://github.com/deluge/ai-usage-monitor.git ~/ai-usage-monitor
```

The display runs with the system-wide `python3`, so the Python packages are installed with `apt` (via `sudo`) instead of a virtual environment.

### 4. Get your Claude login credentials

Follow [Get your Claude login credentials](README.md#get-your-claude-login-credentials) in the main README.

### 5. Save the credentials in the project folder

```bash
cd ~/ai-usage-monitor
nano credentials.json
chmod 600 credentials.json
```

Paste the credentials and change the value after `"expiresAt":` to `0`. The display keeps this file up to date when it refreshes the token. It is listed in `.gitignore`, so it never ends up in Git and `git pull` never touches it.

### 6. Create your settings

Create `settings.py` in the project folder, next to `credentials.json` (also listed in `.gitignore`); the display doesn't start without it. It imports the defaults from [`display_usage/settings.py`](display_usage/settings.py), which also has an example for each setting, and overrides what you need. The first line alone keeps all defaults; this example also turns the picture upside down:

```bash
nano settings.py
```

```python
from display_usage.settings import *  # noqa: F403


DISPLAY_ROTATE = 2
```

All settings and their defaults are listed under [Configuration](#configuration).

### 7. Create main.py

`main.py` starts the display. Create it in the project folder (also listed in `.gitignore`):

```bash
nano main.py
```

```python
from display_usage.display import OledM1547pPizeroW
from display_usage.monitor import UsageMonitor


monitor = UsageMonitor.create(OledM1547pPizeroW)
monitor.run()
```

`UsageMonitor.create()` sets up the display with your `settings.py`; `run()` keeps it updated.

Test it (Ctrl+C to stop):

```bash
python3 main.py
```

### 8. Start on boot

Create the service file:

```bash
sudo nano /etc/systemd/system/usage-monitor.service
```

Paste the following content, replace every `pi` with your username on the Pi, and save:

```ini
[Unit]
Description=Claude usage on OLED
Wants=network-online.target
After=network-online.target

[Service]
User=pi
WorkingDirectory=/home/pi/ai-usage-monitor
ExecStart=/usr/bin/python3 main.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

Then enable and start the service:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now usage-monitor
```

### 9. Log in again on your computer

Follow [Log in again on your computer](README.md#log-in-again-on-your-computer) in the main README.

## Updating

```bash
cd ~/ai-usage-monitor
git pull
sudo systemctl restart usage-monitor
```

Your `main.py`, `settings.py` and `credentials.json` stay untouched.

## Configuration

All settings are in `settings.py` in the project folder (step 6). Restart the service after a change: `sudo systemctl restart usage-monitor`.

The `DISPLAY_*` settings are below; `TIMEZONE_*`, `API_*`, `MONITOR_*` and the [fixed values](README.md#fixed-values) are in the main README. Leave out what you don't change. A misspelled setting stops the start with a message in the log (`journalctl -u usage-monitor`).

| Setting | Default | Meaning |
|---|---|---|
| `DISPLAY_CONTROLLER` | `"ssd1309"` | Display controller; use `"ssd1306"` if the display stays black |
| `DISPLAY_CONTRAST` | `200` | Display brightness (0–255) |
| `DISPLAY_ROTATE` | `0` | Rotation in steps of 90°; `2` turns the picture upside down |
| `DISPLAY_GPIO_DATA_COMMAND` | `24` | GPIO of the DC pin |
| `DISPLAY_GPIO_RESET` | `25` | GPIO of the RES pin |
| `DISPLAY_SPI_PORT` | `0` | SPI bus |
| `DISPLAY_SPI_DEVICE` | `0` | Chip select: `0` = CE0 (GPIO8), `1` = CE1 (GPIO7) |
| `DISPLAY_BUS_SPEED_HZ` | `8000000` | SPI clock; lower it if the picture shows glitches |
| `FONT_DIRECTORY` | `"/usr/share/fonts/truetype/dejavu/"` | Folder with `DejaVuSans.ttf` (from `fonts-dejavu-core`) |
| `PI_CONTROLLERS` | `("ssd1306", "ssd1309")` | Controllers `DISPLAY_CONTROLLER` can name |

## Troubleshooting

See also the [common problems](README.md#troubleshooting) in the main README.

| Display / log | Likely cause | Fix |
|---|---|---|
| Stays black | Wrong controller, SPI off or wiring | Set `DISPLAY_CONTROLLER = "ssd1306"`; check `ls /dev/spidev*`; recheck wiring and 3.3 V |
| `settings.py is missing next to main.py` | No `settings.py` | Create it in the project folder (step 6) |
| `No credentials` | File missing | Create `credentials.json` in the project folder (step 5) |
| `SettingsError: Unknown setting …` / `… isn't used by …` / `ValueError` / `SyntaxError` | Misspelled setting, a `DISPLAY_` setting of the other board, an invalid value or a typo in `settings.py` | Fix `settings.py` (see [Configuration](#configuration)) |
| `Loading...` forever | No network | Check Wi-Fi; see `journalctl -u usage-monitor` |
