from django.urls import path
from .views import TokenGenerateView
from .health import HealthCheckView

urlpatterns = [
    path('health/', HealthCheckView.as_view(), name='health-check'),
    path('tokens/generate/', TokenGenerateView.as_view(), name='token-generate'),
]
