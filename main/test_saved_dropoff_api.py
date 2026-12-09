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

    def test_validation_and_default_name(self):
        client = APIClient()
        client.force_authenticate(user=self.user)

        for invalid in (
            {'name': 'Rumah', 'address': '   ', 'latitude': -6.2, 'longitude': 106.8},
            {'name': 'Rumah', 'address': 'Jl. Mawar', 'latitude': 95.0, 'longitude': 106.8},
            {'name': 'Rumah', 'address': 'Jl. Mawar', 'latitude': -6.2, 'longitude': -181.0},
        ):
            with self.subTest(invalid=invalid):
                response = client.post(ENDPOINT, invalid, format='json')
                self.assertEqual(response.status_code, 400)

        defaulted = client.post(
            ENDPOINT,
            {'name': '   ', 'address': '  Jl. Margonda, Depok  ', 'latitude': -6.37, 'longitude': 106.83},
            format='json',
        )
        self.assertEqual(defaulted.status_code, 201)
        self.assertEqual(defaulted.data['name'], 'Alamat Drop-off')
        self.assertEqual(defaulted.data['address'], 'Jl. Margonda, Depok')

    def test_token_authentication_can_read_and_write_saved_dropoffs(self):
        client = APIClient()
        login = client.post(
            reverse('main:api_login'),
            {'email': self.user.email, 'password': PASSWORD},
            format='json',
        )
        self.assertEqual(login.status_code, 200)
        token = login.data['token']

        token_client = APIClient()
        token_client.credentials(HTTP_AUTHORIZATION=f'Token {token}')
        created = token_client.post(
            ENDPOINT,
            {'name': 'Kampus', 'address': 'Fasilkom UI', 'latitude': -6.364, 'longitude': 106.828},
            format='json',
        )
        self.assertEqual(created.status_code, 201)
        listed = token_client.get(ENDPOINT)
        self.assertEqual(listed.status_code, 200)
        self.assertEqual([item['name'] for item in listed.data], ['Kampus'])

    def test_mobile_api_dropoff_renders_in_web_profile_modal(self):
        api_client = APIClient()
        api_client.force_authenticate(user=self.user)
        created = api_client.post(
            ENDPOINT,
            {'name': 'Kost Depok', 'address': 'Jl. Kutek No. 5', 'latitude': -6.365, 'longitude': 106.821},
            format='json',
        )
        self.assertEqual(created.status_code, 201)

        self.client.force_login(self.user)
        home = self.client.get(reverse('main:show_main'))
        self.assertContains(home, 'Saved drop-off addresses')
        self.assertContains(home, 'Kost Depok')
        self.assertContains(home, 'Jl. Kutek No. 5')

        delete_url = reverse('main:delete_saved_dropoff', args=[created.data['id']])
        self.client.force_login(self.other_user)
        self.assertEqual(self.client.post(delete_url, {'next': '/'}).status_code, 404)

        self.client.force_login(self.user)
        deleted = self.client.post(delete_url, {'next': '/'})
        self.assertRedirects(deleted, '/')
        self.assertEqual(api_client.get(ENDPOINT).data, [])
