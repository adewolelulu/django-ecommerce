from django.db import migrations


def assign_existing_categories(apps, schema_editor):
    Product = apps.get_model("productsysytem", "Product")
    categories = {
        "Wireless Headphones": "Audio",
        "Mechanical Keyboard": "Computer Accessories",
        "USB-C Hub": "Computer Accessories",
        "Portable Charger": "Power",
        "Smart Desk Lamp": "Home Office",
        "Foldable Laptop Stand": "Home Office",
    }
    for product_name, category in categories.items():
        Product.objects.filter(name__iexact=product_name).update(category=category)


class Migration(migrations.Migration):

    dependencies = [
        ("productsysytem", "0005_product_category_saveditem"),
    ]

    operations = [
        migrations.RunPython(
            assign_existing_categories,
            migrations.RunPython.noop,
        ),
    ]
