
from django import forms
from .models import Product


class ProductForm(forms.ModelForm):

    class Meta:
        model = Product

        fields = [
            'category',
            'name',
            'description',
            'price',
            'quantity',
            'unit',
            'image',
            'is_available',
        ]

        widgets = {
            'description': forms.Textarea(attrs={
                'rows': 4,
                'placeholder': 'Describe your product...'
            }),

            'price': forms.NumberInput(attrs={
                'min': '0.01',
                'step': '0.01'
            }),

            'quantity': forms.NumberInput(attrs={
                'min': '0'
            }),
        }

    def clean_price(self):
        price = self.cleaned_data['price']

        if price <= 0:
            raise forms.ValidationError(
                'Price must be greater than zero.'
            )

        return price
