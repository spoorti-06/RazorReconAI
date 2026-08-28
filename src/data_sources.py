"""Datasource interfaces for synthetic data and future payment-provider adapters."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class PaymentDataSource(ABC):
    @abstractmethod
    def payments(self) -> list[dict[str, Any]]:
        raise NotImplementedError


class SettlementDataSource(ABC):
    @abstractmethod
    def settlements(self) -> list[dict[str, Any]]:
        raise NotImplementedError


class BankDataSource(ABC):
    @abstractmethod
    def transactions(self) -> list[dict[str, Any]]:
        raise NotImplementedError


class CsvDataSource(PaymentDataSource, SettlementDataSource, BankDataSource):
    """Minimal adapter contract for the local synthetic CSV demonstration."""

    def __init__(self, loader) -> None:
        self.loader = loader

    def payments(self) -> list[dict[str, Any]]:
        return self.loader("payments.csv")

    def settlements(self) -> list[dict[str, Any]]:
        return self.loader("settlements.csv")

    def transactions(self) -> list[dict[str, Any]]:
        return self.loader("bank_transactions.csv")