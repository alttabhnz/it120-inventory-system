"""Concrete repositories that read and write PostgreSQL through SQLAlchemy.

This is the ONLY place in the app that builds database queries.
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from ..models import Product, StockTransaction
from .base import ProductRepository, TransactionRepository


class SqlAlchemyProductRepository(ProductRepository):
    def __init__(self, session: Session):
        self.session = session

    SORTS = {
        "name": (Product.name,),
        "qty_asc": (Product.quantity, Product.name),
        "qty_desc": (Product.quantity.desc(), Product.name),
        "price_desc": (Product.price.desc(), Product.name),
        "price_asc": (Product.price, Product.name),
        "sku": (Product.sku,),
        "name_desc": (Product.name.desc(),),
        "newest": (Product.created_at.desc(),),
    }

    def list(self, search: str = "", category: str = "", sort: str = "name") -> list[Product]:
        stmt = select(Product).order_by(*self.SORTS.get(sort, self.SORTS["name"]))
        if category:
            stmt = stmt.where(Product.category == category)
        if search:
            like = f"%{search}%"
            stmt = stmt.where(or_(Product.name.ilike(like), Product.sku.ilike(like),
                                  Product.category.ilike(like)))
        return [*self.session.scalars(stmt)]

    def categories(self) -> list[str]:
        return [*self.session.scalars(select(Product.category).distinct().order_by(Product.category))]

    def get(self, product_id: int) -> Optional[Product]:
        return self.session.get(Product, product_id)

    def get_by_sku(self, sku: str) -> Optional[Product]:
        return self.session.scalars(select(Product).where(Product.sku == sku)).first()

    def add(self, product: Product) -> Product:
        self.session.add(product)
        self.session.commit()
        return product

    def update(self, product: Product) -> Product:
        self.session.commit()
        return product

    def delete(self, product: Product) -> None:
        self.session.delete(product)
        self.session.commit()

    def low_stock(self, threshold: int) -> list[Product]:
        stmt = select(Product).where(Product.quantity <= threshold).order_by(Product.quantity)
        return [*self.session.scalars(stmt)]


class SqlAlchemyTransactionRepository(TransactionRepository):
    def __init__(self, session: Session):
        self.session = session

    def add(self, tx: StockTransaction) -> StockTransaction:
        self.session.add(tx)
        self.session.commit()
        return tx

    def for_product(self, product_id: int) -> list[StockTransaction]:
        stmt = (select(StockTransaction).where(StockTransaction.product_id == product_id)
                .order_by(StockTransaction.created_at.desc()))
        return [*self.session.scalars(stmt)]

    def recent(self, limit: int = 10) -> list[StockTransaction]:
        stmt = select(StockTransaction).order_by(StockTransaction.created_at.desc()).limit(limit)
        return [*self.session.scalars(stmt)]

    def since(self, start: datetime) -> list[StockTransaction]:
        stmt = (select(StockTransaction).where(StockTransaction.created_at >= start)
                .order_by(StockTransaction.created_at))
        return [*self.session.scalars(stmt)]
