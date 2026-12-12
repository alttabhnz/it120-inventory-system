"""Repository interfaces: WHAT data operations exist, not HOW they are done."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Optional

from ..models import Product, StockTransaction


class ProductRepository(ABC):
    @abstractmethod
    def list(self, search: str = "") -> list[Product]: ...

    @abstractmethod
    def get(self, product_id: int) -> Optional[Product]: ...

    @abstractmethod
    def get_by_sku(self, sku: str) -> Optional[Product]: ...

    @abstractmethod
    def add(self, product: Product) -> Product: ...

    @abstractmethod
    def update(self, product: Product) -> Product: ...

    @abstractmethod
    def delete(self, product: Product) -> None: ...

    @abstractmethod
    def low_stock(self, threshold: int) -> list[Product]: ...


class TransactionRepository(ABC):
    @abstractmethod
    def add(self, tx: StockTransaction) -> StockTransaction: ...

    @abstractmethod
    def for_product(self, product_id: int) -> list[StockTransaction]: ...

    @abstractmethod
    def recent(self, limit: int = 10) -> list[StockTransaction]: ...
