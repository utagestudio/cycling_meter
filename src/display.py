"""
Draw the meter values on the e-paper (Waveshare 2.13inch V4)
"""
import logging
import socket
import sys
import time

from PIL import Image, ImageDraw, ImageFont

import config

if config.LIB_DIR.exists():
    sys.path.append(str(config.LIB_DIR))
from waveshare_epd import epd2in13_V4

logger = logging.getLogger(__name__)

# Button labels shown on the top edge, right below each tact switch.
# (label, x center of the switch in px, side of the label text from ▲)
# x is adjusted to the actual switch positions on the device.
# The switches are only ~60px apart, so some labels are put on the left side
# of ▲ to avoid overlapping.
BUTTON_LABELS = [
    ('電源ON', 28, 'right'),    # GPIO3  (pin 5 & 9)
    ('リセット', 159, 'left'),  # GPIO5  (pin 25 & 29)
    ('長押OFF', 222, 'left'),   # GPIO19 (pin 35 & 39), shutdown after 1s hold
]

class Display:
    def __init__(self):
        self.epd = None
        self.image = None
        self.draw = None
        self.fonts = {}
        self.last_texts = {}
        self.last_elapsed = 0
        self.full_refreshed_at = time.monotonic()
        self.ip_address = None
        self.ip_checked_at = -config.IP_REFRESH_SEC  # refresh on the first call

    def init(self):
        """ Initialize e-Paper"""
        self.epd = epd2in13_V4.EPD()
        self.epd.init()
        self.epd.Clear(0xFF)

        # Setup FONT
        font = str(config.PIC_DIR / 'Font.ttf')
        font_bold = str(config.PIC_DIR / 'Font_bold.ttf')
        self.fonts = {
            'font12': ImageFont.truetype(font, 12),
            'font15': ImageFont.truetype(font, 15),
            'font15bold': ImageFont.truetype(font_bold, 15),
            'font40bold': ImageFont.truetype(font_bold, 40)
        }

        # Initialize Screen
        self.epd.init_fast()
        self.image = Image.new('1', (self.epd.height, self.epd.width), 255)
        self.draw = ImageDraw.Draw(self.image)

        # Draw fixed elements
        self.draw_labels()
        self.epd.displayPartBaseImage(self.epd.getbuffer(self.image))

        logger.info("E-Paper initialized")


    def draw_labels(self):
        # frame
        self.draw.rectangle([(0,0),(250,122)], fill = 0xFF)
        self.draw.rectangle([(2,2),(246,120)], fill = 0x0)
        self.draw.rectangle([(4,4),(244,118)], fill = 0xFF)

        # button labels
        self.draw_button_labels()

        # labels and units
        self.draw.text((89,23), '距離', font = self.fonts['font15'], fill = 0x0)
        self.draw.text((171,23), 'km', font = self.fonts['font15'], fill = 0x0)
        self.draw.text((6,101), 'スピード', font = self.fonts['font15'], fill = 0x0)
        self.draw.text((104,101), 'km/h', font = self.fonts['font15'], fill = 0x0)
        self.draw.text((150,101), '時間', font = self.fonts['font15'], fill = 0x0)
        self.draw.text((213,65), 'kcal', font = self.fonts['font15'], fill = 0x0)
        self.draw.ellipse((15, 29, 77, 91), outline=0x0, fill = 0xFF)
        self.draw.ellipse((29, 43, 63, 77), outline=0x0, fill = 0xFF)


    def draw_button_labels(self):
        """ Draw the function of each tact switch on the top edge """
        # band
        self.draw.rectangle([(4, 4), (244, 19)], fill = 0x0)

        font = self.fonts['font12']
        triangle_width = 8
        gap = 2
        for label, x_center, side in BUTTON_LABELS:
            # ▲ pointing to the switch
            tx = int(min(max(x_center - triangle_width / 2, 6), 242 - triangle_width))
            self.draw.polygon([(tx, 15), (tx + triangle_width, 15), (tx + triangle_width / 2, 7)], fill = 0xFF)

            # label
            label_width = font.getlength(label)
            if side == 'left':
                lx = tx - gap - label_width
            else:
                lx = tx + triangle_width + gap
            self.draw.text((int(lx), 5), label, font = font, fill = 0xFF)


    def get_ip_address(self):
        """ Return own IPv4 address used for outgoing traffic, or None """
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            # connect() on UDP only selects a route; no packet is sent
            s.connect(('10.255.255.255', 1))
            return s.getsockname()[0]
        except OSError:
            return None
        finally:
            s.close()


    def refresh_ip_address(self):
        """ Refresh the IP address every IP_REFRESH_SEC seconds """
        now = time.monotonic()
        if now - self.ip_checked_at >= config.IP_REFRESH_SEC:
            ip = self.get_ip_address()
            if ip != self.ip_address:
                logger.info(f"IP address: {ip}")
            self.ip_address = ip
            self.ip_checked_at = now
        return self.ip_address


    def show(self, data):
        """ Draw the values only when the shown text changes """
        if not self.epd or not self.draw:
            return

        ip = self.refresh_ip_address()
        texts = {
            'time': data['elapsed_time'],
            'speed': f"{data['speed']:4.1f}",
            'distance': f"{data['distance']:5.2f}",
            'calories': f"{data['calories']:6.1f}",
            'cadence': f"{data['cadence']:5.1f}",
            'ip': f"IP {ip}" if ip else 'No Network',
        }
        if texts == self.last_texts:
            return

        try:
            self.draw_values(texts, data['cadence'])

            # A full refresh clears the ghosting left by partial refreshes
            is_reset = data.get('elapsed_seconds', 0) < self.last_elapsed
            if is_reset or time.monotonic() - self.full_refreshed_at >= config.EPD_FULL_REFRESH_SEC:
                self.epd.init()
                self.epd.displayPartBaseImage(self.epd.getbuffer(self.image))
                self.full_refreshed_at = time.monotonic()
                logger.debug("Display fully refreshed")
            else:
                self.epd.displayPartial(self.epd.getbuffer(self.image))
                logger.debug(f"Display updated: {texts}")

            self.last_texts = texts
            self.last_elapsed = data.get('elapsed_seconds', 0)

        except Exception:
            logger.exception("Failed to update the display")


    def draw_values(self, texts, cadence):
        """ Draw the values on the image (not sent to the e-paper yet) """
        # time
        self.draw.rectangle([(182, 101),(244, 116)], fill = 0xFF)
        self.draw.text((182, 101), texts['time'], font = self.fonts['font15bold'], fill = 0x0)

        # speed
        self.draw.rectangle([(70,101),(100, 116)], fill = 0xFF)
        self.draw.text((70, 101), texts['speed'], font = self.fonts['font15bold'], fill = 0x0)

        # distance
        self.draw.rectangle([(125, 23),(169, 38)], fill = 0xFF)
        self.draw.text((125, 23), texts['distance'], font = self.fonts['font15bold'], fill = 0x0)

        # calories
        self.draw.rectangle([(89, 40),(209, 82)], fill = 0xFF)
        self.draw.text((89, 40), texts['calories'], font = self.fonts['font40bold'], fill = 0x0)

        # ip address, right-aligned to the right edge of "kcal"
        self.draw.rectangle([(89, 86),(244, 99)], fill = 0xFF)
        self.draw.text((243, 86), texts['ip'], font = self.fonts['font12'], fill = 0x0, anchor = 'ra')

        # cadence
        self.draw.ellipse((15, 29, 77, 91), outline=0x0, fill=0xFF)
        max_cadence = 120  # 想定する最大cadence値
        cadence_ratio = min(cadence / max_cadence, 1.0)  # 0-1の範囲に正規化
        end_angle = -90 + (360 * cadence_ratio)
        self.draw.pieslice([(15, 29), (77, 91)], start=-90, end=end_angle, fill=0x0)
        self.draw.ellipse((29, 43, 63, 77), outline=0x0, fill=0xFF)
        self.draw.text((31, 54), texts['cadence'], font = self.fonts['font12'], fill = 0x0)


    def close(self):
        """ Put the e-paper to sleep """
        if self.epd:
            logger.info("E-Paper goes to sleep")
            self.epd.sleep()
            epd2in13_V4.epdconfig.module_exit(cleanup=True)
            self.epd = None
