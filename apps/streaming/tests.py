from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient
from rest_framework import status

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
