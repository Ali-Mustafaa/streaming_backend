import re

ROOM_NAME_PATTERN = re.compile(r'^[a-zA-Z0-9_-]{1,100}$')
USERNAME_PATTERN = re.compile(r'^[a-zA-Z0-9 _-]{0,100}$')


def sanitize_room_name(value: str) -> str:
    """Validate and return a safe room name."""
    cleaned = value.strip()
    if not ROOM_NAME_PATTERN.match(cleaned):
        raise ValueError(
            "Room name must be 1-100 characters and contain only letters, numbers, hyphens, or underscores."
        )
    return cleaned


def sanitize_username(value: str | None) -> str | None:
    """Validate and return a safe display name, or None if empty."""
    if not value:
        return None

    cleaned = value.strip()
    if not cleaned:
        return None

    if not USERNAME_PATTERN.match(cleaned):
        raise ValueError(
            "Username must be at most 100 characters and contain only letters, numbers, spaces, hyphens, or underscores."
        )
    return cleaned
