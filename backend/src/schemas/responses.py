"""
Pydantic models for API responses
"""
from typing import List, Optional, Dict, Any
from pydantic import BaseModel


class CarIdentification(BaseModel):
    make: str
    model: str
    year: str
    confidence: str


class PartDetection(BaseModel):
    class_name: str
    class_id: int
    confidence: float
    bbox: List[float]


class DamageDetection(BaseModel):
    class_name: str
    class_id: int
    confidence: float
    bbox: List[float]
    mask_area: float
    mask_percentage: float


class DamageMapping(BaseModel):
    damage_type: str
    damage_confidence: float
    damage_bbox: List[float]
    damage_area_percentage: float
    part_name: str
    part_confidence: float
    part_bbox: Optional[List[float]]
    overlap_score: float
    match_method: str
    location_description: str


class CostSummary(BaseModel):
    total_parts_cost_tnd: float
    total_labor_cost_tnd: float
    subtotal_tnd: float
    contingency_10_percent: float
    total_estimated_cost_tnd: float
    cost_range_min_tnd: float
    cost_range_max_tnd: float


class InsuranceRecommendation(BaseModel):
    claim_validity: str
    total_loss_assessment: str
    recommended_action: str
    fraud_indicators: List[str]
    notes: str


class AnalysisSummary(BaseModel):
    total_parts: int
    total_damages: int
    total_damage_percentage: float
    severity: str
    unique_damage_types: List[str]
    affected_parts: List[str]


class AnalysisResponse(BaseModel):
    image_name: str
    image_shape: Dict[str, int]
    car_identification: CarIdentification
    parts_detected: List[Dict[str, Any]]
    damages_detected: List[Dict[str, Any]]
    damage_mappings: List[Dict[str, Any]]
    cost_estimate: Optional[Dict[str, Any]]
    summary: AnalysisSummary
    timestamp: str


class HealthResponse(BaseModel):
    status: str
    models_loaded: bool
    device: str
