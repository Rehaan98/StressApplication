"""
Explainability Pydantic Schemas
"""

from typing import List, Dict, Any, Optional
from pydantic import BaseModel

class FeatureImpact(BaseModel):
    feature: str
    shap_value: float
    impact: str

class ExplainabilityResponse(BaseModel):
    prediction_id: str
    predicted_class: str
    top_drivers: List[FeatureImpact]
    lime_rules: List[Dict[str, Any]]


class GlobalFeatureImportanceItem(BaseModel):
    feature: str
    importance: float
    importance_pct: float


class GlobalFeatureImportanceResponse(BaseModel):
    method: str
    model_name: str
    sample_size: int
    generated_at: Optional[str] = None
    features: List[GlobalFeatureImportanceItem]
