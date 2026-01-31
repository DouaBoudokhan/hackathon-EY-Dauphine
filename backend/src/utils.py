"""
Utility functions - IoU, overlap, bbox helpers
"""
import torch
import logging
from typing import List, Dict, Tuple

logger = logging.getLogger(__name__)


def get_device() -> str:
    """Auto-detect the best available device (GPU or CPU)."""
    if torch.cuda.is_available():
        device = 'cuda:0'
        logger.info(f"GPU detected: {torch.cuda.get_device_name(0)}")
    else:
        device = 'cpu'
        logger.info("No GPU detected, using CPU")
    return device


def calculate_iou(box1: List[float], box2: List[float]) -> float:
    """
    Calculate Intersection over Union (IoU) between two bounding boxes.
    
    Args:
        box1, box2: Bounding boxes in format [x1, y1, x2, y2]
        
    Returns:
        IoU value between 0 and 1
    """
    x1 = max(box1[0], box2[0])
    y1 = max(box1[1], box2[1])
    x2 = min(box1[2], box2[2])
    y2 = min(box1[3], box2[3])
    
    intersection = max(0, x2 - x1) * max(0, y2 - y1)
    
    area1 = (box1[2] - box1[0]) * (box1[3] - box1[1])
    area2 = (box2[2] - box2[0]) * (box2[3] - box2[1])
    union = area1 + area2 - intersection
    
    return intersection / union if union > 0 else 0


def calculate_overlap_percentage(damage_bbox: List[float], part_bbox: List[float]) -> float:
    """
    Calculate what percentage of the damage bbox overlaps with the part bbox.
    
    Args:
        damage_bbox: Damage bounding box [x1, y1, x2, y2]
        part_bbox: Part bounding box [x1, y1, x2, y2]
        
    Returns:
        Overlap percentage (0-100)
    """
    x1 = max(damage_bbox[0], part_bbox[0])
    y1 = max(damage_bbox[1], part_bbox[1])
    x2 = min(damage_bbox[2], part_bbox[2])
    y2 = min(damage_bbox[3], part_bbox[3])
    
    intersection = max(0, x2 - x1) * max(0, y2 - y1)
    damage_area = (damage_bbox[2] - damage_bbox[0]) * (damage_bbox[3] - damage_bbox[1])
    
    return (intersection / damage_area * 100) if damage_area > 0 else 0


def is_center_inside(damage_bbox: List[float], part_bbox: List[float]) -> bool:
    """Check if the center of damage bbox is inside the part bbox."""
    damage_cx = (damage_bbox[0] + damage_bbox[2]) / 2
    damage_cy = (damage_bbox[1] + damage_bbox[3]) / 2
    
    return (part_bbox[0] <= damage_cx <= part_bbox[2] and 
            part_bbox[1] <= damage_cy <= part_bbox[3])


def get_bbox_area(bbox: List[float]) -> float:
    """Calculate area of a bounding box."""
    return (bbox[2] - bbox[0]) * (bbox[3] - bbox[1])


def filter_to_main_car(part_detections: List[Dict], img_shape: Tuple[int, int]) -> List[Dict]:
    """
    Filter parts to focus on the main (largest/most central) car.
    
    Strategy:
    1. Find all large structural parts (bumpers, doors, hood, trunk)
    2. Cluster them by proximity
    3. Keep the cluster with highest total confidence/area
    """
    if not part_detections:
        return part_detections
    
    structural_parts = {'front_bumper', 'back_bumper', 'hood', 'trunk', 'tailgate',
                       'front_door', 'back_door', 'front_left_door', 'front_right_door',
                       'back_left_door', 'back_right_door'}
    
    structural = [p for p in part_detections if p['class'] in structural_parts]
    
    if not structural:
        return part_detections
    
    largest_structural = max(structural, key=lambda p: get_bbox_area(p['bbox']))
    anchor_bbox = largest_structural['bbox']
    anchor_center = ((anchor_bbox[0] + anchor_bbox[2]) / 2, 
                     (anchor_bbox[1] + anchor_bbox[3]) / 2)
    
    img_diagonal = (img_shape[0]**2 + img_shape[1]**2) ** 0.5
    max_distance = img_diagonal * 0.5
    
    filtered_parts = []
    for part in part_detections:
        bbox = part['bbox']
        part_center = ((bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2)
        
        distance = ((part_center[0] - anchor_center[0])**2 + 
                   (part_center[1] - anchor_center[1])**2) ** 0.5
        
        if distance <= max_distance:
            filtered_parts.append(part)
    
    logger.info(f"Filtered parts: {len(part_detections)} -> {len(filtered_parts)} (main car focus)")
    return filtered_parts


def classify_severity(damage_mappings: List[Dict], total_damage_percentage: float) -> str:
    """Classify overall damage severity based on mappings and coverage."""
    critical_damages = sum(1 for m in damage_mappings 
                          if m['damage_type'] in ['glass shatter', 'tire flat'])
    
    if critical_damages > 0:
        return 'CRITICAL'
    elif total_damage_percentage > 10 or len(damage_mappings) > 5:
        return 'HIGH'
    elif total_damage_percentage > 5 or len(damage_mappings) > 2:
        return 'MEDIUM'
    elif len(damage_mappings) > 0:
        return 'LOW'
    else:
        return 'NONE'
