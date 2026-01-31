"""
Damage-to-part mapping service
"""
from typing import List, Dict

from src.utils import calculate_iou, calculate_overlap_percentage, is_center_inside


def map_damage_to_parts(
    damage_detections: List[Dict], 
    part_detections: List[Dict],
    iou_threshold: float = 0.05
) -> List[Dict]:
    """
    Map each damage detection to the car part it overlaps with.
    Uses multiple strategies: center-point, overlap percentage, and IoU.
    
    Args:
        damage_detections: List of damage detections
        part_detections: List of car part detections
        iou_threshold: Minimum IoU/overlap to consider a match
        
    Returns:
        List of damage-to-part mappings
    """
    mappings = []
    
    for damage in damage_detections:
        best_match = None
        best_score = 0
        match_method = 'none'
        
        candidates = []
        
        for part in part_detections:
            overlap = calculate_overlap_percentage(damage['bbox'], part['bbox'])
            iou = calculate_iou(damage['bbox'], part['bbox'])
            center_inside = is_center_inside(damage['bbox'], part['bbox'])
            
            center_bonus = 50 if center_inside else 0
            score = max(overlap, iou * 100) + center_bonus
            
            if score > 0 or center_inside:
                candidates.append({
                    'part': part,
                    'overlap': overlap,
                    'iou': iou,
                    'center_inside': center_inside,
                    'score': score
                })
        
        candidates.sort(key=lambda x: x['score'], reverse=True)
        
        if candidates:
            best_candidate = candidates[0]
            if best_candidate['score'] >= iou_threshold * 100 or best_candidate['center_inside']:
                best_match = best_candidate['part']
                best_score = best_candidate['score']
                if best_candidate['center_inside']:
                    match_method = 'center'
                elif best_candidate['overlap'] > best_candidate['iou'] * 100:
                    match_method = 'overlap'
                else:
                    match_method = 'iou'
        
        mapping = {
            'damage_type': damage['class'],
            'damage_confidence': damage['confidence'],
            'damage_bbox': damage['bbox'],
            'damage_area_percentage': damage.get('mask_percentage', 0),
            'part_name': best_match['class'] if best_match else 'unknown',
            'part_confidence': best_match['confidence'] if best_match else 0,
            'part_bbox': best_match['bbox'] if best_match else None,
            'overlap_score': round(best_score, 2),
            'match_method': match_method,
            'location_description': f"{damage['class']} on {best_match['class'] if best_match else 'unknown area'}"
        }
        mappings.append(mapping)
    
    return mappings
