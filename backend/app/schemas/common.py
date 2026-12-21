"""Tipe umum dan validator bersama untuk skema Pydantic."""

from typing import Literal

WalletType = Literal["tunai", "bank", "e-wallet"]
CategoryType = Literal["masuk", "keluar"]
TransactionType = Literal["masuk", "keluar", "transfer"]
TransactionSource = Literal["telegram", "web", "impor", "rutin"]
RecurringFrequency = Literal["harian", "mingguan", "bulanan", "tahunan"]
ImportBatchStatus = Literal["completed", "reverted"]
Granularity = Literal["harian", "mingguan", "bulanan", "tahunan"]
