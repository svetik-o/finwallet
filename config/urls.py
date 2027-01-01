"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from finwallet.views import health_check
from django.contrib import admin
from django.urls import path,include
from django.contrib.auth import views as auth_views
from finwallet.api_views import (
    AccountReadOnlyViewSet,
    ManagerTransactionReadOnlyViewSet,
    TransactionViewSet,
)

from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView, SpectacularRedocView



router = DefaultRouter()
router.register("accounts", AccountReadOnlyViewSet, basename="api-account")
router.register("manager/transactions", ManagerTransactionReadOnlyViewSet, basename="api-manager-transaction")
router.register("transactions", TransactionViewSet, basename="api-transaction")
redirect_authenticated_user=True

urlpatterns = [
    path('admin/', admin.site.urls),
    # path('', include('recipes.urls')),
    path('', include('finwallet.urls')),
    path("accounts/login/", auth_views.LoginView.as_view(redirect_authenticated_user=True), name="login"),
    path('accounts/', include('django.contrib.auth.urls')),
    path("health/", health_check, name="health_check"),
    path("api/", include(router.urls)),
    path("api/token/", TokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("api/token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),

    # path("api/transactions/", TransactionListCreateAPIView.as_view(), name="api-transaction-list"),
    # path("api/transactions/<int:pk>/", TransactionDetailAPIView.as_view(), name="api-transaction-detail"),

]
