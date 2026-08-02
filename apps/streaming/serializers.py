from rest_framework import serializers
from .models import Room, ChatMessage
from .sanitizers import sanitize_room_name, sanitize_username


class TokenGenerateRequestSerializer(serializers.Serializer):
    room_name = serializers.CharField(
        max_length=100,
        default='demo-room',
        help_text="Name of the LiveKit room to connect to."
    )
    role = serializers.ChoiceField(
        choices=['broadcaster', 'viewer'],
        default='viewer',
        help_text="Role determining publishing permissions: 'broadcaster' or 'viewer'."
    )
    username = serializers.CharField(
        max_length=100,
        required=False,
        allow_blank=True,
        help_text="Optional display name for participant."
    )
    password = serializers.CharField(
        max_length=64,
        required=False,
        allow_blank=True,
        help_text="Room password, required when the target room is password-protected."
    )

    def validate_room_name(self, value: str) -> str:
        try:
            return sanitize_room_name(value)
        except ValueError as exc:
            raise serializers.ValidationError(str(exc)) from exc

    def validate_username(self, value: str) -> str | None:
        try:
            return sanitize_username(value)
        except ValueError as exc:
            raise serializers.ValidationError(str(exc)) from exc

    def validate_password(self, value: str) -> str:
        return value.strip()

class TokenGenerateResponseSerializer(serializers.Serializer):
    token = serializers.CharField(help_text="Signed LiveKit AccessToken JWT.")
    livekit_url = serializers.CharField(help_text="LiveKit Cloud WebSocket URL.")
    room_name = serializers.CharField(help_text="Target room name.")
    identity = serializers.CharField(help_text="Assigned participant identity.")
    role = serializers.CharField(help_text="Assigned role.")

class RoomSerializer(serializers.ModelSerializer):
    has_password = serializers.BooleanField(source='is_protected', read_only=True)

    class Meta:
        model = Room
        fields = ['room_name', 'has_password', 'created_at']

class RoomCreateSerializer(serializers.Serializer):
    room_name = serializers.CharField(
        max_length=100,
        help_text="Name of the room to register."
    )
    password = serializers.CharField(
        max_length=64,
        required=False,
        allow_blank=True,
        help_text="Optional password. Leave blank for an open room."
    )

    def validate_room_name(self, value: str) -> str:
        try:
            return sanitize_room_name(value)
        except ValueError as exc:
            raise serializers.ValidationError(str(exc)) from exc

    def validate_password(self, value: str) -> str:
        return value.strip()

class ChatMessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ChatMessage
        fields = ['id', 'sender_name', 'role', 'body', 'created_at']

class ChatMessageCreateSerializer(serializers.Serializer):
    sender_name = serializers.CharField(
        max_length=100,
        required=False,
        allow_blank=True,
        default='Anonymous',
        help_text="Display name of the sender."
    )
    role = serializers.ChoiceField(
        choices=['broadcaster', 'viewer'],
        default='viewer',
        help_text="Role of the sender."
    )
    body = serializers.CharField(
        max_length=500,
        help_text="Message content."
    )
    password = serializers.CharField(
        max_length=64,
        required=False,
        allow_blank=True,
        help_text="Room password, required when posting to a password-protected room."
    )

    def validate_sender_name(self, value: str) -> str:
        cleaned = sanitize_username(value) or 'Anonymous'
        return cleaned

    def validate_body(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("Message body cannot be empty.")
        return cleaned

    def validate_password(self, value: str) -> str:
        return value.strip()

class RoomVerifySerializer(serializers.Serializer):
    room_name = serializers.CharField(
        max_length=100,
        help_text="Name of the room to unlock."
    )
    password = serializers.CharField(
        max_length=64,
        required=False,
        allow_blank=True,
        help_text="Password to verify against the room."
    )

    def validate_room_name(self, value: str) -> str:
        try:
            return sanitize_room_name(value)
        except ValueError as exc:
            raise serializers.ValidationError(str(exc)) from exc

    def validate_password(self, value: str) -> str:
        return value.strip()
