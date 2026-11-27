from django.urls import path
from .api import MyReservationsAPI
from . import views

urlpatterns = [
    path("", views.reservation_list, name="reservation_list"),
    path("new/", views.reservation_create, name="reservation_create"),
    path("<int:pk>/edit/", views.reservation_edit, name="reservation_edit"),
    path("<int:pk>/delete/", views.reservation_delete, name="reservation_delete"),
    path("<int:pk>/cancel/", views.reservation_cancel, name="reservation_cancel"), # Задание 1
    path("api/reservations/", MyReservationsAPI.as_view(), name="reservation_api"),
]

