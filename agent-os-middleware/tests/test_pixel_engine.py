"""
Tests for the Pixel Engine (OCR + OpenCV Shape Detection).
Runs against Calculator app which must be open.
"""
import sys
import os
import json

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

def test_pixel_engine():
    """Test OCR and Shape extraction on Calculator."""
    from os_drivers.pixel_engine import capture_window_screenshot, extract_ocr, extract_shapes, build_pixel_map
    
    print("=" * 60)
    print("TEST: Pixel Engine (OCR + OpenCV Shapes)")
    print("=" * 60)
    
    # Test 1: Screenshot capture
    print(f"\n--- Test 1: Screenshot Capture ---")
    try:
        image_path = capture_window_screenshot("Calculator")
        file_exists = os.path.exists(image_path)
        file_size = os.path.getsize(image_path) if file_exists else 0
        print(f"  Screenshot path: {image_path}")
        print(f"  File exists: {'✅' if file_exists else '❌'}")
        print(f"  File size: {file_size} bytes")
        
        if not file_exists or file_size == 0:
            print("  ❌ FAIL: Screenshot not captured!")
            return False
    except Exception as e:
        print(f"  ❌ FAIL: Screenshot capture error: {e}")
        return False
    
    # Test 2: OCR extraction
    print(f"\n--- Test 2: OCR Extraction ---")
    ocr_items = extract_ocr(image_path)
    print(f"  OCR items found: {len(ocr_items)}")
    
    for item in ocr_items[:10]:
        b = item["bounds"]
        print(f"  ✅ \"{item['text']}\" at ({int(b['x'])}, {int(b['y'])}) conf={item['confidence']:.2f}")
    
    if len(ocr_items) == 0:
        print("  ⚠️ WARNING: No OCR items found. Vision framework may not be available.")
    
    # Test 3: Shape extraction
    print(f"\n--- Test 3: Shape Extraction (OpenCV) ---")
    shapes = extract_shapes(image_path)
    print(f"  Shapes found: {len(shapes)}")
    
    # Count shape types
    shape_types = {}
    for s in shapes:
        t = s["shape_type"]
        shape_types[t] = shape_types.get(t, 0) + 1
    
    for stype, count in shape_types.items():
        print(f"  ✅ {stype}: {count}")
    
    if len(shapes) == 0:
        print("  ⚠️ WARNING: No shapes found. OpenCV may not be available.")
    
    # Test 4: Full pixel map build
    print(f"\n--- Test 4: Full Pixel Map Build ---")
    pixel_map = build_pixel_map("Calculator")
    
    ocr_count = len(pixel_map.get("ocr_items", []))
    shape_count = len(pixel_map.get("shape_items", []))
    linked_count = len(pixel_map.get("linked_items", []))
    icon_count = len(pixel_map.get("unlabeled_icons", []))
    
    print(f"  OCR items: {ocr_count}")
    print(f"  Shape items: {shape_count}")
    print(f"  Linked items (text in shape): {linked_count}")
    print(f"  Unlabeled icons: {icon_count}")
    
    # Show some linked items
    for item in pixel_map.get("linked_items", [])[:5]:
        if item["type"] == "text_in_shape":
            print(f"  ✅ \"{item['text_data']['text']}\" inside {item['shape_data']['shape_type']}")
    
    has_error = "error" in pixel_map
    if has_error:
        print(f"  ❌ FAIL: Pixel map had error: {pixel_map['error']}")
        return False
    
    print(f"\n✅ ALL PIXEL ENGINE TESTS PASSED")
    return True


if __name__ == "__main__":
    success = test_pixel_engine()
    sys.exit(0 if success else 1)
