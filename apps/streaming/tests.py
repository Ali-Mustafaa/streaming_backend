from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from datetime import timedelta
from rest_framework.test import APIClient
from rest_framework import status
from .models import Room, ChatMessage

class LiveKitTokenAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.url = reverse('token-generate')

    def test_generate_broadcaster_token_success(self):
        """Test POST /api/tokens/generate/ with role='broadcaster'"""
        payload = {
            "room_name": "test-room",
            "role": "broadcaster",
            "username": "PresenterAlice"
        }
        response = self.client.post(self.url, payload, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('token', response.data)
        self.assertIn('livekit_url', response.data)
        self.assertEqual(response.data['room_name'], 'test-room')
        self.assertEqual(response.data['role'], 'broadcaster')
        self.assertTrue(response.data['identity'].startswith('PresenterAlice-'))

    def test_generate_viewer_token_success(self):
        """Test POST /api/tokens/generate/ with role='viewer'"""
        payload = {
            "room_name": "test-room",
            "role": "viewer"
        }
        response = self.client.post(self.url, payload, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('token', response.data)
        self.assertEqual(response.data['role'], 'viewer')
        self.assertTrue(response.data['identity'].startswith('viewer-'))

    def test_generate_token_invalid_role(self):
        """Test POST /api/tokens/generate/ with invalid role returns 400 Bad Request"""
        payload = {
            "room_name": "test-room",
            "role": "admin"
        }
        response = self.client.post(self.url, payload, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('error', response.data)

    def test_generate_token_default_parameters(self):
        """Test POST /api/tokens/generate/ with empty body uses defaults"""
        response = self.client.post(self.url, {}, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['room_name'], 'demo-room')
        self.assertEqual(response.data['role'], 'viewer')

    def test_generate_token_invalid_room_name(self):
        """Test POST /api/tokens/generate/ rejects unsafe room names"""
        payload = {
            "room_name": "<script>alert(1)</script>",
            "role": "viewer"
        }
        response = self.client.post(self.url, payload, format='json')

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('error', response.data)

    def test_health_check_returns_ok(self):
        """Test GET /api/health/ returns service status"""
        response = self.client.get(reverse('health-check'))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['status'], 'ok')
        self.assertEqual(response.data['service'], 'streaming-backend')
        self.assertIn('livekit_configured', response.data)

class RoomAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.list_url = reverse('room-list-create')
        self.verify_url = reverse('room-verify')
        self.token_url = reverse('token-generate')

    def test_create_open_room(self):
        """Test POST /api/rooms/ creates an open room"""
        response = self.client.post(self.list_url, {"room_name": "open-room"}, format='json')

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['room_name'], 'open-room')
        self.assertFalse(response.data['has_password'])

    def test_create_protected_room(self):
        """Test POST /api/rooms/ creates a room with a hashed password"""
        response = self.client.post(self.list_url, {"room_name": "private-room", "password": "s3cret!"}, format='json')

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(response.data['has_password'])
        room = Room.objects.get(room_name='private-room')
        self.assertNotEqual(room.password, 's3cret!')
        self.assertTrue(room.check_password('s3cret!'))

    def test_create_room_rejects_unsafe_name(self):
        """Test POST /api/rooms/ rejects unsafe room names"""
        response = self.client.post(self.list_url, {"room_name": "<script>x</script>"}, format='json')

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_list_rooms_never_exposes_passwords(self):
        """Test GET /api/rooms/ returns rooms without password values"""
        Room.objects.create(room_name='a-open')
        protected = Room.objects.create(room_name='b-protected')
        protected.set_password('pw')
        protected.save()

        response = self.client.get(self.list_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        rooms = response.data['rooms']
        self.assertEqual(len(rooms), 2)
        self.assertNotIn('password', rooms[0])
        by_name = {r['room_name']: r for r in rooms}
        self.assertFalse(by_name['a-open']['has_password'])
        self.assertTrue(by_name['b-protected']['has_password'])

    def test_verify_correct_password(self):
        """Test POST /api/rooms/verify/ accepts the correct password"""
        protected = Room.objects.create(room_name='locked')
        protected.set_password('pw123')
        protected.save()

        response = self.client.post(self.verify_url, {"room_name": "locked", "password": "pw123"}, format='json')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data['valid'])

    def test_verify_wrong_password(self):
        """Test POST /api/rooms/verify/ rejects a wrong password"""
        protected = Room.objects.create(room_name='locked')
        protected.set_password('pw123')
        protected.save()

        response = self.client.post(self.verify_url, {"room_name": "locked", "password": "nope"}, format='json')

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertFalse(response.data['valid'])

    def test_verify_missing_room(self):
        """Test POST /api/rooms/verify/ returns 404 for unknown rooms"""
        response = self.client.post(self.verify_url, {"room_name": "ghost", "password": "x"}, format='json')

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_token_denied_without_password(self):
        """Test token generation for a protected room without a password is denied"""
        protected = Room.objects.create(room_name='locked')
        protected.set_password('pw123')
        protected.save()

        response = self.client.post(self.token_url, {"room_name": "locked", "role": "viewer"}, format='json')

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_token_denied_with_wrong_password(self):
        """Test token generation for a protected room with a wrong password is denied"""
        protected = Room.objects.create(room_name='locked')
        protected.set_password('pw123')
        protected.save()

        response = self.client.post(
            self.token_url,
            {"room_name": "locked", "role": "viewer", "password": "wrong"},
            format='json'
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_token_allowed_with_correct_password(self):
        """Test token generation for a protected room with the correct password succeeds"""
        protected = Room.objects.create(room_name='locked')
        protected.set_password('pw123')
        protected.save()

        response = self.client.post(
            self.token_url,
            {"room_name": "locked", "role": "viewer", "password": "pw123"},
            format='json'
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('token', response.data)

    def test_token_allowed_for_open_room(self):
        """Test token generation for an open room requires no password"""
        Room.objects.create(room_name='open-room')

        response = self.client.post(self.token_url, {"room_name": "open-room", "role": "viewer"}, format='json')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('token', response.data)

class ChatAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.token_url = reverse('token-generate')

    def url(self, room_name):
        return reverse('chat-messages', kwargs={'room_name': room_name})

    def test_post_message_requires_existing_room(self):
        """Test posting to an unknown room returns 404"""
        response = self.client.post(
            self.url('ghost-room'),
            {"body": "hello"},
            format='json'
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_post_and_list_messages(self):
        """Test posting a message then listing it"""
        Room.objects.create(room_name='chat-room')

        post = self.client.post(
            self.url('chat-room'),
            {"sender_name": "Alice", "role": "viewer", "body": "Great stream!"},
            format='json'
        )

        self.assertEqual(post.status_code, status.HTTP_201_CREATED)
        self.assertEqual(post.data['body'], 'Great stream!')
        self.assertEqual(post.data['sender_name'], 'Alice')

        listing = self.client.get(self.url('chat-room'))
        self.assertEqual(listing.status_code, status.HTTP_200_OK)
        self.assertEqual(len(listing.data['messages']), 1)
        self.assertEqual(listing.data['messages'][0]['body'], 'Great stream!')

    def test_list_messages_since_filter(self):
        """Test GET messages?since=<id> only returns newer messages"""
        Room.objects.create(room_name='chat-room')
        first = ChatMessage.objects.create(room_name='chat-room', sender_name='A', body='first')
        ChatMessage.objects.create(room_name='chat-room', sender_name='B', body='second')

        listing = self.client.get(self.url('chat-room'), {'since': first.id})

        self.assertEqual(len(listing.data['messages']), 1)
        self.assertEqual(listing.data['messages'][0]['body'], 'second')

    def test_post_empty_body_rejected(self):
        """Test posting a blank message returns 400"""
        Room.objects.create(room_name='chat-room')

        response = self.client.post(
            self.url('chat-room'),
            {"sender_name": "Alice", "body": "   "},
            format='json'
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_post_to_protected_room_requires_password(self):
        """Test posting to a protected room without the password is denied"""
        protected = Room.objects.create(room_name='locked-chat')
        protected.set_password('pw123')
        protected.save()

        denied = self.client.post(
            self.url('locked-chat'),
            {"body": "hello"},
            format='json'
        )
        self.assertEqual(denied.status_code, status.HTTP_403_FORBIDDEN)

        allowed = self.client.post(
            self.url('locked-chat'),
            {"body": "hello", "password": "pw123"},
            format='json'
        )
        self.assertEqual(allowed.status_code, status.HTTP_201_CREATED)

    def test_messages_are_scoped_to_room(self):
        """Test messages in one room do not leak into another"""
        Room.objects.create(room_name='room-a')
        Room.objects.create(room_name='room-b')
        ChatMessage.objects.create(room_name='room-a', body='only in a')

        listing = self.client.get(self.url('room-b'))

        self.assertEqual(len(listing.data['messages']), 0)

class RoomLifecycleTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.list_url = reverse('room-list-create')

    def heartbeat_url(self, room_name):
        return reverse('room-heartbeat', kwargs={'room_name': room_name})

    def delete_url(self, room_name):
        return reverse('room-delete', kwargs={'room_name': room_name})

    def test_heartbeat_updates_last_active(self):
        """Test POST heartbeat refreshes last_active_at"""
        room = Room.objects.create(room_name='active-room')
        before = room.last_active_at

        response = self.client.post(self.heartbeat_url('active-room'), {}, format='json')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        room.refresh_from_db()
        self.assertGreater(room.last_active_at, before)

    def test_heartbeat_missing_room(self):
        """Test heartbeat for an unknown room returns 404"""
        response = self.client.post(self.heartbeat_url('ghost'), {}, format='json')

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_heartbeat_protected_room_requires_password(self):
        """Test heartbeat to a protected room without password is denied"""
        protected = Room.objects.create(room_name='locked-heartbeat')
        protected.set_password('pw123')
        protected.save()

        denied = self.client.post(self.heartbeat_url('locked-heartbeat'), {}, format='json')
        self.assertEqual(denied.status_code, status.HTTP_403_FORBIDDEN)

        allowed = self.client.post(
            self.heartbeat_url('locked-heartbeat'),
            {"password": "pw123"},
            format='json'
        )
        self.assertEqual(allowed.status_code, status.HTTP_200_OK)

    def test_delete_removes_room_and_messages(self):
        """Test DELETE removes the room and its chat history"""
        Room.objects.create(room_name='bye-room')
        ChatMessage.objects.create(room_name='bye-room', body='last words')

        response = self.client.delete(self.delete_url('bye-room'))

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Room.objects.filter(room_name='bye-room').exists())
        self.assertFalse(ChatMessage.objects.filter(room_name='bye-room').exists())

    def test_delete_protected_room_requires_password(self):
        """Test DELETE on a protected room without password is denied"""
        protected = Room.objects.create(room_name='locked-delete')
        protected.set_password('pw123')
        protected.save()

        denied = self.client.delete(self.delete_url('locked-delete'))
        self.assertEqual(denied.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(Room.objects.filter(room_name='locked-delete').exists())

        allowed = self.client.delete(self.delete_url('locked-delete'), {"password": "pw123"}, format='json')
        self.assertEqual(allowed.status_code, status.HTTP_204_NO_CONTENT)

    def test_stale_room_purged_on_list(self):
        """Test rooms without recent heartbeats are removed from the list"""
        stale = Room.objects.create(room_name='stale-room')
        Room.objects.filter(room_name='stale-room').update(
            last_active_at=timezone.now() - timedelta(minutes=10)
        )
        ChatMessage.objects.create(room_name='stale-room', body='old chat')

        response = self.client.get(self.list_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        room_names = [r['room_name'] for r in response.data['rooms']]
        self.assertNotIn('stale-room', room_names)
        self.assertFalse(Room.objects.filter(room_name='stale-room').exists())
        self.assertFalse(ChatMessage.objects.filter(room_name='stale-room').exists())

    def test_fresh_room_kept_on_list(self):
        """Test rooms with recent heartbeats stay in the list"""
        Room.objects.create(room_name='fresh-room')

        response = self.client.get(self.list_url)

        room_names = [r['room_name'] for r in response.data['rooms']]
        self.assertIn('fresh-room', room_names)
