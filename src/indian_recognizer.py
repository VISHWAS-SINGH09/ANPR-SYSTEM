"""
Enhanced OCR Recognition for Indian License Plates (IMPROVED ACCURACY)

Handles spaced plates, multiple preprocessing, and relaxed validation.
"""

import cv2
import numpy as np
import re
import logging
from typing import Tuple, List

logger = logging.getLogger(__name__)


class IndianPlateRecognizer:
    """
    OCR recognizer optimized for Indian license plates.
    Handles various formats including spaced text.
    """
    
    # Indian state codes
    STATE_CODES = {
        'AN', 'AP', 'AR', 'AS', 'BR', 'CG', 'CH', 'DD', 'DL', 'DN',
        'GA', 'GJ', 'HP', 'HR', 'JH', 'JK', 'KA', 'KL', 'LA', 'LD',
        'MH', 'ML', 'MN', 'MP', 'MZ', 'NL', 'OD', 'OR', 'PB', 'PY', 'RJ',
        'SK', 'TN', 'TR', 'TS', 'UK', 'UP', 'WB'
    }
    
    def __init__(self, use_gpu: bool = False):
        """Initialize the recognizer."""
        self.use_gpu = use_gpu
        self.reader = None
        self.ocr_type = None
        self._initialize_ocr()
    
    def _initialize_ocr(self):
        """Initialize OCR engine with best available option."""
        # Try PaddleOCR
        try:
            from paddleocr import PaddleOCR
            logger.info("Initializing PaddleOCR...")
            self.reader = PaddleOCR(
                use_angle_cls=True,
                lang='en',
                use_gpu=self.use_gpu,
                show_log=False,
                det_db_thresh=0.3,
                det_db_box_thresh=0.3,
                rec_algorithm='CRNN'
            )
            self.ocr_type = 'paddle'
            logger.info("PaddleOCR ready!")
            return
        except Exception as e:
            logger.warning(f"PaddleOCR failed: {e}")
        
        # Try EasyOCR
        try:
            import easyocr
            logger.info("Initializing EasyOCR...")
            self.reader = easyocr.Reader(['en'], gpu=self.use_gpu, verbose=False)
            self.ocr_type = 'easy'
            logger.info("EasyOCR ready!")
            return
        except Exception as e:
            logger.warning(f"EasyOCR failed: {e}")
        
        logger.error("No OCR engine available!")
        self.reader = None
        self.ocr_type = None
    
    def recognize(self, plate_image: np.ndarray) -> Tuple[str, float]:
        """
        Recognize text from plate image.
        Returns cleaned plate text and confidence.
        """
        if self.reader is None or plate_image is None or plate_image.size == 0:
            return "", 0.0
        
        # Try multiple preprocessing methods
        candidates = []
        
        # Resize image for better OCR
        plate_image = self._resize_for_ocr(plate_image)
        
        # Method 1: Original
        text1, conf1 = self._run_ocr(plate_image)
        if text1:
            candidates.append((text1, conf1, 'original'))
        
        # Method 2: Grayscale enhanced
        gray = self._preprocess_grayscale(plate_image)
        if gray is not None:
            text2, conf2 = self._run_ocr(gray)
            if text2:
                candidates.append((text2, conf2, 'grayscale'))
        
        # Method 3: Binary threshold
        binary = self._preprocess_binary(plate_image)
        if binary is not None:
            text3, conf3 = self._run_ocr(binary)
            if text3:
                candidates.append((text3, conf3, 'binary'))
        
        # Method 4: Inverted
        if binary is not None:
            inverted = cv2.bitwise_not(binary)
            text4, conf4 = self._run_ocr(inverted)
            if text4:
                candidates.append((text4, conf4, 'inverted'))
        
        # Clean and validate all candidates
        best_result = ("", 0.0)
        
        for text, conf, method in candidates:
            cleaned = self._clean_plate_text(text)
            if cleaned:
                # Check if valid Indian plate
                if self._is_valid_format(cleaned):
                    if conf > best_result[1]:
                        best_result = (cleaned, conf)
                        logger.info(f"Valid plate: {cleaned} (method: {method}, conf: {conf:.2f})")
        
        # If no valid result, try with relaxed validation
        if not best_result[0]:
            for text, conf, method in candidates:
                cleaned = self._clean_plate_text(text)
                if cleaned and len(cleaned) >= 6:
                    # Accept if starts with valid state code
                    if cleaned[:2] in self.STATE_CODES:
                        best_result = (cleaned, conf * 0.8)
                        logger.info(f"Relaxed valid: {cleaned}")
                        break
        
        return best_result
    
    def _resize_for_ocr(self, image: np.ndarray) -> np.ndarray:
        """Resize image for optimal OCR."""
        h, w = image.shape[:2]
        
        # Ensure minimum height
        if h < 60:
            scale = 60 / h
            image = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
        
        # Limit maximum size
        elif h > 200:
            scale = 200 / h
            image = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        
        return image
    
    def _preprocess_grayscale(self, image: np.ndarray) -> np.ndarray:
        """Grayscale with contrast enhancement."""
        try:
            if len(image.shape) == 3:
                gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            else:
                gray = image.copy()
            
            # Denoise
            gray = cv2.bilateralFilter(gray, 9, 75, 75)
            
            # CLAHE for contrast
            clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
            enhanced = clahe.apply(gray)
            
            return enhanced
        except Exception:
            return None
    
    def _preprocess_binary(self, image: np.ndarray) -> np.ndarray:
        """Binary threshold preprocessing."""
        try:
            gray = self._preprocess_grayscale(image)
            if gray is None:
                return None
            
            # Adaptive threshold
            binary = cv2.adaptiveThreshold(
                gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                cv2.THRESH_BINARY, 11, 2
            )
            
            return binary
        except Exception:
            return None
    
    def _run_ocr(self, image: np.ndarray) -> Tuple[str, float]:
        """Run OCR on image."""
        try:
            if self.ocr_type == 'paddle':
                return self._ocr_paddle(image)
            else:
                return self._ocr_easy(image)
        except Exception as e:
            logger.error(f"OCR error: {e}")
            return "", 0.0
    
    def _ocr_paddle(self, image: np.ndarray) -> Tuple[str, float]:
        """PaddleOCR recognition."""
        # Convert grayscale to RGB if needed
        if len(image.shape) == 2:
            image = cv2.cvtColor(image, cv2.COLOR_GRAY2RGB)
        
        result = self.reader.ocr(image, cls=True)
        
        if not result or not result[0]:
            return "", 0.0
        
        texts = []
        confs = []
        
        for line in result[0]:
            if line and len(line) >= 2:
                text = line[1][0]
                conf = line[1][1]
                texts.append(text)
                confs.append(conf)
        
        if not texts:
            return "", 0.0
        
        # Combine all text (for spaced plates)
        combined = ''.join(texts)
        avg_conf = sum(confs) / len(confs)
        
        return combined, avg_conf
    
    def _ocr_easy(self, image: np.ndarray) -> Tuple[str, float]:
        """EasyOCR recognition."""
        result = self.reader.readtext(image, detail=1)
        
        if not result:
            return "", 0.0
        
        texts = []
        confs = []
        
        for item in result:
            if len(item) >= 3:
                texts.append(item[1])
                confs.append(item[2])
        
        if not texts:
            return "", 0.0
        
        combined = ''.join(texts)
        avg_conf = sum(confs) / len(confs)
        
        return combined, avg_conf
    
    def _clean_plate_text(self, text: str) -> str:
        """Clean OCR output - remove spaces and special chars."""
        if not text:
            return ""
        
        # Remove all non-alphanumeric characters
        cleaned = re.sub(r'[^A-Za-z0-9]', '', text)
        cleaned = cleaned.upper()
        
        # Fix common OCR errors
        corrections = {
            'O': '0', 'I': '1', 'Z': '2', 'S': '5', 'B': '8', 'G': '6',
            '0': 'O', '1': 'I', '2': 'Z', '5': 'S', '8': 'B', '6': 'G'
        }
        
        # First 2 chars should be letters (state code)
        if len(cleaned) >= 2:
            state = list(cleaned[:2])
            for i, char in enumerate(state):
                if char.isdigit():
                    if char in corrections:
                        state[i] = corrections[char]
            
            # Check if valid state after correction
            state_str = ''.join(state)
            if state_str in self.STATE_CODES:
                cleaned = state_str + cleaned[2:]
        
        return cleaned
    
    def _is_valid_format(self, text: str) -> bool:
        """
        Check if text matches Indian plate format.
        More relaxed validation for better accuracy.
        """
        if not text or len(text) < 6 or len(text) > 12:
            return False
        
        # Check state code
        state = text[:2]
        if state not in self.STATE_CODES:
            return False
        
        # Check if rest has digits
        rest = text[2:]
        has_digits = any(c.isdigit() for c in rest)
        
        return has_digits
    
    def get_all_candidates(self, plate_image: np.ndarray) -> List[Tuple[str, float]]:
        """Get all OCR candidates for debugging."""
        candidates = []
        
        plate_image = self._resize_for_ocr(plate_image)
        
        # Original
        text, conf = self._run_ocr(plate_image)
        if text:
            candidates.append((self._clean_plate_text(text), conf, 'original'))
        
        # Grayscale
        gray = self._preprocess_grayscale(plate_image)
        if gray is not None:
            text, conf = self._run_ocr(gray)
            if text:
                candidates.append((self._clean_plate_text(text), conf, 'grayscale'))
        
        # Binary
        binary = self._preprocess_binary(plate_image)
        if binary is not None:
            text, conf = self._run_ocr(binary)
            if text:
                candidates.append((self._clean_plate_text(text), conf, 'binary'))
        
        return candidates


def get_recognizer(use_gpu: bool = False) -> IndianPlateRecognizer:
    """Factory function."""
    return IndianPlateRecognizer(use_gpu=use_gpu)
