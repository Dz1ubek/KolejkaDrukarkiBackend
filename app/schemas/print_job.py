from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.models.print_job import PaymentStatus, PrintStatus


class PrintJobBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=150, examples=["Spool Holder Bracket"])
    notes: Optional[str] = Field(None, max_length=1000, examples=["Print with 4 perimeters and 25% infill"])
    material: str = Field(default="PLA", max_length=50, examples=["PLA"])


class PrintJobUserSummary(BaseModel):
    id: int
    username: str
    email: str

    model_config = ConfigDict(from_attributes=True)


class PrintJobResponse(PrintJobBase):
    id: int
    original_filename: str
    file_size_bytes: int
    estimated_weight_g: float
    estimated_time_hours: float
    estimated_price: int
    final_price: Optional[int] = None
    currency: str
    status: PrintStatus
    payment_status: PaymentStatus
    stripe_session_id: Optional[str] = None
    admin_notes: Optional[str] = None
    printer_id: Optional[int] = None
    user_id: int
    user: Optional[PrintJobUserSummary] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PrintJobAdminUpdate(BaseModel):
    estimated_weight_g: Optional[float] = Field(None, ge=0, description="Corrected filament weight in grams")
    estimated_time_hours: Optional[float] = Field(None, ge=0, description="Corrected print duration in hours")
    final_price: Optional[int] = Field(None, ge=0, description="Corrected/approved price in grosze/cents")
    status: Optional[PrintStatus] = None
    payment_status: Optional[PaymentStatus] = None
    notes: Optional[str] = Field(None, max_length=1000)
    admin_notes: Optional[str] = Field(None, max_length=1000)
    printer_id: Optional[int] = Field(None, gt=0)


class PrintJobPaginationResponse(BaseModel):
    total: int
    items: List[PrintJobResponse]
    limit: int
    skip: int


class PrintPriceEstimateResponse(BaseModel):
    estimated_weight_g: float
    estimated_time_hours: float
    estimated_price: int
    currency: str = "PLN"
