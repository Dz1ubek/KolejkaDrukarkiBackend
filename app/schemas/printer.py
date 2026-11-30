from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator


class PrinterCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    model: str = Field(..., min_length=1, max_length=100)
    status: str = Field(default="idle", min_length=1, max_length=50)
    nozzle_diameter: float = Field(default=0.4, gt=0)
    notes: Optional[str] = None


class PrinterUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    model: Optional[str] = Field(None, min_length=1, max_length=100)
    status: Optional[str] = Field(None, min_length=1, max_length=50)
    nozzle_diameter: Optional[float] = Field(None, gt=0)
    notes: Optional[str] = None

    @model_validator(mode="after")
    def reject_null_required_fields(self):
        required_fields = ("name", "model", "status", "nozzle_diameter")
        for field in required_fields:
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self


class PrinterResponse(BaseModel):
    id: int
    name: str
    model: str
    status: str
    nozzle_diameter: float
    notes: Optional[str]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
