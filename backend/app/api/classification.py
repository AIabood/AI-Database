from fastapi import APIRouter

from app.classification.classifier import classify_description
from app.models.requests import ClassifyRequest

router = APIRouter(tags=["classification"])


@router.post("/api/classify")
def classify_endpoint(body: ClassifyRequest):
    """Public classification endpoint for the first-stage domain classifier."""
    return classify_description(body.description)
