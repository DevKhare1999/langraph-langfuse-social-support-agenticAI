from fastapi import APIRouter, Depends, HTTPException
from app.schemas.product import ProductCreate
from app.services.product_service import create_product
from app.routers.deps import get_current_user

router = APIRouter(prefix="/products", tags=["products"])

@router.post("", response_model=dict)
def save_product(payload: ProductCreate, user=Depends(get_current_user)):
    if not payload.name or payload.price is None or not payload.description:
        raise HTTPException(status_code=400, detail="name, price, and description are required")
    create_product(payload.name, float(payload.price), payload.description)
    return {"message": "Product saved successfully"}
