"""In-memory repositories (no database). Used by the unit tests.

Because services depend only on the interfaces in base.py, we can swap
the PostgreSQL repositories for these without changing any service code.
That swap is the main benefit of the Repository pattern.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from ..models import Product, StockTransaction
from .base import ProductRepository, TransactionRepository


class InMemoryProductRepository(ProductRepository):
    def __init__(self):
        self._items: dict[int, Product] = {}
        self._next_id = 1

    def list(self, search: str = "", category: str = "", sort: str = "name") -> list[Product]:
        s = search.lower()
        items = [p for p in self._items.values()
                 if (not category or p.category == category)
                 and (not s or s in p.name.lower() or s in p.sku.lower()
                      or s in (p.category or "").lower())]
        items.sort(key=lambda p: p.name)
        if sort == "qty_asc":
            items.sort(key=lambda p: p.quantity)
        elif sort == "qty_desc":
            items.sort(key=lambda p: p.quantity, reverse=True)
        elif sort == "price_desc":
            items.sort(key=lambda p: p.price, reverse=True)
        elif sort == "price_asc":
            items.sort(key=lambda p: p.price)
        elif sort == "sku":
            items.sort(key=lambda p: p.sku)
        elif sort == "name_desc":
            items.sort(key=lambda p: p.name, reverse=True)
        elif sort == "newest":
            items.sort(key=lambda p: p.id, reverse=True)
        return items

    def categories(self) -> list[str]:
        return sorted({p.category for p in self._items.values()})

    def get(self, product_id: int) -> Optional[Product]:
        return self._items.get(product_id)

    def get_by_sku(self, sku: str) -> Optional[Product]:
        return next((p for p in self._items.values() if p.sku == sku), None)

    def add(self, product: Product) -> Product:
        product.created_at = product.created_at or datetime.now(timezone.utc)
        product.id = self._next_id
        self._next_id += 1
        self._items[product.id] = product
        return product

    def update(self, product: Product) -> Product:
        self._items[product.id] = product
        return product

    def delete(self, product: Product) -> None:
        self._items.pop(product.id, None)

    def low_stock(self, threshold: int) -> list[Product]:
        return sorted((p for p in self._items.values() if p.quantity <= threshold),
                      key=lambda p: p.quantity)


class InMemoryTransactionRepository(TransactionRepository):
    def __init__(self):
        self._items: list[StockTransaction] = []

    def add(self, tx: StockTransaction) -> StockTransaction:
        tx.id = len(self._items) + 1
        tx.created_at = datetime.now(timezone.utc)
        self._items.append(tx)
        return tx

    def for_product(self, product_id: int) -> list[StockTransaction]:
        return [t for t in reversed(self._items) if t.product_id == product_id]

    def recent(self, limit: int = 10) -> list[StockTransaction]:
        return [*reversed(self._items)][:limit]

    def since(self, start: datetime) -> list[StockTransaction]:
        return [t for t in self._items if t.created_at >= start]
