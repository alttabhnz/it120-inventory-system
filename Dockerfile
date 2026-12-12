# ---- Inventory Management System: web application image ----
# Small official Python base image
FROM python:3.12-slim

# Python settings: no .pyc files, log output straight to the terminal
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Install dependencies first so Docker can cache this layer
COPY requirements.txt .
RUN pip install -r requirements.txt

# Copy the application source code
COPY . .

# Run as a non-root user for safety
RUN useradd --create-home appuser && chown -R appuser /app
USER appuser

# The app listens on port 8000 inside the container
EXPOSE 8000

# Docker marks the container unhealthy if the app stops answering
HEALTHCHECK --interval=30s --timeout=3s --start-period=20s \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')" || exit 1

# Start the app with Gunicorn (production WSGI server)
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "2", "--access-logfile", "-", "wsgi:app"]
