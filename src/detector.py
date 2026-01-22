"""
License Plate Detector using Haar Cascade Classifier

This module provides functionality to detect license plates in images
using OpenCV's Haar Cascade classifier.
"""

import cv2
import numpy as np
from pathlib import Path


class PlateDetector:
    """
    Detects license plates in images using Haar Cascade classifier.
    
    Uses the Russian plate number cascade which works well for
    most rectangular license plates globally.
    """
    
    def __init__(self, cascade_path: str = None):
        """
        Initialize the plate detector.
        
        Args:
            cascade_path: Path to Haar Cascade XML file. If None, uses default.
        """
        if cascade_path is None:
            # Default path relative to project
            cascade_path = Path(__file__).parent.parent / "cascades" / "haarcascade_russian_plate_number.xml"
        
        self.cascade_path = str(cascade_path)
        
        if not Path(self.cascade_path).exists():
            raise FileNotFoundError(
                f"Haar Cascade file not found: {self.cascade_path}\n"
                "Please ensure the cascade file is in the 'cascades' folder."
            )
        
        self.plate_cascade = cv2.CascadeClassifier(self.cascade_path)
        
        if self.plate_cascade.empty():
            raise ValueError(f"Failed to load cascade classifier from {self.cascade_path}")
    
    def preprocess(self, image: np.ndarray) -> np.ndarray:
        """
        Preprocess image for better detection.
        
        Args:
            image: Input BGR image
            
        Returns:
            Preprocessed grayscale image
        """
        # Convert to grayscale
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        
        # Apply histogram equalization to improve contrast
        gray = cv2.equalizeHist(gray)
        
        return gray
    
    def detect_plates(self, image: np.ndarray, min_area: int = 500) -> list:
        """
        Detect license plates in an image.
        
        Args:
            image: Input BGR image (OpenCV format)
            min_area: Minimum area of detected plate to filter noise
            
        Returns:
            List of tuples (x, y, w, h) for each detected plate bounding box
        """
        # Preprocess the image
        gray = self.preprocess(image)
        
        # Detect plates with multi-scale detection
        # Parameters tuned for license plates:
        # - scaleFactor: How much the image size is reduced at each scale
        # - minNeighbors: Higher = fewer detections but higher quality
        # - minSize: Minimum possible plate size
        plates = self.plate_cascade.detectMultiScale(
            gray,
            scaleFactor=1.1,
            minNeighbors=4,
            minSize=(25, 25),
            flags=cv2.CASCADE_SCALE_IMAGE
        )
        
        # Filter plates by minimum area
        valid_plates = []
        for (x, y, w, h) in plates:
            area = w * h
            if area >= min_area:
                valid_plates.append((x, y, w, h))
        
        return valid_plates
    
    def extract_plate_regions(self, image: np.ndarray, plates: list, padding: int = 5) -> list:
        """
        Extract the plate regions from the image.
        
        Args:
            image: Original BGR image
            plates: List of (x, y, w, h) bounding boxes
            padding: Extra padding around the plate
            
        Returns:
            List of cropped plate images
        """
        plate_images = []
        h_img, w_img = image.shape[:2]
        
        for (x, y, w, h) in plates:
            # Add padding while staying within image bounds
            x1 = max(0, x - padding)
            y1 = max(0, y - padding)
            x2 = min(w_img, x + w + padding)
            y2 = min(h_img, y + h + padding)
            
            plate_img = image[y1:y2, x1:x2]
            plate_images.append(plate_img)
        
        return plate_images
    
    def draw_detections(self, image: np.ndarray, plates: list, 
                        texts: list = None, color: tuple = (0, 255, 0)) -> np.ndarray:
        """
        Draw bounding boxes and optional text on the image.
        
        Args:
            image: Input image to draw on
            plates: List of (x, y, w, h) bounding boxes
            texts: Optional list of recognized text for each plate
            color: BGR color for the bounding box
            
        Returns:
            Image with annotations drawn
        """
        annotated = image.copy()
        
        for i, (x, y, w, h) in enumerate(plates):
            # Draw rectangle around plate
            cv2.rectangle(annotated, (x, y), (x + w, y + h), color, 2)
            
            # Draw text if available
            if texts and i < len(texts) and texts[i]:
                text = texts[i]
                
                # Background for text
                font = cv2.FONT_HERSHEY_SIMPLEX
                font_scale = 0.8
                thickness = 2
                (text_w, text_h), baseline = cv2.getTextSize(text, font, font_scale, thickness)
                
                # Draw background rectangle
                cv2.rectangle(annotated, 
                            (x, y - text_h - 10), 
                            (x + text_w + 10, y), 
                            color, -1)
                
                # Draw text
                cv2.putText(annotated, text, (x + 5, y - 5), 
                           font, font_scale, (0, 0, 0), thickness)
        
        return annotated


# Convenience function for quick detection
def detect_plates_in_image(image_path: str) -> tuple:
    """
    Convenience function to detect plates in an image file.
    
    Args:
        image_path: Path to the image file
        
    Returns:
        Tuple of (image, plates) where plates is list of (x, y, w, h)
    """
    detector = PlateDetector()
    image = cv2.imread(image_path)
    
    if image is None:
        raise ValueError(f"Could not read image: {image_path}")
    
    plates = detector.detect_plates(image)
    return image, plates
