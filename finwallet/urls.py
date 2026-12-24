
from django.urls import path
from . import views

urlpatterns = [
    path("", views.home, name="home"),
    # path("accounts/", views.account_list, name="account_list"),
    # path("accounts/<int:pk>/", views.account_detail, name="account_detail"),
    path("transfer/", views.make_transfer, name="make_transfer"),
    path("accounts/",views.AccountListView.as_view(), name="account_list"),
    path("accounts/create/",views.AccountCreateView.as_view(), name="account_create"),
    path("accounts/<int:pk>/",views.AccountDetailView.as_view() ,name="account_detail"),
    path( "accounts/<int:pk>/edit/" , views.AccountUpdateView.as_view() ,name="account_update"),
    path("manager/transactions/", views.AllTransactionsView.as_view(), name="manager_transactions")

]