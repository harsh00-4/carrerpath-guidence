from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from profiles.models import StudentProfile


User = get_user_model()


class AuthenticationTests(TestCase):
    password = 'StrongPass123!'

    def registration_data(self, **overrides):
        data = {
            'full_name': 'Asha Sharma',
            'username': 'asha@example.com',
            'password1': self.password,
            'password2': self.password,
        }
        data.update(overrides)
        return data

    def create_user(self):
        return User.objects.create_user(
            username='student@example.com',
            email='student@example.com',
            password=self.password,
        )

    def test_registration_creates_user_and_profile(self):
        response = self.client.post(reverse('accounts:register'), self.registration_data())

        self.assertRedirects(response, reverse('accounts:home'))
        user = User.objects.get(email='asha@example.com')
        self.assertTrue(user.check_password(self.password))
        self.assertEqual(user.student_profile.full_name, 'Asha Sharma')
        self.assertEqual(StudentProfile.objects.count(), 1)

    def test_registration_rejects_existing_email(self):
        self.create_user()

        response = self.client.post(
            reverse('accounts:register'),
            self.registration_data(username='student@example.com'),
        )

        self.assertContains(response, 'An account with this email already exists.')
        self.assertEqual(User.objects.filter(email='student@example.com').count(), 1)

    def test_login_and_invalid_login(self):
        self.create_user()

        response = self.client.post(
            reverse('accounts:login'),
            {'username': 'student@example.com', 'password': self.password},
        )
        self.assertRedirects(response, reverse('accounts:home'))

        self.client.logout()
        response = self.client.post(
            reverse('accounts:login'),
            {'username': 'student@example.com', 'password': 'incorrect-password'},
        )
        self.assertContains(response, 'Please enter a correct email address and password.')

    def test_logout_ends_session(self):
        user = self.create_user()
        self.client.force_login(user)

        response = self.client.post(reverse('accounts:logout'))

        self.assertRedirects(response, reverse('accounts:login'))
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_account_home_requires_authentication(self):
        response = self.client.get(reverse('accounts:home'))

        expected_url = f"{reverse('accounts:login')}?next={reverse('accounts:home')}"
        self.assertRedirects(response, expected_url)
