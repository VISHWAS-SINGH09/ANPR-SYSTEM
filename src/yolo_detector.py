"""
Enhanced License Plate Detector for Indian Plates

Uses multiple detection strategies for maximum accuracy:
1. Contour-based detection (optimized for Indian plates)
2. Morphological operations for plate region extraction
3. Color-based filtering for white/yellow plates
"""

import cv2
import numpy as np
from pathlib import Path
from typing import List, Tuple
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class EnhancedPlateDetector:
    """
    Enhanced license plate detector using multiple algorithms.
    Optimized for Indian license plates (white background, black text).
    """
    
    def __init__(self, confidence: float = 0.5):
        """
        Initialize the detector.
        
        Args:
            confidence: Minimum confidence threshold
        """
        self.confidence = confidence
        self.min_plate_width = 60
        self.min_plate_height = 20
        self.max_plate_width = 400
        self.max_plate_height = 120
        logger.info("Enhanced Plate Detector initialized")
    
    def detect_plates(self, image: np.ndarray) -> List[dict]:
        """
        Detect license plates using multiple methods.
        """
        if image is None or image.size == 0:
            return []
        
        all_detections = []
        
        # Method 1: Contour-based detection
        contour_detections = self._detect_by_contours(image)
        all_detections.extend(contour_detections)
        
        # Method 2: Morphological detection
        morph_detections = self._detect_by_morphology(image)
        all_detections.extend(morph_detections)
        
        # Method 3: Edge-based detection
        edge_detections = self._detect_by_edges(image)
        all_detections.extend(edge_detections)
        
        # Remove duplicates and overlapping detections
        filtered = self._filter_overlapping(all_detections)
        
        # Sort by confidence
        filtered.sort(key=lambda x: x['confidence'], reverse=True)
        
        return filtered[:10]  # Return top 10 candidates
    
    def _detect_by_contours(self, image: np.ndarray) -> List[dict]:
        """Contour-based plate detection."""
        detections = []
        
        # Convert to grayscale
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        
        # Apply bilateral filter
        gray = cv2.bilateralFilter(gray, 11, 17, 17)
        
        # Apply CLAHE for better contrast
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        gray = clahe.apply(gray)
        
        # Multiple threshold attempts
        for thresh_method in [cv2.THRESH_BINARY, cv2.THRESH_BINARY_INV]:
            # Adaptive thresholding
            thresh = cv2.adaptiveThreshold(
                gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                thresh_method, 11, 2
            )
            
            # Find contours
            contours, _ = cv2.findContours(thresh, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
            
            for contour in contours:
                # Get bounding rectangle
                x, y, w, h = cv2.boundingRect(contour)
                
                # Check dimensions
                if not self._is_valid_plate_size(w, h):
                    continue
                
                # Check aspect ratio (Indian plates: 2.0 to 5.0)
                aspect_ratio = w / max(h, 1)
                if aspect_ratio < 1.8 or aspect_ratio > 5.5:
                    continue
                
                # Calculate solidity
                area = cv2.contourArea(contour)
                hull = cv2.convexHull(contour)
                hull_area = cv2.contourArea(hull)
                if hull_area > 0:
                    solidity = area / hull_area
                    if solidity < 0.5:
                        continue
                
                # Extract plate region
                plate_img = image[y:y+h, x:x+w]
                
                # Check if plate-like (mostly white/light colored with dark text)
                if self._is_plate_like(plate_img):
                    confidence = self._calculate_confidence(plate_img, aspect_ratio, solidity if hull_area > 0 else 0.5)
                    detections.append({
                        'bbox': (x, y, w, h),
                        'confidence': confidence,
                        'plate_image': plate_img,
                        'method': 'contour'
                    })
        
        return detections
    
    def _detect_by_morphology(self, image: np.ndarray) -> List[dict]:
        """Morphological operation-based detection."""
        detections = []
        
        # Convert to grayscale
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        
        # Apply Sobel edge detection
        sobel_x = cv2.Sobel(gray, cv2.CV_64F, 1, 0, ksize=3)
        sobel_x = np.uint8(np.absolute(sobel_x))
        
        # Threshold
        _, thresh = cv2.threshold(sobel_x, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        
        # Morphological closing to connect edges
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (17, 3))
        morph = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel)
        
        # Find contours
        contours, _ = cv2.findContours(morph, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        for contour in contours:
            x, y, w, h = cv2.boundingRect(contour)
            
            if not self._is_valid_plate_size(w, h):
                continue
            
            aspect_ratio = w / max(h, 1)
            if aspect_ratio < 2.0 or aspect_ratio > 5.0:
                continue
            
            plate_img = image[y:y+h, x:x+w]
            
            if self._is_plate_like(plate_img):
                detections.append({
                    'bbox': (x, y, w, h),
                    'confidence': 0.6,
                    'plate_image': plate_img,
                    'method': 'morphology'
                })
        
        return detections
    
    def _detect_by_edges(self, image: np.ndarray) -> List[dict]:
        """Edge-based detection with Canny."""
        detections = []
        
        # Convert to grayscale
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        
        # Blur to reduce noise
        blurred = cv2.GaussianBlur(gray, (5, 5), 0)
        
        # Canny edge detection
        edges = cv2.Canny(blurred, 50, 150)
        
        # Dilate edges
        kernel = np.ones((3, 3), np.uint8)
        edges = cv2.dilate(edges, kernel, iterations=1)
        
        # Find contours
        contours, _ = cv2.findContours(edges, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
        
        # Sort by area
        contours = sorted(contours, key=cv2.contourArea, reverse=True)[:30]
        
        for contour in contours:
            # Approximate polygon
            peri = cv2.arcLength(contour, True)
            approx = cv2.approxPolyDP(contour, 0.02 * peri, True)
            
            # Plates are roughly rectangular (4-6 vertices)
            if len(approx) >= 4 and len(approx) <= 8:
                x, y, w, h = cv2.boundingRect(approx)
                
                if not self._is_valid_plate_size(w, h):
                    continue
                
                aspect_ratio = w / max(h, 1)
                if aspect_ratio < 2.0 or aspect_ratio > 5.0:
                    continue
                
                plate_img = image[y:y+h, x:x+w]
                
                if self._is_plate_like(plate_img):
                    detections.append({
                        'bbox': (x, y, w, h),
                        'confidence': 0.55,
                        'plate_image': plate_img,
                        'method': 'edges'
                    })
        
        return detections
    
    def _is_valid_plate_size(self, w: int, h: int) -> bool:
        """Check if dimensions are valid for a license plate."""
        return (self.min_plate_width <= w <= self.max_plate_width and
                self.min_plate_height <= h <= self.max_plate_height)
    
    def _is_plate_like(self, plate_img: np.ndarray) -> bool:
        """Check if image looks like a license plate."""
        if plate_img is None or plate_img.size == 0:
            return False
        
        try:
            # Convert to grayscale
            if len(plate_img.shape) == 3:
                gray = cv2.cvtColor(plate_img, cv2.COLOR_BGR2GRAY)
            else:
                gray = plate_img
            
            # Check if mostly light (white plate) with some dark areas (text)
            mean_val = np.mean(gray)
            std_val = np.std(gray)
            
            # Plates typically have high contrast (text on background)
            # Mean should be medium to high (light background)
            # Std should be significant (contrast between text and background)
            if mean_val > 80 and std_val > 30:
                return True
            
            # Also accept dark plates with light text
            if mean_val < 120 and std_val > 40:
                return True
            
            return False
        except Exception:
            return False
    
    def _calculate_confidence(self, plate_img: np.ndarray, aspect_ratio: float, solidity: float) -> float:
        """Calculate detection confidence."""
        confidence = 0.5
        
        # Aspect ratio bonus (ideal: 3.0-4.0 for Indian plates)
        if 2.5 <= aspect_ratio <= 4.5:
            confidence += 0.2
        
        # Solidity bonus
        if solidity > 0.7:
            confidence += 0.15
        
        # Size bonus
        h, w = plate_img.shape[:2]
        if w > 100 and h > 30:
            confidence += 0.1
        
        return min(confidence, 0.95)
    
    def _filter_overlapping(self, detections: List[dict]) -> List[dict]:
        """Remove overlapping detections, keep highest confidence."""
        if len(detections) <= 1:
            return detections
        
        # Sort by confidence
        detections.sort(key=lambda x: x['confidence'], reverse=True)
        
        filtered = []
        for det in detections:
            x1, y1, w1, h1 = det['bbox']
            
            overlap = False
            for existing in filtered:
                x2, y2, w2, h2 = existing['bbox']
                
                # Calculate IoU
                xi1 = max(x1, x2)
                yi1 = max(y1, y2)
                xi2 = min(x1 + w1, x2 + w2)
                yi2 = min(y1 + h1, y2 + h2)
                
                if xi2 > xi1 and yi2 > yi1:
                    inter_area = (xi2 - xi1) * (yi2 - yi1)
                    area1 = w1 * h1
                    area2 = w2 * h2
                    union_area = area1 + area2 - inter_area
                    
                    iou = inter_area / union_area if union_area > 0 else 0
                    
                    if iou > 0.3:  # 30% overlap threshold
                        overlap = True
                        break
            
            if not overlap:
                filtered.append(det)
        
        return filtered
    
    def draw_detections(self, image: np.ndarray, detections: List[dict], 
                       texts: List[str] = None) -> np.ndarray:
        """Draw bounding boxes on image."""
        annotated = image.copy()
        
        for i, det in enumerate(detections):
            x, y, w, h = det['bbox']
            conf = det['confidence']
            
            # Color based on recognition
            text = texts[i] if texts and i < len(texts) and texts[i] else ""
            color = (0, 255, 0) if text else (0, 165, 255)
            
            # Draw rectangle
            cv2.rectangle(annotated, (x, y), (x + w, y + h), color, 3)
            
            # Draw label
            if text:
                label = f"{text} ({conf:.0%})"
            else:
                label = f"Plate ({conf:.0%})"
            
            font = cv2.FONT_HERSHEY_SIMPLEX
            font_scale = 0.7
            thickness = 2
            (text_w, text_h), _ = cv2.getTextSize(label, font, font_scale, thickness)
            
            # Background
            cv2.rectangle(annotated, (x, y - text_h - 12), 
                         (x + text_w + 10, y), color, -1)
            # Text
            cv2.putText(annotated, label, (x + 5, y - 6), 
                       font, font_scale, (0, 0, 0), thickness)
        
        return annotated


# Alias for compatibility
YOLOPlateDetector = EnhancedPlateDetector

def get_detector(model_path: str = None, confidence: float = 0.5):
    """Factory function."""
    return EnhancedPlateDetector(confidence=confidence)
