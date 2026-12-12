"""CONTROLLER layer (the "C" in MVC).

Controllers read the HTTP request, call the InventoryService and choose
which template (the View) to render. They contain no SQL and no business
rules.
"""
import os
import platform
import socket

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for

from .services import InventoryService, ValidationError

bp = Blueprint("inventory", __name__)


def service() -> InventoryService:
    return current_app.extensions["get_service"]()


@bp.errorhandler(LookupError)
def not_found(err):
    return render_template("404.html", message=str(err)), 404


def _table_args():
    """Search, category filter and sort shared by the product tables."""
    q = request.args.get("q", "")
    category = request.args.get("category", "")
    sort = request.args.get("sort", "name")
    return {"products": service().list_products(q, category, sort), "q": q,
            "category": category, "sort": sort, "categories": service().categories(),
            "sort_options": InventoryService.SORT_OPTIONS,
            "threshold": service().low_stock_threshold}


@bp.get("/")
def dashboard():
    return render_template("dashboard.html",
                           stats=service().dashboard(current_app.extensions["tz"]),
                           **_table_args())


@bp.get("/categories")
def categories():
    return render_template("categories.html", rows=service().category_summary(),
                           threshold=service().low_stock_threshold)


@bp.get("/settings")
def settings():
    """Shows the configuration the container is running with (no secrets)."""
    cfg = current_app.extensions["config"]
    info = {
        "Container hostname": socket.gethostname(),
        "Database host": cfg.DB_HOST,
        "Database port": cfg.DB_PORT,
        "Database name": cfg.DB_NAME,
        "Database user": cfg.DB_USER,
        "Database password": "set (hidden)" if cfg.DB_PASSWORD else "not set",
        "Secret key": "set (hidden)" if cfg.SECRET_KEY != "dev-only-change-me" else "using development default",
        "Low-stock threshold": f"{cfg.LOW_STOCK_THRESHOLD} units",
        "Time zone": cfg.TIMEZONE,
        "Python": platform.python_version(),
        "Worker process": os.getpid(),
    }
    return render_template("settings.html", info=info)


@bp.get("/products")
def product_list():
    return render_template("products/list.html", **_table_args())


@bp.route("/products/new", methods=["GET", "POST"])
def product_create():
    if request.method == "POST":
        try:
            product = service().create_product(request.form)
            flash(f"Added {product.name}.", "success")
            return redirect(url_for("inventory.product_detail", product_id=product.id))
        except ValidationError as e:
            flash(str(e), "error")
    return render_template("products/form.html", product=None, form=request.form)


@bp.get("/products/<int:product_id>")
def product_detail(product_id):
    product = service().get_product(product_id)
    return render_template("products/detail.html", product=product,
                           history=service().history(product_id),
                           threshold=service().low_stock_threshold)


@bp.route("/products/<int:product_id>/edit", methods=["GET", "POST"])
def product_edit(product_id):
    product = service().get_product(product_id)
    if request.method == "POST":
        try:
            service().update_product(product_id, request.form)
            flash("Product updated.", "success")
            return redirect(url_for("inventory.product_detail", product_id=product_id))
        except ValidationError as e:
            flash(str(e), "error")
    return render_template("products/form.html", product=product, form=request.form)


@bp.post("/products/<int:product_id>/delete")
def product_delete(product_id):
    name = service().get_product(product_id).name
    service().delete_product(product_id)
    flash(f"Deleted {name}.", "success")
    return redirect(url_for("inventory.product_list"))


@bp.post("/products/<int:product_id>/stock")
def product_stock(product_id):
    kind = request.form.get("kind")
    try:
        if kind == "IN":
            service().stock_in(product_id, request.form.get("quantity"), request.form.get("note"))
            flash("Stock received.", "success")
        else:
            service().stock_out(product_id, request.form.get("quantity"), request.form.get("note"))
            flash("Stock released.", "success")
    except ValidationError as e:
        flash(str(e), "error")
    return redirect(url_for("inventory.product_detail", product_id=product_id))
