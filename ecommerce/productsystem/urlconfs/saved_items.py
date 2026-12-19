from django.urls import path

from .. import views

urlpatterns = [
    path("saved/", views.saved_items, name="saved_items"),
    path("saved/add/<int:pk>/", views.save_product, name="save_product"),
    path("saved/remove/<int:pk>/", views.unsave_product, name="unsave_product"),
]
