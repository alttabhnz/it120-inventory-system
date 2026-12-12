"""SERVICE layer: business rules of the inventory.

The service receives repositories through its constructor (dependency
injection) and only uses their abstract interface. It has no idea whether
the data lives in PostgreSQL or in memory.
"""
from decimal import Decimal, InvalidOperation

from .models import Product, StockTransaction
from .repositories import ProductRepository, TransactionRepository


class ValidationError(Exception):
    """Raised when user input breaks a business rule."""


class InventoryService:
    def __init__(self, products: ProductRepository, transactions: TransactionRepository,
                 low_stock_threshold: int = 5):
        self.products = products
        self.transactions = transactions
        self.low_stock_threshold = low_stock_threshold

    # ---- Products (CRUD) -------------------------------------------------
    def list_products(self, search: str = "") -> list[Product]:
        return self.products.list(search.strip())

    def get_product(self, product_id: int) -> Product:
        product = self.products.get(product_id)
        if product is None:
            raise LookupError(f"Product {product_id} not found")
        return product

    def create_product(self, data: dict) -> Product:
        clean = self._validate(data)
        if self.products.get_by_sku(clean["sku"]):
            raise ValidationError(f"SKU '{clean['sku']}' already exists.")
        product = Product(**clean, quantity=0)
        self.products.add(product)
        initial = self._to_int(data.get("quantity") or 0, "Initial quantity")
        if initial > 0:
            self.stock_in(product.id, initial, "Initial stock")
        return product

    def update_product(self, product_id: int, data: dict) -> Product:
        product = self.get_product(product_id)
        clean = self._validate(data)
        other = self.products.get_by_sku(clean["sku"])
        if other and other.id != product.id:
            raise ValidationError(f"SKU '{clean['sku']}' already exists.")
        for key, value in clean.items():
            setattr(product, key, value)
        return self.products.update(product)

    def delete_product(self, product_id: int) -> None:
        self.products.delete(self.get_product(product_id))

    # ---- Stock transactions ---------------------------------------------
    def stock_in(self, product_id: int, qty, note: str = "") -> StockTransaction:
        return self._move(product_id, "IN", qty, note)

    def stock_out(self, product_id: int, qty, note: str = "") -> StockTransaction:
        return self._move(product_id, "OUT", qty, note)

    def _move(self, product_id: int, kind: str, qty, note: str) -> StockTransaction:
        product = self.get_product(product_id)
        qty = self._to_int(qty, "Quantity")
        if qty <= 0:
            raise ValidationError("Quantity must be greater than zero.")
        if kind == "OUT" and qty > product.quantity:
            raise ValidationError(
                f"Not enough stock: only {product.quantity} of {product.name} left.")
        product.quantity += qty if kind == "IN" else -qty
        self.products.update(product)
        tx = StockTransaction(product_id=product.id, kind=kind, quantity=qty,
                              note=(note or "").strip()[:200])
        tx.product = product
        return self.transactions.add(tx)

    def history(self, product_id: int) -> list[StockTransaction]:
        return self.transactions.for_product(product_id)

    # ---- Dashboard -------------------------------------------------------
    def dashboard(self) -> dict:
        items = self.products.list()
        by_category: dict[str, dict] = {}
        for p in items:
            c = by_category.setdefault(p.category or "General", {"units": 0, "products": 0})
            c["units"] += p.quantity
            c["products"] += 1
        max_units = max((c["units"] for c in by_category.values()), default=0) or 1
        categories = sorted(
            ({"name": k, **v, "pct": round(v["units"] * 100 / max_units)}
             for k, v in by_category.items()),
            key=lambda c: c["units"], reverse=True)
        return {
            "categories": categories,
            "out_of_stock": sum(1 for p in items if p.quantity == 0),
            "total_products": len(items),
            "total_units": sum(p.quantity for p in items),
            "stock_value": sum((p.price or 0) * p.quantity for p in items),
            "low_stock": self.products.low_stock(self.low_stock_threshold),
            "recent": self.transactions.recent(8),
            "threshold": self.low_stock_threshold,
        }

    # ---- Helpers ---------------------------------------------------------
    def _validate(self, data: dict) -> dict:
        sku = (data.get("sku") or "").strip().upper()
        name = (data.get("name") or "").strip()
        if not sku or not name:
            raise ValidationError("SKU and name are required.")
        try:
            price = Decimal(str(data.get("price") or "0"))
        except InvalidOperation:
            raise ValidationError("Price must be a number.")
        if price < 0:
            raise ValidationError("Price cannot be negative.")
        return {"sku": sku[:40], "name": name[:120],
                "category": (data.get("category") or "General").strip()[:60] or "General",
                "price": price.quantize(Decimal("0.01"))}

    @staticmethod
    def _to_int(value, label: str) -> int:
        try:
            return int(value)
        except (TypeError, ValueError):
            raise ValidationError(f"{label} must be a whole number.")
