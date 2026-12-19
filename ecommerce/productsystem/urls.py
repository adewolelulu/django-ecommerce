from django.urls import include, path

urlpatterns = [
    path("", include("productsystem.urlconfs.accounts")),
    path("", include("productsystem.urlconfs.catalog")),
    path("", include("productsystem.urlconfs.product_management")),
    path("", include("productsystem.urlconfs.saved_items")),
    path("", include("productsystem.urlconfs.cart")),
]

