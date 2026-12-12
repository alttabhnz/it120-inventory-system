"""Unit tests for the business rules.

They run WITHOUT PostgreSQL: we inject the in-memory repositories into
the same InventoryService the web app uses. This is possible only because
of the Repository pattern.
"""
import pytest

from app.repositories import InMemoryProductRepository, InMemoryTransactionRepository
from app.services import InventoryService, ValidationError


@pytest.fixture
def svc():
    return InventoryService(InMemoryProductRepository(), InMemoryTransactionRepository(),
                            low_stock_threshold=5)


def test_create_product_with_initial_stock(svc):
    p = svc.create_product({"sku": "abc-1", "name": "Ballpen", "price": "12.5", "quantity": "10"})
    assert p.sku == "ABC-1" and p.quantity == 10
    assert len(svc.history(p.id)) == 1


def test_duplicate_sku_rejected(svc):
    svc.create_product({"sku": "X1", "name": "A"})
    with pytest.raises(ValidationError):
        svc.create_product({"sku": "x1", "name": "B"})


def test_stock_in_and_out(svc):
    p = svc.create_product({"sku": "S1", "name": "Notebook", "quantity": 3})
    svc.stock_in(p.id, 7)
    svc.stock_out(p.id, 4)
    assert svc.get_product(p.id).quantity == 6


def test_cannot_sell_more_than_stock(svc):
    p = svc.create_product({"sku": "S2", "name": "Eraser", "quantity": 2})
    with pytest.raises(ValidationError):
        svc.stock_out(p.id, 5)
    assert svc.get_product(p.id).quantity == 2


def test_update_and_delete(svc):
    p = svc.create_product({"sku": "S3", "name": "Ruler"})
    svc.update_product(p.id, {"sku": "S3", "name": "Steel ruler", "price": "30"})
    assert svc.get_product(p.id).name == "Steel ruler"
    svc.delete_product(p.id)
    with pytest.raises(LookupError):
        svc.get_product(p.id)


def test_dashboard_low_stock(svc):
    svc.create_product({"sku": "A", "name": "Low", "quantity": 1, "price": "10"})
    svc.create_product({"sku": "B", "name": "High", "quantity": 50, "price": "2"})
    d = svc.dashboard()
    assert d["total_products"] == 2 and d["total_units"] == 51
    assert [p.name for p in d["low_stock"]] == ["Low"]


def test_filter_and_sort(svc):
    svc.create_product({"sku": "A", "name": "Apple", "category": "Food", "quantity": 9})
    svc.create_product({"sku": "B", "name": "Bolt", "category": "Hardware", "quantity": 2})
    svc.create_product({"sku": "C", "name": "Cherry", "category": "Food", "quantity": 4})
    assert [p.name for p in svc.list_products(category="Food")] == ["Apple", "Cherry"]
    assert [p.name for p in svc.list_products(sort="qty_asc")] == ["Bolt", "Cherry", "Apple"]
    assert svc.categories() == ["Food", "Hardware"]


def test_weekly_movement_and_category_share(svc):
    p = svc.create_product({"sku": "A", "name": "Apple", "category": "Food", "price": "10", "quantity": 8})
    svc.stock_out(p.id, 3)
    d = svc.dashboard()
    assert d["week"]["total_in"] == 8 and d["week"]["total_out"] == 3
    assert d["categories"][0]["name"] == "Food" and round(d["categories"][0]["pct"]) == 100


def test_dashboard_trends_and_restock_plan(svc):
    a = svc.create_product({"sku": "A", "name": "Apple", "category": "Food", "quantity": 20})
    b = svc.create_product({"sku": "B", "name": "Bolt", "category": "Hardware", "quantity": 6})
    svc.stock_out(a.id, 5)
    svc.stock_out(b.id, 4)
    d = svc.dashboard()
    assert d["new_products"] == 2
    assert d["level_left"] == 17 and d["level_of"] == 26
    assert [r["name"] for r in d["sales_by_category"]] == ["Food", "Hardware"]
    assert d["restock"][0]["product"].name == "Bolt" and d["restock"][0]["suggested"] == 20
    assert {c["name"]: c["units"] for c in svc.category_summary()} == {"Food": 15, "Hardware": 2}
