"""
Test military plate detection with uploaded images.
"""
from src.indian_recognizer import get_recognizer
from src.detector import PlateDetector
import cv2
import os

def test_military_plate():
    """Test the military plate image."""
    test_images = [
        # Military plate
        ("C:/Users/vishw/.gemini/antigravity/brain/b3e6fb17-aba7-4bc8-a2e6-7ea96e850946/uploaded_image_0_1769139535997.jpg", "02B084821H"),
        # Standard plates
        ("C:/Users/vishw/.gemini/antigravity/brain/b3e6fb17-aba7-4bc8-a2e6-7ea96e850946/uploaded_image_1_1769139535997.jpg", None),
    ]
    
    recognizer = get_recognizer()
    detector = PlateDetector()
    
    print("="*60)
    print("ANPR Test - Military and Standard Plates")
    print("="*60)
    
    for img_path, expected in test_images:
        if not os.path.exists(img_path):
            print(f"[SKIP] File not found: {img_path}")
            continue
            
        img = cv2.imread(img_path)
        if img is None:
            print(f"[ERROR] Could not read: {img_path}")
            continue
        
        print(f"\nImage: {os.path.basename(img_path)}")
        
        # Try direct recognition (for cropped plate images)
        result = recognizer.recognize_with_metadata(img)
        
        print(f"  Direct OCR:")
        print(f"    Plate: {result['plate_number'] or '(none)'}")
        print(f"    Confidence: {result['confidence']*100:.1f}%")
        print(f"    Color: {result['plate_color']}")
        print(f"    Type: {result['vehicle_type']}")
        
        # Also try detection + recognition
        plates = detector.detect_plates(img)
        if plates:
            plate_imgs = detector.extract_plate_regions(img, plates)
            for i, p_img in enumerate(plate_imgs):
                res = recognizer.recognize_with_metadata(p_img)
                print(f"  Detected Plate {i+1}:")
                print(f"    Plate: {res['plate_number'] or '(none)'}")
                print(f"    Confidence: {res['confidence']*100:.1f}%")
                print(f"    Type: {res['vehicle_type']}")
        else:
            print("  No plates detected by detector")


if __name__ == "__main__":
    test_military_plate()
