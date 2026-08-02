from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient
from rest_framework import status
from .models import Room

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
