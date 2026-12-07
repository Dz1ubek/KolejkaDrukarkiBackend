from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ItemBase(BaseModel):
    title: str = Field(
        ...,
        min_length=1,
        max_length=100,
        examples=["Print Bed Cable Guide"],
    )
    description: Optional[str] = Field(
        None,
        max_length=500,
        examples=["Guide for heatbed cable chain"],
    )
    is_completed: bool = Field(default=False)


class ItemCreate(ItemBase):
    pass


class ItemUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=500)
    is_completed: Optional[bool] = None

    @model_validator(mode="after")
    def reject_null_required_fields(self):
        for field in ("title", "is_completed"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self


class ItemResponse(ItemBase):
    id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
