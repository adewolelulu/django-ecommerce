from django.urls import path

from .. import views

urlpatterns = [
    path("", views.products_list, name="catalog_home"),
    path("products/", views.products_list, name="products_list"),
    path("products/<int:pk>/", views.product_detail, name="product_detail"),
]
