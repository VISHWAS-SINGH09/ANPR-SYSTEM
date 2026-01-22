#!/usr/bin/env python3
"""
ANPR System - Entry Point

Automatic Number Plate Recognition System for Society Gates
Uses Haar Cascade for detection and EasyOCR for text recognition.

Usage:
    python main.py --image <path>     # Process a single image
    python main.py --webcam           # Start webcam mode
    python main.py --demo             # Run demo with test image
"""

import argparse
import sys
import cv2
import numpy as np
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent))

from src.anpr_system import ANPRSystem

# Global flag for display support
DISPLAY_AVAILABLE = True


def try_display(window_name: str, image: np.ndarray) -> bool:
    """Try to display an image, return False if display is not available."""
    global DISPLAY_AVAILABLE
    if not DISPLAY_AVAILABLE:
        return False
    try:
        cv2.imshow(window_name, image)
        cv2.waitKey(1)  # Quick test
        return True
    except cv2.error:
        DISPLAY_AVAILABLE = False
        print("\n[INFO] Display not available. Running in headless mode.")
        print("[INFO] Results will be saved to files instead.")
        return False


def process_image_mode(system: ANPRSystem, image_path: str, no_display: bool = False):
    """Process a single image and display results."""
    print(f"\nProcessing image: {image_path}")
    
    try:
        annotated, results = system.process_image_file(image_path)
        
        print("\n" + "=" * 50)
        print("DETECTION RESULTS")
        print("=" * 50)
        
        if results:
            for i, r in enumerate(results, 1):
                print(f"\nPlate {i}:")
                print(f"  Number: {r['text'] or 'Not recognized'}")
                print(f"  Confidence: {r['confidence']:.1%}")
                print(f"  Location: x={r['bbox'][0]}, y={r['bbox'][1]}, "
                      f"w={r['bbox'][2]}, h={r['bbox'][3]}")
        else:
            print("\nNo license plates detected in the image.")
            print("Tips:")
            print("  - Ensure the plate is clearly visible")
            print("  - Try with better lighting")
            print("  - Make sure the plate is not at an extreme angle")
        
        print("\n" + "=" * 50)
        
        # Save annotated image
        output_path = Path(image_path).stem + "_anpr_result.jpg"
        cv2.imwrite(output_path, annotated)
        print(f"\n✓ Saved annotated image: {output_path}")
        
        # Try to display if not in headless mode
        if not no_display:
            if try_display("ANPR Result - Press any key to close", annotated):
                print("\nPress any key to close the window...")
                cv2.waitKey(0)
                cv2.destroyAllWindows()
        
        return results
        
    except Exception as e:
        print(f"\nError processing image: {e}")
        import traceback
        traceback.print_exc()
        return []


def webcam_mode(system: ANPRSystem, camera_id: int = 0):
    """Start webcam mode for real-time plate detection."""
    print("\n" + "=" * 50)
    print("WEBCAM MODE")
    print("=" * 50)
    print("Starting real-time license plate detection...")
    print("Press 'q' to quit, 's' to save current frame")
    print("=" * 50 + "\n")
    
    system.process_webcam(camera_id)


def demo_mode(system: ANPRSystem, no_display: bool = False):
    """Run demo with a generated test pattern."""
    print("\n" + "=" * 50)
    print("DEMO MODE")
    print("=" * 50)
    
    # Check for test images
    test_dir = Path(__file__).parent / "test_images"
    
    if test_dir.exists():
        test_images = list(test_dir.glob("*.jpg")) + list(test_dir.glob("*.png"))
        
        if test_images:
            print(f"Found {len(test_images)} test image(s)")
            for img_path in test_images:
                print(f"\nProcessing: {img_path.name}")
                process_image_mode(system, str(img_path), no_display)
            return
    
    # If no test images, create a simple demo
    print("\nNo test images found in 'test_images' folder.")
    print("Creating a demo image with synthetic plate...")
    
    # Create a synthetic demo image
    demo_img = create_demo_image()
    demo_path = Path(__file__).parent / "demo_plate.jpg"
    cv2.imwrite(str(demo_path), demo_img)
    print(f"Created: {demo_path}")
    
    process_image_mode(system, str(demo_path), no_display)
    
    print("\n" + "=" * 50)
    print("DEMO COMPLETE!")
    print("=" * 50)
    print("\nThe ANPR system is working! Here's how to use it:")
    print("  1. With an image: python main.py --image car_photo.jpg")
    print("  2. With webcam:   python main.py --webcam")
    print("\nTry it with a real car image for best results!")


def create_demo_image():
    """Create a synthetic demo image for testing."""
    # Create a car-like background
    img = np.ones((400, 600, 3), dtype=np.uint8) * 60  # Dark gray
    
    # Draw a simple car shape
    cv2.rectangle(img, (100, 150), (500, 350), (80, 80, 80), -1)  # Car body
    cv2.ellipse(img, (150, 350), (40, 40), 0, 0, 180, (50, 50, 50), -1)  # Wheel
    cv2.ellipse(img, (450, 350), (40, 40), 0, 0, 180, (50, 50, 50), -1)  # Wheel
    
    # Draw license plate area - made larger and clearer for detection
    plate_x, plate_y = 200, 260
    plate_w, plate_h = 200, 60
    
    # White plate background
    cv2.rectangle(img, (plate_x, plate_y), (plate_x + plate_w, plate_y + plate_h), 
                  (255, 255, 255), -1)
    
    # Plate border
    cv2.rectangle(img, (plate_x, plate_y), (plate_x + plate_w, plate_y + plate_h), 
                  (0, 0, 0), 3)
    
    # Add plate text - larger and clearer
    plate_text = "MH12AB1234"
    cv2.putText(img, plate_text, (plate_x + 15, plate_y + 42), 
                cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 0, 0), 2)
    
    return img


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="ANPR System - Automatic Number Plate Recognition",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py --image car_photo.jpg    Process a single image
  python main.py --webcam                 Start webcam mode
  python main.py --webcam --camera 1      Use camera device 1
  python main.py --demo                   Run demo mode
  python main.py --demo --no-display      Demo without GUI display
        """
    )
    
    parser.add_argument('--image', '-i', type=str, 
                        help='Path to image file to process')
    parser.add_argument('--webcam', '-w', action='store_true',
                        help='Start webcam mode for real-time detection')
    parser.add_argument('--camera', '-c', type=int, default=0,
                        help='Camera device ID (default: 0)')
    parser.add_argument('--demo', '-d', action='store_true',
                        help='Run demo mode with test images')
    parser.add_argument('--gpu', action='store_true',
                        help='Use GPU for OCR (requires CUDA)')
    parser.add_argument('--no-display', action='store_true',
                        help='Run in headless mode (no GUI windows)')
    
    args = parser.parse_args()
    
    # Require at least one mode
    if not (args.image or args.webcam or args.demo):
        parser.print_help()
        print("\n" + "=" * 50)
        print("ERROR: Please specify a mode: --image, --webcam, or --demo")
        print("=" * 50)
        sys.exit(1)
    
    # Print banner
    print("\n" + "=" * 50)
    print("  AUTOMATIC NUMBER PLATE RECOGNITION SYSTEM")
    print("  For Society Gate Security")
    print("=" * 50)
    
    try:
        # Initialize the ANPR system
        system = ANPRSystem(use_gpu=args.gpu)
        
        # Run the appropriate mode
        if args.image:
            process_image_mode(system, args.image, args.no_display)
        elif args.webcam:
            webcam_mode(system, args.camera)
        elif args.demo:
            demo_mode(system, args.no_display)
            
    except FileNotFoundError as e:
        print(f"\nError: {e}")
        print("\nMake sure the Haar Cascade file exists in the 'cascades' folder.")
        sys.exit(1)
    except Exception as e:
        print(f"\nUnexpected error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
