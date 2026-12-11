import uuid

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models
from django.db.models import Q


hex_color_validator = RegexValidator(
    regex=r"^#[0-9A-Fa-f]{6}$",
    message="Enter a valid six-digit hexadecimal color, such as #1A2B3C.",
)


class PaymentLinkCheckoutCustomization(models.Model):
    """
    Stores the visual branding and presentation settings for a payment
    link checkout.

    Checkout behavior and customer information requirements are managed
    by PaymentLinkCheckout. This model contains presentation-specific
    configuration only.
    """

    class ThemeMode(models.TextChoices):
        LIGHT = "LIGHT", "Light"
        DARK = "DARK", "Dark"
        SYSTEM = "SYSTEM", "System preference"
        CUSTOM = "CUSTOM", "Custom"

    class FontFamily(models.TextChoices):
        SYSTEM = "SYSTEM", "System default"
        INTER = "INTER", "Inter"
        ROBOTO = "ROBOTO", "Roboto"
        OPEN_SANS = "OPEN_SANS", "Open Sans"
        LATO = "LATO", "Lato"
        MONTSERRAT = "MONTSERRAT", "Montserrat"
        POPPINS = "POPPINS", "Poppins"
        SOURCE_SANS = "SOURCE_SANS", "Source Sans"
        NUNITO = "NUNITO", "Nunito"
        PLAYFAIR_DISPLAY = "PLAYFAIR_DISPLAY", "Playfair Display"

    class ButtonStyle(models.TextChoices):
        SOLID = "SOLID", "Solid"
        OUTLINE = "OUTLINE", "Outline"
        SOFT = "SOFT", "Soft"

    class BorderRadius(models.TextChoices):
        NONE = "NONE", "Square"
        SMALL = "SMALL", "Small"
        MEDIUM = "MEDIUM", "Medium"
        LARGE = "LARGE", "Large"
        PILL = "PILL", "Pill"

    class LogoPosition(models.TextChoices):
        LEFT = "LEFT", "Left"
        CENTER = "CENTER", "Center"
        RIGHT = "RIGHT", "Right"

    class ContentWidth(models.TextChoices):
        NARROW = "NARROW", "Narrow"
        STANDARD = "STANDARD", "Standard"
        WIDE = "WIDE", "Wide"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    checkout = models.OneToOneField(
        "payment_links.PaymentLinkCheckout",
        on_delete=models.CASCADE,
        related_name="customization",
    )

    organization_id = models.UUIDField(
        db_index=True,
    )

    context_id = models.UUIDField(
        null=True,
        blank=True,
        db_index=True,
    )

    is_enabled = models.BooleanField(
        default=True,
        db_index=True,
    )

    theme_mode = models.CharField(
        max_length=20,
        choices=ThemeMode.choices,
        default=ThemeMode.LIGHT,
    )

    brand_name = models.CharField(
        max_length=160,
        blank=True,
        default="",
    )

    logo_url = models.URLField(
        max_length=2048,
        blank=True,
        default="",
    )

    logo_alt_text = models.CharField(
        max_length=255,
        blank=True,
        default="",
    )

    logo_position = models.CharField(
        max_length=10,
        choices=LogoPosition.choices,
        default=LogoPosition.CENTER,
    )

    logo_width = models.PositiveSmallIntegerField(
        default=160,
        validators=[
            MinValueValidator(32),
            MaxValueValidator(480),
        ],
    )

    cover_image_url = models.URLField(
        max_length=2048,
        blank=True,
        default="",
    )

    show_brand_name = models.BooleanField(
        default=True,
    )

    show_logo = models.BooleanField(
        default=True,
    )

    show_cover_image = models.BooleanField(
        default=False,
    )

    primary_color = models.CharField(
        max_length=7,
        default="#2563EB",
        validators=[hex_color_validator],
    )

    secondary_color = models.CharField(
        max_length=7,
        default="#475569",
        validators=[hex_color_validator],
    )

    accent_color = models.CharField(
        max_length=7,
        default="#0EA5E9",
        validators=[hex_color_validator],
    )

    page_background_color = models.CharField(
        max_length=7,
        default="#F8FAFC",
        validators=[hex_color_validator],
    )

    surface_color = models.CharField(
        max_length=7,
        default="#FFFFFF",
        validators=[hex_color_validator],
    )

    heading_color = models.CharField(
        max_length=7,
        default="#0F172A",
        validators=[hex_color_validator],
    )

    body_text_color = models.CharField(
        max_length=7,
        default="#334155",
        validators=[hex_color_validator],
    )

    muted_text_color = models.CharField(
        max_length=7,
        default="#64748B",
        validators=[hex_color_validator],
    )

    border_color = models.CharField(
        max_length=7,
        default="#E2E8F0",
        validators=[hex_color_validator],
    )

    button_background_color = models.CharField(
        max_length=7,
        default="#2563EB",
        validators=[hex_color_validator],
    )

    button_text_color = models.CharField(
        max_length=7,
        default="#FFFFFF",
        validators=[hex_color_validator],
    )

    button_style = models.CharField(
        max_length=10,
        choices=ButtonStyle.choices,
        default=ButtonStyle.SOLID,
    )

    button_border_radius = models.CharField(
        max_length=10,
        choices=BorderRadius.choices,
        default=BorderRadius.MEDIUM,
    )

    card_border_radius = models.CharField(
        max_length=10,
        choices=BorderRadius.choices,
        default=BorderRadius.LARGE,
    )

    input_border_radius = models.CharField(
        max_length=10,
        choices=BorderRadius.choices,
        default=BorderRadius.MEDIUM,
    )

    font_family = models.CharField(
        max_length=24,
        choices=FontFamily.choices,
        default=FontFamily.SYSTEM,
    )

    base_font_size = models.PositiveSmallIntegerField(
        default=16,
        validators=[
            MinValueValidator(12),
            MaxValueValidator(20),
        ],
    )

    heading_font_size = models.PositiveSmallIntegerField(
        default=24,
        validators=[
            MinValueValidator(18),
            MaxValueValidator(40),
        ],
    )

    content_width = models.CharField(
        max_length=10,
        choices=ContentWidth.choices,
        default=ContentWidth.STANDARD,
    )

    show_secure_payment_badge = models.BooleanField(
        default=True,
    )

    show_powered_by = models.BooleanField(
        default=True,
    )

    custom_footer_text = models.CharField(
        max_length=500,
        blank=True,
        default="",
    )

    custom_css_variables = models.JSONField(
        default=dict,
        blank=True,
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "finance_payment_link_checkout_customizations"
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["organization_id", "is_enabled"],
                name="plcc_org_enabled_idx",
            ),
            models.Index(
                fields=["organization_id", "context_id", "is_enabled"],
                name="plcc_org_ctx_enabled_idx",
            ),
            models.Index(
                fields=["organization_id", "created_at"],
                name="plcc_org_created_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(logo_width__gte=32) & Q(logo_width__lte=480),
                name="plcc_logo_width_valid",
            ),
            models.CheckConstraint(
                condition=(
                    Q(base_font_size__gte=12)
                    & Q(base_font_size__lte=20)
                ),
                name="plcc_base_font_size_valid",
            ),
            models.CheckConstraint(
                condition=(
                    Q(heading_font_size__gte=18)
                    & Q(heading_font_size__lte=40)
                ),
                name="plcc_heading_font_size_valid",
            ),
        ]

    def __str__(self):
        return f"Checkout customization for {self.checkout}"

    def clean(self):
        super().clean()

        errors = {}

        if not self.checkout_id:
            errors["checkout"] = "A checkout configuration is required."
        else:
            checkout = self.checkout

            if self.organization_id and (
                self.organization_id != checkout.organization_id
            ):
                errors["organization_id"] = (
                    "The organization must match the associated checkout."
                )

            if self.context_id != checkout.context_id:
                errors["context_id"] = (
                    "The context must match the associated checkout."
                )

        choice_fields = {
            "theme_mode": self.ThemeMode.values,
            "logo_position": self.LogoPosition.values,
            "button_style": self.ButtonStyle.values,
            "button_border_radius": self.BorderRadius.values,
            "card_border_radius": self.BorderRadius.values,
            "input_border_radius": self.BorderRadius.values,
            "font_family": self.FontFamily.values,
            "content_width": self.ContentWidth.values,
        }

        for field_name, allowed_values in choice_fields.items():
            if getattr(self, field_name) not in allowed_values:
                errors[field_name] = "Select a valid option."

        color_fields = (
            "primary_color",
            "secondary_color",
            "accent_color",
            "page_background_color",
            "surface_color",
            "heading_color",
            "body_text_color",
            "muted_text_color",
            "border_color",
            "button_background_color",
            "button_text_color",
        )

        for field_name in color_fields:
            value = getattr(self, field_name, "")
            try:
                hex_color_validator(value)
            except ValidationError as exc:
                errors[field_name] = exc.messages

        if not 32 <= self.logo_width <= 480:
            errors["logo_width"] = (
                "Logo width must be between 32 and 480 pixels."
            )

        if not 12 <= self.base_font_size <= 20:
            errors["base_font_size"] = (
                "Base font size must be between 12 and 20 pixels."
            )

        if not 18 <= self.heading_font_size <= 40:
            errors["heading_font_size"] = (
                "Heading font size must be between 18 and 40 pixels."
            )

        if self.show_logo and not self.logo_url:
            errors["logo_url"] = (
                "A logo URL is required when logo display is enabled."
            )

        if self.show_cover_image and not self.cover_image_url:
            errors["cover_image_url"] = (
                "A cover image URL is required when cover image display is enabled."
            )

        if not isinstance(self.custom_css_variables, dict):
            errors["custom_css_variables"] = (
                "Custom CSS variables must be a valid JSON object."
            )
        else:
            for key, value in self.custom_css_variables.items():
                if not isinstance(key, str) or not key.startswith("--"):
                    errors["custom_css_variables"] = (
                        "Custom CSS variable names must start with '--'."
                    )
                    break

                if not isinstance(value, (str, int, float)):
                    errors["custom_css_variables"] = (
                        "Custom CSS variable values must be strings or numbers."
                    )
                    break

        if not isinstance(self.metadata, dict):
            errors["metadata"] = "Metadata must be a valid JSON object."

        for field_name in (
            "brand_name",
            "logo_alt_text",
            "custom_footer_text",
        ):
            value = getattr(self, field_name, "")
            if value != value.strip():
                errors[field_name] = (
                    "This value must not contain leading or trailing whitespace."
                )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        if self.checkout_id:
            self.organization_id = self.checkout.organization_id
            self.context_id = self.checkout.context_id

        if self.custom_css_variables is None:
            self.custom_css_variables = {}

        if self.metadata is None:
            self.metadata = {}

        super().save(*args, **kwargs)

    @property
    def displays_branding(self):
        return self.show_brand_name or self.show_logo

    @property
    def uses_custom_theme(self):
        return self.theme_mode == self.ThemeMode.CUSTOM

    @property
    def has_cover_image(self):
        return self.show_cover_image and bool(self.cover_image_url)

    @property
    def has_logo(self):
        return self.show_logo and bool(self.logo_url)

    def is_available(self):
        if not self.is_enabled:
            return False

        if not self.checkout_id:
            return False

        return self.checkout.is_available()

    def get_color_palette(self):
        return {
            "primary": self.primary_color,
            "secondary": self.secondary_color,
            "accent": self.accent_color,
            "background": self.page_background_color,
            "surface": self.surface_color,
            "heading": self.heading_color,
            "text": self.body_text_color,
            "muted_text": self.muted_text_color,
            "border": self.border_color,
            "button_background": self.button_background_color,
            "button_text": self.button_text_color,
        }

    def get_typography_settings(self):
        return {
            "font_family": self.font_family,
            "base_font_size": self.base_font_size,
            "heading_font_size": self.heading_font_size,
        }

    def get_branding_settings(self):
        return {
            "brand_name": self.brand_name,
            "show_brand_name": self.show_brand_name,
            "show_logo": self.show_logo,
            "logo_url": self.logo_url if self.has_logo else None,
            "logo_alt_text": self.logo_alt_text,
            "logo_position": self.logo_position,
            "logo_width": self.logo_width,
            "show_cover_image": self.has_cover_image,
            "cover_image_url": (
                self.cover_image_url if self.has_cover_image else None
            ),
        }

    def get_presentation_settings(self):
        return {
            "theme_mode": self.theme_mode,
            "button_style": self.button_style,
            "button_border_radius": self.button_border_radius,
            "card_border_radius": self.card_border_radius,
            "input_border_radius": self.input_border_radius,
            "content_width": self.content_width,
            "show_secure_payment_badge": self.show_secure_payment_badge,
            "show_powered_by": self.show_powered_by,
            "custom_footer_text": self.custom_footer_text,
        }

    def get_customization_settings(self):
        return {
            "branding": self.get_branding_settings(),
            "colors": self.get_color_palette(),
            "typography": self.get_typography_settings(),
            "presentation": self.get_presentation_settings(),
            "css_variables": dict(self.custom_css_variables),
        }