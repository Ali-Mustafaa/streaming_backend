from django.conf import settings
from rest_framework.response import Response
from rest_framework.views import APIView


class HealthCheckView(APIView):
    """GET /api/health/ — lightweight readiness probe for deployment platforms."""

    authentication_classes = []
    permission_classes = []

    def get(self, request, *args, **kwargs):
        livekit_configured = all([
            settings.LIVEKIT_URL,
            settings.LIVEKIT_API_KEY,
            settings.LIVEKIT_API_SECRET,
            'placeholder' not in settings.LIVEKIT_API_KEY.lower(),
            'placeholder' not in settings.LIVEKIT_API_SECRET.lower(),
        ])

        return Response({
            'status': 'ok',
            'service': 'streaming-backend',
            'livekit_configured': livekit_configured,
        })
