
from django import forms
from django.contrib.auth.models import User
from django.contrib.auth.forms import UserCreationForm

from .models import AccountProfile


class RegistrationForm(UserCreationForm):

    email = forms.EmailField(required=True)

    first_name = forms.CharField(max_length=150)
    last_name = forms.CharField(max_length=150)

    role = forms.ChoiceField(
        choices=AccountProfile.ROLE_CHOICES
    )

    phone = forms.CharField(max_length=20)
    location = forms.CharField(max_length=150)

    class Meta:
        model = User
        fields = [
            'username',
            'first_name',
            'last_name',
            'email',
            'role',
            'phone',
            'location',
            'password1',
            'password2',
        ]

    def clean_email(self):
        email = self.cleaned_data['email']

        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(
                "This email address is already registered."
            )

        return email

    def save(self, commit=True):
        user = super().save(commit=False)

        user.email = self.cleaned_data['email']
        user.first_name = self.cleaned_data['first_name']
        user.last_name = self.cleaned_data['last_name']

        if commit:
            user.save()

            role = self.cleaned_data['role']

            AccountProfile.objects.create(
                user=user,
                role=role,
                phone=self.cleaned_data['phone'],
                location=self.cleaned_data['location'],
                seller_status=(
                    'pending' if role == 'seller'
                    else 'not_applicable'
                )
            )

        return user
