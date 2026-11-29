import logging
import re

from paddleocr import PaddleOCR

import anpr_core.config as config

# Suppress PaddleOCR logging
logging.getLogger("ppocr").setLevel(logging.ERROR)
logger = logging.getLogger(__name__)


class PaddleLicenseReader:
    def __init__(self, lang='en'):
        """
        Initialize the PaddleLicenseReader.
        :param lang: Language code (default 'en').
        """
        logger.info("Loading PaddleOCR model...")
        # use_angle_cls=True enables orientation classification (useful for rotated plates)
        self.ocr = PaddleOCR(use_angle_cls=True, lang=lang)

    def format_license(self, text):
        """
        Format the license plate text according to standard UK format (LLNN LLL).
        Applies character mapping to correct common OCR errors.
        """
        text = re.sub(r'[^a-zA-Z0-9]', '', text).upper()

        if len(text) != 7:
            return text

        text_list = list(text)

        # Expected format: L L N N L L L (indices 0,1,4,5,6 letters; 2,3 numbers)
        for i in [0, 1, 4, 5, 6]:
            if text_list[i] in config.DICT_NUM_TO_CHAR:
                text_list[i] = config.DICT_NUM_TO_CHAR[text_list[i]]

        for i in [2, 3]:
            if text_list[i] in config.DICT_CHAR_TO_NUM:
                text_list[i] = config.DICT_CHAR_TO_NUM[text_list[i]]

        return "".join(text_list)

    def read_text(self, image, det=True, enable_logic=False):
        """
        Read text from an image.
        :param image: Input image (vehicle crop or plate crop).
        :param det: Whether to use Paddle's text detector. Set False if image is already a cropped plate.
        :param enable_logic: Whether to apply UK format logic/correction.
        :return: List of tuples [(text, confidence, box), ...]
        """
        if det:
            result = self.ocr.ocr(image, det=True, cls=True)
        else:
            result = self.ocr.ocr(image, det=False, cls=True)

        detections = []
        raw_detections = []

        if det:
            if result and result[0]:
                for line in result[0]:
                    box = line[0]
                    text_info = line[1]
                    raw_detections.append((text_info[0], text_info[1], box))
        else:
            if result and result[0]:
                for item in result:
                    if isinstance(item, list):
                        for subitem in item:
                            raw_detections.append((subitem[0], subitem[1], None))
                    elif isinstance(item, tuple):
                        raw_detections.append((item[0], item[1], None))

        for text, confidence, box in raw_detections:
            if confidence > 0.5:
                if enable_logic:
                    text = self.format_license(text)
                detections.append((text, confidence, box))

        return detections
