"""
Settings shared by all modules.
Paths are resolved from this file, so the programs work from any directory.
"""
from pathlib import Path

# Paths
ROOT_DIR = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT_DIR / 'src'
LOG_DIR = ROOT_DIR / 'log'
DATA_FILE = LOG_DIR / 'cycling_data.json'
PIC_DIR = SRC_DIR / 'pic'      # Font.ttf, Font_bold.ttf
LIB_DIR = SRC_DIR / 'lib'      # waveshare_epd
TEMPLATE_DIR = ROOT_DIR / 'templates'

# GPIO (BCM numbers)
CADENCE_PIN = 20   # rotation sensor
RESET_PIN = 5      # reset button
SHUTDOWN_PIN = 19  # shutdown button (hold 1s)

# Calculation
WHEEL_CIRCUMFERENCE_M = 4.45   # distance per rotation
CALORIES_PER_ROTATION = 0.065  # kcal per rotation
CADENCE_WINDOW_SEC = 10        # cadence is calculated from rotations in this window
# A signal is counted only after this quiet time since the last signal;
# others are chattering of the sensor (measured: bursts of 1-100ms).
# 0.1s = 600rpm, far above human cadence
MIN_ROTATION_INTERVAL_SEC = 0.1

# Timing
SAVE_INTERVAL_SEC = 10   # save the data at this interval
IP_REFRESH_SEC = 30      # Wi-Fi may connect after boot
EPD_FULL_REFRESH_SEC = 30 * 60  # full refresh of the e-paper to clear ghosting

# Web
WEB_PORT = 5000
