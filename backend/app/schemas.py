from pydantic import BaseModel, Field, model_validator


class EstimateRequest(BaseModel):
    state: str = Field(..., min_length=2, max_length=2)
    city: str = Field(..., min_length=1, max_length=100)
    zip: str = Field(..., pattern=r"^\d{5}$")
    bedrooms: int = Field(..., ge=1, le=10)
    bathrooms: float = Field(..., ge=1.0, le=8.0)
    living_area_sqft: float = Field(..., ge=250, le=20000)
    lot_area_sqft: float = Field(..., ge=250, le=2000000)

    @model_validator(mode="after")
    def check_realistic_dimensions(self):
        if self.bedrooms >= 5 and self.living_area_sqft < 700:
            raise ValueError(
                f"Unrealistic input: {self.bedrooms} bedrooms in {int(self.living_area_sqft)} sq ft."
            )
        if self.living_area_sqft / self.bedrooms < 110:
            raise ValueError(
                "Living area is too small for the selected number of bedrooms."
            )
        return self


class DriverItem(BaseModel):
    feature: str
    dollar_impact: float


class EstimateResponse(BaseModel):
    estimated_price: float
    lower: float
    upper: float
    confidence: str
    confidence_reason: str
    price_per_sqft: float
    local_median_price_per_sqft: float
    drivers: list[DriverItem]
    model_version: str
    data_vintage: str
    is_demo_data: bool
    disclaimer: str
