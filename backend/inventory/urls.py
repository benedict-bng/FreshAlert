from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("categories", views.CategoryViewSet)
router.register("products", views.ProductViewSet)
router.register("batches", views.StockBatchViewSet)
router.register("actions", views.StockActionViewSet)

urlpatterns = [
    path("auth/login/", views.login),
    path("auth/me/", views.me),
    path("payments/initiate/", views.MpesaPaymentInitiateView.as_view()),
    path("payments/callback/", views.mpesa_callback),
    path("payments/<int:payment_id>/", views.MpesaPaymentStatusView.as_view()),
    path("settings/", views.SettingsView.as_view()),
    path("alerts/", views.AlertsView.as_view()),
    path("dashboard/", views.DashboardView.as_view()),
    path("reports/", views.ReportsView.as_view()),
    path("", include(router.urls)),
]
