"""SERVICE layer: business rules of the inventory.

The service receives repositories through its constructor (dependency
injection) and only uses their abstract interface. It has no idea whether
the data lives in PostgreSQL or in memory.
"""
from datetime import datetime, timedelta, timezone, tzinfo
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
    SORT_OPTIONS = {"name": "Name (A–Z)", "name_desc": "Name (Z–A)", "sku": "Product ID",
                     "qty_asc": "Lowest stock", "qty_desc": "Highest stock",
                     "price_asc": "Lowest price", "price_desc": "Highest price", "newest": "Newest"}

    def list_products(self, search: str = "", category: str = "", sort: str = "name") -> list[Product]:
        if sort not in self.SORT_OPTIONS:
            sort = "name"
        return self.products.list(search.strip(), category.strip(), sort)

    def categories(self) -> list[str]:
        return self.products.categories()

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
    def dashboard(self, tz: tzinfo = timezone.utc) -> dict:
        items = self.products.list()
        low = self.products.low_stock(self.low_stock_threshold)
        out = sum(1 for p in items if p.quantity == 0)
        units = sum(p.quantity for p in items)
        value = sum(((p.price or 0) * p.quantity for p in items), Decimal("0"))
        now = datetime.now(timezone.utc)
        week_ago, two_weeks_ago = now - timedelta(days=7), now - timedelta(days=14)
        txs = self.transactions.since(two_weeks_ago)
        this_week = [t for t in txs if t.created_at >= week_ago]
        last_week = [t for t in txs if t.created_at < week_ago]
        net = sum(t.quantity if t.kind == "IN" else -t.quantity for t in this_week)
        start_units = units - net
        released_week: dict[int, int] = {}
        for t in this_week:
            if t.kind == "OUT":
                released_week[t.product_id] = released_week.get(t.product_id, 0) + t.quantity
        top = sorted(items, key=lambda p: p.quantity, reverse=True)[:5]
        return {
            "total_products": len(items),
            "total_units": units,
            "stock_value": value,
            "in_stock": len(items) - len(low),
            "low_stock": low,
            "low_only": len(low) - out,
            "out_of_stock": out,
            "threshold": self.low_stock_threshold,
            "recent": self.transactions.recent(8),
            "categories": self._value_by_category(items, value),
            "week": self._weekly_movement(tz),
            "new_products": sum(1 for p in items if p.created_at and p.created_at >= week_ago),
            "units_change_pct": (net * 100 / start_units) if start_units else 0.0,
            "units_net": net,
            "units_start": start_units,
            # Stock level: what is left of (current stock + what was released this week).
            "stock_level": [{"product": p, "left": p.quantity,
                             "of": p.quantity + released_week.get(p.id, 0)} for p in top],
            "level_left": units,
            "level_of": units + sum(released_week.values()),
            "sales_by_category": self._sales_by_category(this_week, last_week, tz),
            "restock": self._restock_plan(low),
        }

    def _sales_by_category(self, this_week, last_week, tz: tzinfo) -> list[dict]:
        """Units released (sold/used) per category this week, its share, last week's
        share and a 7-day series for a sparkline."""
        today = datetime.now(tz).date()
        days = [today - timedelta(days=i) for i in range(6, -1, -1)]
        cur: dict[str, dict] = {}
        prev: dict[str, int] = {}
        for t in this_week:
            if t.kind != "OUT":
                continue
            c = cur.setdefault(t.product.category, {"units": 0, "series": {d: 0 for d in days}})
            c["units"] += t.quantity
            d = t.created_at.astimezone(tz).date()
            if d in c["series"]:
                c["series"][d] += t.quantity
        for t in last_week:
            if t.kind == "OUT":
                prev[t.product.category] = prev.get(t.product.category, 0) + t.quantity
        total, prev_total = sum(c["units"] for c in cur.values()), sum(prev.values())
        rows = []
        for name, c in cur.items():
            share = c["units"] * 100 / total if total else 0
            prev_share = prev.get(name, 0) * 100 / prev_total if prev_total else 0
            rows.append({"name": name, "units": c["units"], "share": share, "prev_share": prev_share,
                         "up": share >= prev_share, "series": [c["series"][d] for d in days]})
        return sorted(rows, key=lambda r: r["units"], reverse=True)[:5]

    def _restock_plan(self, low: list[Product]) -> list[dict]:
        """Suggested reorder for each low-stock product: enough to reach four
        times the low-stock threshold, rounded up to a multiple of 5."""
        target = self.low_stock_threshold * 4
        plan = []
        for p in low:
            need = max(target - p.quantity, self.low_stock_threshold)
            need = -(-need // 5) * 5
            last_in = next((t for t in self.transactions.for_product(p.id) if t.kind == "IN"), None)
            plan.append({"product": p, "suggested": need,
                         "last_received": last_in.created_at if last_in else None})
        return plan

    def category_summary(self) -> list[dict]:
        """Products, units and value per category (for the Categories page)."""
        rows: dict[str, dict] = {}
        for p in self.products.list():
            r = rows.setdefault(p.category, {"name": p.category, "products": 0, "units": 0,
                                             "value": Decimal("0"), "low": 0})
            r["products"] += 1
            r["units"] += p.quantity
            r["value"] += (p.price or 0) * p.quantity
            r["low"] += p.quantity <= self.low_stock_threshold
        return sorted(rows.values(), key=lambda r: r["value"], reverse=True)

    def alerts(self) -> list[Product]:
        """Products that need attention, for the notification bell."""
        return self.products.low_stock(self.low_stock_threshold)

    @staticmethod
    def _value_by_category(items, total_value) -> list[dict]:
        """Stock value per category, as shares of the total (for the donut chart)."""
        totals: dict[str, dict] = {}
        for p in items:
            c = totals.setdefault(p.category or "General", {"value": Decimal("0"), "units": 0})
            c["value"] += (p.price or 0) * p.quantity
            c["units"] += p.quantity
        rows = sorted(({"name": k, **v} for k, v in totals.items()),
                      key=lambda c: c["value"], reverse=True)
        offset = 0.0
        for r in rows:
            r["pct"] = float(r["value"] * 100 / total_value) if total_value else 0.0
            r["offset"] = offset
            offset += r["pct"]
        return rows

    def _weekly_movement(self, tz: tzinfo) -> dict:
        """Units received (IN) and released (OUT) per day for the last 7 days."""
        today = datetime.now(tz).date()
        days = [today - timedelta(days=i) for i in range(6, -1, -1)]
        start = datetime.combine(days[0], datetime.min.time(), tz)
        series = {d: {"IN": 0, "OUT": 0} for d in days}
        for t in self.transactions.since(start):
            d = t.created_at.astimezone(tz).date()
            if d in series:
                series[d][t.kind] += t.quantity
        rows = [{"label": d.strftime("%a"), "date": d.strftime("%b %d"), **series[d]} for d in days]
        return {"days": rows, "max": max([r["IN"] for r in rows] + [r["OUT"] for r in rows] + [1]),
                "total_in": sum(r["IN"] for r in rows), "total_out": sum(r["OUT"] for r in rows)}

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
