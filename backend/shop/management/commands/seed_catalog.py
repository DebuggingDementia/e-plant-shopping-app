"""Idempotently import the existing, deduplicated storefront catalog."""
import json
from decimal import Decimal
from pathlib import Path
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils.text import slugify
from shop.models import Category, Product, ProductImage

CATALOG_PATH = Path(__file__).resolve().parents[4] / 'src' / 'catalog.json'

class Command(BaseCommand):
    help = 'Import existing Paradise Nursery plants without overwriting staff-managed inventory.'

    def add_arguments(self, parser):
        parser.add_argument('--demo-stock', type=int, default=None, help='Set stock for local demonstrations only; do not use for real inventory.')

    @transaction.atomic
    def handle(self, *args, **options):
        stock = options['demo_stock']
        if stock is not None and stock < 0:
            raise ValueError('Demo stock must be nonnegative.')
        catalog = json.loads(CATALOG_PATH.read_text())
        seen = set()
        for index, item in enumerate(catalog):
            if item['id'] in seen:
                raise ValueError(f'Duplicate product ID: {item["id"]}')
            seen.add(item['id'])
            defaults = {'slug': slugify(item['id']), 'name': item['name'],
                        'short_description': item['description'][:240], 'full_description': item['description'],
                        'price': Decimal(str(item['price'])), 'currency': 'USD', 'sort_order': index}
            if stock is not None:
                defaults['stock_quantity'] = stock
            product, created = Product.objects.get_or_create(pk=item['id'], defaults=defaults)
            if not created:
                for key, value in defaults.items():
                    if key != 'stock_quantity':
                        setattr(product, key, value)
                if stock is not None:
                    product.stock_quantity = stock
                product.save()
            categories = []
            for name in item['categories']:
                category, _ = Category.objects.get_or_create(name=name, defaults={'slug': slugify(name)})
                categories.append(category)
            product.categories.set(categories)
            ProductImage.objects.update_or_create(product=product, position=0,
                defaults={'static_path': item['image'], 'alt_text': item['name'] + ' plant', 'image': ''})
        self.stdout.write(self.style.SUCCESS(f'Seeded {len(seen)} unique products and {Category.objects.count()} categories.'))
