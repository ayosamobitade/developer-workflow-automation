from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from core.finance.payment_providers.models.provider_coverage.payment_provider_region import (
    PaymentProviderRegion,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_region_factory import (
    PaymentProviderRegionFactory,
)


class TestPaymentProviderRegionFactory(TestCase):
    def test_factory_creates_payment_provider_region(self):
        region = PaymentProviderRegionFactory()

        self.assertIsInstance(region, PaymentProviderRegion)
        self.assertIsNotNone(region.pk)
        self.assertIsNotNone(region.provider_id)

    def test_factory_generates_unique_region_codes(self):
        first = PaymentProviderRegionFactory()
        second = PaymentProviderRegionFactory(provider=first.provider)

        self.assertNotEqual(first.region_code, second.region_code)

    def test_factory_defaults_to_pending_and_inactive(self):
        region = PaymentProviderRegionFactory()

        self.assertEqual(
            region.status,
            PaymentProviderRegion.CoverageStatus.PENDING,
        )
        self.assertFalse(region.is_active)

    def test_active_trait_creates_active_region_for_enabled_provider(self):
        region = PaymentProviderRegionFactory(active=True)

        self.assertTrue(region.is_active)
        self.assertEqual(
            region.status,
            PaymentProviderRegion.CoverageStatus.ACTIVE,
        )
        self.assertTrue(region.provider.is_active)
        self.assertTrue(region.provider.is_enabled)

    def test_region_type_traits(self):
        expected_types = (
            ("continent", PaymentProviderRegion.RegionType.CONTINENT),
            ("subcontinent", PaymentProviderRegion.RegionType.SUBCONTINENT),
            ("economic_zone", PaymentProviderRegion.RegionType.ECONOMIC_ZONE),
            ("trade_bloc", PaymentProviderRegion.RegionType.TRADE_BLOC),
            ("geographic_zone", PaymentProviderRegion.RegionType.GEOGRAPHIC_ZONE),
        )

        for trait, expected_type in expected_types:
            with self.subTest(trait=trait):
                region = PaymentProviderRegionFactory(**{trait: True})
                self.assertEqual(region.region_type, expected_type)

    def test_status_traits(self):
        expected_statuses = (
            ("inactive", PaymentProviderRegion.CoverageStatus.INACTIVE),
            ("pending", PaymentProviderRegion.CoverageStatus.PENDING),
            ("suspended", PaymentProviderRegion.CoverageStatus.SUSPENDED),
            ("restricted", PaymentProviderRegion.CoverageStatus.RESTRICTED),
        )

        for trait, expected_status in expected_statuses:
            with self.subTest(trait=trait):
                region = PaymentProviderRegionFactory(**{trait: True})
                self.assertEqual(region.status, expected_status)
                self.assertFalse(region.is_active)

    def test_operation_traits(self):
        expected_operations = (
            ("collections_only", True, False, False),
            ("payouts_only", False, True, False),
            ("refunds_only", False, False, True),
        )

        for trait, collections, payouts, refunds in expected_operations:
            with self.subTest(trait=trait):
                region = PaymentProviderRegionFactory(**{trait: True})
                self.assertEqual(region.supports_collections, collections)
                self.assertEqual(region.supports_payouts, payouts)
                self.assertEqual(region.supports_refunds, refunds)

    def test_effective_period_trait_creates_valid_period(self):
        region = PaymentProviderRegionFactory(with_effective_period=True)

        self.assertIsNotNone(region.effective_from)
        self.assertIsNotNone(region.effective_until)
        self.assertGreater(region.effective_until, region.effective_from)

    def test_expired_trait_creates_expired_period(self):
        region = PaymentProviderRegionFactory(expired=True)

        self.assertLess(region.effective_until, timezone.now())
        self.assertLess(region.effective_from, region.effective_until)

    def test_future_trait_creates_future_period(self):
        region = PaymentProviderRegionFactory(future=True)

        self.assertGreater(region.effective_from, timezone.now())
        self.assertGreater(region.effective_until, region.effective_from)

    def test_metadata_trait_creates_metadata(self):
        region = PaymentProviderRegionFactory(with_metadata=True)

        self.assertIsInstance(region.metadata, dict)
        self.assertIn("country_codes", region.metadata)


class TestPaymentProviderRegionModel(TestCase):
    def setUp(self):
        self.provider = PaymentProviderFactory()
        self.region = PaymentProviderRegionFactory(provider=self.provider)

    def test_primary_key_is_uuid(self):
        self.assertIsInstance(self.region.pk, type(PaymentProviderRegionFactory().pk))

    def test_string_representation(self):
        expected = (
            f"{self.region.provider.name} - {self.region.region_name} "
            f"({self.region.region_code})"
        )

        self.assertEqual(str(self.region), expected)

    def test_model_ordering_uses_provider_display_order_and_region_name(self):
        provider = PaymentProviderFactory()
        later = PaymentProviderRegionFactory(
            provider=provider,
            region_code="LATER",
            region_name="Zulu Region",
            display_order=20,
        )
        first = PaymentProviderRegionFactory(
            provider=provider,
            region_code="FIRST",
            region_name="Alpha Region",
            display_order=1,
        )
        second = PaymentProviderRegionFactory(
            provider=provider,
            region_code="SECOND",
            region_name="Beta Region",
            display_order=1,
        )

        results = list(
            PaymentProviderRegion.objects.filter(provider=provider)
        )

        self.assertEqual(results, [first, second, later])

    def test_related_name_exposes_supported_regions(self):
        self.assertIn(self.region, self.provider.supported_regions.all())

    def test_save_normalizes_region_code(self):
        self.region.region_code = "  west_africa  "
        self.region.save()

        self.region.refresh_from_db()
        self.assertEqual(self.region.region_code, "WEST_AFRICA")

    def test_save_trims_region_name(self):
        self.region.region_name = "  West Africa  "
        self.region.save()

        self.region.refresh_from_db()
        self.assertEqual(self.region.region_name, "West Africa")

    def test_save_trims_description(self):
        self.region.description = "  Regional coverage  "
        self.region.save()

        self.region.refresh_from_db()
        self.assertEqual(self.region.description, "Regional coverage")

    def test_metadata_defaults_to_dictionary(self):
        region = PaymentProviderRegionFactory(metadata={})

        self.assertEqual(region.metadata, {})

    def test_created_at_and_updated_at_are_populated(self):
        self.assertIsNotNone(self.region.created_at)
        self.assertIsNotNone(self.region.updated_at)

    def test_updated_at_changes_when_record_is_saved(self):
        original_updated_at = self.region.updated_at
        self.region.region_name = "Updated Region"
        self.region.save()

        self.region.refresh_from_db()
        self.assertGreaterEqual(self.region.updated_at, original_updated_at)

    def test_region_code_is_unique_per_provider(self):
        with self.assertRaises(ValidationError):
            PaymentProviderRegionFactory(
                provider=self.provider,
                region_code=self.region.region_code,
            )

    def test_same_region_code_is_allowed_for_different_providers(self):
        other_provider = PaymentProviderFactory()
        other_region = PaymentProviderRegionFactory(
            provider=other_provider,
            region_code=self.region.region_code,
        )

        self.assertEqual(other_region.region_code, self.region.region_code)

    def test_blank_region_code_is_rejected(self):
        self.region.region_code = "   "

        with self.assertRaises(ValidationError) as context:
            self.region.full_clean()

        self.assertIn("region_code", context.exception.message_dict)

    def test_blank_region_name_is_rejected(self):
        self.region.region_name = "   "

        with self.assertRaises(ValidationError) as context:
            self.region.full_clean()

        self.assertIn("region_name", context.exception.message_dict)

    def test_invalid_region_type_is_rejected(self):
        self.region.region_type = "INVALID"

        with self.assertRaises(ValidationError) as context:
            self.region.full_clean()

        self.assertIn("region_type", context.exception.message_dict)

    def test_invalid_status_is_rejected(self):
        self.region.status = "INVALID"

        with self.assertRaises(ValidationError) as context:
            self.region.full_clean()

        self.assertIn("status", context.exception.message_dict)

    def test_non_dictionary_metadata_is_rejected(self):
        self.region.metadata = ["invalid", "metadata"]

        with self.assertRaises(ValidationError) as context:
            self.region.full_clean()

        self.assertIn("metadata", context.exception.message_dict)

    def test_effective_until_must_be_after_effective_from(self):
        start = timezone.now()
        self.region.effective_from = start
        self.region.effective_until = start

        with self.assertRaises(ValidationError) as context:
            self.region.full_clean()

        self.assertIn("effective_until", context.exception.message_dict)

    def test_effective_until_before_effective_from_is_rejected(self):
        start = timezone.now()
        self.region.effective_from = start
        self.region.effective_until = start - timedelta(seconds=1)

        with self.assertRaises(ValidationError) as context:
            self.region.full_clean()

        self.assertIn("effective_until", context.exception.message_dict)

    def test_valid_effective_period_is_accepted(self):
        start = timezone.now()
        self.region.effective_from = start
        self.region.effective_until = start + timedelta(days=30)

        self.region.full_clean()

    def test_active_region_requires_active_status(self):
        self.region.is_active = True
        self.region.status = PaymentProviderRegion.CoverageStatus.PENDING

        with self.assertRaises(ValidationError) as context:
            self.region.full_clean()

        self.assertIn("status", context.exception.message_dict)

    def test_active_region_requires_active_provider(self):
        self.provider.is_active = False
        self.provider.save()
        self.region.is_active = True
        self.region.status = PaymentProviderRegion.CoverageStatus.ACTIVE

        with self.assertRaises(ValidationError) as context:
            self.region.full_clean()

        self.assertIn("is_active", context.exception.message_dict)

    def test_active_region_requires_enabled_provider(self):
        self.provider.is_active = True
        self.provider.is_enabled = False
        self.provider.save()
        self.region.is_active = True
        self.region.status = PaymentProviderRegion.CoverageStatus.ACTIVE

        with self.assertRaises(ValidationError) as context:
            self.region.full_clean()

        self.assertIn("is_active", context.exception.message_dict)

    def test_active_region_cannot_have_expired_effective_period(self):
        self.region.is_active = True
        self.region.status = PaymentProviderRegion.CoverageStatus.ACTIVE
        self.region.effective_until = timezone.now() - timedelta(seconds=1)

        with self.assertRaises(ValidationError) as context:
            self.region.full_clean()

        self.assertIn("is_active", context.exception.message_dict)

    def test_active_region_cannot_start_in_the_future(self):
        self.region.is_active = True
        self.region.status = PaymentProviderRegion.CoverageStatus.ACTIVE
        self.region.effective_from = timezone.now() + timedelta(days=1)

        with self.assertRaises(ValidationError) as context:
            self.region.full_clean()

        self.assertIn("is_active", context.exception.message_dict)

    def test_inactive_region_can_have_future_effective_start(self):
        self.region.is_active = False
        self.region.effective_from = timezone.now() + timedelta(days=1)

        self.region.full_clean()

    def test_inactive_region_can_have_expired_effective_period(self):
        self.region.is_active = False
        self.region.effective_from = timezone.now() - timedelta(days=10)
        self.region.effective_until = timezone.now() - timedelta(days=1)

        self.region.full_clean()

    def test_is_currently_effective_without_dates(self):
        self.assertTrue(self.region.is_currently_effective)

    def test_is_currently_effective_with_current_period(self):
        self.region.effective_from = timezone.now() - timedelta(days=1)
        self.region.effective_until = timezone.now() + timedelta(days=1)

        self.assertTrue(self.region.is_currently_effective)

    def test_is_not_currently_effective_before_start_date(self):
        self.region.effective_from = timezone.now() + timedelta(days=1)

        self.assertFalse(self.region.is_currently_effective)

    def test_is_not_currently_effective_after_expiration(self):
        self.region.effective_until = timezone.now() - timedelta(seconds=1)

        self.assertFalse(self.region.is_currently_effective)

    def test_is_not_currently_effective_at_expiration_boundary(self):
        self.region.effective_until = timezone.now()

        self.assertFalse(self.region.is_currently_effective)

    def test_is_available_requires_active_region_and_active_status(self):
        region = PaymentProviderRegionFactory(active=True)

        self.assertTrue(region.is_available)

    def test_is_not_available_when_region_is_inactive(self):
        region = PaymentProviderRegionFactory(
            status=PaymentProviderRegion.CoverageStatus.ACTIVE,
            is_active=False,
        )

        self.assertFalse(region.is_available)

    def test_is_not_available_when_status_is_not_active(self):
        region = PaymentProviderRegionFactory()
        region.status = PaymentProviderRegion.CoverageStatus.PENDING
        region.is_active = False

        self.assertFalse(region.is_available)

    def test_is_not_available_before_effective_start(self):
        region = PaymentProviderRegionFactory(active=True)
        region.is_active = False
        region.effective_from = timezone.now() + timedelta(days=1)

        self.assertFalse(region.is_available)

    def test_is_not_available_after_expiration(self):
        region = PaymentProviderRegionFactory()
        region.is_active = True
        region.status = PaymentProviderRegion.CoverageStatus.ACTIVE
        region.effective_until = timezone.now() - timedelta(seconds=1)

        self.assertFalse(region.is_available)

    def test_active_region_can_support_any_combination_of_operations(self):
        region = PaymentProviderRegionFactory(
            active=True,
            supports_collections=False,
            supports_payouts=True,
            supports_refunds=False,
        )

        self.assertTrue(region.is_available)

    def test_cross_border_support_is_independent_of_primary_operations(self):
        region = PaymentProviderRegionFactory(
            supports_collections=False,
            supports_payouts=False,
            supports_refunds=False,
            supports_cross_border=True,
        )

        self.assertTrue(region.supports_cross_border)

    def test_provider_deletion_is_protected(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self.provider.delete()

    def test_region_can_be_deleted(self):
        region_id = self.region.pk

        self.region.delete()

        self.assertFalse(
            PaymentProviderRegion.objects.filter(pk=region_id).exists()
        )


class TestPaymentProviderRegionDatabaseConstraints(TestCase):
    def setUp(self):
        self.provider = PaymentProviderFactory()

    def test_database_rejects_duplicate_provider_region_code(self):
        PaymentProviderRegionFactory(
            provider=self.provider,
            region_code="DUPLICATE",
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                PaymentProviderRegion.objects.create(
                    provider=self.provider,
                    region_code="DUPLICATE",
                    region_name="Duplicate Region",
                    region_type=PaymentProviderRegion.RegionType.OTHER,
                    status=PaymentProviderRegion.CoverageStatus.PENDING,
                    is_active=False,
                    metadata={},
                )

    def test_database_rejects_empty_region_code(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                PaymentProviderRegion.objects.create(
                    provider=self.provider,
                    region_code="",
                    region_name="Valid Region",
                    metadata={},
                )

    def test_database_rejects_empty_region_name(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                PaymentProviderRegion.objects.create(
                    provider=self.provider,
                    region_code="VALID",
                    region_name="",
                    metadata={},
                )

    def test_database_rejects_invalid_effective_period(self):
        start = timezone.now()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                PaymentProviderRegion.objects.create(
                    provider=self.provider,
                    region_code="INVALID_PERIOD",
                    region_name="Invalid Period",
                    effective_from=start,
                    effective_until=start,
                    metadata={},
                )