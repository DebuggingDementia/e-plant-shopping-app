from django.db import migrations

def preserve_unpublished(apps, schema_editor):
    Product = apps.get_model('shop', 'Product')
    Product.objects.filter(active=False).update(publication_status='draft')

class Migration(migrations.Migration):
    dependencies = [('shop', '0002_product_publication_status_analyticssession_auditlog_and_more')]
    operations = [migrations.RunPython(preserve_unpublished, migrations.RunPython.noop)]
