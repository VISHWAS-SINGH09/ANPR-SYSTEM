"""
Text Recognition Module using EasyOCR

This module provides OCR functionality for extracting text from
license plate images using the EasyOCR library.
"""

import cv2
import numpy as np
import easyocr
import re


class PlateRecognizer:
    """
    Recognizes text from license plate images using EasyOCR.
    
    EasyOCR is chosen for its simplicity and good accuracy on
    varied license plate fonts without requiring Tesseract installation.
    """
    
    def __init__(self, languages: list = None, gpu: bool = False):
        """
        Initialize the OCR recognizer.
        
        Args:
            languages: List of language codes. Default is English.
            gpu: Whether to use GPU acceleration (requires CUDA)
        """
        if languages is None:
            languages = ['en']
        
        print("Initializing EasyOCR (first run may download models)...")
        self.reader = easyocr.Reader(languages, gpu=gpu, verbose=False)
        print("EasyOCR initialized successfully!")
    
    def preprocess_plate(self, plate_image: np.ndarray) -> np.ndarray:
        """
        Preprocess the plate image for better OCR accuracy.
        
        Args:
            plate_image: Cropped plate image in BGR format
            
        Returns:
            Preprocessed grayscale image
        """
        # Convert to grayscale
        gray = cv2.cvtColor(plate_image, cv2.COLOR_BGR2GRAY)
        
        # Resize if too small (EasyOCR works better with larger images)
        height, width = gray.shape
        if height < 50:
            scale = 50 / height
            gray = cv2.resize(gray, None, fx=scale, fy=scale, 
                            interpolation=cv2.INTER_CUBIC)
        
        # Apply bilateral filter to reduce noise while keeping edges sharp
        gray = cv2.bilateralFilter(gray, 11, 17, 17)
        
        # Apply adaptive thresholding for better character separation
        thresh = cv2.adaptiveThreshold(
            gray, 255, 
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C, 
            cv2.THRESH_BINARY, 11, 2
        )
        
        return thresh
    
    def clean_text(self, text: str) -> str:
        """
        Clean and normalize recognized text.
        
        Args:
            text: Raw OCR output
            
        Returns:
            Cleaned plate number
        """
        # Remove any non-alphanumeric characters except space
        text = re.sub(r'[^A-Za-z0-9\s]', '', text)
        
        # Convert to uppercase
        text = text.upper()
        
        # Remove extra whitespace
        text = ' '.join(text.split())
        
        return text.strip()
    
    def recognize(self, plate_image: np.ndarray, preprocess: bool = True) -> str:
        """
        Recognize text from a plate image.
        
        Args:
            plate_image: Cropped plate image (BGR format)
            preprocess: Whether to apply preprocessing
            
        Returns:
            Recognized and cleaned plate number text
        """
        if plate_image is None or plate_image.size == 0:
            return ""
        
        # Preprocess if requested
        if preprocess:
            processed = self.preprocess_plate(plate_image)
        else:
            processed = plate_image
        
        try:
            # Run OCR
            results = self.reader.readtext(processed)
            
            # Combine all detected text
            all_text = []
            for (bbox, text, confidence) in results:
                if confidence > 0.2:  # Filter low confidence detections
                    all_text.append(text)
            
            combined_text = ' '.join(all_text)
            cleaned = self.clean_text(combined_text)
            
            return cleaned
            
        except Exception as e:
            print(f"OCR Error: {e}")
            return ""
    
    def recognize_with_confidence(self, plate_image: np.ndarray) -> tuple:
        """
        Recognize text and return confidence score.
        
        Args:
            plate_image: Cropped plate image (BGR format)
            
        Returns:
            Tuple of (recognized_text, average_confidence)
        """
        if plate_image is None or plate_image.size == 0:
            return "", 0.0
        
        processed = self.preprocess_plate(plate_image)
        
        try:
            results = self.reader.readtext(processed)
            
            if not results:
                return "", 0.0
            
            texts = []
            confidences = []
            
            for (bbox, text, confidence) in results:
                if confidence > 0.2:
                    texts.append(text)
                    confidences.append(confidence)
            
            if not texts:
                return "", 0.0
            
            combined_text = ' '.join(texts)
            cleaned = self.clean_text(combined_text)
            avg_confidence = sum(confidences) / len(confidences)
            
            return cleaned, avg_confidence
            
        except Exception as e:
            print(f"OCR Error: {e}")
            return "", 0.0


# Singleton instance for performance (avoid re-loading models)
_recognizer_instance = None

def get_recognizer(gpu: bool = False) -> PlateRecognizer:
    """
    Get a singleton recognizer instance.
    
    Args:
        gpu: Whether to use GPU
        
    Returns:
        PlateRecognizer instance
    """
    global _recognizer_instance
    if _recognizer_instance is None:
        _recognizer_instance = PlateRecognizer(gpu=gpu)
    return _recognizer_instance
