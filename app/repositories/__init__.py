"""REPOSITORY PATTERN.

Every database operation of the app lives in a repository class. The rest
of the app (services and controllers) only talks to the abstract
interfaces in base.py, so it never writes SQL and never imports SQLAlchemy.

    base.py        -> the contracts (abstract classes)
    sqlalchemy.py  -> real implementation, stores data in PostgreSQL
    memory.py      -> in-memory implementation, used by the unit tests
"""
from .base import ProductRepository, TransactionRepository
from .memory import InMemoryProductRepository, InMemoryTransactionRepository
from .sqlalchemy import SqlAlchemyProductRepository, SqlAlchemyTransactionRepository

__all__ = [
    "ProductRepository", "TransactionRepository",
    "SqlAlchemyProductRepository", "SqlAlchemyTransactionRepository",
    "InMemoryProductRepository", "InMemoryTransactionRepository",
]
