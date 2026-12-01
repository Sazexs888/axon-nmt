"""Request/response schemas for optional IRT API routes."""
from pydantic import BaseModel, Field


class IRTResponseInput(BaseModel):
    a: float = Field(gt=0, description="Calibrated item discrimination")
    b: float = Field(description="Calibrated item difficulty")
    correct: bool


class AbilityInput(BaseModel):
    responses: list[IRTResponseInput] = Field(min_length=1, max_length=500)
    prior_mean: float = 0.0
    prior_sd: float = Field(default=1.0, gt=0)
