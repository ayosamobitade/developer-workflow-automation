from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from core.finance.payment_links.models.checkout.payment_link_checkout_customization import (
    PaymentLinkCheckoutCustomization,
)
from core.finance.payment_links.tests.factories.payment_link_checkout_customization_factory import (
    PaymentLinkCheckoutCustomizationFactory,
)
from core.finance.payment_links.tests.factories.payment_link_factory import (
    PaymentLinkFactory,
)


class PaymentLinkCheckoutCustomizationModelTest(TestCase):
    def setUp(self):
        self.customization = PaymentLinkCheckoutCustomizationFactory()

    def test_factory_creates_valid_customization(self):
        self.assertIsInstance(
            self.customization,
            PaymentLinkCheckoutCustomization,
        )
        self.assertIsNotNone(self.customization.pk)
        self.assertTrue(self.customization.checkout_id)
        self.assertEqual(
            self.customization.organization_id,
            self.customization.checkout.organization_id,
        )
        self.assertEqual(
            self.customization.context_id,
            self.customization.checkout.context_id,
        )

    def test_string_representation(self):
        self.assertEqual(
            str(self.customization),
            f"Checkout customization for {self.customization.checkout}",
        )

    def test_default_values(self):
        customization = PaymentLinkCheckoutCustomizationFactory()

        self.assertTrue(customization.is_enabled)
        self.assertEqual(
            customization.theme_mode,
            PaymentLinkCheckoutCustomization.ThemeMode.LIGHT,
        )
        self.assertEqual(customization.logo_position, "CENTER")
        self.assertEqual(customization.logo_width, 160)
        self.assertTrue(customization.show_brand_name)
        self.assertTrue(customization.show_logo)
        self.assertFalse(customization.show_cover_image)
        self.assertEqual(customization.primary_color, "#2563EB")
        self.assertEqual(customization.button_style, "SOLID")
        self.assertEqual(customization.font_family, "SYSTEM")
        self.assertEqual(customization.base_font_size, 16)
        self.assertEqual(customization.heading_font_size, 24)
        self.assertEqual(customization.content_width, "STANDARD")
        self.assertTrue(customization.show_secure_payment_badge)
        self.assertTrue(customization.show_powered_by)
        self.assertEqual(customization.custom_css_variables, {})
        self.assertEqual(customization.metadata, {})

    def test_uuid_primary_key_is_generated(self):
        self.assertIsNotNone(self.customization.pk)
        self.assertEqual(self.customization.pk.version, 4)

    def test_timestamps_are_populated(self):
        self.assertIsNotNone(self.customization.created_at)
        self.assertIsNotNone(self.customization.updated_at)

    def test_database_table_name(self):
        self.assertEqual(
            PaymentLinkCheckoutCustomization._meta.db_table,
            "finance_payment_link_checkout_customizations",
        )

    def test_model_ordering(self):
        self.assertEqual(
            PaymentLinkCheckoutCustomization._meta.ordering,
            ["-created_at"],
        )

    def test_one_to_one_relationship(self):
        self.assertEqual(
            self.customization.checkout.customization,
            self.customization,
        )

    def test_checkout_relationship_cascades_on_delete(self):
        customization_id = self.customization.pk
        checkout = self.customization.checkout

        checkout.delete()

        self.assertFalse(
            PaymentLinkCheckoutCustomization.objects.filter(
                pk=customization_id
            ).exists()
        )

    def test_organization_id_is_derived_from_checkout_on_save(self):
        self.customization.organization_id = PaymentLinkFactory().organization_id
        self.customization.save()

        self.customization.refresh_from_db()

        self.assertEqual(
            self.customization.organization_id,
            self.customization.checkout.organization_id,
        )

    def test_context_id_is_derived_from_checkout_on_save(self):
        self.customization.context_id = None
        self.customization.save()

        self.customization.refresh_from_db()

        self.assertEqual(
            self.customization.context_id,
            self.customization.checkout.context_id,
        )

    def test_none_css_variables_are_normalized_to_empty_dict(self):
        self.customization.custom_css_variables = None
        self.customization.save()

        self.customization.refresh_from_db()

        self.assertEqual(self.customization.custom_css_variables, {})

    def test_none_metadata_is_normalized_to_empty_dict(self):
        self.customization.metadata = None
        self.customization.save()

        self.customization.refresh_from_db()

        self.assertEqual(self.customization.metadata, {})

    def test_valid_customization_passes_full_clean(self):
        self.customization.full_clean()

    def test_missing_checkout_fails_validation(self):
        customization = PaymentLinkCheckoutCustomization(
            organization_id=self.customization.organization_id,
            context_id=self.customization.context_id,
            show_logo=False,
        )

        with self.assertRaises(ValidationError) as context:
            customization.full_clean()

        self.assertIn("checkout", context.exception.message_dict)

    def test_organization_mismatch_fails_validation(self):
        self.customization.organization_id = PaymentLinkFactory().organization_id

        with self.assertRaises(ValidationError) as context:
            self.customization.full_clean()

        self.assertIn("organization_id", context.exception.message_dict)

    def test_context_mismatch_fails_validation(self):
        self.customization.context_id = (
            self.customization.context_id or self.customization.organization_id
        )

        if self.customization.context_id == self.customization.checkout.context_id:
            self.customization.context_id = None

        with self.assertRaises(ValidationError) as context:
            self.customization.full_clean()

        self.assertIn("context_id", context.exception.message_dict)

    def test_invalid_theme_mode_fails_validation(self):
        self.customization.theme_mode = "INVALID"

        with self.assertRaises(ValidationError) as context:
            self.customization.full_clean()

        self.assertIn("theme_mode", context.exception.message_dict)

    def test_invalid_logo_position_fails_validation(self):
        self.customization.logo_position = "INVALID"

        with self.assertRaises(ValidationError) as context:
            self.customization.full_clean()

        self.assertIn("logo_position", context.exception.message_dict)

    def test_invalid_button_style_fails_validation(self):
        self.customization.button_style = "INVALID"

        with self.assertRaises(ValidationError) as context:
            self.customization.full_clean()

        self.assertIn("button_style", context.exception.message_dict)

    def test_invalid_border_radius_values_fail_validation(self):
        for field_name in (
            "button_border_radius",
            "card_border_radius",
            "input_border_radius",
        ):
            with self.subTest(field=field_name):
                setattr(self.customization, field_name, "INVALID")

                with self.assertRaises(ValidationError) as context:
                    self.customization.full_clean()

                self.assertIn(field_name, context.exception.message_dict)

                setattr(
                    self.customization,
                    field_name,
                    PaymentLinkCheckoutCustomization.BorderRadius.MEDIUM,
                )

    def test_invalid_font_family_fails_validation(self):
        self.customization.font_family = "INVALID"

        with self.assertRaises(ValidationError) as context:
            self.customization.full_clean()

        self.assertIn("font_family", context.exception.message_dict)

    def test_invalid_content_width_fails_validation(self):
        self.customization.content_width = "INVALID"

        with self.assertRaises(ValidationError) as context:
            self.customization.full_clean()

        self.assertIn("content_width", context.exception.message_dict)

    def test_invalid_hex_color_fails_validation(self):
        self.customization.primary_color = "blue"

        with self.assertRaises(ValidationError) as context:
            self.customization.full_clean()

        self.assertIn("primary_color", context.exception.message_dict)

    def test_hex_color_requires_six_digits(self):
        invalid_colors = (
            "#FFF",
            "#12345",
            "#1234567",
            "123456",
            "#GGGGGG",
        )

        for color in invalid_colors:
            with self.subTest(color=color):
                self.customization.primary_color = color

                with self.assertRaises(ValidationError):
                    self.customization.full_clean()

    def test_valid_hex_color_accepts_uppercase_and_lowercase(self):
        for color in ("#A1B2C3", "#a1b2c3"):
            with self.subTest(color=color):
                self.customization.primary_color = color
                self.customization.full_clean()

    def test_logo_width_below_minimum_fails_validation(self):
        self.customization.logo_width = 31

        with self.assertRaises(ValidationError) as context:
            self.customization.full_clean()

        self.assertIn("logo_width", context.exception.message_dict)

    def test_logo_width_above_maximum_fails_validation(self):
        self.customization.logo_width = 481

        with self.assertRaises(ValidationError) as context:
            self.customization.full_clean()

        self.assertIn("logo_width", context.exception.message_dict)

    def test_logo_width_boundary_values_are_valid(self):
        for width in (32, 480):
            with self.subTest(width=width):
                self.customization.logo_width = width
                self.customization.full_clean()

    def test_base_font_size_below_minimum_fails_validation(self):
        self.customization.base_font_size = 11

        with self.assertRaises(ValidationError) as context:
            self.customization.full_clean()

        self.assertIn("base_font_size", context.exception.message_dict)

    def test_base_font_size_above_maximum_fails_validation(self):
        self.customization.base_font_size = 21

        with self.assertRaises(ValidationError) as context:
            self.customization.full_clean()

        self.assertIn("base_font_size", context.exception.message_dict)

    def test_base_font_size_boundary_values_are_valid(self):
        for size in (12, 20):
            with self.subTest(size=size):
                self.customization.base_font_size = size
                self.customization.full_clean()

    def test_heading_font_size_below_minimum_fails_validation(self):
        self.customization.heading_font_size = 17

        with self.assertRaises(ValidationError) as context:
            self.customization.full_clean()

        self.assertIn("heading_font_size", context.exception.message_dict)

    def test_heading_font_size_above_maximum_fails_validation(self):
        self.customization.heading_font_size = 41

        with self.assertRaises(ValidationError) as context:
            self.customization.full_clean()

        self.assertIn("heading_font_size", context.exception.message_dict)

    def test_heading_font_size_boundary_values_are_valid(self):
        for size in (18, 40):
            with self.subTest(size=size):
                self.customization.heading_font_size = size
                self.customization.full_clean()

    def test_logo_is_required_when_logo_display_is_enabled(self):
        self.customization.show_logo = True
        self.customization.logo_url = ""

        with self.assertRaises(ValidationError) as context:
            self.customization.full_clean()

        self.assertIn("logo_url", context.exception.message_dict)

    def test_logo_url_is_not_required_when_logo_display_is_disabled(self):
        self.customization.show_logo = False
        self.customization.logo_url = ""

        self.customization.full_clean()

    def test_cover_image_is_required_when_cover_display_is_enabled(self):
        self.customization.show_cover_image = True
        self.customization.cover_image_url = ""

        with self.assertRaises(ValidationError) as context:
            self.customization.full_clean()

        self.assertIn("cover_image_url", context.exception.message_dict)

    def test_cover_image_url_is_not_required_when_cover_display_is_disabled(self):
        self.customization.show_cover_image = False
        self.customization.cover_image_url = ""

        self.customization.full_clean()

    def test_custom_css_variables_must_be_a_dictionary(self):
        self.customization.custom_css_variables = ["--brand-color"]

        with self.assertRaises(ValidationError) as context:
            self.customization.full_clean()

        self.assertIn(
            "custom_css_variables",
            context.exception.message_dict,
        )

    def test_custom_css_variable_names_must_start_with_double_hyphen(self):
        self.customization.custom_css_variables = {
            "brand-color": "#123456",
        }

        with self.assertRaises(ValidationError) as context:
            self.customization.full_clean()

        self.assertIn(
            "custom_css_variables",
            context.exception.message_dict,
        )

    def test_custom_css_variable_values_must_be_strings_or_numbers(self):
        self.customization.custom_css_variables = {
            "--brand-color": ["#123456"],
        }

        with self.assertRaises(ValidationError) as context:
            self.customization.full_clean()

        self.assertIn(
            "custom_css_variables",
            context.exception.message_dict,
        )

    def test_custom_css_variables_accept_valid_values(self):
        self.customization.custom_css_variables = {
            "--brand-color": "#123456",
            "--spacing": "1rem",
            "--opacity": 0.8,
            "--z-index": 10,
        }

        self.customization.full_clean()

    def test_metadata_must_be_a_dictionary(self):
        self.customization.metadata = ["invalid"]

        with self.assertRaises(ValidationError) as context:
            self.customization.full_clean()

        self.assertIn("metadata", context.exception.message_dict)

    def test_brand_name_rejects_leading_or_trailing_whitespace(self):
        self.customization.brand_name = " Example Brand "

        with self.assertRaises(ValidationError) as context:
            self.customization.full_clean()

        self.assertIn("brand_name", context.exception.message_dict)

    def test_logo_alt_text_rejects_leading_or_trailing_whitespace(self):
        self.customization.logo_alt_text = " Example logo "

        with self.assertRaises(ValidationError) as context:
            self.customization.full_clean()

        self.assertIn("logo_alt_text", context.exception.message_dict)

    def test_footer_text_rejects_leading_or_trailing_whitespace(self):
        self.customization.custom_footer_text = " Footer text "

        with self.assertRaises(ValidationError) as context:
            self.customization.full_clean()

        self.assertIn("custom_footer_text", context.exception.message_dict)

    def test_valid_branding_values_pass_validation(self):
        self.customization.brand_name = "Example Brand"
        self.customization.logo_alt_text = "Example Brand logo"
        self.customization.custom_footer_text = "Thank you for your payment."

        self.customization.full_clean()

    def test_displays_branding_when_brand_name_is_enabled(self):
        self.customization.show_brand_name = True
        self.customization.show_logo = False

        self.assertTrue(self.customization.displays_branding)

    def test_displays_branding_when_logo_is_enabled(self):
        self.customization.show_brand_name = False
        self.customization.show_logo = True

        self.assertTrue(self.customization.displays_branding)

    def test_does_not_display_branding_when_all_branding_is_disabled(self):
        self.customization.show_brand_name = False
        self.customization.show_logo = False

        self.assertFalse(self.customization.displays_branding)

    def test_uses_custom_theme(self):
        self.customization.theme_mode = (
            PaymentLinkCheckoutCustomization.ThemeMode.CUSTOM
        )

        self.assertTrue(self.customization.uses_custom_theme)

    def test_non_custom_theme_does_not_use_custom_theme(self):
        self.customization.theme_mode = (
            PaymentLinkCheckoutCustomization.ThemeMode.DARK
        )

        self.assertFalse(self.customization.uses_custom_theme)

    def test_has_cover_image_when_enabled_and_url_exists(self):
        self.customization.show_cover_image = True
        self.customization.cover_image_url = "https://example.com/cover.jpg"

        self.assertTrue(self.customization.has_cover_image)

    def test_has_no_cover_image_when_disabled(self):
        self.customization.show_cover_image = False
        self.customization.cover_image_url = "https://example.com/cover.jpg"

        self.assertFalse(self.customization.has_cover_image)

    def test_has_no_cover_image_when_url_is_empty(self):
        self.customization.show_cover_image = True
        self.customization.cover_image_url = ""

        self.assertFalse(self.customization.has_cover_image)

    def test_has_logo_when_enabled_and_url_exists(self):
        self.assertTrue(self.customization.has_logo)

    def test_has_no_logo_when_disabled(self):
        self.customization.show_logo = False

        self.assertFalse(self.customization.has_logo)

    def test_has_no_logo_when_url_is_empty(self):
        self.customization.logo_url = ""

        self.assertFalse(self.customization.has_logo)

    def test_is_available_when_enabled_and_checkout_is_available(self):
        with patch.object(
            type(self.customization.checkout),
            "is_available",
            return_value=True,
        ):
            self.assertTrue(self.customization.is_available())

    def test_is_not_available_when_customization_is_disabled(self):
        self.customization.is_enabled = False

        with patch.object(
            type(self.customization.checkout),
            "is_available",
            return_value=True,
        ):
            self.assertFalse(self.customization.is_available())

    def test_is_not_available_when_checkout_is_unavailable(self):
        with patch.object(
            type(self.customization.checkout),
            "is_available",
            return_value=False,
        ):
            self.assertFalse(self.customization.is_available())

    def test_color_palette_contains_all_configured_colors(self):
        palette = self.customization.get_color_palette()

        self.assertEqual(
            palette,
            {
                "primary": self.customization.primary_color,
                "secondary": self.customization.secondary_color,
                "accent": self.customization.accent_color,
                "background": self.customization.page_background_color,
                "surface": self.customization.surface_color,
                "heading": self.customization.heading_color,
                "text": self.customization.body_text_color,
                "muted_text": self.customization.muted_text_color,
                "border": self.customization.border_color,
                "button_background": self.customization.button_background_color,
                "button_text": self.customization.button_text_color,
            },
        )

    def test_typography_settings(self):
        self.customization.font_family = (
            PaymentLinkCheckoutCustomization.FontFamily.INTER
        )
        self.customization.base_font_size = 17
        self.customization.heading_font_size = 30

        self.assertEqual(
            self.customization.get_typography_settings(),
            {
                "font_family": "INTER",
                "base_font_size": 17,
                "heading_font_size": 30,
            },
        )

    def test_branding_settings_include_visible_logo(self):
        settings = self.customization.get_branding_settings()

        self.assertEqual(settings["brand_name"], self.customization.brand_name)
        self.assertTrue(settings["show_brand_name"])
        self.assertTrue(settings["show_logo"])
        self.assertEqual(settings["logo_url"], self.customization.logo_url)
        self.assertEqual(
            settings["logo_alt_text"],
            self.customization.logo_alt_text,
        )
        self.assertEqual(settings["logo_position"], "CENTER")
        self.assertEqual(settings["logo_width"], 160)
        self.assertFalse(settings["show_cover_image"])
        self.assertIsNone(settings["cover_image_url"])

    def test_branding_settings_hide_disabled_logo_url(self):
        self.customization.show_logo = False

        settings = self.customization.get_branding_settings()

        self.assertIsNone(settings["logo_url"])

    def test_branding_settings_include_enabled_cover_image(self):
        self.customization.show_cover_image = True
        self.customization.cover_image_url = "https://example.com/cover.jpg"

        settings = self.customization.get_branding_settings()

        self.assertTrue(settings["show_cover_image"])
        self.assertEqual(
            settings["cover_image_url"],
            "https://example.com/cover.jpg",
        )

    def test_presentation_settings(self):
        settings = self.customization.get_presentation_settings()

        self.assertEqual(settings["theme_mode"], "LIGHT")
        self.assertEqual(settings["button_style"], "SOLID")
        self.assertEqual(settings["button_border_radius"], "MEDIUM")
        self.assertEqual(settings["card_border_radius"], "LARGE")
        self.assertEqual(settings["input_border_radius"], "MEDIUM")
        self.assertEqual(settings["content_width"], "STANDARD")
        self.assertTrue(settings["show_secure_payment_badge"])
        self.assertTrue(settings["show_powered_by"])
        self.assertEqual(settings["custom_footer_text"], "")

    def test_customization_settings_combines_all_settings(self):
        settings = self.customization.get_customization_settings()

        self.assertEqual(
            settings["branding"],
            self.customization.get_branding_settings(),
        )
        self.assertEqual(
            settings["colors"],
            self.customization.get_color_palette(),
        )
        self.assertEqual(
            settings["typography"],
            self.customization.get_typography_settings(),
        )
        self.assertEqual(
            settings["presentation"],
            self.customization.get_presentation_settings(),
        )
        self.assertEqual(
            settings["css_variables"],
            self.customization.custom_css_variables,
        )

    def test_customization_settings_returns_copy_of_css_variables(self):
        self.customization.custom_css_variables = {
            "--brand-color": "#123456",
        }

        settings = self.customization.get_customization_settings()
        settings["css_variables"]["--brand-color"] = "#FFFFFF"

        self.assertEqual(
            self.customization.custom_css_variables["--brand-color"],
            "#123456",
        )

    def test_multiple_customizations_cannot_share_checkout(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                PaymentLinkCheckoutCustomizationFactory(
                    checkout=self.customization.checkout,
                )

    def test_customization_can_be_disabled_and_saved(self):
        self.customization.is_enabled = False
        self.customization.save()
        self.customization.refresh_from_db()

        self.assertFalse(self.customization.is_enabled)

    def test_customization_can_be_updated(self):
        self.customization.brand_name = "Updated Brand"
        self.customization.theme_mode = (
            PaymentLinkCheckoutCustomization.ThemeMode.DARK
        )
        self.customization.primary_color = "#112233"
        self.customization.save()
        self.customization.refresh_from_db()

        self.assertEqual(self.customization.brand_name, "Updated Brand")
        self.assertEqual(self.customization.theme_mode, "DARK")
        self.assertEqual(self.customization.primary_color, "#112233")

    def test_factory_dark_theme_trait(self):
        customization = PaymentLinkCheckoutCustomizationFactory(dark_theme=True)

        self.assertEqual(customization.theme_mode, "DARK")
        self.assertEqual(customization.page_background_color, "#0F172A")
        self.assertEqual(customization.surface_color, "#1E293B")

    def test_factory_custom_theme_trait(self):
        customization = PaymentLinkCheckoutCustomizationFactory(
            custom_theme=True,
        )

        self.assertEqual(customization.theme_mode, "CUSTOM")

    def test_factory_cover_image_trait(self):
        customization = PaymentLinkCheckoutCustomizationFactory(
            with_cover_image=True,
        )

        self.assertTrue(customization.show_cover_image)
        self.assertTrue(customization.cover_image_url)

    def test_factory_without_logo_trait(self):
        customization = PaymentLinkCheckoutCustomizationFactory(
            without_logo=True,
        )

        self.assertFalse(customization.show_logo)
        self.assertEqual(customization.logo_url, "")

    def test_factory_disabled_trait(self):
        customization = PaymentLinkCheckoutCustomizationFactory(disabled=True)

        self.assertFalse(customization.is_enabled)

    def test_model_indexes_are_defined(self):
        index_names = {
            index.name
            for index in PaymentLinkCheckoutCustomization._meta.indexes
        }

        self.assertIn("plcc_org_enabled_idx", index_names)
        self.assertIn("plcc_org_ctx_enabled_idx", index_names)
        self.assertIn("plcc_org_created_idx", index_names)

    def test_model_check_constraints_are_defined(self):
        constraint_names = {
            constraint.name
            for constraint in PaymentLinkCheckoutCustomization._meta.constraints
        }

        self.assertIn("plcc_logo_width_valid", constraint_names)
        self.assertIn("plcc_base_font_size_valid", constraint_names)
        self.assertIn("plcc_heading_font_size_valid", constraint_names)