from django.db import models
from django.contrib.auth.hashers import check_password, make_password


class Room(models.Model):
    room_name = models.CharField(max_length=100, unique=True)
    password = models.CharField(max_length=128, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    last_active_at = models.DateTimeField(auto_now=True)

    @property
    def is_protected(self) -> bool:
        return bool(self.password)

    def set_password(self, raw_password: str) -> None:
        self.password = make_password(raw_password) if raw_password else ''

    def check_password(self, raw_password: str) -> bool:
        if not self.is_protected:
            return True
        return bool(raw_password) and check_password(raw_password, self.password)

    def authorize(self, raw_password: str) -> bool:
        """Return True when the caller may interact with this room."""
        if not self.is_protected:
            return True
        return self.check_password(raw_password)

    def __str__(self) -> str:
        return self.room_name


class ChatMessage(models.Model):
    room_name = models.CharField(max_length=100, db_index=True)
    sender_name = models.CharField(max_length=100, default='Anonymous')
    role = models.CharField(max_length=20, default='viewer')
    body = models.CharField(max_length=500)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['id']
