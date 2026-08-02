from django.urls import path
from .views import TokenGenerateView, RoomListCreateView, RoomVerifyView, ChatMessageListCreateView
from .health import HealthCheckView

urlpatterns = [
    path('health/', HealthCheckView.as_view(), name='health-check'),
    path('tokens/generate/', TokenGenerateView.as_view(), name='token-generate'),
    path('rooms/', RoomListCreateView.as_view(), name='room-list-create'),
    path('rooms/verify/', RoomVerifyView.as_view(), name='room-verify'),
    path('rooms/<str:room_name>/messages/', ChatMessageListCreateView.as_view(), name='chat-messages'),
]
