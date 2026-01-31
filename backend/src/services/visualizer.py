"""
Visualization service - generates annotated images with parts and damage overlays
"""
import cv2
import numpy as np
import base64
from typing import List, Dict, Any, Optional, Tuple
from ..config import PART_COLORS, DAMAGE_COLORS


def draw_parts_visualization(
    image_path: str,
    parts: List[Dict[str, Any]],
    line_thickness: int = 3,
    font_scale: float = 0.9
) -> np.ndarray:
    """
    Draw bounding boxes for detected car parts.
    
    Args:
        image_path: Path to the original image
        parts: List of part detections with 'class', 'confidence', 'bbox'
        line_thickness: Thickness of bounding box lines
        font_scale: Scale of label text
        
    Returns:
        Annotated image as numpy array
    """
    img = cv2.imread(image_path)
    if img is None:
        raise ValueError(f"Could not read image: {image_path}")
    
    img_viz = img.copy()
    
    for part in parts:
        class_name = part.get('class', 'unknown')
        confidence = part.get('confidence', 0)
        bbox = part.get('bbox', [])
        
        if len(bbox) != 4:
            continue
            
        x1, y1, x2, y2 = map(int, bbox)
        
        # Get color for this part type (BGR for OpenCV)
        rgb_color = PART_COLORS.get(class_name, (128, 128, 128))
        bgr_color = (rgb_color[2], rgb_color[1], rgb_color[0])
        
        # Draw bounding box
        cv2.rectangle(img_viz, (x1, y1), (x2, y2), bgr_color, line_thickness)
        
        # Create label with background
        label = f"{class_name}: {confidence:.2f}"
        (label_w, label_h), baseline = cv2.getTextSize(
            label, cv2.FONT_HERSHEY_SIMPLEX, font_scale, 2
        )
        
        # Draw label background
        cv2.rectangle(
            img_viz,
            (x1, y1 - label_h - 12),
            (x1 + label_w + 8, y1),
            bgr_color,
            -1
        )
        
        # Draw label text (white)
        cv2.putText(
            img_viz,
            label,
            (x1 + 4, y1 - 6),
            cv2.FONT_HERSHEY_SIMPLEX,
            font_scale,
            (255, 255, 255),
            2,
            cv2.LINE_AA
        )
    
    return img_viz


def draw_damage_visualization(
    image_path: str,
    damages: List[Dict[str, Any]],
    line_thickness: int = 3,
    font_scale: float = 0.9,
    mask_alpha: float = 0.4
) -> np.ndarray:
    """
    Draw damage overlays with masks and bounding boxes.
    
    Args:
        image_path: Path to the original image
        damages: List of damage detections with 'class', 'confidence', 'bbox', optional 'mask'
        line_thickness: Thickness of bounding box lines
        font_scale: Scale of label text
        mask_alpha: Transparency of mask overlay (0-1)
        
    Returns:
        Annotated image as numpy array
    """
    img = cv2.imread(image_path)
    if img is None:
        raise ValueError(f"Could not read image: {image_path}")
    
    img_viz = img.copy()
    overlay = img.copy()
    
    for damage in damages:
        class_name = damage.get('class', 'unknown')
        confidence = damage.get('confidence', 0)
        bbox = damage.get('bbox', [])
        mask = damage.get('mask')
        
        # Get color for this damage type (BGR for OpenCV)
        rgb_color = DAMAGE_COLORS.get(class_name, (255, 0, 0))
        bgr_color = (rgb_color[2], rgb_color[1], rgb_color[0])
        
        # Draw mask if available
        if mask is not None:
            try:
                mask_array = np.array(mask, dtype=np.uint8)
                if mask_array.shape[:2] == img.shape[:2]:
                    overlay[mask_array > 0] = bgr_color
            except Exception:
                pass  # Skip mask if there's an error
        
        # Draw bounding box
        if len(bbox) == 4:
            x1, y1, x2, y2 = map(int, bbox)
            cv2.rectangle(img_viz, (x1, y1), (x2, y2), bgr_color, line_thickness)
            
            # Create label with background
            label = f"{class_name}: {confidence:.2f}"
            (label_w, label_h), baseline = cv2.getTextSize(
                label, cv2.FONT_HERSHEY_SIMPLEX, font_scale, 2
            )
            
            # Draw label background
            cv2.rectangle(
                img_viz,
                (x1, y1 - label_h - 12),
                (x1 + label_w + 8, y1),
                bgr_color,
                -1
            )
            
            # Draw label text (white)
            cv2.putText(
                img_viz,
                label,
                (x1 + 4, y1 - 6),
                cv2.FONT_HERSHEY_SIMPLEX,
                font_scale,
                (255, 255, 255),
                2,
                cv2.LINE_AA
            )
    
    # Blend overlay with original
    img_viz = cv2.addWeighted(overlay, mask_alpha, img_viz, 1 - mask_alpha, 0)
    
    return img_viz


def draw_combined_visualization(
    image_path: str,
    parts: List[Dict[str, Any]],
    damages: List[Dict[str, Any]],
    damage_mappings: List[Dict[str, Any]],
    line_thickness: int = 3,
    font_scale: float = 0.9,
    mask_alpha: float = 0.3
) -> np.ndarray:
    """
    Draw combined visualization showing parts, damages, and their relationships.
    
    Args:
        image_path: Path to the original image
        parts: List of part detections
        damages: List of damage detections
        damage_mappings: List of damage-to-part mappings
        
    Returns:
        Annotated image as numpy array
    """
    img = cv2.imread(image_path)
    if img is None:
        raise ValueError(f"Could not read image: {image_path}")
    
    img_viz = img.copy()
    overlay = img.copy()
    
    # First, draw part boxes (lighter, dashed style effect via thinner lines)
    for part in parts:
        class_name = part.get('class', 'unknown')
        bbox = part.get('bbox', [])
        
        if len(bbox) != 4:
            continue
            
        x1, y1, x2, y2 = map(int, bbox)
        rgb_color = PART_COLORS.get(class_name, (128, 128, 128))
        bgr_color = (rgb_color[2], rgb_color[1], rgb_color[0])
        
        # Draw semi-transparent part box
        cv2.rectangle(img_viz, (x1, y1), (x2, y2), bgr_color, 2)
    
    # Draw damage masks and boxes (more prominent)
    for damage in damages:
        class_name = damage.get('class', 'unknown')
        confidence = damage.get('confidence', 0)
        bbox = damage.get('bbox', [])
        mask = damage.get('mask')
        
        rgb_color = DAMAGE_COLORS.get(class_name, (255, 0, 0))
        bgr_color = (rgb_color[2], rgb_color[1], rgb_color[0])
        
        # Draw mask
        if mask is not None:
            try:
                mask_array = np.array(mask, dtype=np.uint8)
                if mask_array.shape[:2] == img.shape[:2]:
                    overlay[mask_array > 0] = bgr_color
            except Exception:
                pass
        
        # Draw damage bounding box
        if len(bbox) == 4:
            x1, y1, x2, y2 = map(int, bbox)
            cv2.rectangle(img_viz, (x1, y1), (x2, y2), bgr_color, line_thickness + 2)
            
            # Label
            label = f"{class_name}: {confidence:.2f}"
            (label_w, label_h), _ = cv2.getTextSize(
                label, cv2.FONT_HERSHEY_SIMPLEX, font_scale, 2
            )
            cv2.rectangle(img_viz, (x1, y1 - label_h - 12), (x1 + label_w + 8, y1), bgr_color, -1)
            cv2.putText(img_viz, label, (x1 + 4, y1 - 6), cv2.FONT_HERSHEY_SIMPLEX, font_scale, (255, 255, 255), 2, cv2.LINE_AA)
    
    # Blend
    img_viz = cv2.addWeighted(overlay, mask_alpha, img_viz, 1 - mask_alpha, 0)
    
    return img_viz


def image_to_base64(img: np.ndarray, format: str = '.jpg', quality: int = 85) -> str:
    """
    Convert numpy image to base64 string.
    
    Args:
        img: Image as numpy array (BGR format)
        format: Image format (.jpg, .png)
        quality: JPEG quality (1-100)
        
    Returns:
        Base64 encoded string
    """
    encode_params = []
    if format.lower() in ['.jpg', '.jpeg']:
        encode_params = [cv2.IMWRITE_JPEG_QUALITY, quality]
    elif format.lower() == '.png':
        encode_params = [cv2.IMWRITE_PNG_COMPRESSION, 6]
    
    success, buffer = cv2.imencode(format, img, encode_params)
    if not success:
        raise ValueError("Failed to encode image")
    
    base64_str = base64.b64encode(buffer).decode('utf-8')
    
    # Add data URL prefix
    mime_type = 'image/jpeg' if format.lower() in ['.jpg', '.jpeg'] else 'image/png'
    return f"data:{mime_type};base64,{base64_str}"


def generate_visualization_images(
    image_path: str,
    parts: List[Dict[str, Any]],
    damages: List[Dict[str, Any]],
    damage_mappings: List[Dict[str, Any]]
) -> Dict[str, str]:
    """
    Generate all visualization images as base64 strings.
    
    Args:
        image_path: Path to the original image
        parts: List of part detections
        damages: List of damage detections (WITH masks for overlay)
        damage_mappings: List of damage-to-part mappings
        
    Returns:
        Dictionary with base64 encoded images:
        - parts_image: Image with part bounding boxes
        - damage_image: Image with damage overlays
        - combined_image: Image with both parts and damages
    """
    result = {}
    
    try:
        # Parts visualization
        parts_img = draw_parts_visualization(image_path, parts)
        result['parts_image'] = image_to_base64(parts_img)
    except Exception as e:
        result['parts_image'] = None
        result['parts_error'] = str(e)
    
    try:
        # Damage visualization
        damage_img = draw_damage_visualization(image_path, damages)
        result['damage_image'] = image_to_base64(damage_img)
    except Exception as e:
        result['damage_image'] = None
        result['damage_error'] = str(e)
    
    try:
        # Combined visualization
        combined_img = draw_combined_visualization(image_path, parts, damages, damage_mappings)
        result['combined_image'] = image_to_base64(combined_img)
    except Exception as e:
        result['combined_image'] = None
        result['combined_error'] = str(e)
    
    return result
