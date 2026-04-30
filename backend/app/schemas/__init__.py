"""Pydantic request/response schemas."""

from datetime import date, datetime

from app.schemas.auth import MeOut, RefreshIn, TokenOut

__all__ = ["MeOut", "RefreshIn", "TokenOut"]

from pydantic import BaseModel, ConfigDict, Field

from app.models import AssetCategory, AssetStatus
from app.models.inventory import InventoryAuditStatus


class AssetCreateRequest(BaseModel):
    asset_no: str = Field(min_length=1, max_length=32)
    category: AssetCategory
    model: str = Field(min_length=1, max_length=200)
    serial: str | None = Field(default=None, max_length=100)
    purchased_at: date | None = None
    notes: str | None = None
    photo_url: str | None = Field(default=None, max_length=500)


class AssetResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    asset_no: str
    qr_token: str
    category: AssetCategory
    model: str
    serial: str | None
    status: AssetStatus
    location: str | None
    purchased_at: date | None
    photo_url: str | None = None
    created_at: datetime
    updated_at: datetime


class HolderInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
    department: str | None


class AssetWithHolderResponse(AssetResponse):
    current_holder: HolderInfo | None = None


class QRBatchRequest(BaseModel):
    asset_ids: list[int] = Field(min_length=1, max_length=200)


class AssignmentRequest(BaseModel):
    qr_token: str = Field(min_length=1, max_length=64)
    location: str | None = Field(default=None, max_length=200)
    note: str | None = None


class AssignmentMoveRequest(AssignmentRequest):
    location: str = Field(min_length=1, max_length=200)


class ReturnRequest(BaseModel):
    """Return action — no location field (return doesn't change where the asset is)."""

    qr_token: str = Field(min_length=1, max_length=64)
    note: str | None = None


class EmployeeRef(BaseModel):
    id: int
    name: str
    email: str
    department: str | None


class AssignmentHistoryItem(BaseModel):
    id: int
    action: str
    location: str | None
    note: str | None
    occurred_at: datetime
    actor: EmployeeRef | None
    employee: EmployeeRef | None


class AssetUpdateRequest(BaseModel):
    category: AssetCategory | None = None
    model: str | None = Field(default=None, max_length=200)
    serial: str | None = Field(default=None, max_length=100)
    status: AssetStatus | None = None
    location: str | None = Field(default=None, max_length=200)
    purchased_at: date | None = None
    notes: str | None = None
    photo_url: str | None = Field(default=None, max_length=500)


class AssetImportRow(BaseModel):
    asset_no: str = Field(min_length=1, max_length=32)
    category: AssetCategory
    model: str = Field(min_length=1, max_length=200)
    serial: str | None = None
    purchased_at: date | None = None
    notes: str | None = None


class AssetImportResult(BaseModel):
    created: int
    failed: list[dict]


class EmployeeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nw_user_id: str
    email: str
    name: str
    department: str | None
    role: str
    is_active: bool
    last_synced_at: datetime
    created_at: datetime


class InventoryAuditResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    status: InventoryAuditStatus
    started_by_id: int
    started_at: datetime
    ended_by_id: int | None
    ended_at: datetime | None


class InventoryStartRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)


class InventoryReportResponse(BaseModel):
    audit: InventoryAuditResponse
    scanned_count: int
    unscanned: list[AssetResponse]
