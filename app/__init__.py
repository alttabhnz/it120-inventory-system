"""Application factory: wires config, database, repositories and controllers."""
import logging
import time
from zoneinfo import ZoneInfo

from flask import Flask, g
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError, OperationalError, ProgrammingError
from sqlalchemy.orm import scoped_session, sessionmaker

from .charts import smooth_path
from .config import Config
from .models import Base
from .repositories import SqlAlchemyProductRepository, SqlAlchemyTransactionRepository
from .services import InventoryService

log = logging.getLogger(__name__)


def _wait_for_db(engine, attempts: int = 30) -> None:
    """The DB container may still be starting, so retry for a while."""
    for i in range(1, attempts + 1):
        try:
            Base.metadata.create_all(engine)
            return
        except (OperationalError, ProgrammingError, IntegrityError):
            # OperationalError: DB still starting. The other two: both Gunicorn
            # workers tried to create the tables at the same moment.
            log.warning("Database not ready (attempt %s/%s), retrying...", i, attempts)
            time.sleep(2)
    raise RuntimeError("Could not connect to the database")


def create_app(config: Config | None = None) -> Flask:
    config = config or Config()
    app = Flask(__name__)
    app.config["SECRET_KEY"] = config.SECRET_KEY
    tz = ZoneInfo(config.TIMEZONE)
    app.extensions["tz"] = tz
    app.extensions["config"] = config
    app.jinja_env.globals["smooth_path"] = smooth_path

    @app.template_filter("local")
    def local_time(dt, fmt="%b %d, %Y %H:%M"):
        """Times are stored in UTC; show them in the local time zone."""
        return dt.astimezone(tz).strftime(fmt)

    @app.template_filter("dayname")
    def dayname(dt):
        """Today / Yesterday / a date, in the local time zone."""
        from datetime import datetime, timedelta
        d, today = dt.astimezone(tz).date(), datetime.now(tz).date()
        if d == today:
            return "Today"
        if d == today - timedelta(days=1):
            return "Yesterday"
        return d.strftime("%B %d")

    @app.template_filter("charsum")
    def charsum(text):
        """Stable number from a string, used to pick an avatar colour."""
        return sum(map(ord, text or ""))

    engine = create_engine(config.database_url, pool_pre_ping=True)
    _wait_for_db(engine)
    Session = scoped_session(sessionmaker(bind=engine, expire_on_commit=False))

    def get_service() -> InventoryService:
        """Build the service for this request, injecting the PostgreSQL repositories."""
        if "service" not in g:
            session = Session()
            g.service = InventoryService(
                SqlAlchemyProductRepository(session),
                SqlAlchemyTransactionRepository(session),
                low_stock_threshold=config.LOW_STOCK_THRESHOLD,
            )
        return g.service

    app.extensions["get_service"] = get_service

    @app.teardown_appcontext
    def remove_session(exc=None):
        Session.remove()

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.context_processor
    def inject_alerts():
        """Low-stock products for the notification bell on every page."""
        try:
            return {"alerts": get_service().alerts()}
        except Exception:  # never break a page because of the bell
            return {"alerts": []}

    from .routes import bp
    app.register_blueprint(bp)
    return app
