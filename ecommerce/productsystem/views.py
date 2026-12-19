from decimal import Decimal

from django.contrib import messages
from django.contrib.auth import login as auth_login, logout as auth_logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.admin.views.decorators import staff_member_required
from django.core.paginator import Paginator
from django.db.models import Exists, OuterRef, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST, require_http_methods

from .cart import CART_SESSION_KEY
from .forms import ProductForm
from .models import Product, SavedItem


def sign_in(request):
    if request.user.is_authenticated:
        return redirect("products_list")

    if request.method == "POST":
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            auth_login(request, user)
            messages.success(request, "You are signed in.")
            next_url = request.POST.get("next")
            if (
                not user.is_staff
                and next_url
                and url_has_allowed_host_and_scheme(
                    next_url,
                    allowed_hosts={request.get_host()},
                    require_https=request.is_secure(),
                )
            ):
                return redirect(next_url)
            return redirect("products_list")
    else:
        form = AuthenticationForm(request)
    form.fields["username"].widget.attrs.pop("autofocus", None)
    return render(
        request,
        "registration/login.html",
        {"form": form, "next": request.GET.get("next", "")},
    )


def sign_up(request):
    if request.user.is_authenticated:
        return redirect("products_list")

    if request.method == "POST":
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.is_staff = False
            user.is_superuser = False
            user.save()
            auth_login(request, user)
            messages.success(request, "Your customer account is ready.")
            return redirect("products_list")
    else:
        form = UserCreationForm()
    form.fields["username"].widget.attrs.pop("autofocus", None)
    return render(request, "registration/signup.html", {"form": form})


@require_POST
def sign_out(request):
    auth_logout(request)
    messages.success(request, "You are signed out.")
    return redirect("products_list")


def products_list(request):
    products = Product.objects.all()
    search_query = request.GET.get("q", "").strip()[:100]
    selected_category = request.GET.get("category", "").strip()[:80]
    sort = request.GET.get("sort", "name")
    in_stock_only = request.GET.get("availability") == "in_stock"

    if search_query:
        products = products.filter(
            Q(name__icontains=search_query)
            | Q(description__icontains=search_query)
            | Q(category__icontains=search_query)
        )
    if selected_category:
        products = products.filter(category__iexact=selected_category)
    if in_stock_only:
        products = products.filter(stock__gt=0)

    sort_fields = {
        "name": "name",
        "price_low": "price",
        "price_high": "-price",
    }
    products = products.order_by(sort_fields.get(sort, "name"), "pk")
    if request.user.is_authenticated:
        products = products.annotate(
            is_saved=Exists(
                SavedItem.objects.filter(
                    user=request.user,
                    product_id=OuterRef("pk"),
                )
            )
        )

    categories = (
        Product.objects.exclude(category="")
        .order_by("category")
        .values_list("category", flat=True)
        .distinct()
    )
    page_obj = Paginator(products, 12).get_page(request.GET.get("page"))
    filter_params = request.GET.copy()
    filter_params.pop("page", None)
    return render(
        request,
        "products.html",
        {
            "products": page_obj.object_list,
            "page_obj": page_obj,
            "total_count": page_obj.paginator.count,
            "categories": categories,
            "search_query": search_query,
            "selected_category": selected_category,
            "in_stock_only": in_stock_only,
            "sort": sort if sort in sort_fields else "name",
            "filter_query": filter_params.urlencode(),
        },
    )


def product_detail(request, pk):
    product = get_object_or_404(Product, pk=pk)
    is_saved = (
        request.user.is_authenticated
        and SavedItem.objects.filter(user=request.user, product=product).exists()
    )
    return render(
        request,
        "product_detail.html",
        {"product": product, "is_saved": is_saved},
    )


def _saved_product_redirect(request, product):
    next_url = request.POST.get("next")
    if next_url and url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return redirect(next_url)
    return redirect("product_detail", pk=product.pk)


@login_required(login_url="login")
def saved_items(request):
    items = SavedItem.objects.filter(user=request.user).select_related("product")
    return render(request, "saved_items.html", {"saved_items": items})


@login_required(login_url="login")
@require_POST
def save_product(request, pk):
    product = get_object_or_404(Product, pk=pk)
    SavedItem.objects.get_or_create(user=request.user, product=product)
    messages.success(request, f"{product.name} was added to your wishlist.")
    return _saved_product_redirect(request, product)


@login_required(login_url="login")
@require_POST
def unsave_product(request, pk):
    product = get_object_or_404(Product, pk=pk)
    SavedItem.objects.filter(user=request.user, product=product).delete()
    messages.success(request, f"{product.name} was removed from your wishlist.")
    return _saved_product_redirect(request, product)


@staff_member_required(login_url="login")
def product_create(request):
    if request.method == "POST":
        form = ProductForm(request.POST, request.FILES)
        if form.is_valid():
            product = form.save()
            messages.success(request, f"{product.name} was added.")
            return redirect("product_detail", pk=product.pk)
    else:
        form = ProductForm()
    return render(
        request,
        "product_form.html",
        {"form": form, "page_title": "Add a product"},
    )


@staff_member_required(login_url="login")
def product_edit(request, pk):
    product = get_object_or_404(Product, pk=pk)
    if request.method == "POST":
        form = ProductForm(request.POST, request.FILES, instance=product)
        if form.is_valid():
            product = form.save()
            messages.success(request, f"{product.name} was updated.")
            return redirect("product_detail", pk=product.pk)
    else:
        form = ProductForm(instance=product)
    return render(
        request,
        "product_form.html",
        {"form": form, "page_title": "Edit product", "product": product},
    )


@staff_member_required(login_url="login")
@require_http_methods(["GET", "POST"])
def product_delete(request, pk):
    product = get_object_or_404(Product, pk=pk)
    if request.method == "POST":
        product_name = product.name
        product.delete()
        messages.success(request, f"{product_name} was deleted.")
        return redirect("products_list")
    return render(request, "product_confirm_delete.html", {"product": product})


@require_POST
def cart_add(request, pk):
    product = get_object_or_404(Product, pk=pk)
    try:
        quantity = int(request.POST.get("quantity", "1"))
    except (TypeError, ValueError):
        messages.error(request, "Enter a valid quantity.")
        return redirect("product_detail", pk=product.pk)

    if quantity < 1:
        messages.error(request, "Quantity must be at least one.")
        return redirect("product_detail", pk=product.pk)

    cart = request.session.get(CART_SESSION_KEY, {})
    product_id = str(product.pk)
    cart_quantity = cart.get(product_id, 0)
    if cart_quantity + quantity > product.stock:
        messages.error(request, f"Only {product.stock} of {product.name} are in stock.")
        return redirect("product_detail", pk=product.pk)

    cart[product_id] = cart_quantity + quantity
    request.session[CART_SESSION_KEY] = cart
    messages.success(request, f"{product.name} was added to your cart.")
    return redirect("cart_detail")


def cart_detail(request):
    cart = request.session.get(CART_SESSION_KEY, {})
    products = Product.objects.filter(pk__in=cart.keys())
    products_by_id = {str(product.pk): product for product in products}
    cart_items = []
    current_cart = {}
    subtotal = Decimal("0.00")

    for product_id, quantity in cart.items():
        product = products_by_id.get(str(product_id))
        if product is None or product.stock == 0:
            continue
        quantity = min(quantity, product.stock)
        current_cart[str(product.pk)] = quantity
        line_total = product.price * quantity
        cart_items.append(
            {
                "product": product,
                "quantity": quantity,
                "line_total": line_total,
            }
        )
        subtotal += line_total

    if current_cart != cart:
        request.session[CART_SESSION_KEY] = current_cart
        messages.warning(
            request,
            "Your cart was adjusted because product availability changed.",
        )

    return render(
        request,
        "cart.html",
        {"cart_items": cart_items, "subtotal": subtotal},
    )


@require_POST
def cart_update(request, pk):
    product = get_object_or_404(Product, pk=pk)
    cart = request.session.get(CART_SESSION_KEY, {})
    product_id = str(product.pk)
    if product_id not in cart:
        messages.error(request, "That product is not in your cart.")
        return redirect("cart_detail")

    try:
        quantity = int(request.POST.get("quantity", ""))
    except (TypeError, ValueError):
        messages.error(request, "Enter a valid quantity.")
        return redirect("cart_detail")

    if quantity < 1 or quantity > product.stock:
        messages.error(request, f"Choose a quantity between 1 and {product.stock}.")
        return redirect("cart_detail")

    cart[product_id] = quantity
    request.session[CART_SESSION_KEY] = cart
    messages.success(request, "Your cart was updated.")
    return redirect("cart_detail")


@require_POST
def cart_remove(request, pk):
    cart = request.session.get(CART_SESSION_KEY, {})
    cart.pop(str(pk), None)
    request.session[CART_SESSION_KEY] = cart
    messages.success(request, "The product was removed from your cart.")
    return redirect("cart_detail")
