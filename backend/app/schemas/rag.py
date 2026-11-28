"""
RAG Coping Interventions Pydantic Schemas
"""

from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field

class RAGQueryRequest(BaseModel):
    prediction_id: Optional[str] = None
    query_text: Optional[str] = Field(default="", max_length=2000)
    top_k: int = Field(default=3, ge=1, le=10)
    emotion: Optional[str] = Field(default="", max_length=50)

class InterventionItem(BaseModel):
    id: str
    category: str
    title: str
    summary: str
    protocol: List[str]
    evidence_base: str
    difficulty: str
    duration_min: int
    relevance_score: float

class RAGCopingResponse(BaseModel):
    query_text: str
    stress_level: Optional[str] = None
    interventions: List[InterventionItem]
