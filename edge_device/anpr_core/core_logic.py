import logging
import re

import cv2

import anpr_core.config as config

logger = logging.getLogger(__name__)


def validate_and_clean_plate(text):
    """
    Validate and clean license plate text according to configured PLATE_FORMAT.
    - UK: Strip non-alphanumeric, apply 7-char positional OCR correction, match UK_REGEX, format 'AB12 CDE'.
    - Non-UK: Strip non-alphanumeric, match CUSTOM_PLATE_REGEX or GENERIC_REGEX if strict validation is enabled.
    Returns: (is_valid, formatted_text)
    """
    text = re.sub(r'[^A-Z0-9]', '', text.upper())
    if not text:
        return False, None

    if config.PLATE_FORMAT == "UK":
        if config.ENABLE_CHAR_CORRECTION and len(text) == 7:
            text_list = list(text)

            for i in [0, 1, 4, 5, 6]:
                if text_list[i] in config.DICT_NUM_TO_CHAR:
                    text_list[i] = config.DICT_NUM_TO_CHAR[text_list[i]]

            for i in [2, 3]:
                if text_list[i] in config.DICT_CHAR_TO_NUM:
                    text_list[i] = config.DICT_CHAR_TO_NUM[text_list[i]]

            text = "".join(text_list)

        if config.ENABLE_STRICT_REGEX:
            match = re.search(config.UK_REGEX, text)
            if match:
                formatted = text[:4] + " " + text[4:]
                return True, formatted
            return False, None

        if len(text) == 7:
            formatted = text[:4] + " " + text[4:]
            return True, formatted
        return True, text

    if config.ENABLE_STRICT_REGEX:
        pattern = config.CUSTOM_PLATE_REGEX or config.GENERIC_REGEX
        if re.search(pattern, text):
            return True, text
        return False, None

    return True, text


def process_plate_detection(frame, vehicle_box, plate_detector, reader, annotated_frame):
    """
    Detects plate on the vehicle crop, pads it, and performs OCR.
    Returns (plate_text, avg_confidence, area) or (None, 0.0, 0).
    """
    x1, y1, x2, y2 = vehicle_box
    car_crop = frame[y1:y2, x1:x2]

    if car_crop.size == 0:
        return None, 0.0, 0

    plate_box = plate_detector.detect_plate(car_crop)
    if not plate_box:
        return None, 0.0, 0

    px, py, pw, ph = plate_box

    pad_w = int(pw * 0.1)
    pad_h = int(ph * 0.1)

    pad_px = max(0, px - pad_w)
    pad_py = max(0, py - pad_h)
    pad_pw = min(car_crop.shape[1] - pad_px, pw + 2 * pad_w)
    pad_ph = min(car_crop.shape[0] - pad_py, ph + 2 * pad_h)

    if annotated_frame is not None:
        cv2.rectangle(
            annotated_frame,
            (x1 + pad_px, y1 + pad_py),
            (x1 + pad_px + pad_pw, y1 + pad_py + pad_ph),
            (255, 0, 255),
            2,
        )

    plate_crop = car_crop[pad_py:pad_py + pad_ph, pad_px:pad_px + pad_pw]

    if plate_crop.size == 0:
        return None, 0.0, 0

    results = reader.read_text(plate_crop, det=False, enable_logic=config.ENABLE_OCR_LOGIC_LAYER)
    if not results:
        return None, 0.0, 0

    valid_texts = []
    valid_confs = []
    for (text, conf, _) in results:
        is_valid, clean_text = validate_and_clean_plate(text)
        if is_valid:
            valid_texts.append(clean_text)
            valid_confs.append(conf)

    if valid_texts:
        final_text = " ".join(valid_texts)
        avg_conf = sum(valid_confs) / len(valid_confs)
        area = pw * ph
        return final_text, avg_conf, area

    return None, 0.0, 0


class VehicleTracker:
    def __init__(self):
        # {track_id: {'reads': [], 'last_seen': 0, 'best_frame': None, 'best_frame_conf': -1.0}}
        self.vehicle_data = {}

    def update(self, track_id, frame_count):
        if track_id not in self.vehicle_data:
            self.vehicle_data[track_id] = {
                'reads': [],
                'last_seen': frame_count,
                'best_frame': None,
                'best_frame_conf': -1.0,
            }
        else:
            self.vehicle_data[track_id]['last_seen'] = frame_count

    def add_read(self, track_id, text, conf, area, frame=None):
        if track_id in self.vehicle_data:
            data = self.vehicle_data[track_id]
            data['reads'].append((text, conf, area))
            if frame is not None and conf > data['best_frame_conf']:
                data['best_frame'] = frame.copy() if hasattr(frame, "copy") else frame
                data['best_frame_conf'] = conf

    def check_exiting_vehicles(self, current_frame_count):
        """
        Checks for vehicles that haven't been seen for > 15 frames, finalizes them,
        and evicts them from memory.
        Returns a dict of finalized vehicle data.
        """
        finalized_this_frame = {}

        for t_id in list(self.vehicle_data.keys()):
            data = self.vehicle_data[t_id]

            if current_frame_count - data['last_seen'] > 15:
                reads = data['reads']
                if reads:
                    best_plate, confidence = self._finalize_vote(t_id, reads)
                    if best_plate:
                        finalized_this_frame[t_id] = {
                            'best_plate': best_plate,
                            'confidence': confidence,
                            'history': reads,
                            'best_frame': data.get('best_frame'),
                        }
                else:
                    logger.debug("Vehicle %s left frame with no valid plates read.", t_id)

                del self.vehicle_data[t_id]

        return finalized_this_frame

    def _compute_weight(self, area):
        if config.ENABLE_RESOLUTION_WEIGHTING:
            return max(float(area) / 5000.0, 1e-6)
        return 1.0

    def _finalize_vote(self, t_id, reads):
        vote_scores = {}
        vote_counts = {}
        total_weight = 0.0
        weighted_conf_sum = 0.0

        for text, conf, area in reads:
            weight = self._compute_weight(area)
            score = conf * weight if config.ENABLE_CONFIDENCE_WEIGHTING else weight

            vote_scores[text] = vote_scores.get(text, 0.0) + score
            vote_counts[text] = vote_counts.get(text, 0) + 1
            total_weight += weight
            weighted_conf_sum += float(conf) * weight

        logger.debug("Vehicle %s vote candidates: %s", t_id, vote_scores)

        final_text = max(vote_scores, key=vote_scores.get)
        vote_count = vote_counts[final_text]
        normalized_confidence = min(1.0, max(0.0, weighted_conf_sum / total_weight)) if total_weight > 0 else 0.0

        if config.ENABLE_POSITIONAL_VOTING and config.PLATE_FORMAT == "UK":
            consensus = self._positional_consensus(final_text, reads)
            if consensus:
                if config.ENABLE_STRICT_REGEX:
                    is_valid, clean_consensus = validate_and_clean_plate(consensus)
                    if is_valid and clean_consensus:
                        final_text = clean_consensus
                else:
                    final_text = consensus

        logger.info(
            "Vehicle %s finalized: %s (Conf: %.2f, Votes: %d/%d)",
            t_id,
            final_text,
            normalized_confidence,
            vote_count,
            len(reads),
        )
        return final_text, normalized_confidence

    def _positional_consensus(self, final_text, reads):
        valid_cons_reads = [
            (r[0].replace(" ", ""), r[1], r[2])
            for r in reads
            if len(r[0].replace(" ", "")) == 7
        ]

        if len(valid_cons_reads) <= 1:
            return None

        constructed_plate = []
        for i in range(7):
            char_scores = {}
            for r_text, r_conf, r_area in valid_cons_reads:
                weight = self._compute_weight(r_area)
                r_score = r_conf * weight if config.ENABLE_CONFIDENCE_WEIGHTING else weight
                char = r_text[i]
                char_scores[char] = char_scores.get(char, 0.0) + r_score

            if len(char_scores) > 1:
                sorted_chars = sorted(char_scores.items(), key=lambda x: x[1], reverse=True)
                logger.debug("Pos %d votes: %s", i, sorted_chars)

            best_char = max(char_scores, key=char_scores.get)
            constructed_plate.append(best_char)

        consensus_text = "".join(constructed_plate)
        consensus_formatted = consensus_text[:4] + " " + consensus_text[4:]

        if consensus_formatted != final_text:
            logger.info(
                "Positional consensus reconstructed '%s' (was '%s') from %d reads",
                consensus_formatted,
                final_text,
                len(valid_cons_reads),
            )
        return consensus_formatted
