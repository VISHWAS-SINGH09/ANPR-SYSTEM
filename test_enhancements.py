"""
Test script for ANPR system enhancements.
Tests: OCR, confidence score, plate color detection, vehicle classification, Excel output.
"""

from src.indian_recognizer import get_recognizer
from src.vehicle_tracker import get_tracker
from src.data_manager import get_data_manager
from src.detector import PlateDetector
import cv2

def test_anpr_enhancements():
    # Load image
    img = cv2.imread('demo_plate.jpg')
    if img is None:
        print("ERROR: Could not load demo_plate.jpg")
        return False
    
    detector = PlateDetector()
    
    # Detect plates
    plates = detector.detect_plates(img)
    plate_imgs = detector.extract_plate_regions(img, plates)
    
    print(f"Detected {len(plates)} plate(s)")
    
    if len(plates) == 0:
        print("WARNING: No plates detected in test image")
        return False
    
    # Recognize with metadata
    recognizer = get_recognizer()
    tracker = get_tracker()
    dm = get_data_manager()
    
    all_passed = True
    
    for i, plate_img in enumerate(plate_imgs):
        result = recognizer.recognize_with_metadata(plate_img)
        print(f"\n=== Plate {i+1} ===")
        print(f"  Number:      {result['plate_number']}")
        print(f"  Confidence:  {result['confidence']*100:.1f}%")
        print(f"  Plate Color: {result['plate_color']}")
        print(f"  Vehicle Type: {result['vehicle_type']}")
        print(f"  Obscured:    {result['is_obscured']}")
        
        # Verify required fields
        if not result['plate_number']:
            print("  [FAIL] No plate number detected!")
            all_passed = False
        else:
            print("  [PASS] Plate number detected")
        
        if result['confidence'] > 0:
            print("  [PASS] Confidence score available")
        else:
            print("  [WARN] Zero confidence")
        
        if result['plate_color'] != 'unknown':
            print(f"  [PASS] Plate color detected: {result['plate_color']}")
        else:
            print("  [WARN] Could not detect plate color")
        
        if result['vehicle_type'] != 'Unknown':
            print(f"  [PASS] Vehicle type classified: {result['vehicle_type']}")
        else:
            print("  [WARN] Vehicle type unknown")
        
        # Test tracker
        event, record = tracker.process_detection(
            result['plate_number'],
            confidence=result['confidence'],
            vehicle_type=result['vehicle_type'],
            plate_color=result['plate_color']
        )
        print(f"  Event: {event}")
        
        # Save to Excel
        if record:
            record_dict = record.to_dict()
            print(f"  Record dict keys: {list(record_dict.keys())}")
            
            # Verify new fields are present
            if 'confidence' in record_dict:
                print("  [PASS] Confidence in record dict")
            else:
                print("  [FAIL] Missing 'confidence' in record")
                all_passed = False
                
            if 'vehicle_type' in record_dict:
                print("  [PASS] Vehicle type in record dict")
            else:
                print("  [FAIL] Missing 'vehicle_type' in record")
                all_passed = False
                
            if 'plate_color' in record_dict:
                print("  [PASS] Plate color in record dict")
            else:
                print("  [FAIL] Missing 'plate_color' in record")
                all_passed = False
            
            dm.save_record(record_dict)
            print("  [PASS] Saved to Excel!")
    
    print("\n" + "="*50)
    if all_passed:
        print("All tests PASSED!")
    else:
        print("Some tests FAILED!")
    
    return all_passed

if __name__ == "__main__":
    test_anpr_enhancements()
