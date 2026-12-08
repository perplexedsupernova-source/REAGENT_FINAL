from django.urls import path
from . import views
urlpatterns = [
    path("", views.inventory_list, name="inventory_list"),
    path("chemicals/", views.chemical_catalogue, name="chemical_catalogue"),
    path("chemicals/add/", views.add_chemical, name="add_chemical"),
    path("chemicals/<int:pk>/edit/", views.edit_chemical, name="edit_chemical"),
    path("add/", views.add_record, name="add_record"),
    path("transactions/", views.transaction_history, name="transaction_history"),
    path("storage/", views.storage_locations, name="storage_locations"),
    path("storage/add/", views.add_storage_location, name="add_storage_location"),
    path("<int:pk>/edit/", views.edit_record, name="edit_record"),
    path("<int:pk>/remove/", views.remove_record, name="remove_record"),
    path("<int:pk>/transaction/", views.transact, name="transact"),
    path("<int:pk>/history/", views.history, name="history"),
]
