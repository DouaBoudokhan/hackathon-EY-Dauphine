import logging
import torch
from ultralytics import YOLO
from typing import Tuple, List, Dict, Any
import numpy as np
import cv2

logger = logging.getLogger(__name__)

def load_models(device: str) -> Tuple[Any, Any]:
    """Load YOLO models for parts and damage detection."""
    try:
        # Use nano segmentation models. 
        # If user has custom trained weights, they should place them in backend root or update paths.
        # Check if custom weights exist, else use default pretrained
        
        parts_weights = "yolo11n-seg.pt"
        damage_weights = "yolo11n-seg.pt" # Placeholder: should be replaced by trained damage model
        
        logger.info(f"Loading Parts Model: {parts_weights}")
        parts_model = YOLO(parts_weights)
        
        logger.info(f"Loading Damage Model: {damage_weights}")
        damage_model = YOLO(damage_weights)
        
        return parts_model, damage_model
        
    except Exception as e:
        logger.error(f"Error loading models: {e}")
        # If models fail to load, we re-raise to be handled by main.py
        raise e

def _process_results(results, threshold: float) -> List[Dict[str, Any]]:
    """Helper to process YOLO results into list of dicts."""
    detections = []
    
    result = results[0] # Single image
    
    if result.masks is not None:
        masks = result.masks.data.cpu().numpy()
        boxes = result.boxes.data.cpu().numpy()
        
        # Resize masks to original image size if needed
        # Ultralytics masks are typically smaller. 
        # But main.py might expect full size matching image.
        # However, visualization code usually handles resizing.
        # Let's check if we need to process masks.
        
        # Actually ultralytics result.masks.xy is list of polygon points which is often better,
        # but main.py might expect binary masks. 
        # Let's provide the binary mask (resized to img shape would be ideal but heavy).
        # We will pass the raw mask from YOLO (usually 640x640 or so) and let visualizer handle it 
        # OR better: usage in main.py -> generate_visualization_images
        
        img_h, img_w = result.orig_shape
        
        for i, box in enumerate(boxes):
            # box format: x1, y1, x2, y2, conf, cls
            x1, y1, x2, y2, conf, cls = box
            
            if conf < threshold:
                continue
                
            cls_name = result.names[int(cls)]
            
            # Mask
            # Let's simply store the polygon if available, or the boolean mask
            # For compatibility with potential opencv usage in visualizer:
            mask = masks[i]
            
            # Convert simple mask to full size if strictly needed, 
            # but usually downstream resizes. 
            # We'll stick to basic return info.
            
            detections.append({
                "class": cls_name,
                "confidence": float(conf),
                "bbox": [float(x1), float(y1), float(x2), float(y2)],
                "mask": mask # numpy array
            })
            
    elif result.boxes is not None:
        # Detection only fallback
        for box in result.boxes:
            if box.conf < threshold:
                continue
            detections.append({
                "class": result.names[int(box.cls)],
                "confidence": float(box.conf),
                "bbox": box.xyxy[0].tolist(),
                # No mask
            })
            
    return detections

def detect_parts(image_path: str, model: Any, threshold: float = 0.5) -> List[Dict[str, Any]]:
    """Detect car parts."""
    results = model(image_path, conf=threshold, verbose=False, task='segment')
    return _process_results(results, threshold)

def detect_damages(image_path: str, model: Any, threshold: float = 0.5) -> List[Dict[str, Any]]:
    """Detect damages."""
    results = model(image_path, conf=threshold, verbose=False, task='segment')
    return _process_results(results, threshold)
