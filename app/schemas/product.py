from pydantic import BaseModel
from typing import Optional

class ProductCreate(BaseModel):
    name: str
    price: float
    description: str

class ProductOut(BaseModel):
    id: Optional[int]
    name: str
    price: float
    description: str
