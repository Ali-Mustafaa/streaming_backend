import uuid
from datetime import timedelta
from typing import Dict, Any
from django.conf import settings
from livekit.api import AccessToken, VideoGrants

TOKEN_TTL = timedelta(hours=2)

def generate_token(room_name: str, role: str, username: str = None) -> Dict[str, Any]:
    """
    Generates a signed LiveKit JWT token with role-based permissions.
    
    Broadcaster permissions:
        - room_join = True
        - can_publish = True
        - can_subscribe = True
        - can_publish_data = True
        
    Viewer permissions:
        - room_join = True
        - can_publish = False (Read-only)
        - can_subscribe = True
        - can_publish_data = False
    """
    is_broadcaster = (role.lower() == 'broadcaster')
    
    # Construct unique identity
    prefix = 'broadcaster' if is_broadcaster else 'viewer'
    unique_id = str(uuid.uuid4())[:8]
    identity = f"{prefix}-{unique_id}" if not username else f"{username}-{unique_id}"
    
    # Initialize LiveKit AccessToken
    token = AccessToken(
        api_key=settings.LIVEKIT_API_KEY,
        api_secret=settings.LIVEKIT_API_SECRET
    )
    token.with_ttl(TOKEN_TTL)
    token.with_identity(identity)
    token.with_name(username or identity)
    
    # Set video grants
    grants = VideoGrants(
        room_join=True,
        room=room_name,
        can_publish=is_broadcaster,
        can_subscribe=True,
        can_publish_data=is_broadcaster
    )
    token.with_grants(grants)
    
    jwt_string = token.to_jwt()
    
    return {
        'token': jwt_string,
        'livekit_url': settings.LIVEKIT_URL,
        'room_name': room_name,
        'identity': identity,
        'role': role.lower()
    }
