# Software Design Pattern Implementation

> Draft for the "Software Design Pattern Implementation" section of the PDF
> documentation. Edit freely and put it in your group's own words.

## 1. Selected Design Pattern

**Repository Pattern**, used inside an **MVC** (Model–View–Controller) structure.

## 2. Purpose

The Repository pattern puts all data-access code (queries, inserts, updates,
deletes) behind a class with a simple, collection-like interface such as
`list()`, `get()`, `add()`, `update()` and `delete()`. The rest of the
application asks the repository for data and never talks to the database
directly. This separates **data access** from **business logic**.

## 3. Reason for Selection

An inventory system is mostly about records: products and stock
transactions. Every feature reads or changes those records, so without a
clear boundary, SQL would end up scattered across routes and pages.
The Repository pattern fits because:

- The business rules (for example, "stock cannot go below zero") can be
  written and tested once, without worrying about SQL.
- The database (PostgreSQL in a separate Docker container) can change, or be
  replaced with an in-memory store for testing, without touching the rules
  or the pages.
- It matches the brief's suggested use: "Managing database operations in
  inventory or student information systems."

## 4. Implementation

| Layer | File | Role |
|---|---|---|
| Model | `app/models.py` | `Product` and `StockTransaction` tables |
| Repository interface | `app/repositories/base.py` | `ProductRepository`, `TransactionRepository` (abstract classes) |
| Concrete repository | `app/repositories/sqlalchemy.py` | Reads/writes PostgreSQL. The only file that builds queries |
| Alternative repository | `app/repositories/memory.py` | Stores data in Python dictionaries; used by unit tests |
| Service | `app/services.py` | `InventoryService`: business rules, receives repositories through its constructor |
| Controller | `app/routes.py` | Handles HTTP requests, calls the service, picks a template |
| View | `app/templates/` | Jinja2 HTML pages |

Flow of one request, "Stock out 15 ballpens":

1. The browser sends `POST /products/1/stock`.
2. The controller `product_stock()` calls `service.stock_out(1, 15)`.
3. `InventoryService` asks `ProductRepository.get(1)`, checks there is enough
   stock, lowers the quantity, then calls `ProductRepository.update()` and
   `TransactionRepository.add()`.
4. `SqlAlchemyProductRepository` turns those calls into SQL for PostgreSQL.
5. The controller redirects to the product page (the view) with a message.

The service never imports SQLAlchemy, and the controller never sees SQL.

## 5. Code Implementation

**The contract** (`app/repositories/base.py`): what operations exist.

```python
class ProductRepository(ABC):
    @abstractmethod
    def list(self, search: str = "", category: str = "", sort: str = "name") -> list[Product]: ...
    @abstractmethod
    def categories(self) -> list[str]: ...
    @abstractmethod
    def get(self, product_id: int) -> Optional[Product]: ...
    @abstractmethod
    def add(self, product: Product) -> Product: ...
    @abstractmethod
    def update(self, product: Product) -> Product: ...
    @abstractmethod
    def delete(self, product: Product) -> None: ...
    @abstractmethod
    def low_stock(self, threshold: int) -> list[Product]: ...
```

**The PostgreSQL implementation** (`app/repositories/sqlalchemy.py`): how they are done.

```python
class SqlAlchemyProductRepository(ProductRepository):
    def __init__(self, session: Session):
        self.session = session

    def low_stock(self, threshold: int) -> list[Product]:
        stmt = select(Product).where(Product.quantity <= threshold).order_by(Product.quantity)
        return list(self.session.scalars(stmt))
```

**The service depends only on the interface** (`app/services.py`).

```python
class InventoryService:
    def __init__(self, products: ProductRepository, transactions: TransactionRepository,
                 low_stock_threshold: int = 5):
        self.products = products
        self.transactions = transactions

    def stock_out(self, product_id, qty, note=""):
        ...
        if kind == "OUT" and qty > product.quantity:
            raise ValidationError(f"Not enough stock: only {product.quantity} ... left.")
        product.quantity -= qty
        self.products.update(product)
        return self.transactions.add(StockTransaction(...))
```

**Wiring for the real app** (`app/__init__.py`): inject the PostgreSQL repositories.

```python
g.service = InventoryService(
    SqlAlchemyProductRepository(session),
    SqlAlchemyTransactionRepository(session),
)
```

**Wiring for the tests** (`tests/test_inventory_service.py`): same service, different repositories.

```python
svc = InventoryService(InMemoryProductRepository(), InMemoryTransactionRepository())
```

This swap is the clearest proof that the pattern works: the same
`InventoryService` runs against PostgreSQL in Docker and against plain Python
lists in the tests, with no change to its code.

## 6. Architecture Diagram

```mermaid
classDiagram
    direction LR
    class Controller {
        routes.py
        product_list()
        product_create()
        product_stock()
    }
    class InventoryService {
        create_product()
        update_product()
        delete_product()
        stock_in()
        stock_out()
        dashboard()
    }
    class ProductRepository {
        <<interface>>
        list()
        categories()
        get()
        add()
        update()
        delete()
        low_stock()
    }
    class TransactionRepository {
        <<interface>>
        add()
        for_product()
        recent()
        since()
    }
    class SqlAlchemyProductRepository
    class SqlAlchemyTransactionRepository
    class InMemoryProductRepository
    class InMemoryTransactionRepository
    class PostgreSQL {
        db container
    }
    class Views {
        templates/*.html
    }

    Controller --> InventoryService : calls
    Controller --> Views : renders
    InventoryService --> ProductRepository : uses
    InventoryService --> TransactionRepository : uses
    ProductRepository <|.. SqlAlchemyProductRepository
    ProductRepository <|.. InMemoryProductRepository
    TransactionRepository <|.. SqlAlchemyTransactionRepository
    TransactionRepository <|.. InMemoryTransactionRepository
    SqlAlchemyProductRepository --> PostgreSQL : SQL
    SqlAlchemyTransactionRepository --> PostgreSQL : SQL
```

(Paste this into https://mermaid.live to export a PNG for the PDF.)

## 7. Benefits and Limitations

**Benefits**

- **Organization:** each layer has one job. SQL lives in one folder, rules in one file, HTML in templates.
- **Maintainability:** changing a query touches one repository method only. Example from this project: product sorting, the category filter and the 7-day movement chart were added by giving the repositories `list(category, sort)`, `categories()` and `since()`. No controller or template wrote any SQL.
- **Testability:** business rules are tested in under a second with in-memory repositories, no database needed.
- **Flexibility:** moving to another database, or adding a cache, means writing a new repository class; the service and controllers stay the same.
- **Reusability:** the same `InventoryService` could serve a future REST API or mobile app.

**Limitations**

- **More files and classes** than putting queries straight in the routes; for a tiny app this can feel like extra work.
- **Two implementations to keep in sync:** when the interface gains a method, every repository must implement it.
- **Leaky abstraction risk:** SQLAlchemy model objects still pass through the layers, so the service is not 100% independent of the ORM.
- **Less direct access to database features:** special PostgreSQL queries must be wrapped in new repository methods before the service can use them.
