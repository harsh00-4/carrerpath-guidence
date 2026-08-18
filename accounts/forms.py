from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

from profiles.models import StudentProfile


User = get_user_model()


class RegistrationForm(UserCreationForm):
    full_name = forms.CharField(max_length=150, label='Full name')
    username = forms.EmailField(label='Email address')

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ('full_name', 'username', 'password1', 'password2')

    def clean_username(self):
        email = self.cleaned_data['username'].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('An account with this email already exists.')
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        email = self.cleaned_data['username']
        full_name = self.cleaned_data['full_name'].strip()
        user.username = email
        user.email = email
        user.first_name = full_name
        if commit:
            user.save()
            StudentProfile.objects.get_or_create(
                user=user,
                defaults={'full_name': full_name},
            )
        return user


class EmailAuthenticationForm(AuthenticationForm):
    username = forms.EmailField(label='Email address')
    error_messages = {
        **AuthenticationForm.error_messages,
        'invalid_login': 'Please enter a correct email address and password.',
    }
