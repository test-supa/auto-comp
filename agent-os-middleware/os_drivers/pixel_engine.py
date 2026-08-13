import sys
import os
import subprocess
import json
import math
import logging
from typing import List, Dict, Any, Optional

logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')

# Try importing AppKit and Quartz for Window ID retrieval
try:
    from AppKit import NSWorkspace
    from Quartz import CGWindowListCopyWindowInfo, kCGWindowListOptionOnScreenOnly, kCGNullWindowID
    MAC_NATIVE_SUPPORT = True
except ImportError:
    MAC_NATIVE_SUPPORT = False
    logging.warning("AppKit/Quartz not available. Window-specific screenshots won't work.")

# Try importing Vision framework for OCR via objc.loadBundle
try:
    import objc
    _vision_globals = {}
    objc.loadBundle('Vision', bundle_path='/System/Library/Frameworks/Vision.framework', module_globals=_vision_globals)
    VNRecognizeTextRequest = _vision_globals['VNRecognizeTextRequest']
    VNImageRequestHandler = _vision_globals['VNImageRequestHandler']
    VNRequestTextRecognitionLevelAccurate = _vision_globals.get('VNRequestTextRecognitionLevelAccurate', 1)
    import Quartz.CoreGraphics as CG
    from Foundation import NSURL
    VISION_SUPPORT = True
except (ImportError, KeyError) as e:
    VISION_SUPPORT = False
    logging.warning(f"Vision framework not available ({e}). OCR will be disabled.")

# Try importing OpenCV for shape detection
try:
    import cv2
    import numpy as np
    OPENCV_SUPPORT = True
except ImportError:
    OPENCV_SUPPORT = False
    logging.warning("OpenCV (cv2) not available. Shape extraction will be disabled.")


def capture_window_screenshot(app_name: str) -> Dict[str, Any]:
    """
    Captures a screenshot of the specified app's frontmost window.
    Returns a dict with:
      - image_path: path to the saved PNG
      - window_x: window's X position on screen (in points)
      - window_y: window's Y position on screen (in points)
      - window_w: window's width on screen (in points)
      - window_h: window's height on screen (in points)
    """
    temp_path = "/tmp/agentOS_screenshot.png"
    window_id = None
    window_x, window_y, window_w, window_h = 0.0, 0.0, 0.0, 0.0

    if MAC_NATIVE_SUPPORT:
        try:
            options = kCGWindowListOptionOnScreenOnly
            window_list = CGWindowListCopyWindowInfo(options, kCGNullWindowID)
            
            for window in window_list:
                owner_name = window.get('kCGWindowOwnerName', '')
                if owner_name == app_name:
                    window_id = window.get('kCGWindowNumber')
                    # Extract window's absolute screen position (in points)
                    bounds = window.get('kCGWindowBounds', {})
                    window_x = float(bounds.get('X', 0))
                    window_y = float(bounds.get('Y', 0))
                    window_w = float(bounds.get('Width', 0))
                    window_h = float(bounds.get('Height', 0))
                    break
        except Exception as e:
            logging.error(f"Error finding window ID for {app_name}: {e}")

    try:
        if window_id:
            subprocess.run(['screencapture', '-l', str(window_id), temp_path], check=True)
            logging.info(f"Captured window {window_id} for app {app_name} to {temp_path}")
        else:
            logging.warning(f"Window for {app_name} not found. Capturing entire screen.")
            subprocess.run(['screencapture', '-x', temp_path], check=True)
            logging.info(f"Captured screen to {temp_path}")
        
        return {
            "image_path": temp_path,
            "window_x": window_x,
            "window_y": window_y,
            "window_w": window_w,
            "window_h": window_h,
        }
    except subprocess.CalledProcessError as e:
        logging.error(f"Failed to capture screenshot: {e}")
        raise


def extract_ocr(image_path: str) -> List[Dict[str, Any]]:
    """Extracts text from an image using Apple's Vision framework."""
    if not VISION_SUPPORT:
        logging.warning("Vision framework not available, returning empty OCR list.")
        return []

    try:
        # Load image via NSImage -> CGImage
        from AppKit import NSImage
        ns_image = NSImage.alloc().initWithContentsOfFile_(image_path)
        if not ns_image:
            logging.error(f"Could not read image at {image_path}")
            return []
        
        # Get CGImage from NSImage (returns tuple: (cgimage, rect))
        cg_result = ns_image.CGImageForProposedRect_context_hints_(None, None, None)
        if isinstance(cg_result, tuple):
            cg_image = cg_result[0]
        else:
            cg_image = cg_result
        if not cg_image:
            logging.error("Failed to create CGImage from NSImage.")
            return []

        width = CG.CGImageGetWidth(cg_image)
        height = CG.CGImageGetHeight(cg_image)

        # Create request WITHOUT completion handler (synchronous approach)
        request = VNRecognizeTextRequest.alloc().init()
        request.setRecognitionLevel_(VNRequestTextRecognitionLevelAccurate)

        # Perform the request synchronously
        image_handler = VNImageRequestHandler.alloc().initWithCGImage_options_(cg_image, None)
        try:
            image_handler.performRequests_error_([request], None)
        except Exception as req_err:
            logging.error(f"OCR request failed: {req_err}")
            return []

        # Read results directly from the request object
        observations = request.results()
        if not observations:
            return []

        results = []
        for obs in observations:
            text_candidates = obs.topCandidates_(1)
            if not text_candidates:
                continue
            
            candidate = text_candidates[0]
            text = str(candidate.string())
            confidence = float(candidate.confidence())
            
            # Bounding box in normalized coordinates (bottom-left origin)
            bbox = obs.boundingBox()
            
            # Convert to pixel coordinates (top-left origin)
            x = bbox.origin.x * width
            y = (1.0 - bbox.origin.y - bbox.size.height) * height
            w = bbox.size.width * width
            h = bbox.size.height * height
            
            results.append({
                "text": text,
                "bounds": {"x": float(x), "y": float(y), "w": float(w), "h": float(h)},
                "confidence": confidence
            })
        
        # Sort top to bottom, then left to right
        results.sort(key=lambda item: (item["bounds"]["y"], item["bounds"]["x"]))
        return results

    except Exception as e:
        logging.error(f"Error during OCR extraction: {e}")
        return []


def extract_shapes(image_path: str) -> List[Dict[str, Any]]:
    """Extracts geometric shapes from an image using OpenCV."""
    if not OPENCV_SUPPORT:
        logging.warning("OpenCV not available, returning empty shapes list.")
        return []

    try:
        img = cv2.imread(image_path)
        if img is None:
            logging.error(f"Could not load image for shape extraction: {image_path}")
            return []

        img_area = img.shape[0] * img.shape[1]
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        
        # Adaptive thresholding
        thresh = cv2.adaptiveThreshold(
            gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 11, 2
        )

        contours, hierarchy = cv2.findContours(thresh, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
        
        if hierarchy is None:
            return []
            
        hierarchy = hierarchy[0]
        
        shapes = []
        for idx, (contour, hier) in enumerate(zip(contours, hierarchy)):
            area = cv2.contourArea(contour)
            
            # Skip tiny noise or massive frame
            if area < 100 or area > 0.8 * img_area:
                continue

            # Approximate polygon
            epsilon = 0.02 * cv2.arcLength(contour, True)
            approx = cv2.approxPolyDP(contour, epsilon, True)
            vertex_count = len(approx)

            # Classify shape
            shape_type = "complex_polygon"
            if vertex_count == 3:
                shape_type = "triangle"
            elif vertex_count == 4:
                x, y, w, h = cv2.boundingRect(approx)
                aspect_ratio = float(w) / h
                if 0.95 <= aspect_ratio <= 1.05:
                    shape_type = "square"
                else:
                    shape_type = "rectangle"
            elif 5 <= vertex_count <= 8:
                shape_type = "polygon"
            elif vertex_count > 8:
                # Calculate circularity: 4 * pi * area / (perimeter * perimeter)
                perimeter = cv2.arcLength(contour, True)
                if perimeter > 0:
                    circularity = 4 * math.pi * area / (perimeter * perimeter)
                    if circularity > 0.8:
                        shape_type = "circle"

            x, y, w, h = cv2.boundingRect(contour)
            
            parent_idx = int(hier[3]) if hier[3] != -1 else None
            has_children = int(hier[2]) != -1

            shapes.append({
                "id": idx, # Temporary ID for hierarchy processing
                "bounds": {"x": int(x), "y": int(y), "w": int(w), "h": int(h)},
                "shape_type": shape_type,
                "vertex_count": int(vertex_count),
                "area": float(area),
                "parent_index_raw": parent_idx,
                "has_children": has_children
            })

        # Map raw OpenCV indices to our filtered list indices
        valid_indices = {s["id"]: i for i, s in enumerate(shapes)}
        
        for s in shapes:
            raw_parent = s.pop("parent_index_raw")
            s["parent_index"] = valid_indices.get(raw_parent) if raw_parent is not None else None
            s.pop("id")

        # Sort by area (largest first)
        shapes.sort(key=lambda s: s["area"], reverse=True)
        return shapes

    except Exception as e:
        logging.error(f"Error during shape extraction: {e}")
        return []


def is_inside(inner_bounds: Dict[str, float], outer_bounds: Dict[str, float]) -> bool:
    """Checks if inner_bounds's center is inside outer_bounds."""
    center_x = inner_bounds["x"] + inner_bounds["w"] / 2
    center_y = inner_bounds["y"] + inner_bounds["h"] / 2

    return (outer_bounds["x"] <= center_x <= outer_bounds["x"] + outer_bounds["w"]) and \
           (outer_bounds["y"] <= center_y <= outer_bounds["y"] + outer_bounds["h"])


def build_pixel_map(app_name: str) -> Dict[str, Any]:
    """
    Orchestrates image capture, OCR, shape extraction, and data linkage.
    Computes bulletproof absolute screen click coordinates for every OCR item,
    accounting for Retina scaling and window screen offset.
    """
    try:
        logging.info(f"Building pixel map for {app_name}...")
        capture_result = capture_window_screenshot(app_name)
        image_path = capture_result["image_path"]
        win_x = capture_result["window_x"]
        win_y = capture_result["window_y"]
        win_w = capture_result["window_w"]
        win_h = capture_result["window_h"]
        
        ocr_items = extract_ocr(image_path)
        logging.info(f"Extracted {len(ocr_items)} OCR items.")
        
        shape_items = extract_shapes(image_path)
        logging.info(f"Extracted {len(shape_items)} shape items.")
        
        # --- CRITICAL: Shadow-aware coordinate conversion ---
        # macOS `screencapture -l` captures the window INCLUDING its drop shadow.
        # The shadow adds extra pixels around the actual window content.
        # We must: 1) detect the Retina scale, 2) compute shadow padding, 3) subtract it.
        retina_scale = 2.0  # Default for Retina Macs
        shadow_pad_x = 0.0  # Shadow padding in pixels (per side)
        shadow_pad_y = 0.0  # Shadow padding in pixels (top)
        
        if win_w > 0 and win_h > 0 and OPENCV_SUPPORT:
            img = cv2.imread(image_path)
            if img is not None:
                img_pixel_w = img.shape[1]
                img_pixel_h = img.shape[0]
                
                # Detect true Retina scale from the closest integer ratio
                raw_scale = img_pixel_w / win_w
                retina_scale = round(raw_scale)  # Should be 2 for Retina, 1 for non-Retina
                if retina_scale < 1:
                    retina_scale = 1.0
                
                # Expected image size if there were NO shadow
                expected_w = win_w * retina_scale
                expected_h = win_h * retina_scale
                
                # Shadow padding = (actual - expected) / 2 for each side
                shadow_pad_x = (img_pixel_w - expected_w) / 2.0
                shadow_pad_y = (img_pixel_h - expected_h) / 2.0
                
                # Clamp to 0 (if image is somehow smaller than expected)
                shadow_pad_x = max(0, shadow_pad_x)
                shadow_pad_y = max(0, shadow_pad_y)
                
                logging.info(f"Retina scale: {retina_scale}x, Shadow padding: X={shadow_pad_x:.0f}px, Y={shadow_pad_y:.0f}px per side")
        
        # --- Convert OCR bounds from image-pixels to absolute screen-points ---
        for ocr in ocr_items:
            b = ocr["bounds"]
            # Step 1: Subtract shadow padding (shift coordinates to content origin)
            content_px_x = b["x"] - shadow_pad_x
            content_px_y = b["y"] - shadow_pad_y
            content_px_w = b["w"]
            content_px_h = b["h"]
            
            # Step 2: Convert from content pixels to window points
            point_x = content_px_x / retina_scale
            point_y = content_px_y / retina_scale
            point_w = content_px_w / retina_scale
            point_h = content_px_h / retina_scale
            
            # Step 3: Calculate center in window-relative points
            center_x_in_window = point_x + (point_w / 2)
            center_y_in_window = point_y + (point_h / 2)
            
            # Step 4: Add window's absolute screen position
            screen_click_x = win_x + center_x_in_window
            screen_click_y = win_y + center_y_in_window
            
            ocr["click_x"] = round(screen_click_x)
            ocr["click_y"] = round(screen_click_y)
        
        # --- Also convert shape bounds to screen coordinates ---
        for shape in shape_items:
            b = shape["bounds"]
            content_px_x = b["x"] - shadow_pad_x
            content_px_y = b["y"] - shadow_pad_y
            
            point_x = content_px_x / retina_scale
            point_y = content_px_y / retina_scale
            point_w = b["w"] / retina_scale
            point_h = b["h"] / retina_scale
            
            shape["click_x"] = round(win_x + point_x + (point_w / 2))
            shape["click_y"] = round(win_y + point_y + (point_h / 2))
        
        # --- Link OCR text to enclosing shapes ---
        linked_items = []
        unlabeled_icons = []
        shapes_with_text = set()

        for ocr in ocr_items:
            best_shape = None
            min_area = float('inf')
            
            for idx, shape in enumerate(shape_items):
                if is_inside(ocr["bounds"], shape["bounds"]):
                    if shape["area"] < min_area:
                        min_area = shape["area"]
                        best_shape = shape
                        shape_idx = idx
            
            if best_shape:
                linked_items.append({
                    "type": "text_in_shape",
                    "text_data": ocr,
                    "shape_data": best_shape
                })
                shapes_with_text.add(shape_idx)
            else:
                linked_items.append({
                    "type": "text_only",
                    "text_data": ocr
                })

        for idx, shape in enumerate(shape_items):
            if idx not in shapes_with_text and shape.get("shape_type") not in ("rectangle", "square"):
                unlabeled_icons.append(shape)

        return {
            "ocr_items": ocr_items,
            "shape_items": shape_items,
            "linked_items": linked_items,
            "unlabeled_icons": unlabeled_icons,
            "window_position": {"x": win_x, "y": win_y, "w": win_w, "h": win_h},
            "retina_scale": retina_scale,
            "shadow_padding": {"x": shadow_pad_x, "y": shadow_pad_y}
        }

    except Exception as e:
        logging.error(f"Error building pixel map: {e}")
        return {
            "ocr_items": [],
            "shape_items": [],
            "linked_items": [],
            "error": str(e)
        }


if __name__ == '__main__':
    # Add parent directory to sys.path
    import sys
    import os
    sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    
    app_to_test = "Calculator"
    print(f"Testing pixel_engine on app: {app_to_test}")
    
    result = build_pixel_map(app_to_test)
    
    print("\n--- Summary ---")
    print(f"OCR Items Found: {len(result.get('ocr_items', []))}")
    print(f"Shape Items Found: {len(result.get('shape_items', []))}")
    print(f"Linked Items: {len(result.get('linked_items', []))}")
    print(f"Potential Unlabeled Icons: {len(result.get('unlabeled_icons', []))}")
