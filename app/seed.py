"""Load sample data for demos:  docker compose exec web python -m app.seed

Adds a few products and two weeks of stock movements so the dashboard charts
have something to show. It refuses to run if products already exist.
"""
import random
from datetime import datetime, timedelta, timezone

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from .config import Config
from .models import Base
from .repositories import SqlAlchemyProductRepository, SqlAlchemyTransactionRepository
from .services import InventoryService

SAMPLE = [
    ("PEN-001", "Ballpen (blue)", "School Supplies", "12.50"),
    ("NB-A5", "Notebook A5", "School Supplies", "45.00"),
    ("BP-30", "Bond Paper (ream)", "School Supplies", "235.00"),
    ("STP-01", "Stapler", "Office", "180.00"),
    ("FLD-10", "Expanding Folder", "Office", "65.00"),
    ("USB-32", "USB Flash Drive 32GB", "Electronics", "299.00"),
    ("MSE-01", "Wireless Mouse", "Electronics", "450.00"),
    ("HDP-02", "Earphones", "Electronics", "350.00"),
    ("H2O-500", "Bottled Water 500ml", "Pantry", "18.00"),
    ("CFE-3IN1", "Coffee 3-in-1 (10s)", "Pantry", "95.00"),
]


def main() -> None:
    engine = create_engine(Config().database_url)
    Base.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as session:
        products = SqlAlchemyProductRepository(session)
        txs = SqlAlchemyTransactionRepository(session)
        if products.list():
            print("Products already exist; sample data not loaded.")
            return
        svc = InventoryService(products, txs)
        rng = random.Random(120)
        now = datetime.now(timezone.utc)
        for sku, name, cat, price in SAMPLE:
            p = svc.create_product({"sku": sku, "name": name, "category": cat, "price": price})
            # Two weeks of deliveries and sales, oldest first.
            for day in range(13, -1, -1):
                when = now - timedelta(days=day)
                if day == 13 or rng.random() < 0.45:
                    t = svc.stock_in(p.id, rng.randint(15, 35) if day == 13 else rng.randint(4, 14),
                                     "Supplier delivery")
                    t.created_at = when - timedelta(hours=rng.randint(4, 8))
                if p.quantity > 4 and rng.random() < 0.85:
                    t = svc.stock_out(p.id, rng.randint(2, min(9, p.quantity - 2)), "Sold")
                    t.created_at = when - timedelta(hours=rng.randint(0, 3))
            session.commit()
        # Leave a couple of items low / out of stock for the demo.
        for sku, left in (("USB-32", 0), ("NB-A5", 3), ("CFE-3IN1", 4)):
            p = products.get_by_sku(sku)
            if p.quantity > left:
                svc.stock_out(p.id, p.quantity - left, "Bulk order")
        print(f"Loaded {len(SAMPLE)} sample products.")


if __name__ == "__main__":
    main()
