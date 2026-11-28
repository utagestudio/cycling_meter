#!/bin/bash
# Run the cycling meter in the foreground (for development). Stop with Ctrl+C.
# On the device, use systemd instead: see option/cycling-meter.service
exec python3 "$(dirname "$0")/src/cycling_meter.py"
