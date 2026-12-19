from django import forms
from django.core.exceptions import ValidationError

from .models import Product


class ProductForm(forms.ModelForm):
    def clean_category(self):
        return self.cleaned_data["category"].strip()

    def clean_image(self):
        image = self.cleaned_data.get("image")
        if not image or getattr(image, "_committed", False):
            return image

        if image.size > 5 * 1024 * 1024:
            raise ValidationError("Images must be 5 MB or smaller.")

        uploaded_image = getattr(image, "image", None)
        if uploaded_image is None or uploaded_image.format not in {
            "JPEG",
            "PNG",
            "WEBP",
        }:
            raise ValidationError("Upload a JPEG, PNG, or WebP image.")

        if uploaded_image.width > 6000 or uploaded_image.height > 6000:
            raise ValidationError("Image dimensions must not exceed 6000 × 6000 pixels.")

        image.seek(0)
        return image

    class Meta:
        model = Product
        fields = ["name", "description", "price", "stock", "image", "category", "color"]
