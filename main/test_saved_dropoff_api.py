from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

User = get_user_model()
PASSWORD = 'Clothing-Cycle!37-Market'
ENDPOINT = '/api/v1/dropoff/'


class SavedDropoffApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            username='saved-dropoff-user',
            email='saved-dropoff@example.test',
            password=PASSWORD,
        )
        cls.other_user = User.objects.create_user(username='other-saved-dropoff-user')

    def test_guest_cannot_list_or_create_dropoff_addresses(self):
        client = APIClient()

        self.assertEqual(client.get(ENDPOINT).status_code, 403)
        self.assertEqual(
            client.post(
                ENDPOINT,
                {'name': 'Rumah', 'address': 'Jl. Mawar', 'latitude': -6.2, 'longitude': 106.8},
                format='json',
            ).status_code,
            403,
        )

    def test_saved_addresses_are_json_crud_and_scoped_to_the_owner(self):
        client = APIClient()
        client.force_authenticate(user=self.user)
        created = client.post(
            ENDPOINT,
            {'name': 'Rumah', 'address': 'Jl. Mawar, Depok', 'latitude': -6.2, 'longitude': 106.8},
            format='json',
        )

        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.data['name'], 'Rumah')
        self.assertIsNotNone(created.data['updated_at'])

        listed = client.get(ENDPOINT)
        self.assertEqual(listed.status_code, 200)
        self.assertIsInstance(listed.data, list)
        self.assertEqual([item['id'] for item in listed.data], [created.data['id']])

        other_client = APIClient()
        other_client.force_authenticate(user=self.other_user)
        self.assertEqual(other_client.get(ENDPOINT).data, [])
        self.assertEqual(other_client.delete(f'{ENDPOINT}{created.data["id"]}/').status_code, 404)

        deleted = client.delete(f'{ENDPOINT}{created.data["id"]}/')
        self.assertEqual(deleted.status_code, 204)
        self.assertEqual(client.get(ENDPOINT).data, [])

    def test_browser_session_post_requires_and_accepts_csrf_token(self):
        client = APIClient(enforce_csrf_checks=True)
        origin = 'http://localhost:58635'
        login = client.post(
            reverse('main:api_login'),
            {'email': self.user.email, 'password': PASSWORD},
            format='json',
            HTTP_ORIGIN=origin,
        )
        self.assertEqual(login.status_code, 200)

        payload = {'name': 'Kantor', 'address': 'Jl. Melati', 'latitude': -6.3, 'longitude': 106.9}
        missing_csrf = client.post(ENDPOINT, payload, format='json', HTTP_ORIGIN=origin)
        self.assertEqual(missing_csrf.status_code, 403)

        saved = client.post(
            ENDPOINT,
            payload,
            format='json',
            HTTP_ORIGIN=origin,
            HTTP_X_CSRFTOKEN=login.data['csrf_token'],
        )
        self.assertEqual(saved.status_code, 201)
        self.assertEqual(saved.data['name'], 'Kantor')
