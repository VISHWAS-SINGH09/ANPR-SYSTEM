"""
ANPR System - Main Pipeline

Combines plate detection and text recognition into a complete
Automatic Number Plate Recognition system.
"""

import cv2
import numpy as np
from datetime import datetime
from pathlib import Path
from typing import List, Tuple, Optional

from .detector import PlateDetector
from .recognizer import PlateRecognizer


class ANPRSystem:
    """
    Complete ANPR System combining detection and recognition.
    
    This class provides a high-level interface for processing
    images and video streams to detect and read license plates.
    """
    
    def __init__(self, cascade_path: str = None, use_gpu: bool = False):
        """
        Initialize the ANPR system.
        
        Args:
            cascade_path: Optional path to Haar Cascade XML file
            use_gpu: Whether to use GPU for OCR (requires CUDA)
        """
        print("=" * 50)
        print("Initializing ANPR System...")
        print("=" * 50)
        
        # Initialize detector
        self.detector = PlateDetector(cascade_path)
        print("✓ Plate detector loaded")
        
        # Initialize recognizer
        self.recognizer = PlateRecognizer(gpu=use_gpu)
        print("✓ OCR recognizer loaded")
        
        print("=" * 50)
        print("ANPR System ready!")
        print("=" * 50)
    
    def process_image(self, image: np.ndarray) -> Tuple[np.ndarray, List[dict]]:
        """
        Process a single image for license plates.
        
        Args:
            image: Input BGR image
            
        Returns:
            Tuple of (annotated_image, results)
            where results is a list of dicts with keys:
            - 'bbox': (x, y, w, h) bounding box
            - 'text': recognized plate text
            - 'confidence': OCR confidence score
            - 'plate_image': cropped plate image
        """
        results = []
        
        # Detect plates
        plates = self.detector.detect_plates(image)
        
        if not plates:
            return image.copy(), []
        
        # Extract plate regions
        plate_images = self.detector.extract_plate_regions(image, plates)
        
        # Recognize text in each plate
        texts = []
        for plate_img in plate_images:
            text, confidence = self.recognizer.recognize_with_confidence(plate_img)
            texts.append(text)
            
            results.append({
                'bbox': plates[len(results)],
                'text': text,
                'confidence': confidence,
                'plate_image': plate_img
            })
        
        # Draw annotations
        annotated = self.detector.draw_detections(image, plates, texts)
        
        return annotated, results
    
    def process_image_file(self, image_path: str) -> Tuple[np.ndarray, List[dict]]:
        """
        Process an image file.
        
        Args:
            image_path: Path to the image file
            
        Returns:
            Tuple of (annotated_image, results)
        """
        image = cv2.imread(image_path)
        
        if image is None:
            raise ValueError(f"Could not read image: {image_path}")
        
        return self.process_image(image)
    
    def process_webcam(self, camera_id: int = 0, 
                       window_name: str = "ANPR System - Press 'q' to quit"):
        """
        Process live webcam feed for license plates.
        
        Args:
            camera_id: Camera device ID (0 for default)
            window_name: Name of the display window
        """
        print(f"\nStarting webcam (camera {camera_id})...")
        print("Press 'q' to quit, 's' to save current frame")
        
        cap = cv2.VideoCapture(camera_id)
        
        if not cap.isOpened():
            print("Error: Could not open webcam!")
            print("Make sure a camera is connected and not in use by another application.")
            return
        
        # Set camera properties for better quality
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        
        frame_count = 0
        
        while True:
            ret, frame = cap.read()
            
            if not ret:
                print("Error reading from webcam")
                break
            
            frame_count += 1
            
            # Process every 3rd frame for performance
            if frame_count % 3 == 0:
                annotated, results = self.process_image(frame)
                
                # Print detected plates to console
                for r in results:
                    if r['text']:
                        print(f"[{datetime.now().strftime('%H:%M:%S')}] "
                              f"Detected: {r['text']} (confidence: {r['confidence']:.2f})")
            else:
                annotated = frame
            
            # Add FPS counter and instructions
            cv2.putText(annotated, "Press 'q' to quit, 's' to save", 
                       (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
            
            # Show the frame
            cv2.imshow(window_name, annotated)
            
            # Handle key presses
            key = cv2.waitKey(1) & 0xFF
            
            if key == ord('q'):
                print("\nQuitting...")
                break
            elif key == ord('s'):
                # Save current frame
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                save_path = f"anpr_capture_{timestamp}.jpg"
                cv2.imwrite(save_path, annotated)
                print(f"Saved: {save_path}")
        
        cap.release()
        cv2.destroyAllWindows()
    
    def save_results(self, results: List[dict], output_dir: str = ".") -> str:
        """
        Save detection results with timestamps.
        
        Args:
            results: List of detection results
            output_dir: Directory to save results
            
        Returns:
            Path to the saved log file
        """
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)
        
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        log_file = output_path / f"anpr_log_{timestamp}.txt"
        
        with open(log_file, 'w') as f:
            f.write(f"ANPR Detection Log - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write("=" * 50 + "\n\n")
            
            for i, r in enumerate(results, 1):
                f.write(f"Detection {i}:\n")
                f.write(f"  Plate Number: {r['text'] or 'Not recognized'}\n")
                f.write(f"  Confidence: {r['confidence']:.2%}\n")
                f.write(f"  Bounding Box: {r['bbox']}\n")
                f.write("\n")
            
            f.write(f"\nTotal plates detected: {len(results)}\n")
        
        return str(log_file)


def create_system(cascade_path: str = None, use_gpu: bool = False) -> ANPRSystem:
    """
    Factory function to create an ANPR system instance.
    
    Args:
        cascade_path: Optional path to Haar Cascade file
        use_gpu: Whether to use GPU for OCR
        
    Returns:
        Configured ANPRSystem instance
    """
    return ANPRSystem(cascade_path=cascade_path, use_gpu=use_gpu)
