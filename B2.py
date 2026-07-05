from enum import Enum
from fastapi import FastAPI, status, HTTPException, Query
from pydantic import BaseModel, Field
import re

assets = [
    {"id": 1, "serial_number": "SN-MAC-01", "model": "MacBook Pro M3", "stock_available": 5, "status": "READY"},
    {"id": 2, "serial_number": "SN-DELL-02", "model": "Dell UltraSharp 27", "stock_available": 10, "status": "READY"},
    {"id": 3, "serial_number": "SN-THINK-03", "model": "ThinkPad X1 Carbon", "stock_available": 0, "status": "REPAIRING"}
]

allocations = [
    {
        "id": 1,
        "asset_id": 1,
        "employee_email": "dev.nguyen@company.com",
        "allocated_quantity": 1,
        "start_date": "2026-07-01",
        "duration_months": 12
    }
]

app = FastAPI()

class AssetStatus(str, Enum):
    READY = "READY"
    ALLOCATED = "ALLOCATED"
    REPAIRING = "REPAIRING"
    SCRAPPED = "SCRAPPED"

class NewAsset(BaseModel):
    serial_number: str
    model: str = Field(..., min_length=2, max_length=255)
    stock_available: int = Field(..., ge=0)
    status: AssetStatus

class NewAllocation(BaseModel):
    asset_id: int
    employee_email: str
    allocated_quantity: int = Field(..., gt=0)
    start_date: str
    duration_months: int = Field(..., ge=1, le=12)

@app.get("/assets")
async def show_assets(keyword: str = "", status: AssetStatus = Query(None), min_stock: int = 0):
    result = assets

    if keyword:
        keyword = keyword.lower()
        result = [asset for asset in result if keyword in asset["serial_number"].lower() or keyword in asset["model"].lower()]

    if status:
        result = [asset for asset in result if asset["status"] == status.value]

    if min_stock:
        result = [asset for asset in result if asset["stock_available"] >= min_stock]

    return result

@app.get("/assets/{asset_id}")
async def get_asset(asset_id: int):
    for asset in assets:
        if asset["id"] == asset_id:
            return asset

    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found")

@app.post("/assets", status_code=status.HTTP_201_CREATED)
async def create_asset(new_asset: NewAsset):
    for item in assets:
        if item["serial_number"] == new_asset.serial_number:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Serial number already exists.")

    asset = new_asset.model_dump()
    asset["id"] = len(assets) + 1
    asset["status"] = new_asset.status.value

    assets.append(asset)
    return asset

@app.put("/assets/{asset_id}")
async def update_asset(asset_id: int, update_asset: NewAsset):
    asset = None

    for item in assets:
        if item["id"] == asset_id:
            asset = item
            break

    if asset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found")

    for item in assets:
        if item["serial_number"] == update_asset.serial_number and item["id"] != asset_id:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Serial number already exists.")

    asset["serial_number"] = update_asset.serial_number
    asset["model"] = update_asset.model
    asset["stock_available"] = update_asset.stock_available
    asset["status"] = update_asset.status.value

    return asset

@app.delete("/assets/{asset_id}")
async def delete_asset(asset_id: int):
    for item in assets:
        if item["id"] == asset_id:
            assets.remove(item)
            return {"message": "Asset deleted successfully."}

    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found")

@app.post("/allocations", status_code=status.HTTP_201_CREATED)
async def create_allocation(new_allocation: NewAllocation):
    asset = None

    for item in assets:
        if item["id"] == new_allocation.asset_id:
            asset = item
            break

    if asset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found")

    if asset["status"] != "READY":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Asset is not ready.")

    if new_allocation.allocated_quantity > asset["stock_available"]:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Allocated quantity exceeds available stock.")

    if not re.fullmatch(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$", new_allocation.employee_email):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid email format.")

    allocation = new_allocation.model_dump()
    allocation["id"] = len(allocations) + 1

    allocations.append(allocation)
    asset["stock_available"] -= new_allocation.allocated_quantity

    if asset["stock_available"] == 0:
        asset["status"] = "ALLOCATED"

    return allocation

@app.get("/allocations")
async def show_allocations():
    return allocations