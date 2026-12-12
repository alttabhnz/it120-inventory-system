# StockRoom: Inventory Management System (Dockerized)

IT 120 Final Project. A simple web-based inventory system built with
**Flask + PostgreSQL**, packaged and run with **Docker** and **Docker Compose**.
The code is organized with the **Repository design pattern** inside an
**MVC** structure (see [docs/design-pattern.md](docs/design-pattern.md)).

## Features

- Product records: create, view, search, edit and delete (full CRUD)
- Stock transactions: record stock **IN** (received) and **OUT** (sold/used), with a history per product
- Business rule: stock can never go below zero
- Dashboard: total products, units, stock value, low-stock alerts and recent transactions

## Tech stack

| Part | Technology |
|---|---|
| Web app | Python 3.12, Flask 3, Gunicorn |
| Database | PostgreSQL 16 |
| Data access | SQLAlchemy 2 (behind the Repository pattern) |
| Containers | Docker, Docker Compose |

## Architecture

```
WEB BROWSER  --http://localhost:8000-->  web container (Flask + Gunicorn, port 8000)
                                              |
                                   Compose network "inventory_net"
                                              |
                                         db container (PostgreSQL, port 5432)
                                              |
                                   named volume "inventory_data" (persistent data)
```

## Project structure

```
it120-inventory-system/
├── app/
│   ├── __init__.py          # app factory: wires config, DB, repositories, routes
│   ├── config.py            # settings from environment variables
│   ├── models.py            # MODEL: Product, StockTransaction tables
│   ├── repositories/        # REPOSITORY PATTERN
│   │   ├── base.py          #   interfaces (abstract classes)
│   │   ├── sqlalchemy.py    #   PostgreSQL implementation
│   │   └── memory.py        #   in-memory implementation (tests)
│   ├── services.py          # business rules (InventoryService)
│   ├── routes.py            # CONTROLLER: HTTP routes
│   ├── templates/           # VIEW: HTML pages (Jinja2)
│   └── static/style.css
├── tests/                   # unit tests (run without a database)
├── docs/design-pattern.md   # design pattern write-up + diagram
├── Dockerfile
├── docker-compose.yml
├── .env.example             # template for .env (no real passwords)
├── requirements.txt
└── wsgi.py                  # Gunicorn entry point
```

## Prerequisites

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (Windows/macOS) or Docker Engine + Compose plugin (Linux)
- Git

Check they are installed:

```bash
docker --version
docker compose version
```

## Build and run (Docker Compose, recommended)

```bash
# 1. Get the code
git clone https://github.com/alttabhnz/it120-inventory-system.git
cd it120-inventory-system

# 2. Create your environment file, then edit the passwords in it
cp .env.example .env          # Windows PowerShell: copy .env.example .env

# 3. Build the image and start both containers in the background
docker compose up --build -d

# 4. Check that both services are running (db should say "healthy")
docker compose ps
```

Open **http://localhost:8000** in your browser.

Optional: load sample products and two weeks of stock movements so the dashboard
charts have data for your demo (only works on an empty database):

```bash
docker compose exec web python -m app.seed
```

Stop everything with `docker compose down`. Your data stays in the
`inventory_data` volume. To also delete the data: `docker compose down -v`.

## Docker commands for the demo

| Purpose | Command |
|---|---|
| Docker / Compose version | `docker --version` / `docker compose version` |
| Build the image only | `docker build -t inventory-app .` |
| List images | `docker images` |
| Start the stack | `docker compose up --build -d` |
| Running containers | `docker ps` / `docker compose ps` |
| All containers | `docker ps -a` |
| Logs | `docker logs inventory_web` / `docker compose logs -f` |
| Inspect a container | `docker inspect inventory_web` |
| Stop / start a container | `docker stop inventory_web` / `docker start inventory_web` |
| Remove a container | `docker stop inventory_web && docker rm inventory_web` |
| List volumes | `docker volume ls` |
| Inspect the data volume | `docker volume inspect inventory-app_inventory_data` |
| Open the database shell | `docker exec -it inventory_db psql -U inventory_user -d inventory` |
| Stop the stack | `docker compose down` |

### Showing that data persists (volume)

1. Add a product in the browser.
2. `docker compose down` (both containers are removed).
3. `docker compose up -d` and refresh the page: the product is still there,
   because PostgreSQL stores its files in the `inventory_data` volume.

### Showing that web and database talk to each other

```bash
docker exec -it inventory_db psql -U inventory_user -d inventory -c "SELECT sku, name, quantity FROM products;"
```

The rows match what the browser shows. The web container reaches the database
using the hostname `db` (the Compose service name) over `inventory_net`.

### Running the web container alone (single-container demo)

`docker run` needs a database to connect to, so start the db first:

```bash
docker compose up -d db
docker run -d --name inventory_web_solo --network inventory-app_inventory_net \
  --env-file .env -e DB_HOST=db -p 8001:8000 inventory-app
# open http://localhost:8001, then clean up:
docker stop inventory_web_solo && docker rm inventory_web_solo
```

## Environment variables

The app's **Settings** page (sidebar → Settings) shows the values the running
container received, including the container hostname, with secrets hidden.
It is a quick way to show environment variables working during the demo.

| Variable | Used by | Meaning |
|---|---|---|
| `POSTGRES_DB` | web, db | Database name |
| `POSTGRES_USER` | web, db | Database user |
| `POSTGRES_PASSWORD` | web, db | Database password (**keep secret**) |
| `SECRET_KEY` | web | Flask session signing key (**keep secret**) |
| `LOW_STOCK_THRESHOLD` | web | Quantity at or below which a product is "low stock" (default 5) |
| `APP_TIMEZONE` | web | Time zone for displayed dates (default Asia/Manila) |
| `WEB_PORT` | compose | Host port for the app (default 8000) |

`.env` is listed in `.gitignore` and `.dockerignore`, so real passwords never
go into GitHub or into the image.

## Running the unit tests (optional, no Docker needed)

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
python -m pytest
```

The tests use the in-memory repositories, so they need no database.

## Troubleshooting

- **Port 8000 already in use:** set `WEB_PORT=8080` in `.env`, then open http://localhost:8080.
- **Changed the DB password after the first run:** PostgreSQL keeps the old one in the volume. Run `docker compose down -v` (deletes data) and start again.
- **Web container keeps restarting:** check `docker compose logs web`; usually `.env` is missing.
