"""Skema Pydantic untuk seluruh entitas CRUD Receh."""

from datetime import date as dt_date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.common import (
    CategoryType,
    ImportBatchStatus,
    RecurringFrequency,
    TransactionSource,
    TransactionType,
    WalletType,
)


class ORMBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --- Wallets ---
class WalletBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    type: WalletType
    initial_balance: int = 0
    color: str = Field(default="#38bdf8", max_length=20)
    icon: str = Field(default="wallet", max_length=40)
    is_archived: bool = False

    @field_validator("name")
    @classmethod
    def strip_name(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Nama dompet tidak boleh kosong")
        return cleaned


class WalletCreate(WalletBase):
    pass


class WalletUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    type: WalletType | None = None
    initial_balance: int | None = None
    color: str | None = Field(default=None, max_length=20)
    icon: str | None = Field(default=None, max_length=40)
    is_archived: bool | None = None


class WalletOut(WalletBase, ORMBase):
    id: int
    balance: int = 0
    created_at: datetime
    updated_at: datetime


# --- Categories ---
class CategoryBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    type: CategoryType
    color: str = Field(default="#64748b", max_length=20)
    icon: str = Field(default="tag", max_length=40)

    @field_validator("name")
    @classmethod
    def strip_name(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Nama kategori tidak boleh kosong")
        return cleaned


class CategoryCreate(CategoryBase):
    pass


class CategoryUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    type: CategoryType | None = None
    color: str | None = Field(default=None, max_length=20)
    icon: str | None = Field(default=None, max_length=40)


class CategoryOut(CategoryBase, ORMBase):
    id: int
    is_default: bool
    created_at: datetime
    updated_at: datetime


# --- Transactions ---
class TransactionCreate(BaseModel):
    date: dt_date
    type: TransactionType
    amount: int = Field(..., gt=0, strict=True, description="Nominal integer rupiah > 0")
    wallet_id: int
    to_wallet_id: int | None = None
    category_id: int | None = None
    note: str = Field(default="", max_length=500)
    source: TransactionSource = "web"
    # Biaya admin opsional khusus transfer (dicatat sebagai transaksi keluar terpisah)
    admin_fee: int = Field(default=0, ge=0, strict=True)

    @model_validator(mode="after")
    def validate_transfer_fields(self) -> "TransactionCreate":
        if self.type == "transfer":
            if self.to_wallet_id is None:
                raise ValueError("Dompet tujuan wajib diisi untuk transaksi transfer")
            if self.to_wallet_id == self.wallet_id:
                raise ValueError("Dompet asal dan tujuan tidak boleh sama")
            if self.category_id is not None:
                raise ValueError("Transaksi transfer tidak memakai kategori")
        else:
            if self.to_wallet_id is not None:
                raise ValueError("Dompet tujuan hanya boleh diisi untuk transfer")
            if self.admin_fee > 0:
                raise ValueError("Biaya admin hanya berlaku untuk transaksi transfer")
        return self


class TransactionUpdate(BaseModel):
    date: dt_date | None = None
    type: TransactionType | None = None
    amount: int | None = Field(default=None, gt=0, strict=True)
    wallet_id: int | None = None
    to_wallet_id: int | None = None
    category_id: int | None = None
    note: str | None = Field(default=None, max_length=500)


class TransactionOut(ORMBase):
    id: int
    date: dt_date
    type: TransactionType
    amount: int
    wallet_id: int
    wallet_name: str | None = None
    to_wallet_id: int | None = None
    to_wallet_name: str | None = None
    category_id: int | None = None
    category_name: str | None = None
    category_color: str | None = None
    note: str
    source: TransactionSource
    attachment_path: str | None = None
    import_batch_id: int | None = None
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None = None


class TransactionCreateResult(BaseModel):
    transaction: TransactionOut
    admin_fee_transaction: TransactionOut | None = None


class TransactionListResponse(BaseModel):
    items: list[TransactionOut]
    total: int
    limit: int
    offset: int


# --- Budgets ---
class BudgetCreate(BaseModel):
    category_id: int
    monthly_limit: int = Field(..., gt=0, strict=True)


class BudgetUpdate(BaseModel):
    monthly_limit: int = Field(..., gt=0, strict=True)


class BudgetOut(ORMBase):
    id: int
    category_id: int
    category_name: str | None = None
    category_color: str | None = None
    monthly_limit: int
    spent: int = 0
    percent: float = 0.0
    created_at: datetime
    updated_at: datetime


# --- Savings Goals ---
class SavingsGoalCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    target_amount: int = Field(..., gt=0, strict=True)
    current_amount: int = Field(default=0, ge=0, strict=True)
    deadline: dt_date | None = None
    color: str = Field(default="#22c55e", max_length=20)
    icon: str = Field(default="target", max_length=40)


class SavingsGoalUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    target_amount: int | None = Field(default=None, gt=0, strict=True)
    current_amount: int | None = Field(default=None, ge=0, strict=True)
    deadline: dt_date | None = None
    color: str | None = Field(default=None, max_length=20)
    icon: str | None = Field(default=None, max_length=40)


class SavingsGoalOut(ORMBase):
    id: int
    name: str
    target_amount: int
    current_amount: int
    deadline: dt_date | None = None
    color: str
    icon: str
    percent: float = 0.0
    created_at: datetime
    updated_at: datetime


# --- Recurring ---
class RecurringCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    type: TransactionType
    amount: int = Field(..., gt=0, strict=True)
    wallet_id: int
    to_wallet_id: int | None = None
    category_id: int | None = None
    frequency: RecurringFrequency
    interval_value: int = Field(default=1, gt=0, strict=True)
    next_run_date: dt_date
    is_active: bool = True
    note: str = Field(default="", max_length=500)

    @model_validator(mode="after")
    def validate_transfer(self) -> "RecurringCreate":
        if self.type == "transfer":
            if self.to_wallet_id is None or self.to_wallet_id == self.wallet_id:
                raise ValueError("Transfer berulang wajib memiliki dompet tujuan berbeda")
        elif self.to_wallet_id is not None:
            raise ValueError("Dompet tujuan hanya boleh diisi untuk transfer")
        return self


class RecurringUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    type: TransactionType | None = None
    amount: int | None = Field(default=None, gt=0, strict=True)
    wallet_id: int | None = None
    to_wallet_id: int | None = None
    category_id: int | None = None
    frequency: RecurringFrequency | None = None
    interval_value: int | None = Field(default=None, gt=0, strict=True)
    next_run_date: dt_date | None = None
    is_active: bool | None = None
    note: str | None = Field(default=None, max_length=500)


class RecurringOut(ORMBase):
    id: int
    name: str
    type: TransactionType
    amount: int
    wallet_id: int
    wallet_name: str | None = None
    to_wallet_id: int | None = None
    to_wallet_name: str | None = None
    category_id: int | None = None
    category_name: str | None = None
    frequency: RecurringFrequency
    interval_value: int
    next_run_date: dt_date
    is_active: bool
    note: str
    created_at: datetime
    updated_at: datetime


# --- Category Rules ---
class CategoryRuleCreate(BaseModel):
    keyword: str = Field(..., min_length=1, max_length=100)
    category_id: int
    priority: int = 0

    @field_validator("keyword")
    @classmethod
    def normalize_keyword(cls, v: str) -> str:
        cleaned = v.strip().lower()
        if not cleaned:
            raise ValueError("Kata kunci tidak boleh kosong")
        return cleaned


class CategoryRuleUpdate(BaseModel):
    keyword: str | None = Field(default=None, min_length=1, max_length=100)
    category_id: int | None = None
    priority: int | None = None

    @field_validator("keyword")
    @classmethod
    def normalize_keyword(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = v.strip().lower()
        if not cleaned:
            raise ValueError("Kata kunci tidak boleh kosong")
        return cleaned


class CategoryRuleOut(ORMBase):
    id: int
    keyword: str
    category_id: int
    category_name: str | None = None
    category_type: CategoryType | None = None
    priority: int
    created_at: datetime
    updated_at: datetime


# --- Import Batches ---
class ImportBatchCreate(BaseModel):
    filename: str = Field(..., min_length=1, max_length=255)
    bank_format: str = Field(default="lainnya", max_length=40)
    total_rows: int = Field(default=0, ge=0, strict=True)
    imported_rows: int = Field(default=0, ge=0, strict=True)
    skipped_rows: int = Field(default=0, ge=0, strict=True)


class ImportBatchOut(ORMBase):
    id: int
    filename: str
    bank_format: str
    total_rows: int
    imported_rows: int
    skipped_rows: int
    status: ImportBatchStatus
    created_at: datetime
    reverted_at: datetime | None = None


# --- App Settings ---
class SettingOut(ORMBase):
    key: str
    value: str
    updated_at: datetime


class SettingUpdate(BaseModel):
    value: str = Field(..., max_length=500)
