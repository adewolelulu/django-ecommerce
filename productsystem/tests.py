from io import BytesIO
import os

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from PIL import Image

from .forms import ProductForm
from .models import Product, SavedItem


class ProductTests(TestCase):
    def setUp(self):
        self.product = Product.objects.create(
            name="Test Product",
            description="A product in the catalog",
            price="19.99",
            stock=5,
            color="blue",
        )

    def test_products_list_shows_database_products(self):
        response = self.client.get(reverse("products_list"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Test Product")
        self.assertContains(response, "5")

    def test_product_detail_is_public(self):
        response = self.client.get(
            reverse("product_detail", args=[self.product.pk])
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Test Product")
        self.assertContains(response, "Add to cart")

    def test_staff_sees_low_inventory_flag_but_customers_do_not(self):
        self.product.stock = 3
        self.product.save(update_fields=["stock"])

        self.assertNotContains(
            self.client.get(
                reverse("product_detail", args=[self.product.pk])
            ),
            "Low inventory",
        )

        staff_user = get_user_model().objects.create_user(
            username="stock-manager",
            password="Strong-password-923!",
            is_staff=True,
        )
        self.client.force_login(staff_user)
        self.assertContains(
            self.client.get(
                reverse("product_detail", args=[self.product.pk])
            ),
            "Low inventory",
        )

    def test_product_management_requires_staff(self):
        response = self.client.get(reverse("product_create"))

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith("/accounts/login/"))

    def test_customer_cannot_create_edit_or_delete_products(self):
        user_model = get_user_model()
        customer = user_model.objects.create_user(
            username="customer",
            password="test-password",
        )
        self.client.force_login(customer)

        detail_response = self.client.get(
            reverse("product_detail", args=[self.product.pk])
        )
        self.assertNotContains(detail_response, "Edit product")
        self.assertNotContains(detail_response, "Delete product")

        protected_urls = [
            reverse("product_create"),
            reverse("product_edit", args=[self.product.pk]),
            reverse("product_delete", args=[self.product.pk]),
        ]
        for url in protected_urls:
            response = self.client.post(
                url,
                {
                    "name": "Unauthorized change",
                    "description": "Should not be saved",
                    "price": "1.00",
                    "stock": "1",
                },
            )
            self.assertEqual(response.status_code, 302)

        self.product.refresh_from_db()
        self.assertEqual(self.product.name, "Test Product")
        self.assertEqual(Product.objects.count(), 1)

    def test_staff_can_create_edit_and_delete_products(self):
        user_model = get_user_model()
        staff_user = user_model.objects.create_user(
            username="manager",
            password="test-password",
            is_staff=True,
        )
        self.client.force_login(staff_user)

        response = self.client.post(
            reverse("product_create"),
            {
                "name": "New Product",
                "description": "Created by staff",
                "price": "12.50",
                "stock": "3",
                "category": "Accessories",
                "color": "green",
            },
        )
        product = Product.objects.get(name="New Product")
        self.assertRedirects(
            response, reverse("product_detail", args=[product.pk])
        )

        response = self.client.post(
            reverse("product_edit", args=[product.pk]),
            {
                "name": "Updated Product",
                "description": "Updated by staff",
                "price": "15.00",
                "stock": "4",
                "category": "Accessories",
                "color": "green",
            },
        )
        product.refresh_from_db()
        self.assertEqual(product.name, "Updated Product")
        self.assertRedirects(
            response, reverse("product_detail", args=[product.pk])
        )

        response = self.client.get(reverse("product_delete", args=[product.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(Product.objects.filter(pk=product.pk).exists())

        response = self.client.post(reverse("product_delete", args=[product.pk]))
        self.assertRedirects(response, reverse("products_list"))
        self.assertFalse(Product.objects.filter(pk=product.pk).exists())


class CartTests(TestCase):
    def setUp(self):
        self.product = Product.objects.create(
            name="Cart Product",
            description="A product for cart tests",
            price="19.99",
            stock=5,
        )

    def test_add_and_update_cart_quantity(self):
        response = self.client.post(
            reverse("cart_add", args=[self.product.pk]),
            {"quantity": "2"},
        )
        self.assertRedirects(response, reverse("cart_detail"))
        self.assertEqual(
            self.client.session["cart"], {str(self.product.pk): 2}
        )
        self.assertContains(self.client.get(reverse("cart_detail")), "₦39.98")

        response = self.client.post(
            reverse("cart_update", args=[self.product.pk]),
            {"quantity": "4"},
        )
        self.assertRedirects(response, reverse("cart_detail"))
        self.assertEqual(
            self.client.session["cart"], {str(self.product.pk): 4}
        )

    def test_cart_rejects_quantity_above_stock(self):
        response = self.client.post(
            reverse("cart_add", args=[self.product.pk]),
            {"quantity": "6"},
        )

        self.assertRedirects(
            response, reverse("product_detail", args=[self.product.pk])
        )
        self.assertNotIn("cart", self.client.session)

    def test_cart_item_can_be_removed(self):
        self.client.post(
            reverse("cart_add", args=[self.product.pk]),
            {"quantity": "1"},
        )

        response = self.client.post(
            reverse("cart_remove", args=[self.product.pk])
        )

        self.assertRedirects(response, reverse("cart_detail"))
        self.assertEqual(self.client.session["cart"], {})

    def test_cart_is_reduced_when_stock_falls(self):
        self.client.post(
            reverse("cart_add", args=[self.product.pk]),
            {"quantity": "4"},
        )
        self.product.stock = 2
        self.product.save(update_fields=["stock"])

        response = self.client.get(reverse("cart_detail"))

        self.assertContains(response, "cart was adjusted")
        self.assertEqual(
            self.client.session["cart"], {str(self.product.pk): 2}
        )


class AccountTests(TestCase):
    def test_auth_pages_do_not_autofocus_past_the_colorful_intro(self):
        for route_name in ("login", "signup"):
            with self.subTest(route_name=route_name):
                response = self.client.get(reverse(route_name))

                self.assertNotContains(response, "autofocus")
                self.assertContains(response, "auth-showcase")

    def test_public_signup_creates_customer_even_if_username_is_admin(self):
        response = self.client.post(
            reverse("signup"),
            {
                "username": "admin",
                "password1": "Strong-password-923!",
                "password2": "Strong-password-923!",
                "is_staff": "on",
                "is_superuser": "on",
            },
        )

        self.assertRedirects(response, reverse("products_list"))
        user = get_user_model().objects.get(username="admin")
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertEqual(
            self.client.session["_auth_user_id"], str(user.pk)
        )
        self.assertContains(
            self.client.get(reverse("products_list")), "Customer"
        )
        response = self.client.get(reverse("products_list"))
        self.assertContains(response, "Hello,")
        self.assertContains(response, "<strong>admin</strong>")

    def test_staff_login_is_identified_as_staff(self):
        staff_user = get_user_model().objects.create_user(
            username="catalog-manager",
            password="Strong-password-923!",
            is_staff=True,
        )

        response = self.client.post(
            reverse("login"),
            {"username": staff_user.username, "password": "Strong-password-923!"},
        )

        self.assertRedirects(response, reverse("products_list"))
        response = self.client.get(reverse("products_list"))
        self.assertContains(response, "Staff")
        self.assertContains(response, "Hello,")
        self.assertContains(response, "<strong>catalog-manager</strong>")
        self.assertContains(response, "Add product")

    def test_login_success_shows_a_toast_after_redirect(self):
        customer = get_user_model().objects.create_user(
            username="toast-shopper",
            password="Strong-password-923!",
        )

        response = self.client.post(
            reverse("login"),
            {"username": customer.username, "password": "Strong-password-923!"},
            follow=True,
        )

        self.assertEqual(
            response.redirect_chain, [(reverse("products_list"), 302)]
        )
        self.assertContains(response, "toast--success")
        self.assertContains(response, "You are signed in.")

    def test_logout_ends_the_authenticated_session(self):
        customer = get_user_model().objects.create_user(
            username="shopper",
            password="Strong-password-923!",
        )
        self.client.force_login(customer)

        response = self.client.post(reverse("logout"), follow=True)

        self.assertEqual(
            response.redirect_chain, [(reverse("products_list"), 302)]
        )
        self.assertContains(response, "toast--success")
        self.assertContains(response, "You are signed out.")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_authenticated_page_includes_logout_confirmation(self):
        customer = get_user_model().objects.create_user(
            username="logout-shopper",
            password="Strong-password-923!",
        )
        self.client.force_login(customer)

        response = self.client.get(reverse("products_list"))

        self.assertContains(response, "data-logout-form")
        self.assertContains(response, "data-logout-dialog")
        self.assertContains(response, "data-logout-cancel")
        self.assertContains(response, "data-logout-confirm")
        self.assertContains(response, "Are you sure you want to log out?")
        self.assertContains(response, "Hello,")
        self.assertContains(response, "<strong>logout-shopper</strong>")


class AdminAccessTests(TestCase):
    def test_staff_can_manage_products_but_not_access_django_admin(self):
        staff_user = get_user_model().objects.create_user(
            username="catalog-staff",
            password="Strong-password-923!",
            is_staff=True,
        )
        self.client.force_login(staff_user)

        response = self.client.get(reverse("admin:index"))

        self.assertIn(response.status_code, (302, 403))

    def test_superuser_can_access_django_admin(self):
        admin_user = get_user_model().objects.create_superuser(
            username="user",
            password="Strong-password-923!",
        )
        self.client.force_login(admin_user)

        response = self.client.get(reverse("admin:index"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Good Things Market")
        self.assertContains(response, "Store management")
        self.assertContains(response, "css/admin.css")

    def test_other_superuser_cannot_access_django_admin(self):
        other_admin = get_user_model().objects.create_superuser(
            username="other-admin",
            password="Strong-password-923!",
        )
        self.client.force_login(other_admin)

        response = self.client.get(reverse("admin:index"))

        self.assertIn(response.status_code, (302, 403))


class CatalogTests(TestCase):
    def setUp(self):
        self.product = Product.objects.create(
            name="Wireless Speaker",
            description="Portable audio",
            price="35.00",
            stock=8,
            category="Audio",
        )
        Product.objects.create(
            name="Desk Lamp",
            description="Warm task lighting",
            price="25.00",
            stock=0,
            category="Home",
        )

    def test_catalog_home_page_loads(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Wireless Speaker")

    def test_search_category_and_availability_filters(self):
        response = self.client.get(
            reverse("products_list"),
            {"q": "wireless", "category": "Audio", "availability": "in_stock"},
        )

        self.assertContains(response, "Wireless Speaker")
        self.assertNotContains(response, "Desk Lamp")
        self.assertEqual(response.context["total_count"], 1)

    def test_search_pagination_preserves_active_filters(self):
        for index in range(13):
            Product.objects.create(
                name=f"Travel Mug {index}",
                description="Insulated cup",
                price="12.00",
                stock=4,
                category="Travel",
            )

        response = self.client.get(
            reverse("products_list"),
            {"q": "Travel Mug", "category": "Travel", "page": "2"},
        )

        self.assertEqual(response.context["page_obj"].number, 2)
        self.assertEqual(response.context["total_count"], 13)
        self.assertContains(response, "Page 2 of 2")
        self.assertIn("category=Travel", response.context["filter_query"])

    def test_product_page_is_filled_before_next_page(self):
        for index in range(11):
            Product.objects.create(
                name=f"Extra Product {index}",
                description="Everyday product",
                price="15.00",
                stock=2,
                category="General",
            )

        response = self.client.get(reverse("products_list"))

        self.assertEqual(len(response.context["products"]), 12)
        self.assertContains(response, "Page 1 of 2")
        self.assertNotContains(response, "PRODUCTS IN THE CATALOG")
        self.assertNotContains(response, "13 items")

    def test_product_form_rejects_non_image_uploads(self):
        form = ProductForm(
            data={
                "name": "Invalid Image Product",
                "description": "Description",
                "price": "10.00",
                "stock": "1",
                "category": "General",
                "color": "black",
            },
            files={
                "image": SimpleUploadedFile(
                    "not-an-image.png",
                    b"not an image",
                    content_type="image/png",
                )
            },
        )

        self.assertFalse(form.is_valid())
        self.assertIn("image", form.errors)

    def test_product_form_rejects_oversized_image(self):
        pixels = os.urandom(1600 * 1600 * 3)
        output = BytesIO()
        Image.frombytes("RGB", (1600, 1600), pixels).save(output, format="PNG")
        image_bytes = output.getvalue()
        self.assertGreater(len(image_bytes), 5 * 1024 * 1024)

        form = ProductForm(
            data={
                "name": "Large Image Product",
                "description": "Description",
                "price": "10.00",
                "stock": "1",
                "category": "General",
                "color": "black",
            },
            files={
                "image": SimpleUploadedFile(
                    "large.png", image_bytes, content_type="image/png"
                )
            },
        )

        self.assertFalse(form.is_valid())
        self.assertIn("5 MB or smaller", str(form.errors["image"]))

    def test_product_form_rejects_oversized_image_dimensions(self):
        output = BytesIO()
        Image.new("RGB", (6001, 1), "white").save(output, format="PNG")

        form = ProductForm(
            data={
                "name": "Wide Image Product",
                "description": "Description",
                "price": "10.00",
                "stock": "1",
                "category": "General",
                "color": "black",
            },
            files={
                "image": SimpleUploadedFile(
                    "wide.png", output.getvalue(), content_type="image/png"
                )
            },
        )

        self.assertFalse(form.is_valid())
        self.assertIn("6000", str(form.errors["image"]))


class SavedItemsTests(TestCase):
    def setUp(self):
        self.product = Product.objects.create(
            name="Saved Product",
            description="A product to save",
            price="22.00",
            stock=4,
        )
        self.customer = get_user_model().objects.create_user(
            username="saved-customer",
            password="Strong-password-923!",
        )

    def test_customer_can_save_and_remove_a_product(self):
        self.client.force_login(self.customer)

        response = self.client.post(
            reverse("save_product", args=[self.product.pk])
        )
        self.assertRedirects(
            response, reverse("product_detail", args=[self.product.pk])
        )
        self.assertTrue(
            SavedItem.objects.filter(
                user=self.customer,
                product=self.product,
            ).exists()
        )
        wishlist_response = self.client.get(reverse("saved_items"))
        self.assertContains(wishlist_response, "Saved Product")
        self.assertContains(wishlist_response, "Wishlist")
        self.assertContains(wishlist_response, "Remove from wishlist")

        response = self.client.post(
            reverse("unsave_product", args=[self.product.pk]),
            {"next": reverse("saved_items")},
        )
        self.assertRedirects(response, reverse("saved_items"))
        self.assertFalse(
            SavedItem.objects.filter(
                user=self.customer,
                product=self.product,
            ).exists()
        )

    def test_saved_items_requires_login(self):
        response = self.client.get(reverse("saved_items"))

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith("/accounts/login/"))
