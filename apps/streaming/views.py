from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .serializers import TokenGenerateRequestSerializer, TokenGenerateResponseSerializer
from .services import generate_token

class TokenGenerateView(APIView):
    """
    POST /api/tokens/generate/
    
    Generates a secure, role-scoped LiveKit JWT AccessToken for WebRTC connections.
    """
    
    def post(self, request, *args, **kwargs):
        serializer = TokenGenerateRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {"error": "Invalid request parameters.", "details": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST
            )
            
        validated_data = serializer.validated_data
        room_name = validated_data.get('room_name', 'demo-room')
        role = validated_data.get('role', 'viewer')
        username = validated_data.get('username') or None
        
        try:
            token_data = generate_token(
                room_name=room_name,
                role=role,
                username=username
            )
            response_serializer = TokenGenerateResponseSerializer(token_data)
            return Response(response_serializer.data, status=status.HTTP_200_OK)
        except Exception as e:
            return Response(
                {"error": "Failed to generate LiveKit token.", "message": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
