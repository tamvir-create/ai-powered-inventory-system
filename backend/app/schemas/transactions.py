from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

TransactionType = Literal[
    "OPENING", "RECEIPT", "ISSUE", "RETURN", "ADJUSTMENT_IN", "ADJUSTMENT_OUT"
]
StockCondition = Literal["USABLE", "DAMAGED"]
TransactionStatus = Literal["PENDING", "APPROVED", "REJECTED", "CANCELLED"]


class TransactionCreate(BaseModel):
    item_id: int = Field(gt=0)
    transaction_type: TransactionType
    stock_condition: StockCondition = "USABLE"
    quantity: float = Field(gt=0, description="Always positive. Type decides the direction.")
    lot_number: str | None = Field(default=None, max_length=80)
    reference_note: str | None = Field(default=None, max_length=160)
    transaction_ref: str | None = Field(
        default=None, max_length=50, description="Optional unique reference. Auto-generated if empty."
    )


class TransactionOut(BaseModel):
    transaction_id: int
    transaction_ref: str
    item_id: int
    item_code: str | None = None
    item_name: str | None = None
    unit: str | None = None
    transaction_type: TransactionType
    stock_condition: StockCondition
    quantity: float
    lot_number: str | None = None
    reference_note: str | None = None
    transaction_date: datetime
    status: TransactionStatus
    created_by: int
    created_by_name: str | None = None
    created_at: datetime
    updated_at: datetime
    # Filled when the transaction has a decision.
    decision: str | None = None
    decision_note: str | None = None
    decided_by: int | None = None
    decided_by_name: str | None = None
    decided_at: datetime | None = None


class ApprovalDecisionIn(BaseModel):
    decision: Literal["APPROVED", "REJECTED"]
    decision_note: str | None = Field(default=None, max_length=500)


class ApprovalOut(TransactionOut):
    approval_id: int | None = None


class CountCreate(BaseModel):
    item_id: int = Field(gt=0)
    counted_quantity: float = Field(ge=0)
    counted_condition: StockCondition = "USABLE"
    notes: str | None = Field(default=None, max_length=500)


class CountReviewIn(BaseModel):
    review_status: Literal["REVIEWED", "REJECTED"]
    notes: str | None = Field(default=None, max_length=500)
    create_adjustment: bool = Field(
        default=False,
        description="When REVIEWED and a difference exists, create a PENDING adjustment transaction.",
    )


class CountOut(BaseModel):
    count_id: int
    item_id: int
    item_code: str | None = None
    item_name: str | None = None
    unit: str | None = None
    counted_quantity: float
    system_quantity: float | None = None
    difference: float | None = None
    counted_condition: StockCondition
    count_date: datetime
    counted_by: int
    counted_by_name: str | None = None
    notes: str | None = None
    review_status: Literal["PENDING", "REVIEWED", "REJECTED"]
    reviewed_by: int | None = None
    reviewed_at: datetime | None = None
    adjustment_transaction_id: int | None = None
