"""CONTROLLER layer (the "C" in MVC).

Controllers read the HTTP request, call the InventoryService and choose
which template (the View) to render. They contain no SQL and no business
rules.
"""
from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for

from .services import InventoryService, ValidationError

bp = Blueprint("inventory", __name__)


def service() -> InventoryService:
    return current_app.extensions["get_service"]()


@bp.errorhandler(LookupError)
def not_found(err):
    return render_template("404.html", message=str(err)), 404


@bp.get("/")
def dashboard():
    return render_template("dashboard.html",
                           stats=service().dashboard(current_app.extensions["tz"]))


@bp.get("/products")
def product_list():
    q = request.args.get("q", "")
    category = request.args.get("category", "")
    sort = request.args.get("sort", "name")
    return render_template("products/list.html",
                           products=service().list_products(q, category, sort),
                           q=q, category=category, sort=sort,
                           categories=service().categories(),
                           sort_options=InventoryService.SORT_OPTIONS,
                           threshold=service().low_stock_threshold)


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
