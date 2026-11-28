#!/usr/bin/python3
"""
Cycling meter: count rotations of the exercise bike and show the values
on the e-paper and the web page.

    python3 src/cycling_meter.py
"""
import logging
import os
import signal
import subprocess
import threading
import time

from gpiozero import Button

import config
import web
from meter import Meter

logger = logging.getLogger('cycling_meter')


def display_loop(meter, stop):
    """ Draw the latest values on the e-paper every second """
    try:
        from display import Display
        display = Display()
        display.init()
    except Exception:
        logger.exception("E-Paper is not available. Continue without it")
        return

    try:
        while not stop.is_set():
            display.show(meter.snapshot())
            # draw right after the main loop updates the values (x.0s), so
            # the clock on the e-paper ticks every second. A partial refresh
            # takes ~0.6s, which fits in a second
            delay = 1.1 - time.time() % 1
            stop.wait(delay - 1 if delay > 1 else delay)
    finally:
        display.close()


def main():
    # Logs go to stderr. Under systemd they are kept by journald:
    #   journalctl -u cycling-meter
    # Set LOG_LEVEL=DEBUG to see every rotation and display update.
    # The level applies only to this program's modules, not to libraries
    # (the e-paper library logs every busy wait at DEBUG).
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s %(levelname)s [%(threadName)s] %(message)s',
    )
    level = os.environ.get('LOG_LEVEL', 'INFO').upper()
    for name in ('cycling_meter', 'meter', 'display', 'web'):
        logging.getLogger(name).setLevel(level)
    logging.getLogger('werkzeug').setLevel(logging.WARNING)  # no log per request
    logger.info("Cycling meter starts")

    meter = Meter()
    stop = threading.Event()
    shutdown_requested = threading.Event()

    # GPIO: the callbacks only touch the meter's thread-safe methods or flags
    rotation_sensor = Button(config.CADENCE_PIN, pull_up=True)
    rotation_sensor.when_pressed = meter.on_rotation
    # bounce_time: with lgpio the level must stay for this time to be a press,
    # so keep it short (1s required a long press)
    reset_button = Button(config.RESET_PIN, pull_up=True, bounce_time=0.05)
    reset_button.when_pressed = meter.request_reset
    shutdown_button = Button(config.SHUTDOWN_PIN, pull_up=True, bounce_time=0.05, hold_time=1)
    shutdown_button.when_held = shutdown_requested.set

    # stop on `systemctl stop` (SIGTERM) as well as Ctrl+C
    signal.signal(signal.SIGTERM, lambda signum, frame: stop.set())

    display_thread = threading.Thread(target=display_loop, args=(meter, stop), name='display')
    display_thread.start()
    threading.Thread(target=web.run, args=(meter,), name='web', daemon=True).start()

    last_saved = time.monotonic()
    try:
        while not stop.is_set():
            # wake up at the start of each second so the elapsed time ticks evenly
            # (the wall clock is used only for this alignment)
            stop.wait(1 - time.time() % 1)
            meter.update()

            if time.monotonic() - last_saved >= config.SAVE_INTERVAL_SEC:
                meter.save()
                last_saved = time.monotonic()

            if shutdown_requested.is_set():
                logger.info("Shutdown button was held")
                break
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        meter.save()
        display_thread.join(timeout=10)
        logger.info("Cycling meter stopped")

    if shutdown_requested.is_set():
        subprocess.call(['sudo', 'shutdown', '-h', 'now'])


if __name__ == '__main__':
    main()
