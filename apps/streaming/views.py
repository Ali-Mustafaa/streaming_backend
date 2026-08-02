from datetime import timedelta

from django.utils import timezone
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import Room, ChatMessage
from .serializers import (
    TokenGenerateRequestSerializer,
    TokenGenerateResponseSerializer,
    RoomSerializer,
    RoomCreateSerializer,
    RoomVerifySerializer,
    ChatMessageSerializer,
    ChatMessageCreateSerializer,
)
from .services import generate_token

ROOM_STALE_GRACE_SECONDS = 120


def purge_stale_rooms() -> int:
    """Delete rooms whose broadcaster stopped heartbeating (closed tab/browser)."""
    cutoff = timezone.now() - timedelta(seconds=ROOM_STALE_GRACE_SECONDS)
    stale = Room.objects.filter(last_active_at__lt=cutoff)
    count = stale.count()
    for room_name in stale.values_list('room_name', flat=True):
        ChatMessage.objects.filter(room_name=room_name).delete()
    stale.delete()
    return count


class TokenGenerateView(APIView):
    """
    POST /api/tokens/generate/

    Generates a secure, role-scoped LiveKit JWT AccessToken for WebRTC connections.
    Requires the room password when the target room is password-protected.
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
        password = validated_data.get('password', '')

        room = Room.objects.filter(room_name=room_name).first()
        if room is not None and not room.authorize(password):
            return Response(
                {"error": "This room is password-protected. A valid password is required."},
                status=status.HTTP_403_FORBIDDEN
            )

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


class RoomListCreateView(APIView):
    """
    GET  /api/rooms/  - List all registered rooms (passwords are never exposed).
    POST /api/rooms/  - Register a room with an optional password.
    """

    def get(self, request, *args, **kwargs):
        purge_stale_rooms()
        rooms = Room.objects.all().order_by('-created_at')
        serializer = RoomSerializer(rooms, many=True)
        return Response({"rooms": serializer.data}, status=status.HTTP_200_OK)

    def post(self, request, *args, **kwargs):
        serializer = RoomCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {"error": "Invalid request parameters.", "details": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST
            )

        validated_data = serializer.validated_data
        room_name = validated_data['room_name']
        password = validated_data.get('password', '')

        room, created = Room.objects.get_or_create(room_name=room_name)
        room.set_password(password)
        room.save(update_fields=['password'])

        response_serializer = RoomSerializer(room)
        return Response(response_serializer.data, status=status.HTTP_201_CREATED)


class RoomVerifyView(APIView):
    """
    POST /api/rooms/verify/ - Verify a room password.
    Returns 200 on success, 403 on wrong/missing password, 404 if the room does not exist.
    """

    def post(self, request, *args, **kwargs):
        serializer = RoomVerifySerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {"error": "Invalid request parameters.", "details": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST
            )

        validated_data = serializer.validated_data
        room_name = validated_data['room_name']
        password = validated_data.get('password', '')

        room = Room.objects.filter(room_name=room_name).first()
        if room is None:
            return Response(
                {"error": "Room not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        if not room.check_password(password):
            return Response(
                {"valid": False, "error": "Incorrect password."},
                status=status.HTTP_403_FORBIDDEN
            )

        return Response({"valid": True, "room_name": room_name}, status=status.HTTP_200_OK)


class ChatMessageListCreateView(APIView):
    """
    GET  /api/rooms/<room_name>/messages/?since=<id>  - List chat messages (id > since).
    POST /api/rooms/<room_name>/messages/             - Post a chat message.
    """

    def get(self, request, room_name, *args, **kwargs):
        if not Room.objects.filter(room_name=room_name).exists():
            return Response(
                {"error": "Room not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        queryset = ChatMessage.objects.filter(room_name=room_name)
        since = request.query_params.get('since')
        if since is not None:
            try:
                queryset = queryset.filter(id__gt=int(since))
            except (TypeError, ValueError):
                return Response(
                    {"error": "Invalid 'since' parameter."},
                    status=status.HTTP_400_BAD_REQUEST
                )

        serializer = ChatMessageSerializer(queryset, many=True)
        return Response({"messages": serializer.data}, status=status.HTTP_200_OK)

    def post(self, request, room_name, *args, **kwargs):
        room = Room.objects.filter(room_name=room_name).first()
        if room is None:
            return Response(
                {"error": "Room not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        serializer = ChatMessageCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {"error": "Invalid request parameters.", "details": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST
            )

        validated_data = serializer.validated_data
        password = validated_data.get('password', '')
        if not room.authorize(password):
            return Response(
                {"error": "This room is password-protected. A valid password is required to send messages."},
                status=status.HTTP_403_FORBIDDEN
            )

        message = ChatMessage.objects.create(
            room_name=room_name,
            sender_name=validated_data.get('sender_name', 'Anonymous'),
            role=validated_data.get('role', 'viewer'),
            body=validated_data['body'],
        )
        response_serializer = ChatMessageSerializer(message)
        return Response(response_serializer.data, status=status.HTTP_201_CREATED)


class RoomHeartbeatView(APIView):
    """
    POST /api/rooms/<room_name>/heartbeat/

    Keeps a room alive while the broadcaster is connected. Rooms whose
    heartbeat stops are purged from the room list automatically.
    """

    def post(self, request, room_name, *args, **kwargs):
        room = Room.objects.filter(room_name=room_name).first()
        if room is None:
            return Response(
                {"error": "Room not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        password = request.data.get('password', '')
        if not room.authorize(password):
            return Response(
                {"error": "This room is password-protected. A valid password is required."},
                status=status.HTTP_403_FORBIDDEN
            )

        Room.objects.filter(room_name=room_name).update(last_active_at=timezone.now())
        return Response({"ok": True}, status=status.HTTP_200_OK)


class RoomDeleteView(APIView):
    """
    DELETE /api/rooms/<room_name>/

    Removes a room (and its chat history) once the broadcaster ends the stream.
    """

    def delete(self, request, room_name, *args, **kwargs):
        room = Room.objects.filter(room_name=room_name).first()
        if room is None:
            return Response(
                {"error": "Room not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        password = request.data.get('password', '')
        if not room.authorize(password):
            return Response(
                {"error": "This room is password-protected. A valid password is required."},
                status=status.HTTP_403_FORBIDDEN
            )

        ChatMessage.objects.filter(room_name=room_name).delete()
        room.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
