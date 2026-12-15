
from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth.models import User
from accounts.models import AccountProfile
from marketplace.models import Category, Product


class Command(BaseCommand):
    help = "Create sample marketplace products for testing"

    def handle(self, *args, **options):

        profile = AccountProfile.objects.filter(
            role="seller",
            seller_status="approved"
        ).select_related("user").first()

        if not profile:
            raise CommandError(
                "No approved seller found. Approve a seller account first."
            )

        seller = profile.user

        sample_products = [
            {
                "category": "Cereals",
                "name": "Maize",
                "description": "Quality dry maize, suitable for household and commercial use.",
                "price": 65,
                "quantity": 100,
                "unit": "kg",
            },
            {
                "category": "Legumes",
                "name": "Dry Beans",
                "description": "Clean and well-dried beans.",
                "price": 150,
                "quantity": 50,
                "unit": "kg",
            },
            {
                "category": "Vegetables",
                "name": "Fresh Tomatoes",
                "description": "Fresh farm-grown tomatoes.",
                "price": 80,
                "quantity": 40,
                "unit": "kg",
            },
            {
                "category": "Seeds",
                "name": "Hybrid Maize Seeds",
                "description": "Quality hybrid maize seeds for planting.",
                "price": 450,
                "quantity": 20,
                "unit": "packet",
            },
            {
                "category": "Fertilisers",
                "name": "NPK Fertiliser",
                "description": "Fertiliser for crop growth and soil nutrition.",
                "price": 3200,
                "quantity": 15,
                "unit": "bag",
            },
            {
                "category": "Animal Feeds",
                "name": "Poultry Feed",
                "description": "Nutritious feed for poultry.",
                "price": 2500,
                "quantity": 10,
                "unit": "bag",
            },
        ]

        created = 0

        for item in sample_products:
            category = Category.objects.get(name=item["category"])

            product, was_created = Product.objects.get_or_create(
                seller=seller,
                name=item["name"],
                defaults={
                    "category": category,
                    "description": item["description"],
                    "price": item["price"],
                    "quantity": item["quantity"],
                    "unit": item["unit"],
                    "is_available": True,
                },
            )

            if was_created:
                created += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Done! Created {created} sample products for {seller.username}."
            )
        )
