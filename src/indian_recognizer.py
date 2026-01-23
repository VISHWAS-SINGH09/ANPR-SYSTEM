"""
Enhanced OCR Recognition for Indian License Plates (IMPROVED ACCURACY v2)

Features:
- Strict Indian plate format validation (SS##XX####)
- Plate color detection for vehicle classification
- Obscured/muddy plate handling
- Confidence scoring
"""

import cv2
import numpy as np
import re
import logging
from typing import Tuple, List, Dict, Optional

logger = logging.getLogger(__name__)


class IndianPlateRecognizer:
    """
    OCR recognizer optimized for Indian license plates.
    Handles various formats including spaced text.
    """
    
    # Indian state codes (including AB for testing sample plates)
    STATE_CODES = {
        'AB',  # Test/Sample plates
        'AN', 'AP', 'AR', 'AS', 'BR', 'CG', 'CH', 'DD', 'DL', 'DN',
        'GA', 'GJ', 'HP', 'HR', 'JH', 'JK', 'KA', 'KL', 'LA', 'LD',
        'MH', 'ML', 'MN', 'MP', 'MZ', 'NL', 'OD', 'OR', 'PB', 'PY', 'RJ',
        'SK', 'TN', 'TR', 'TS', 'UK', 'UP', 'WB'
    }
    
    # Strict Indian plate format patterns
    # Format: SS##XX#### (State 2 letters, District 2 digits, Series 1-2 letters, Number 4 digits)
    PLATE_PATTERNS = [
        r'^[A-Z]{2}[0-9]{2}[A-Z]{1,2}[0-9]{4}$',   # Standard: MH12AB1234
        r'^[A-Z]{2}[0-9]{2}[A-Z]{1,3}[0-9]{4}$',   # With 3 letter series: MH12ABC1234
        r'^[A-Z]{2}[0-9]{2}[0-9]{4}$',              # Old format without series: MH121234
    ]
    
    # Defense/Military plate patterns (black plates)
    # Format: NN X NNNNNN X (2 digits service + letter + 5-6 digits + optional letter)
    # Example: 02B084821H (Navy)
    DEFENSE_PATTERNS = [
        r'^[0-9]{2}[A-Z][0-9]{5,6}[A-Z]?$',    # 02B084821H, 01A12345
        r'^[0-9]{2}[A-Z]{1,2}[0-9]{4,6}[A-Z]?$', # 02AB12345H
        r'^[A-Z]?[0-9]{2}[A-Z][0-9]{5,6}[A-Z]?$', # With leading arrow as A
    ]
    
    # Defense plate symbols (↑ = upward arrow commonly used)
    DEFENSE_SYMBOLS = ['↑', '▲', '*', '⬆']
    
    # Color classification thresholds
    PLATE_COLORS = {
        'white': {'h_range': (0, 180), 's_max': 50, 'v_min': 180},
        'yellow': {'h_range': (15, 35), 's_min': 80, 'v_min': 150},
        'green': {'h_range': (35, 85), 's_min': 50, 'v_min': 80},
        'black': {'v_max': 60}
    }
    
    # Vehicle type mapping based on plate color with detailed info
    VEHICLE_TYPES = {
        'white': 'Private',
        'yellow': 'Commercial',
        'green': 'Electric',
        'black': 'Defense/Govt',
        'red': 'VIP/Govt',
        'unknown': 'Unknown'
    }
    
    # Defense vehicle subtypes based on number prefix
    DEFENSE_SUBTYPES = {
        '01': 'Army',
        '02': 'Navy', 
        '03': 'Air Force',
        '04': 'Coast Guard',
        '05': 'BSF',
        '06': 'CRPF',
        '07': 'ITBP',
        '08': 'SSB',
        '09': 'CISF',
        '10': 'NSG',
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
                det_db_box_thresh=0.3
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
        
        # Check if plate appears obscured/muddy
        is_obscured = self._detect_obscured_plate(plate_image)
        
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
        
        # Method 5: Yellow plate preprocessing (dark text on bright/yellow background)
        # Detect if plate is yellow and apply special processing
        plate_color = self.detect_plate_color(plate_image)
        if plate_color == 'yellow':
            yellow_processed = self._preprocess_yellow_plate(plate_image)
            if yellow_processed is not None:
                text_y, conf_y = self._run_ocr(yellow_processed)
                if text_y:
                    candidates.append((text_y, conf_y, 'yellow'))
        
        # Method 6: Obscured plate preprocessing (if detected)
        if is_obscured:
            cleaned = self._preprocess_obscured(plate_image)
            if cleaned is not None:
                text5, conf5 = self._run_ocr(cleaned)
                if text5:
                    # Lower confidence for obscured plates
                    candidates.append((text5, conf5 * 0.7, 'obscured'))
        
        # Clean and validate all candidates with STRICT validation
        best_result = ("", 0.0)
        
        for text, conf, method in candidates:
            cleaned = self._clean_plate_text(text)
            if cleaned:
                # Check if valid Indian plate with STRICT format
                if self._is_valid_format_strict(cleaned):
                    if conf > best_result[1]:
                        best_result = (cleaned, conf)
                        logger.info(f"Valid plate: {cleaned} (method: {method}, conf: {conf:.2f})")
        
        # If no strict civilian match, check for DEFENSE/MILITARY plates
        # These have different format: ##X#####X (e.g., 02B084821H)
        if not best_result[0]:
            for text, conf, method in candidates:
                cleaned = self._clean_defense_plate(text)
                if cleaned and self._is_valid_defense_format(cleaned):
                    if conf > best_result[1]:
                        best_result = (cleaned, conf)
                        logger.info(f"Defense plate: {cleaned} (method: {method}, conf: {conf:.2f})")
        
        # If still no match, try relaxed civilian validation
        if not best_result[0]:
            for text, conf, method in candidates:
                cleaned = self._clean_plate_text(text)
                if cleaned and len(cleaned) >= 9 and len(cleaned) <= 11:
                    # Check: Valid state code + 2 digits (district) + ends with 4 digits
                    if (cleaned[:2] in self.STATE_CODES and 
                        cleaned[2:4].isdigit() and  # District code must be 2 digits
                        cleaned[-4:].isdigit()):     # Must end with 4 digit number
                        # Apply confidence penalty for relaxed validation
                        adjusted_conf = conf * 0.7
                        if adjusted_conf > best_result[1]:
                            best_result = (cleaned, adjusted_conf)
                            logger.info(f"Relaxed valid: {cleaned} (conf: {adjusted_conf:.2f})")
        
        return best_result
    
    def recognize_with_metadata(self, plate_image: np.ndarray) -> Dict:
        """
        Recognize plate and return full metadata including color classification.
        Returns dict with: plate_number, confidence, plate_color, vehicle_type, is_obscured
        """
        result = {
            'plate_number': '',
            'confidence': 0.0,
            'plate_color': 'unknown',
            'vehicle_type': 'Unknown',
            'is_obscured': False
        }
        
        if plate_image is None or plate_image.size == 0:
            return result
        
        # Detect plate color
        result['plate_color'] = self.detect_plate_color(plate_image)
        result['vehicle_type'] = self.VEHICLE_TYPES.get(result['plate_color'], 'Unknown')
        
        # Check if obscured
        result['is_obscured'] = self._detect_obscured_plate(plate_image)
        
        # Recognize text
        plate_text, confidence = self.recognize(plate_image)
        result['plate_number'] = plate_text
        result['confidence'] = confidence
        
        # Apply penalty for obscured plates
        if result['is_obscured'] and result['confidence'] > 0:
            result['confidence'] *= 0.8
        
        # If plate matches DEFENSE format, override color detection
        # (Defense plates may have reflective surfaces that confuse color detection)
        if plate_text and self._is_valid_defense_format(plate_text):
            result['plate_color'] = 'black'
            defense_info = self._get_defense_details(plate_text)
            if defense_info:
                result['vehicle_type'] = defense_info['type']
                result['defense_subtype'] = defense_info.get('subtype', '')
                result['defense_symbol'] = defense_info.get('symbol', '')
        elif result['plate_color'] == 'black' and plate_text:
            # Also check if detected black plate has defense pattern
            defense_info = self._get_defense_details(plate_text)
            if defense_info:
                result['vehicle_type'] = defense_info['type']
                result['defense_subtype'] = defense_info.get('subtype', '')
                result['defense_symbol'] = defense_info.get('symbol', '')
        
        return result
    
    def _get_defense_details(self, plate_text: str) -> Dict:
        """
        Extract defense/military vehicle details from plate number.
        Returns type, subtype (Army/Navy/etc), and any symbols.
        """
        details = {
            'type': 'Defense/Govt',
            'subtype': '',
            'symbol': ''
        }
        
        if not plate_text:
            return details
        
        # Check for defense plate pattern (starts with 2 digits)
        if len(plate_text) >= 2 and plate_text[:2].isdigit():
            prefix = plate_text[:2]
            if prefix in self.DEFENSE_SUBTYPES:
                details['subtype'] = self.DEFENSE_SUBTYPES[prefix]
                details['type'] = f"Defense ({details['subtype']})"
            else:
                details['type'] = 'Defense/Govt'
        
        # Check for upward arrow symbol (common in military plates)
        # The OCR might detect it as 'A' at the start or end
        if plate_text.startswith('A') or plate_text.endswith('A'):
            details['symbol'] = '↑'
        
        return details
    
    def detect_plate_color(self, plate_image: np.ndarray) -> str:
        """
        Detect the dominant color of the license plate background.
        Returns: 'white', 'yellow', 'green', 'black', or 'unknown'
        """
        if plate_image is None or plate_image.size == 0:
            return 'unknown'
        
        try:
            # Convert to HSV for better color detection
            hsv = cv2.cvtColor(plate_image, cv2.COLOR_BGR2HSV)
            
            # Get the central region (avoid edges with text)
            h, w = plate_image.shape[:2]
            margin_h = max(int(h * 0.2), 2)
            margin_w = max(int(w * 0.1), 2)
            central = hsv[margin_h:h-margin_h, margin_w:w-margin_w]
            
            if central.size == 0:
                central = hsv
            
            # Calculate mean HSV values
            mean_h = np.mean(central[:, :, 0])
            mean_s = np.mean(central[:, :, 1])
            mean_v = np.mean(central[:, :, 2])
            
            logger.debug(f"Plate HSV: H={mean_h:.1f}, S={mean_s:.1f}, V={mean_v:.1f}")
            
            # Check for black plate (Defense/Govt)
            if mean_v < 60:
                return 'black'
            
            # Check for yellow plate (Commercial) - widened thresholds for various image profiles
            # Yellow can appear in H range 15-100 depending on image color profile
            if 10 <= mean_h <= 100 and mean_s > 60 and 60 < mean_v < 200:
                # Distinguish from green by checking if it's more towards yellow/orange
                if mean_h < 50 or (mean_s > 100 and mean_v > 80):
                    return 'yellow'
            
            # Check for green plate (Electric Vehicle) - tighter range
            if 40 <= mean_h <= 90 and mean_s > 40 and mean_v > 60 and mean_v < 180:
                return 'green'
            
            # Check for red plate (VIP/Govt - rare)
            if (mean_h < 10 or mean_h > 170) and mean_s > 100 and mean_v > 100:
                return 'red'
            
            # Check for white plate (Private) - low saturation, high value
            if mean_s < 50 and mean_v > 150:
                return 'white'
            
            # Default to white if high value
            if mean_v > 120:
                return 'white'
            
            return 'unknown'
            
        except Exception as e:
            logger.warning(f"Color detection error: {e}")
            return 'unknown'
    
    def _detect_obscured_plate(self, image: np.ndarray) -> bool:
        """
        Detect if plate appears obscured (muddy, dirty, damaged).
        Returns True if plate seems obscured.
        """
        try:
            if len(image.shape) == 3:
                gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            else:
                gray = image.copy()
            
            # Check contrast - obscured plates have lower contrast
            std_dev = np.std(gray)
            
            # Check for brown/muddy tones
            if len(image.shape) == 3:
                hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
                mean_s = np.mean(hsv[:, :, 1])
                mean_h = np.mean(hsv[:, :, 0])
                
                # Brown/mud colors typically have H between 10-30 and moderate S
                is_muddy = (10 <= mean_h <= 40 and 30 <= mean_s <= 120)
            else:
                is_muddy = False
            
            # Low contrast or muddy appearance suggests obscured
            is_low_contrast = std_dev < 35
            
            return is_low_contrast or is_muddy
            
        except Exception:
            return False
    
    def _preprocess_obscured(self, image: np.ndarray) -> Optional[np.ndarray]:
        """
        Special preprocessing for obscured/muddy plates.
        Apply aggressive denoising and contrast enhancement.
        """
        try:
            if len(image.shape) == 3:
                gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            else:
                gray = image.copy()
            
            # Aggressive denoising
            denoised = cv2.fastNlMeansDenoising(gray, None, h=15, templateWindowSize=7, searchWindowSize=21)
            
            # Strong CLAHE for contrast
            clahe = cv2.createCLAHE(clipLimit=4.0, tileGridSize=(4, 4))
            enhanced = clahe.apply(denoised)
            
            # Morphological operations to clean up
            kernel = np.ones((2, 2), np.uint8)
            cleaned = cv2.morphologyEx(enhanced, cv2.MORPH_OPEN, kernel)
            cleaned = cv2.morphologyEx(cleaned, cv2.MORPH_CLOSE, kernel)
            
            # Adaptive threshold
            binary = cv2.adaptiveThreshold(
                cleaned, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                cv2.THRESH_BINARY, 15, 5
            )
            
            return binary
            
        except Exception as e:
            logger.warning(f"Obscured preprocessing error: {e}")
            return None
    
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
    
    def _preprocess_grayscale(self, image: np.ndarray) -> Optional[np.ndarray]:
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
    
    def _preprocess_binary(self, image: np.ndarray) -> Optional[np.ndarray]:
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
    
    def _preprocess_yellow_plate(self, image: np.ndarray) -> Optional[np.ndarray]:
        """
        Special preprocessing for yellow plates (commercial vehicles).
        Yellow plates have dark text on bright yellow background.
        """
        try:
            # Convert to grayscale
            if len(image.shape) == 3:
                gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            else:
                gray = image.copy()
            
            # For yellow plates, we need to extract dark text from bright background
            # Use Otsu's thresholding which works well for bimodal distributions
            blur = cv2.GaussianBlur(gray, (5, 5), 0)
            _, binary = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            
            # Invert so text is white on black (better for OCR)
            inverted = cv2.bitwise_not(binary)
            
            # Clean up with morphological operations
            kernel = np.ones((2, 2), np.uint8)
            cleaned = cv2.morphologyEx(inverted, cv2.MORPH_CLOSE, kernel)
            
            return cleaned
            
        except Exception as e:
            logger.warning(f"Yellow plate preprocessing error: {e}")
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
        """
        Clean OCR output - remove spaces, special chars, and extra characters.
        Enforces maximum plate length to prevent extra digits.
        """
        if not text:
            return ""
        
        # Remove all non-alphanumeric characters (including arrow symbols ↑▲⬆)
        cleaned = re.sub(r'[^A-Za-z0-9]', '', text)
        cleaned = cleaned.upper()
        
        # Remove common OCR noise at edges (single digits/chars at start/end)
        # This helps remove artifacts
        if len(cleaned) > 10:
            # Remove leading single digits
            while cleaned and cleaned[0].isdigit() and len(cleaned) > 10:
                cleaned = cleaned[1:]
            # Remove trailing extra characters beyond valid plate length
            if len(cleaned) > 11:
                cleaned = cleaned[:11]
        
        # Fix common OCR errors for state code
        corrections_to_alpha = {
            '0': 'O', '1': 'I', '2': 'Z', '5': 'S', '8': 'B', '6': 'G'
        }
        corrections_to_digit = {
            'O': '0', 'I': '1', 'Z': '2', 'S': '5', 'B': '8', 'G': '6'
        }
        
        if len(cleaned) >= 2:
            # First 2 chars should be letters (state code)
            state = list(cleaned[:2])
            for i, char in enumerate(state):
                if char.isdigit() and char in corrections_to_alpha:
                    state[i] = corrections_to_alpha[char]
            
            # Check if valid state after correction
            state_str = ''.join(state)
            if state_str in self.STATE_CODES:
                cleaned = state_str + cleaned[2:]
        
        # Ensure last 4 characters are digits (plate number)
        if len(cleaned) >= 9:
            # Find where the final number sequence starts
            last_4 = list(cleaned[-4:])
            for i, char in enumerate(last_4):
                if char.isalpha() and char in corrections_to_digit:
                    last_4[i] = corrections_to_digit[char]
            cleaned = cleaned[:-4] + ''.join(last_4)
        
        return cleaned
    
    def _is_valid_format_strict(self, text: str) -> bool:
        """
        Check if text matches STRICT Indian plate format.
        Format: SS##XX#### (State-District-Series-Number)
        - 2 letters (state code)
        - 2 digits (district code)
        - 1-3 letters (series, usually 1-2)
        - 4 digits (registration number, NOT 5)
        """
        if not text or len(text) < 9 or len(text) > 11:
            return False
        
        # Check state code
        state = text[:2]
        if state not in self.STATE_CODES:
            return False
        
        # Check against strict patterns
        for pattern in self.PLATE_PATTERNS:
            if re.match(pattern, text):
                return True
        
        return False
    
    def _is_valid_format(self, text: str) -> bool:
        """
        Check if text matches Indian plate format (relaxed).
        More lenient for edge cases.
        """
        if not text or len(text) < 8 or len(text) > 12:
            return False
        
        # Check state code
        state = text[:2]
        if state not in self.STATE_CODES:
            return False
        
        # Check if rest has digits
        rest = text[2:]
        has_digits = any(c.isdigit() for c in rest)
        
        # Should end with digits
        ends_with_digit = text[-1].isdigit()
        
        return has_digits and ends_with_digit
    
    def _clean_defense_plate(self, text: str) -> str:
        """
        Clean OCR output for defense/military plates.
        Format: ##X#####X (e.g., 02B084821H)
        """
        if not text:
            return ""
        
        # Remove all non-alphanumeric and common OCR artifacts
        cleaned = re.sub(r'[^A-Za-z0-9]', '', text)
        cleaned = cleaned.upper()
        
        # Remove leading 'A' if it's likely an arrow symbol misread
        # Arrow ↑ is often read as 'A' or 'T' at the start
        if len(cleaned) > 10 and cleaned[0] in ['A', 'T', 'I', 'L']:
            # Check if removing it gives valid defense format
            without_first = cleaned[1:]
            if len(without_first) >= 9 and without_first[:2].isdigit():
                cleaned = without_first
        
        return cleaned
    
    def _is_valid_defense_format(self, text: str) -> bool:
        """
        Check if text matches defense/military plate format.
        Format: ##X#####X (2 digits service code + letter + 5-6 digits + optional letter)
        Examples: 02B084821H (Navy), 01A123456 (Army)
        """
        if not text or len(text) < 8 or len(text) > 12:
            return False
        
        # Check against defense patterns
        for pattern in self.DEFENSE_PATTERNS:
            if re.match(pattern, text):
                # Also verify the service code is valid
                service_code = text[:2]
                if service_code.isdigit():
                    return True
        
        return False
    
    def get_all_candidates(self, plate_image: np.ndarray) -> List[Tuple[str, float, str]]:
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
