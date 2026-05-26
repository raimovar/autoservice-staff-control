from pydantic import BaseModel


class VehicleProfile(BaseModel):
    id: str
    customer_id: str
    plate_number: str
    brand: str | None = None
    model: str | None = None
    year: int | None = None


class CustomerProfile(BaseModel):
    id: str
    full_name: str
    phone: str
    notes: str | None = None
    vehicles: list[VehicleProfile] = []
