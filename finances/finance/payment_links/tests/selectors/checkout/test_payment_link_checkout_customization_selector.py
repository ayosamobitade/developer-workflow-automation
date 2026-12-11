from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone

from core.finance.payment_links.models.checkout.payment_link_checkout_customization import (
    PaymentLinkCheckoutCustomization,
)
from core.finance.payment_links.selectors.checkout.payment_link_checkout_customization_selector import (
    PaymentLinkCheckoutCustomizationSelector,
)
from core.finance.payment_links.tests.factories.payment_link_checkout_customization_factory import (
    PaymentLinkCheckoutCustomizationFactory,
)


class PaymentLinkCheckoutCustomizationSelectorTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.customization = PaymentLinkCheckoutCustomizationFactory()
        cls.checkout = cls.customization.checkout
        cls.payment_link = cls.checkout.payment_link
        cls.organization_id = cls.customization.organization_id
        cls.context_id = cls.customization.context_id

        cls.other_organization_customization = (
            PaymentLinkCheckoutCustomizationFactory()
        )

        cls.disabled_customization = (
            PaymentLinkCheckoutCustomizationFactory(
                is_enabled=False,
            )
        )

        cls.dark_customization = PaymentLinkCheckoutCustomizationFactory(
            theme_mode=PaymentLinkCheckoutCustomization.ThemeMode.DARK,
        )

        cls.custom_theme_customization = (
            PaymentLinkCheckoutCustomizationFactory(
                theme_mode=PaymentLinkCheckoutCustomization.ThemeMode.CUSTOM,
            )
        )

        cls.inter_customization = PaymentLinkCheckoutCustomizationFactory(
            font_family=PaymentLinkCheckoutCustomization.FontFamily.INTER,
        )

        cls.with_cover_customization = (
            PaymentLinkCheckoutCustomizationFactory(
                show_cover_image=True,
                cover_image_url="https://example.com/cover.jpg",
            )
        )

        cls.with_custom_css_customization = (
            PaymentLinkCheckoutCustomizationFactory(
                custom_css_variables={
                    "--brand-primary": "#2563EB",
                    "--brand-spacing": "1rem",
                },
            )
        )

        cls.with_footer_customization = (
            PaymentLinkCheckoutCustomizationFactory(
                custom_footer_text="Thank you for your payment.",
            )
        )

    def test_base_queryset_selects_related_checkout_and_payment_link(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.base_queryset()

        with self.assertNumQueries(1):
            customization = queryset.get(pk=self.customization.pk)
            self.assertEqual(
                customization.checkout.pk,
                self.checkout.pk,
            )
            self.assertEqual(
                customization.checkout.payment_link.pk,
                self.payment_link.pk,
            )

    def test_scope_queryset_filters_by_organization(self):
        queryset = PaymentLinkCheckoutCustomizationSelector._scope_queryset(
            PaymentLinkCheckoutCustomization.objects.all(),
            organization_id=self.organization_id,
        )

        self.assertTrue(
            queryset.filter(pk=self.customization.pk).exists()
        )
        self.assertFalse(
            queryset.filter(
                pk=self.other_organization_customization.pk,
            ).exists()
        )

    def test_scope_queryset_filters_by_context(self):
        queryset = PaymentLinkCheckoutCustomizationSelector._scope_queryset(
            PaymentLinkCheckoutCustomization.objects.all(),
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        self.assertTrue(
            queryset.filter(pk=self.customization.pk).exists()
        )

    def test_scope_queryset_without_optional_scope_returns_all_records(self):
        queryset = PaymentLinkCheckoutCustomizationSelector._scope_queryset(
            PaymentLinkCheckoutCustomization.objects.all(),
        )

        self.assertEqual(
            queryset.count(),
            PaymentLinkCheckoutCustomization.objects.count(),
        )

    def test_normalize_limit_accepts_none(self):
        self.assertIsNone(
            PaymentLinkCheckoutCustomizationSelector._normalize_limit(None)
        )

    def test_normalize_limit_accepts_non_negative_integer(self):
        self.assertEqual(
            PaymentLinkCheckoutCustomizationSelector._normalize_limit(5),
            5,
        )

    def test_normalize_limit_rejects_negative_integer(self):
        with self.assertRaises(ValueError):
            PaymentLinkCheckoutCustomizationSelector._normalize_limit(-1)

    def test_normalize_limit_rejects_boolean(self):
        with self.assertRaises(ValueError):
            PaymentLinkCheckoutCustomizationSelector._normalize_limit(True)

    def test_normalize_limit_rejects_non_integer(self):
        for value in ("5", 1.5, [], {}):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    PaymentLinkCheckoutCustomizationSelector._normalize_limit(
                        value
                    )

    def test_normalize_values_returns_empty_tuple_for_none(self):
        self.assertEqual(
            PaymentLinkCheckoutCustomizationSelector._normalize_values(None),
            (),
        )

    def test_normalize_values_wraps_string(self):
        self.assertEqual(
            PaymentLinkCheckoutCustomizationSelector._normalize_values(
                "LIGHT"
            ),
            ("LIGHT",),
        )

    def test_normalize_values_removes_falsey_values(self):
        self.assertEqual(
            PaymentLinkCheckoutCustomizationSelector._normalize_values(
                ["LIGHT", "", None, "DARK"]
            ),
            ("LIGHT", "DARK"),
        )

    def test_get_by_id_returns_matching_customization(self):
        result = PaymentLinkCheckoutCustomizationSelector.get_by_id(
            self.customization.pk,
        )

        self.assertEqual(result, self.customization)

    def test_get_by_id_returns_none_for_unknown_id(self):
        result = PaymentLinkCheckoutCustomizationSelector.get_by_id(
            "00000000-0000-0000-0000-000000000000",
        )

        self.assertIsNone(result)

    def test_get_by_id_respects_organization_scope(self):
        result = PaymentLinkCheckoutCustomizationSelector.get_by_id(
            self.customization.pk,
            organization_id=self.other_organization_customization.organization_id,
        )

        self.assertIsNone(result)

    def test_get_by_id_respects_context_scope(self):
        result = PaymentLinkCheckoutCustomizationSelector.get_by_id(
            self.customization.pk,
            organization_id=self.organization_id,
            context_id=self.other_organization_customization.context_id,
        )

        if self.context_id != self.other_organization_customization.context_id:
            self.assertIsNone(result)

    def test_get_all_returns_customizations(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_all()

        self.assertIn(self.customization, queryset)
        self.assertIn(self.disabled_customization, queryset)

    def test_get_all_filters_by_organization(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_all(
            organization_id=self.organization_id,
        )

        self.assertTrue(
            queryset.filter(pk=self.customization.pk).exists()
        )
        self.assertFalse(
            queryset.filter(
                pk=self.other_organization_customization.pk,
            ).exists()
        )

    def test_get_all_filters_by_context(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_all(
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        self.assertTrue(
            queryset.filter(pk=self.customization.pk).exists()
        )

    def test_get_by_organization_returns_organization_records(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_by_organization(
            self.organization_id,
        )

        self.assertTrue(
            queryset.filter(pk=self.customization.pk).exists()
        )
        self.assertFalse(
            queryset.filter(
                pk=self.other_organization_customization.pk,
            ).exists()
        )

    def test_get_by_organization_can_filter_by_context(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_by_organization(
            self.organization_id,
            context_id=self.context_id,
        )

        self.assertTrue(
            queryset.filter(pk=self.customization.pk).exists()
        )

    def test_get_by_context_returns_matching_records(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_by_context(
            self.organization_id,
            self.context_id,
        )

        self.assertTrue(
            queryset.filter(pk=self.customization.pk).exists()
        )

    def test_get_without_context_returns_records_without_context(self):
        customization = PaymentLinkCheckoutCustomizationFactory(
            context_id=None,
        )

        queryset = PaymentLinkCheckoutCustomizationSelector.get_without_context(
            customization.organization_id,
        )

        self.assertIn(customization, queryset)
        self.assertFalse(
            queryset.filter(context_id__isnull=False).exists()
        )

    def test_get_by_checkout_returns_matching_customization(self):
        result = PaymentLinkCheckoutCustomizationSelector.get_by_checkout(
            self.checkout.pk,
        )

        self.assertEqual(result, self.customization)

    def test_get_by_checkout_returns_none_for_unknown_checkout(self):
        result = PaymentLinkCheckoutCustomizationSelector.get_by_checkout(
            "00000000-0000-0000-0000-000000000000",
        )

        self.assertIsNone(result)

    def test_get_by_checkout_respects_organization_scope(self):
        result = PaymentLinkCheckoutCustomizationSelector.get_by_checkout(
            self.checkout.pk,
            organization_id=self.other_organization_customization.organization_id,
        )

        self.assertIsNone(result)

    def test_get_by_payment_link_returns_matching_customization(self):
        result = PaymentLinkCheckoutCustomizationSelector.get_by_payment_link(
            self.payment_link.pk,
        )

        self.assertEqual(result, self.customization)

    def test_get_by_payment_link_respects_organization_scope(self):
        result = PaymentLinkCheckoutCustomizationSelector.get_by_payment_link(
            self.payment_link.pk,
            organization_id=self.other_organization_customization.organization_id,
        )

        self.assertIsNone(result)

    def test_get_enabled_returns_only_enabled_records(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_enabled()

        self.assertIn(self.customization, queryset)
        self.assertNotIn(self.disabled_customization, queryset)

    def test_get_enabled_respects_organization_scope(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_enabled(
            organization_id=self.organization_id,
        )

        self.assertTrue(
            queryset.filter(pk=self.customization.pk).exists()
        )
        self.assertFalse(
            queryset.filter(
                pk=self.other_organization_customization.pk,
            ).exists()
        )

    def test_get_disabled_returns_only_disabled_records(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_disabled()

        self.assertIn(self.disabled_customization, queryset)
        self.assertNotIn(self.customization, queryset)

    def test_get_by_theme_mode_returns_matching_records(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_by_theme_mode(
            PaymentLinkCheckoutCustomization.ThemeMode.DARK,
        )

        self.assertIn(self.dark_customization, queryset)
        self.assertNotIn(self.custom_theme_customization, queryset)

    def test_get_by_font_family_returns_matching_records(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_by_font_family(
            PaymentLinkCheckoutCustomization.FontFamily.INTER,
        )

        self.assertIn(self.inter_customization, queryset)
        self.assertNotIn(self.customization, queryset)

    def test_get_using_custom_theme_returns_custom_theme_records(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_using_custom_theme()

        self.assertIn(self.custom_theme_customization, queryset)
        self.assertNotIn(self.dark_customization, queryset)

    def test_get_with_branding_returns_branding_records(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_with_branding()

        self.assertIn(self.customization, queryset)

    def test_get_with_logo_returns_records_with_visible_logo(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_with_logo()

        self.assertIn(self.customization, queryset)
        self.assertNotIn(self.disabled_customization, queryset)

    def test_get_with_cover_image_returns_records_with_visible_cover(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_with_cover_image()

        self.assertIn(self.with_cover_customization, queryset)
        self.assertNotIn(self.customization, queryset)

    def test_get_with_custom_css_returns_records_with_css_variables(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_with_custom_css()

        self.assertIn(self.with_custom_css_customization, queryset)
        self.assertNotIn(self.customization, queryset)

    def test_filter_customizations_filters_by_checkout(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.filter_customizations(
            checkout_id=self.checkout.pk,
        )

        self.assertIn(self.customization, queryset)
        self.assertNotIn(self.disabled_customization, queryset)

    def test_filter_customizations_filters_by_payment_link(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.filter_customizations(
            payment_link_id=self.payment_link.pk,
        )

        self.assertIn(self.customization, queryset)

    def test_filter_customizations_filters_by_enabled_status(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.filter_customizations(
            is_enabled=False,
        )

        self.assertIn(self.disabled_customization, queryset)
        self.assertNotIn(self.customization, queryset)

    def test_filter_customizations_filters_by_theme_mode(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.filter_customizations(
            theme_mode=PaymentLinkCheckoutCustomization.ThemeMode.DARK,
        )

        self.assertIn(self.dark_customization, queryset)
        self.assertNotIn(self.customization, queryset)

    def test_filter_customizations_filters_by_multiple_theme_modes(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.filter_customizations(
            theme_modes=[
                PaymentLinkCheckoutCustomization.ThemeMode.DARK,
                PaymentLinkCheckoutCustomization.ThemeMode.CUSTOM,
            ],
        )

        self.assertIn(self.dark_customization, queryset)
        self.assertIn(self.custom_theme_customization, queryset)
        self.assertNotIn(self.customization, queryset)

    def test_filter_customizations_accepts_single_theme_mode_string(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.filter_customizations(
            theme_modes=PaymentLinkCheckoutCustomization.ThemeMode.DARK,
        )

        self.assertIn(self.dark_customization, queryset)

    def test_filter_customizations_filters_by_font_family(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.filter_customizations(
            font_family=PaymentLinkCheckoutCustomization.FontFamily.INTER,
        )

        self.assertIn(self.inter_customization, queryset)

    def test_filter_customizations_filters_by_multiple_font_families(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.filter_customizations(
            font_families=[
                PaymentLinkCheckoutCustomization.FontFamily.INTER,
                PaymentLinkCheckoutCustomization.FontFamily.SYSTEM,
            ],
        )

        self.assertIn(self.inter_customization, queryset)
        self.assertIn(self.customization, queryset)

    def test_filter_customizations_filters_by_presentation_options(self):
        customization = PaymentLinkCheckoutCustomizationFactory(
            button_style=PaymentLinkCheckoutCustomization.ButtonStyle.OUTLINE,
            logo_position=PaymentLinkCheckoutCustomization.LogoPosition.LEFT,
            content_width=PaymentLinkCheckoutCustomization.ContentWidth.WIDE,
        )

        queryset = PaymentLinkCheckoutCustomizationSelector.filter_customizations(
            button_style=PaymentLinkCheckoutCustomization.ButtonStyle.OUTLINE,
            logo_position=PaymentLinkCheckoutCustomization.LogoPosition.LEFT,
            content_width=PaymentLinkCheckoutCustomization.ContentWidth.WIDE,
        )

        self.assertIn(customization, queryset)

    def test_filter_customizations_filters_boolean_presentation_fields(self):
        customization = PaymentLinkCheckoutCustomizationFactory(
            show_brand_name=False,
            show_secure_payment_badge=False,
            show_powered_by=False,
        )

        queryset = PaymentLinkCheckoutCustomizationSelector.filter_customizations(
            show_brand_name=False,
            show_secure_payment_badge=False,
            show_powered_by=False,
        )

        self.assertIn(customization, queryset)

    def test_filter_customizations_filters_show_logo(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.filter_customizations(
            show_logo=False,
        )

        self.assertTrue(
            all(not item.show_logo for item in queryset)
        )

    def test_filter_customizations_filters_show_cover_image(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.filter_customizations(
            show_cover_image=True,
        )

        self.assertIn(self.with_cover_customization, queryset)

    def test_filter_customizations_filters_custom_theme_true(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.filter_customizations(
            uses_custom_theme=True,
        )

        self.assertIn(self.custom_theme_customization, queryset)
        self.assertNotIn(self.dark_customization, queryset)

    def test_filter_customizations_filters_custom_theme_false(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.filter_customizations(
            uses_custom_theme=False,
        )

        self.assertNotIn(self.custom_theme_customization, queryset)
        self.assertIn(self.dark_customization, queryset)

    def test_filter_customizations_filters_has_logo_true(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.filter_customizations(
            has_logo=True,
        )

        self.assertIn(self.customization, queryset)
        self.assertNotIn(self.disabled_customization, queryset)

    def test_filter_customizations_filters_has_logo_false(self):
        customization = PaymentLinkCheckoutCustomizationFactory(
            show_logo=False,
            logo_url="",
        )

        queryset = PaymentLinkCheckoutCustomizationSelector.filter_customizations(
            has_logo=False,
        )

        self.assertIn(customization, queryset)

    def test_filter_customizations_filters_has_cover_image_true(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.filter_customizations(
            has_cover_image=True,
        )

        self.assertIn(self.with_cover_customization, queryset)

    def test_filter_customizations_filters_has_cover_image_false(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.filter_customizations(
            has_cover_image=False,
        )

        self.assertIn(self.customization, queryset)

    def test_filter_customizations_filters_created_date_range(self):
        now = timezone.now()

        queryset = PaymentLinkCheckoutCustomizationSelector.filter_customizations(
            created_after=now - timedelta(days=1),
            created_before=now + timedelta(days=1),
        )

        self.assertIn(self.customization, queryset)

    def test_filter_customizations_filters_updated_date_range(self):
        now = timezone.now()

        queryset = PaymentLinkCheckoutCustomizationSelector.filter_customizations(
            updated_after=now - timedelta(days=1),
            updated_before=now + timedelta(days=1),
        )

        self.assertIn(self.customization, queryset)

    def test_filter_customizations_searches_brand_name(self):
        customization = PaymentLinkCheckoutCustomizationFactory(
            brand_name="Unique Brand Search",
        )

        queryset = PaymentLinkCheckoutCustomizationSelector.filter_customizations(
            search="Unique Brand Search",
        )

        self.assertIn(customization, queryset)

    def test_filter_customizations_searches_logo_alt_text(self):
        customization = PaymentLinkCheckoutCustomizationFactory(
            logo_alt_text="Unique Logo Description",
        )

        queryset = PaymentLinkCheckoutCustomizationSelector.filter_customizations(
            search="Unique Logo Description",
        )

        self.assertIn(customization, queryset)

    def test_filter_customizations_searches_custom_footer(self):
        customization = PaymentLinkCheckoutCustomizationFactory(
            custom_footer_text="Unique Footer Search",
        )

        queryset = PaymentLinkCheckoutCustomizationSelector.filter_customizations(
            search="Unique Footer Search",
        )

        self.assertIn(customization, queryset)

    def test_filter_customizations_searches_payment_link_name(self):
        self.payment_link.name = "Unique Payment Link Search"
        self.payment_link.save(update_fields=["name"])

        queryset = PaymentLinkCheckoutCustomizationSelector.filter_customizations(
            search="Unique Payment Link Search",
        )

        self.assertIn(self.customization, queryset)

    def test_filter_customizations_searches_payment_link_title(self):
        self.payment_link.title = "Unique Payment Link Title"
        self.payment_link.save(update_fields=["title"])

        queryset = PaymentLinkCheckoutCustomizationSelector.filter_customizations(
            search="Unique Payment Link Title",
        )

        self.assertIn(self.customization, queryset)

    def test_filter_customizations_searches_payment_link_public_token(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.filter_customizations(
            search=self.payment_link.public_token,
        )

        self.assertIn(self.customization, queryset)

    def test_filter_customizations_ignores_blank_search(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.filter_customizations(
            search="   ",
        )

        self.assertIn(self.customization, queryset)

    def test_filter_customizations_combines_organization_and_context_scope(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.filter_customizations(
            organization_id=self.organization_id,
            context_id=self.context_id,
            is_enabled=True,
        )

        self.assertIn(self.customization, queryset)

    def test_get_recent_respects_limit(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_recent(
            limit=2,
        )

        self.assertLessEqual(queryset.count(), 2)

    def test_get_recent_accepts_unlimited_limit(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_recent(
            limit=None,
        )

        self.assertEqual(
            queryset.count(),
            PaymentLinkCheckoutCustomization.objects.count(),
        )

    def test_get_recent_rejects_invalid_limit(self):
        with self.assertRaises(ValueError):
            PaymentLinkCheckoutCustomizationSelector.get_recent(limit=-1)

    def test_get_recent_enabled_returns_enabled_records(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_recent_enabled(
            limit=10,
        )

        self.assertIn(self.customization, queryset)
        self.assertNotIn(self.disabled_customization, queryset)

    def test_get_recent_enabled_respects_limit(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_recent_enabled(
            limit=1,
        )

        self.assertLessEqual(queryset.count(), 1)

    def test_get_recent_for_checkout_returns_matching_record(self):
        result = PaymentLinkCheckoutCustomizationSelector.get_recent_for_checkout(
            self.checkout.pk,
        )

        self.assertEqual(result, self.customization)

    def test_get_recent_for_checkout_returns_none_when_not_found(self):
        result = PaymentLinkCheckoutCustomizationSelector.get_recent_for_checkout(
            "00000000-0000-0000-0000-000000000000",
        )

        self.assertIsNone(result)

    def test_get_recent_for_checkout_respects_scope(self):
        result = PaymentLinkCheckoutCustomizationSelector.get_recent_for_checkout(
            self.checkout.pk,
            organization_id=self.other_organization_customization.organization_id,
        )

        self.assertIsNone(result)

    def test_get_recent_for_payment_link_returns_matching_record(self):
        result = PaymentLinkCheckoutCustomizationSelector.get_recent_for_payment_link(
            self.payment_link.pk,
        )

        self.assertEqual(result, self.customization)

    def test_get_recent_for_payment_link_returns_none_when_not_found(self):
        result = PaymentLinkCheckoutCustomizationSelector.get_recent_for_payment_link(
            "00000000-0000-0000-0000-000000000000",
        )

        self.assertIsNone(result)

    def test_get_recent_for_payment_link_respects_scope(self):
        result = PaymentLinkCheckoutCustomizationSelector.get_recent_for_payment_link(
            self.payment_link.pk,
            organization_id=self.other_organization_customization.organization_id,
        )

        self.assertIsNone(result)

    def test_get_with_custom_footer_returns_non_empty_footer_records(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_with_custom_footer()

        self.assertIn(self.with_footer_customization, queryset)
        self.assertNotIn(self.customization, queryset)

    def test_get_with_secure_payment_badge_returns_enabled_badge_records(self):
        queryset = (
            PaymentLinkCheckoutCustomizationSelector
            .get_with_secure_payment_badge()
        )

        self.assertIn(self.customization, queryset)

    def test_get_with_powered_by_returns_powered_by_records(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_with_powered_by()

        self.assertIn(self.customization, queryset)

    def test_get_available_returns_enabled_checkout_and_active_link(self):
        self.payment_link.is_active = True
        self.payment_link.status = "ACTIVE"
        self.payment_link.save(
            update_fields=["is_active", "status"]
        )

        self.checkout.is_enabled = True
        self.checkout.save(update_fields=["is_enabled"])

        self.customization.is_enabled = True
        self.customization.save(update_fields=["is_enabled"])

        queryset = PaymentLinkCheckoutCustomizationSelector.get_available(
            organization_id=self.organization_id,
        )

        self.assertIn(self.customization, queryset)

    def test_get_available_excludes_disabled_customization(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_available()

        self.assertNotIn(self.disabled_customization, queryset)

    def test_get_unavailable_includes_disabled_customization(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_unavailable()

        self.assertIn(self.disabled_customization, queryset)

    def test_get_unavailable_excludes_fully_available_customization(self):
        self.payment_link.is_active = True
        self.payment_link.status = "ACTIVE"
        self.payment_link.save(
            update_fields=["is_active", "status"]
        )

        self.checkout.is_enabled = True
        self.checkout.save(update_fields=["is_enabled"])

        self.customization.is_enabled = True
        self.customization.save(update_fields=["is_enabled"])

        queryset = PaymentLinkCheckoutCustomizationSelector.get_unavailable()

        self.assertNotIn(self.customization, queryset)

    def test_get_created_between_returns_records_in_range(self):
        start = timezone.now() - timedelta(days=1)
        end = timezone.now() + timedelta(days=1)

        queryset = PaymentLinkCheckoutCustomizationSelector.get_created_between(
            start,
            end,
        )

        self.assertIn(self.customization, queryset)

    def test_get_created_between_rejects_reversed_dates(self):
        start = timezone.now()
        end = start - timedelta(days=1)

        with self.assertRaises(ValueError):
            PaymentLinkCheckoutCustomizationSelector.get_created_between(
                start,
                end,
            )

    def test_get_created_on_date_returns_records_for_date(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_created_on_date(
            timezone.localdate(),
        )

        self.assertIn(self.customization, queryset)

    def test_get_created_on_date_accepts_datetime(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_created_on_date(
            timezone.now(),
        )

        self.assertIn(self.customization, queryset)

    def test_get_created_on_date_rejects_invalid_value(self):
        with self.assertRaises(ValueError):
            PaymentLinkCheckoutCustomizationSelector.get_created_on_date(
                "2026-01-01",
            )

    def test_get_created_today_returns_today_records(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_created_today()

        self.assertIn(self.customization, queryset)

    def test_get_for_checkout_ids_returns_matching_records(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_for_checkout_ids(
            [self.checkout.pk],
        )

        self.assertIn(self.customization, queryset)

    def test_get_for_checkout_ids_accepts_empty_values(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_for_checkout_ids(
            [],
        )

        self.assertFalse(queryset.exists())

    def test_get_for_checkout_ids_accepts_none(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_for_checkout_ids(
            None,
        )

        self.assertFalse(queryset.exists())

    def test_get_for_checkout_ids_accepts_single_string_value(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_for_checkout_ids(
            str(self.checkout.pk),
        )

        self.assertIn(self.customization, queryset)

    def test_get_for_checkout_ids_respects_organization_scope(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_for_checkout_ids(
            [self.checkout.pk],
            organization_id=self.other_organization_customization.organization_id,
        )

        self.assertFalse(queryset.exists())

    def test_get_for_payment_link_ids_returns_matching_records(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_for_payment_link_ids(
            [self.payment_link.pk],
        )

        self.assertIn(self.customization, queryset)

    def test_get_for_payment_link_ids_accepts_empty_values(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_for_payment_link_ids(
            [],
        )

        self.assertFalse(queryset.exists())

    def test_get_for_payment_link_ids_accepts_single_string_value(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_for_payment_link_ids(
            str(self.payment_link.pk),
        )

        self.assertIn(self.customization, queryset)

    def test_get_for_payment_link_ids_respects_organization_scope(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_for_payment_link_ids(
            [self.payment_link.pk],
            organization_id=self.other_organization_customization.organization_id,
        )

        self.assertFalse(queryset.exists())

    def test_count_by_theme_mode_returns_grouped_counts(self):
        results = PaymentLinkCheckoutCustomizationSelector.count_by_theme_mode()

        result_map = {
            item["theme_mode"]: item["total"]
            for item in results
        }

        self.assertGreaterEqual(
            result_map.get(
                PaymentLinkCheckoutCustomization.ThemeMode.DARK,
                0,
            ),
            1,
        )
        self.assertGreaterEqual(
            result_map.get(
                PaymentLinkCheckoutCustomization.ThemeMode.CUSTOM,
                0,
            ),
            1,
        )

    def test_count_by_font_family_returns_grouped_counts(self):
        results = PaymentLinkCheckoutCustomizationSelector.count_by_font_family()

        result_map = {
            item["font_family"]: item["total"]
            for item in results
        }

        self.assertGreaterEqual(
            result_map.get(
                PaymentLinkCheckoutCustomization.FontFamily.INTER,
                0,
            ),
            1,
        )

    def test_count_by_button_style_returns_grouped_counts(self):
        results = PaymentLinkCheckoutCustomizationSelector.count_by_button_style()

        self.assertTrue(
            all(
                "button_style" in item and "total" in item
                for item in results
            )
        )

    def test_count_by_logo_position_returns_grouped_counts(self):
        results = PaymentLinkCheckoutCustomizationSelector.count_by_logo_position()

        self.assertTrue(
            all(
                "logo_position" in item and "total" in item
                for item in results
            )
        )

    def test_count_by_content_width_returns_grouped_counts(self):
        results = PaymentLinkCheckoutCustomizationSelector.count_by_content_width()

        self.assertTrue(
            all(
                "content_width" in item and "total" in item
                for item in results
            )
        )

    def test_get_distinct_theme_modes_returns_distinct_values(self):
        values = list(
            PaymentLinkCheckoutCustomizationSelector.get_distinct_theme_modes()
        )

        self.assertIn(
            PaymentLinkCheckoutCustomization.ThemeMode.DARK,
            values,
        )
        self.assertEqual(len(values), len(set(values)))

    def test_get_distinct_font_families_returns_distinct_values(self):
        values = list(
            PaymentLinkCheckoutCustomizationSelector.get_distinct_font_families()
        )

        self.assertIn(
            PaymentLinkCheckoutCustomization.FontFamily.INTER,
            values,
        )
        self.assertEqual(len(values), len(set(values)))

    def test_get_distinct_button_styles_returns_distinct_values(self):
        values = list(
            PaymentLinkCheckoutCustomizationSelector.get_distinct_button_styles()
        )

        self.assertTrue(values)
        self.assertEqual(len(values), len(set(values)))

    def test_get_latest_for_checkouts_returns_matching_customization(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_latest_for_checkouts(
            [self.checkout.pk],
        )

        self.assertEqual(
            list(queryset.values_list("pk", flat=True)),
            [self.customization.pk],
        )

    def test_get_latest_for_checkouts_accepts_empty_values(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_latest_for_checkouts(
            [],
        )

        self.assertFalse(queryset.exists())

    def test_get_latest_for_checkouts_respects_organization_scope(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_latest_for_checkouts(
            [self.checkout.pk],
            organization_id=self.other_organization_customization.organization_id,
        )

        self.assertFalse(queryset.exists())

    def test_get_queryset_for_export_filters_by_organization(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_queryset_for_export(
            organization_id=self.organization_id,
        )

        self.assertIn(self.customization, queryset)
        self.assertFalse(
            queryset.filter(
                pk=self.other_organization_customization.pk,
            ).exists()
        )

    def test_get_queryset_for_export_filters_by_context(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_queryset_for_export(
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        self.assertIn(self.customization, queryset)

    def test_get_queryset_for_export_filters_created_range(self):
        now = timezone.now()

        queryset = PaymentLinkCheckoutCustomizationSelector.get_queryset_for_export(
            organization_id=self.organization_id,
            created_after=now - timedelta(days=1),
            created_before=now + timedelta(days=1),
        )

        self.assertIn(self.customization, queryset)

    def test_get_queryset_for_export_filters_theme_modes(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_queryset_for_export(
            organization_id=self.dark_customization.organization_id,
            theme_modes=[
                PaymentLinkCheckoutCustomization.ThemeMode.DARK,
            ],
        )

        self.assertIn(self.dark_customization, queryset)

    def test_get_queryset_for_export_can_exclude_disabled_records(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_queryset_for_export(
            organization_id=self.disabled_customization.organization_id,
            include_disabled=False,
        )

        self.assertNotIn(self.disabled_customization, queryset)

    def test_get_queryset_for_export_includes_disabled_by_default(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_queryset_for_export(
            organization_id=self.disabled_customization.organization_id,
        )

        self.assertIn(self.disabled_customization, queryset)

    def test_get_activity_summary_returns_expected_keys(self):
        summary = PaymentLinkCheckoutCustomizationSelector.get_activity_summary(
            organization_id=self.organization_id,
        )

        expected_keys = {
            "total",
            "enabled",
            "disabled",
            "custom_themes",
            "with_logo",
            "with_cover_image",
            "unique_checkouts",
            "unique_payment_links",
        }

        self.assertEqual(set(summary.keys()), expected_keys)

    def test_get_activity_summary_counts_records(self):
        summary = PaymentLinkCheckoutCustomizationSelector.get_activity_summary(
            organization_id=self.organization_id,
        )

        self.assertGreaterEqual(summary["total"], 1)
        self.assertGreaterEqual(summary["enabled"], 1)
        self.assertGreaterEqual(summary["unique_checkouts"], 1)
        self.assertGreaterEqual(summary["unique_payment_links"], 1)

    def test_get_activity_summary_counts_disabled_records(self):
        summary = PaymentLinkCheckoutCustomizationSelector.get_activity_summary(
            organization_id=self.disabled_customization.organization_id,
        )

        self.assertGreaterEqual(summary["disabled"], 1)

    def test_get_activity_summary_respects_context_scope(self):
        summary = PaymentLinkCheckoutCustomizationSelector.get_activity_summary(
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        self.assertGreaterEqual(summary["total"], 1)

    def test_get_activity_summary_respects_date_range(self):
        now = timezone.now()

        summary = PaymentLinkCheckoutCustomizationSelector.get_activity_summary(
            organization_id=self.organization_id,
            created_after=now - timedelta(days=1),
            created_before=now + timedelta(days=1),
        )

        self.assertGreaterEqual(summary["total"], 1)

    def test_get_queryset_for_enabled_review_returns_enabled_records(self):
        queryset = (
            PaymentLinkCheckoutCustomizationSelector
            .get_queryset_for_enabled_review(self.organization_id)
        )

        self.assertIn(self.customization, queryset)
        self.assertNotIn(self.disabled_customization, queryset)

    def test_get_queryset_for_enabled_review_orders_by_updated_at(self):
        queryset = (
            PaymentLinkCheckoutCustomizationSelector
            .get_queryset_for_enabled_review(self.organization_id)
        )

        self.assertEqual(
            queryset.query.order_by,
            ("-updated_at",),
        )

    def test_get_queryset_for_custom_theme_review_returns_custom_themes(self):
        queryset = (
            PaymentLinkCheckoutCustomizationSelector
            .get_queryset_for_custom_theme_review(
                self.custom_theme_customization.organization_id,
            )
        )

        self.assertIn(self.custom_theme_customization, queryset)
        self.assertNotIn(self.dark_customization, queryset)

    def test_get_queryset_for_branding_review_returns_branding_records(self):
        queryset = (
            PaymentLinkCheckoutCustomizationSelector
            .get_queryset_for_branding_review(self.organization_id)
        )

        self.assertIn(self.customization, queryset)

    def test_selector_methods_return_querysets_where_expected(self):
        queryset_methods = (
            PaymentLinkCheckoutCustomizationSelector.get_all,
            PaymentLinkCheckoutCustomizationSelector.get_enabled,
            PaymentLinkCheckoutCustomizationSelector.get_disabled,
            PaymentLinkCheckoutCustomizationSelector.get_with_branding,
            PaymentLinkCheckoutCustomizationSelector.get_with_logo,
            PaymentLinkCheckoutCustomizationSelector.get_with_cover_image,
            PaymentLinkCheckoutCustomizationSelector.get_with_custom_css,
            PaymentLinkCheckoutCustomizationSelector.get_with_custom_footer,
            PaymentLinkCheckoutCustomizationSelector.get_with_secure_payment_badge,
            PaymentLinkCheckoutCustomizationSelector.get_with_powered_by,
            PaymentLinkCheckoutCustomizationSelector.get_available,
            PaymentLinkCheckoutCustomizationSelector.get_unavailable,
        )

        for method in queryset_methods:
            with self.subTest(method=method.__name__):
                self.assertTrue(
                    hasattr(method(), "query"),
                    f"{method.__name__} should return a QuerySet.",
                )

    def test_related_payment_link_search_does_not_duplicate_customizations(self):
        queryset = (
            PaymentLinkCheckoutCustomizationSelector
            .filter_customizations(search=self.payment_link.name)
        )

        self.assertEqual(
            queryset.filter(pk=self.customization.pk).count(),
            1,
        )

    def test_get_recent_for_checkout_rejects_invalid_limit(self):
        with self.assertRaises(ValueError):
            PaymentLinkCheckoutCustomizationSelector.get_recent_for_checkout(
                self.checkout.pk,
                limit=-1,
            )

    def test_get_recent_for_payment_link_rejects_invalid_limit(self):
        with self.assertRaises(ValueError):
            PaymentLinkCheckoutCustomizationSelector.get_recent_for_payment_link(
                self.payment_link.pk,
                limit=-1,
            )

    def test_get_queryset_for_export_can_filter_multiple_theme_modes(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_queryset_for_export(
            organization_id=self.dark_customization.organization_id,
            theme_modes=(
                PaymentLinkCheckoutCustomization.ThemeMode.DARK,
                PaymentLinkCheckoutCustomization.ThemeMode.CUSTOM,
            ),
        )

        self.assertIn(self.dark_customization, queryset)

    def test_get_latest_for_checkouts_uses_postgresql_distinct_on(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_latest_for_checkouts(
            [self.checkout.pk],
        )

        self.assertEqual(
            queryset.query.distinct_fields,
            ("checkout_id",),
        )

    def test_related_objects_are_available_without_additional_queries(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_all(
            organization_id=self.organization_id,
        )

        with self.assertNumQueries(1):
            customizations = list(queryset)
            for customization in customizations:
                _ = customization.checkout
                _ = customization.checkout.payment_link

    def test_selector_returns_records_in_descending_created_order(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_all()

        created_values = list(
            queryset.values_list("created_at", flat=True)
        )

        self.assertEqual(
            created_values,
            sorted(created_values, reverse=True),
        )

    def test_selector_scoping_prevents_cross_organization_results(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.filter_customizations(
            organization_id=self.organization_id,
        )

        self.assertFalse(
            queryset.filter(
                organization_id=self.other_organization_customization.organization_id,
            ).exists()
        )

    def test_get_available_respects_organization_scope(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_available(
            organization_id=self.organization_id,
        )

        self.assertFalse(
            queryset.filter(
                organization_id=self.other_organization_customization.organization_id,
            ).exists()
        )

    def test_get_unavailable_respects_context_scope(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_unavailable(
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        self.assertTrue(
            all(
                item.organization_id == self.organization_id
                and item.context_id == self.context_id
                for item in queryset
            )
        )

    def test_get_created_between_includes_boundary_values(self):
        customization = PaymentLinkCheckoutCustomizationFactory()

        customization.refresh_from_db()
        queryset = PaymentLinkCheckoutCustomizationSelector.get_created_between(
            customization.created_at,
            customization.created_at,
        )

        self.assertIn(customization, queryset)

    def test_get_activity_summary_returns_zero_counts_for_empty_scope(self):
        summary = PaymentLinkCheckoutCustomizationSelector.get_activity_summary(
            organization_id=self.customization.organization_id,
            context_id="00000000-0000-0000-0000-000000000000",
        )

        self.assertEqual(summary["total"], 0)
        self.assertEqual(summary["enabled"], 0)
        self.assertEqual(summary["disabled"], 0)
        self.assertEqual(summary["custom_themes"], 0)
        self.assertEqual(summary["with_logo"], 0)
        self.assertEqual(summary["with_cover_image"], 0)
        self.assertEqual(summary["unique_checkouts"], 0)
        self.assertEqual(summary["unique_payment_links"], 0)

    def test_get_with_custom_css_respects_organization_scope(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_with_custom_css(
            organization_id=self.with_custom_css_customization.organization_id,
        )

        self.assertIn(self.with_custom_css_customization, queryset)
        self.assertFalse(
            queryset.filter(
                organization_id=self.other_organization_customization.organization_id,
            ).exists()
        )

    def test_filter_customizations_can_combine_multiple_filters(self):
        customization = PaymentLinkCheckoutCustomizationFactory(
            theme_mode=PaymentLinkCheckoutCustomization.ThemeMode.DARK,
            font_family=PaymentLinkCheckoutCustomization.FontFamily.INTER,
            is_enabled=True,
            show_cover_image=True,
            cover_image_url="https://example.com/combined-cover.jpg",
        )

        queryset = PaymentLinkCheckoutCustomizationSelector.filter_customizations(
            organization_id=customization.organization_id,
            theme_mode=PaymentLinkCheckoutCustomization.ThemeMode.DARK,
            font_family=PaymentLinkCheckoutCustomization.FontFamily.INTER,
            is_enabled=True,
            has_cover_image=True,
        )

        self.assertIn(customization, queryset)
        self.assertNotIn(self.customization, queryset)

    def test_filter_customizations_returns_empty_queryset_for_unmatched_filters(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.filter_customizations(
            organization_id=self.organization_id,
            theme_mode="UNKNOWN_THEME",
        )

        self.assertFalse(queryset.exists())

    def test_get_recent_zero_limit_returns_empty_queryset(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_recent(limit=0)

        self.assertEqual(queryset.count(), 0)

    def test_get_recent_enabled_zero_limit_returns_empty_queryset(self):
        queryset = (
            PaymentLinkCheckoutCustomizationSelector.get_recent_enabled(
                limit=0,
            )
        )

        self.assertEqual(queryset.count(), 0)

    def test_get_queryset_for_export_empty_theme_modes_does_not_filter(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_queryset_for_export(
            organization_id=self.organization_id,
            theme_modes=[],
        )

        self.assertIn(self.customization, queryset)

    def test_get_created_on_date_uses_local_date_boundary(self):
        target_date = timezone.localdate()

        queryset = PaymentLinkCheckoutCustomizationSelector.get_created_on_date(
            target_date,
            organization_id=self.organization_id,
        )

        self.assertIn(self.customization, queryset)

    def test_get_available_excludes_inactive_payment_link(self):
        self.payment_link.is_active = False
        self.payment_link.status = "ACTIVE"
        self.payment_link.save(
            update_fields=["is_active", "status"]
        )

        queryset = PaymentLinkCheckoutCustomizationSelector.get_available()

        self.assertNotIn(self.customization, queryset)

    def test_get_available_excludes_non_active_payment_link_status(self):
        self.payment_link.is_active = True
        self.payment_link.status = "DRAFT"
        self.payment_link.save(
            update_fields=["is_active", "status"]
        )

        queryset = PaymentLinkCheckoutCustomizationSelector.get_available()

        self.assertNotIn(self.customization, queryset)

    def test_get_available_excludes_disabled_checkout(self):
        self.checkout.is_enabled = False
        self.checkout.save(update_fields=["is_enabled"])

        queryset = PaymentLinkCheckoutCustomizationSelector.get_available()

        self.assertNotIn(self.customization, queryset)

    def test_get_unavailable_includes_disabled_checkout(self):
        self.checkout.is_enabled = False
        self.checkout.save(update_fields=["is_enabled"])

        queryset = PaymentLinkCheckoutCustomizationSelector.get_unavailable()

        self.assertIn(self.customization, queryset)

    def test_get_unavailable_includes_inactive_payment_link(self):
        self.payment_link.is_active = False
        self.payment_link.save(update_fields=["is_active"])

        queryset = PaymentLinkCheckoutCustomizationSelector.get_unavailable()

        self.assertIn(self.customization, queryset)

    def test_get_unavailable_includes_non_active_payment_link_status(self):
        self.payment_link.status = "DRAFT"
        self.payment_link.save(update_fields=["status"])

        queryset = PaymentLinkCheckoutCustomizationSelector.get_unavailable()

        self.assertIn(self.customization, queryset)

    def test_get_by_context_does_not_include_other_organizations(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_by_context(
            self.organization_id,
            self.context_id,
        )

        self.assertFalse(
            queryset.filter(
                organization_id=self.other_organization_customization.organization_id,
            ).exists()
        )

    def test_get_without_context_is_scoped_to_organization(self):
        customization = PaymentLinkCheckoutCustomizationFactory(
            context_id=None,
        )

        other_customization = (
            PaymentLinkCheckoutCustomizationFactory(context_id=None)
        )

        queryset = PaymentLinkCheckoutCustomizationSelector.get_without_context(
            customization.organization_id,
        )

        self.assertIn(customization, queryset)
        self.assertNotIn(other_customization, queryset)

    def test_get_for_checkout_ids_filters_by_context(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_for_checkout_ids(
            [self.checkout.pk],
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        self.assertIn(self.customization, queryset)

    def test_get_for_payment_link_ids_filters_by_context(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_for_payment_link_ids(
            [self.payment_link.pk],
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        self.assertIn(self.customization, queryset)

    def test_get_queryset_for_enabled_review_respects_context(self):
        queryset = (
            PaymentLinkCheckoutCustomizationSelector
            .get_queryset_for_enabled_review(
                self.organization_id,
                context_id=self.context_id,
            )
        )

        self.assertTrue(
            all(item.context_id == self.context_id for item in queryset)
        )

    def test_get_queryset_for_custom_theme_review_respects_context(self):
        queryset = (
            PaymentLinkCheckoutCustomizationSelector
            .get_queryset_for_custom_theme_review(
                self.custom_theme_customization.organization_id,
                context_id=self.custom_theme_customization.context_id,
            )
        )

        self.assertIn(self.custom_theme_customization, queryset)

    def test_get_queryset_for_branding_review_respects_context(self):
        queryset = (
            PaymentLinkCheckoutCustomizationSelector
            .get_queryset_for_branding_review(
                self.organization_id,
                context_id=self.context_id,
            )
        )

        self.assertTrue(
            all(item.context_id == self.context_id for item in queryset)
        )

    def test_get_recent_for_checkout_limit_one_returns_matching_record(self):
        result = PaymentLinkCheckoutCustomizationSelector.get_recent_for_checkout(
            self.checkout.pk,
            limit=1,
        )

        self.assertEqual(result, self.customization)

    def test_get_recent_for_payment_link_limit_one_returns_matching_record(self):
        result = PaymentLinkCheckoutCustomizationSelector.get_recent_for_payment_link(
            self.payment_link.pk,
            limit=1,
        )

        self.assertEqual(result, self.customization)

    def test_get_distinct_methods_respect_organization_scope(self):
        theme_modes = list(
            PaymentLinkCheckoutCustomizationSelector.get_distinct_theme_modes(
                organization_id=self.organization_id,
            )
        )

        self.assertIn(
            self.customization.theme_mode,
            theme_modes,
        )

    def test_count_methods_respect_organization_scope(self):
        results = (
            PaymentLinkCheckoutCustomizationSelector.count_by_theme_mode(
                organization_id=self.organization_id,
            )
        )

        self.assertGreaterEqual(
            sum(item["total"] for item in results),
            1,
        )

    def test_search_is_case_insensitive(self):
        customization = PaymentLinkCheckoutCustomizationFactory(
            brand_name="Distinctive Checkout Brand",
        )

        queryset = PaymentLinkCheckoutCustomizationSelector.filter_customizations(
            search="distinctive checkout brand",
        )

        self.assertIn(customization, queryset)

    def test_get_with_branding_can_return_show_brand_name_records(self):
        customization = PaymentLinkCheckoutCustomizationFactory(
            show_brand_name=True,
            show_logo=False,
            logo_url="",
        )

        queryset = PaymentLinkCheckoutCustomizationSelector.get_with_branding()

        self.assertIn(customization, queryset)

    def test_get_with_branding_can_return_show_logo_records(self):
        customization = PaymentLinkCheckoutCustomizationFactory(
            show_brand_name=False,
            show_logo=True,
        )

        queryset = PaymentLinkCheckoutCustomizationSelector.get_with_branding()

        self.assertIn(customization, queryset)

    def test_get_with_custom_footer_respects_context_scope(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_with_custom_footer(
            organization_id=self.with_footer_customization.organization_id,
            context_id=self.with_footer_customization.context_id,
        )

        self.assertIn(self.with_footer_customization, queryset)

    def test_get_with_powered_by_can_exclude_disabled_setting(self):
        customization = PaymentLinkCheckoutCustomizationFactory(
            show_powered_by=False,
        )

        queryset = PaymentLinkCheckoutCustomizationSelector.get_with_powered_by()

        self.assertNotIn(customization, queryset)

    def test_get_with_secure_payment_badge_can_exclude_disabled_setting(self):
        customization = PaymentLinkCheckoutCustomizationFactory(
            show_secure_payment_badge=False,
        )

        queryset = (
            PaymentLinkCheckoutCustomizationSelector
            .get_with_secure_payment_badge()
        )

        self.assertNotIn(customization, queryset)

    def test_get_queryset_for_export_returns_queryset(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_queryset_for_export(
            organization_id=self.organization_id,
        )

        self.assertTrue(hasattr(queryset, "query"))

    def test_get_activity_summary_values_are_non_negative_integers(self):
        summary = PaymentLinkCheckoutCustomizationSelector.get_activity_summary(
            organization_id=self.organization_id,
        )

        for value in summary.values():
            self.assertIsInstance(value, int)
            self.assertGreaterEqual(value, 0)

    def test_latest_for_checkouts_returns_queryset(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_latest_for_checkouts(
            [self.checkout.pk],
        )

        self.assertTrue(hasattr(queryset, "query"))

    def test_filter_customizations_uses_related_payment_link_fields(self):
        self.payment_link.name = "Checkout Selector Search Target"
        self.payment_link.save(update_fields=["name"])

        queryset = PaymentLinkCheckoutCustomizationSelector.filter_customizations(
            search="Checkout Selector Search Target",
        )

        self.assertIn(self.customization, queryset)

    def test_selector_queryset_is_lazy(self):
        with self.assertNumQueries(0):
            queryset = PaymentLinkCheckoutCustomizationSelector.get_all(
                organization_id=self.organization_id,
            )

        self.assertTrue(hasattr(queryset, "query"))

    def test_get_by_checkout_returns_none_for_wrong_context(self):
        result = PaymentLinkCheckoutCustomizationSelector.get_by_checkout(
            self.checkout.pk,
            organization_id=self.organization_id,
            context_id="00000000-0000-0000-0000-000000000000",
        )

        self.assertIsNone(result)

    def test_get_by_payment_link_returns_none_for_wrong_context(self):
        result = PaymentLinkCheckoutCustomizationSelector.get_by_payment_link(
            self.payment_link.pk,
            organization_id=self.organization_id,
            context_id="00000000-0000-0000-0000-000000000000",
        )

        self.assertIsNone(result)

    def test_get_recent_orders_by_created_at_descending(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_recent(
            limit=10,
        )

        values = list(queryset.values_list("created_at", flat=True))

        self.assertEqual(values, sorted(values, reverse=True))

    def test_get_recent_enabled_orders_by_created_at_descending(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_recent_enabled(
            limit=10,
        )

        values = list(queryset.values_list("created_at", flat=True))

        self.assertEqual(values, sorted(values, reverse=True))

    def test_get_queryset_for_custom_theme_review_orders_by_updated_at(self):
        queryset = (
            PaymentLinkCheckoutCustomizationSelector
            .get_queryset_for_custom_theme_review(
                self.custom_theme_customization.organization_id,
            )
        )

        self.assertEqual(
            queryset.query.order_by,
            ("-updated_at",),
        )

    def test_get_queryset_for_branding_review_orders_by_updated_at(self):
        queryset = (
            PaymentLinkCheckoutCustomizationSelector
            .get_queryset_for_branding_review(self.organization_id)
        )

        self.assertEqual(
            queryset.query.order_by,
            ("-updated_at",),
        )

    def test_created_between_can_filter_by_organization_and_context(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_created_between(
            timezone.now() - timedelta(days=1),
            timezone.now() + timedelta(days=1),
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        self.assertIn(self.customization, queryset)

    def test_created_on_date_can_filter_by_organization_and_context(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_created_on_date(
            timezone.localdate(),
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        self.assertIn(self.customization, queryset)

    def test_get_available_can_filter_by_context(self):
        self.payment_link.is_active = True
        self.payment_link.status = "ACTIVE"
        self.payment_link.save(
            update_fields=["is_active", "status"]
        )

        self.checkout.is_enabled = True
        self.checkout.save(update_fields=["is_enabled"])

        queryset = PaymentLinkCheckoutCustomizationSelector.get_available(
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        self.assertTrue(
            all(item.context_id == self.context_id for item in queryset)
        )

    def test_get_unavailable_can_filter_by_organization(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_unavailable(
            organization_id=self.disabled_customization.organization_id,
        )

        self.assertIn(self.disabled_customization, queryset)

    def test_filter_customizations_returns_ordered_queryset(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.filter_customizations()

        created_values = list(
            queryset.values_list("created_at", flat=True)
        )

        self.assertEqual(
            created_values,
            sorted(created_values, reverse=True),
        )

    def test_get_for_checkout_ids_preserves_related_object_optimization(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_for_checkout_ids(
            [self.checkout.pk],
        )

        with self.assertNumQueries(1):
            customization = queryset.get()
            _ = customization.checkout
            _ = customization.checkout.payment_link

    def test_get_for_payment_link_ids_preserves_related_object_optimization(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_for_payment_link_ids(
            [self.payment_link.pk],
        )

        with self.assertNumQueries(1):
            customization = queryset.get()
            _ = customization.checkout
            _ = customization.checkout.payment_link

    def test_get_recent_for_checkout_returns_none_for_wrong_organization(self):
        result = PaymentLinkCheckoutCustomizationSelector.get_recent_for_checkout(
            self.checkout.pk,
            organization_id=self.other_organization_customization.organization_id,
        )

        self.assertIsNone(result)

    def test_get_recent_for_payment_link_returns_none_for_wrong_organization(self):
        result = PaymentLinkCheckoutCustomizationSelector.get_recent_for_payment_link(
            self.payment_link.pk,
            organization_id=self.other_organization_customization.organization_id,
        )

        self.assertIsNone(result)

    def test_get_activity_summary_uses_distinct_checkout_and_payment_link_counts(self):
        summary = PaymentLinkCheckoutCustomizationSelector.get_activity_summary(
            organization_id=self.organization_id,
        )

        self.assertLessEqual(
            summary["unique_checkouts"],
            summary["total"],
        )
        self.assertLessEqual(
            summary["unique_payment_links"],
            summary["total"],
        )

    def test_selector_methods_do_not_mutate_database_records(self):
        original_enabled = self.customization.is_enabled
        original_theme = self.customization.theme_mode

        list(
            PaymentLinkCheckoutCustomizationSelector.filter_customizations(
                organization_id=self.organization_id,
                is_enabled=original_enabled,
                theme_mode=original_theme,
            )
        )

        self.customization.refresh_from_db()

        self.assertEqual(self.customization.is_enabled, original_enabled)
        self.assertEqual(self.customization.theme_mode, original_theme)

    def test_get_created_on_date_excludes_records_from_other_dates(self):
        yesterday = timezone.localdate() - timedelta(days=1)

        queryset = PaymentLinkCheckoutCustomizationSelector.get_created_on_date(
            yesterday,
            organization_id=self.organization_id,
        )

        self.assertNotIn(self.customization, queryset)

    def test_get_queryset_for_export_can_return_empty_result(self):
        queryset = PaymentLinkCheckoutCustomizationSelector.get_queryset_for_export(
            organization_id=self.organization_id,
            theme_modes=["NON_EXISTENT_THEME"],
        )

        self.assertFalse(queryset.exists())

    def test_get_distinct_theme_modes_respects_context_scope(self):
        values = list(
            PaymentLinkCheckoutCustomizationSelector.get_distinct_theme_modes(
                organization_id=self.organization_id,
                context_id=self.context_id,
            )
        )

        self.assertIn(self.customization.theme_mode, values)

    def test_count_by_font_family_respects_context_scope(self):
        results = (
            PaymentLinkCheckoutCustomizationSelector.count_by_font_family(
                organization_id=self.organization_id,
                context_id=self.context_id,
            )
        )

        self.assertGreaterEqual(
            sum(item["total"] for item in results),
            1,
        )

    def test_count_by_button_style_respects_context_scope(self):
        results = (
            PaymentLinkCheckoutCustomizationSelector.count_by_button_style(
                organization_id=self.organization_id,
                context_id=self.context_id,
            )
        )

        self.assertGreaterEqual(
            sum(item["total"] for item in results),
            1,
        )

    def test_count_by_logo_position_respects_context_scope(self):
        results = (
            PaymentLinkCheckoutCustomizationSelector.count_by_logo_position(
                organization_id=self.organization_id,
                context_id=self.context_id,
            )
        )

        self.assertGreaterEqual(
            sum(item["total"] for item in results),
            1,
        )

    def test_count_by_content_width_respects_context_scope(self):
        results = (
            PaymentLinkCheckoutCustomizationSelector.count_by_content_width(
                organization_id=self.organization_id,
                context_id=self.context_id,
            )
        )

        self.assertGreaterEqual(
            sum(item["total"] for item in results),
            1,
        )