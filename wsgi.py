"""Entry point used by Gunicorn inside the container: `gunicorn wsgi:app`."""
from app import create_app

app = create_app()
