import uuid

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from core.finance.payment_providers.models.core_provider.payment_provider_status import (
    PaymentProviderStatus,
)
from core.finance.payment_providers.tests.factories.payment_provider_status_factory import (
    PaymentProviderStatusFactory,
)


class TestPaymentProviderStatusModel(TestCase):
    def test_factory_creates_valid_payment_provider_status(self):
        status = PaymentProviderStatusFactory()

        self.assertIsInstance(status, PaymentProviderStatus)
        self.assertIsInstance(status.id, uuid.UUID)
        self.assertTrue(status.pk)
        self.assertTrue(status.code)
        self.assertTrue(status.name)
        self.assertIn(status.status, PaymentProviderStatus.StatusChoices.values)

    def test_factory_generates_unique_codes_and_names(self):
        first = PaymentProviderStatusFactory()
        second = PaymentProviderStatusFactory()

        self.assertNotEqual(first.code, second.code)
        self.assertNotEqual(first.name, second.name)

    def test_factory_generates_distinct_status_choices(self):
        statuses = [
            PaymentProviderStatusFactory()
            for _ in range(len(PaymentProviderStatus.StatusChoices.choices))
        ]

        status_values = [item.status for item in statuses]

        self.assertEqual(
            len(status_values),
            len(set(status_values)),
        )

    def test_factory_system_trait(self):
        status = PaymentProviderStatusFactory(system=True)

        self.assertTrue(status.is_system)

    def test_factory_inactive_trait(self):
        status = PaymentProviderStatusFactory(inactive=True)

        self.assertFalse(status.is_active)

    def test_factory_available_trait(self):
        status = PaymentProviderStatusFactory(available=True)

        self.assertTrue(status.is_available)
        self.assertFalse(status.is_terminal)

    def test_factory_terminal_trait(self):
        status = PaymentProviderStatusFactory(terminal=True)

        self.assertTrue(status.is_terminal)
        self.assertFalse(status.is_available)

    def test_string_representation_returns_name(self):
        status = PaymentProviderStatusFactory(name="Active Provider")

        self.assertEqual(str(status), "Active Provider")

    def test_default_field_values(self):
        status = PaymentProviderStatusFactory()

        self.assertTrue(status.is_active)
        self.assertFalse(status.is_system)
        self.assertFalse(status.is_available)
        self.assertFalse(status.is_terminal)
        self.assertEqual(status.metadata, {})
        self.assertIsNotNone(status.created_at)
        self.assertIsNotNone(status.updated_at)

    def test_metadata_accepts_dictionary(self):
        metadata = {
            "source": "platform",
            "priority": 10,
            "configuration": {"visible": True},
        }
        status = PaymentProviderStatusFactory(metadata=metadata)

        self.assertEqual(status.metadata, metadata)

    def test_metadata_default_is_independent_between_instances(self):
        first = PaymentProviderStatusFactory()
        second = PaymentProviderStatusFactory()

        first.metadata["source"] = "first"

        self.assertEqual(second.metadata, {})

    def test_code_is_normalized_on_save(self):
        status = PaymentProviderStatusFactory(code="  CUSTOM-STATUS  ")

        self.assertEqual(status.code, "custom-status")

    def test_name_is_trimmed_on_save(self):
        status = PaymentProviderStatusFactory(name="  Custom Status  ")

        self.assertEqual(status.name, "Custom Status")

    def test_code_and_name_are_normalized_when_updated(self):
        status = PaymentProviderStatusFactory(
            code="initial-status",
            name="Initial Status",
        )

        status.code = "  UPDATED-STATUS  "
        status.name = "  Updated Status  "
        status.save()

        status.refresh_from_db()

        self.assertEqual(status.code, "updated-status")
        self.assertEqual(status.name, "Updated Status")

    def test_clean_accepts_valid_status(self):
        status = PaymentProviderStatusFactory.build()

        status.full_clean()

    def test_clean_rejects_whitespace_only_code(self):
        status = PaymentProviderStatusFactory.build(code="   ")

        with self.assertRaises(ValidationError) as context:
            status.clean()

        self.assertIn("code", context.exception.message_dict)

    def test_clean_rejects_whitespace_only_name(self):
        status = PaymentProviderStatusFactory.build(name="   ")

        with self.assertRaises(ValidationError) as context:
            status.clean()

        self.assertIn("name", context.exception.message_dict)

    def test_clean_rejects_invalid_status_choice(self):
        status = PaymentProviderStatusFactory.build(status="INVALID")

        with self.assertRaises(ValidationError) as context:
            status.clean()

        self.assertIn("status", context.exception.message_dict)

    def test_clean_rejects_non_dictionary_metadata(self):
        status = PaymentProviderStatusFactory.build(
            metadata=["invalid", "metadata"],
        )

        with self.assertRaises(ValidationError) as context:
            status.clean()

        self.assertIn("metadata", context.exception.message_dict)

    def test_clean_rejects_terminal_status_marked_available(self):
        status = PaymentProviderStatusFactory.build(
            is_terminal=True,
            is_available=True,
        )

        with self.assertRaises(ValidationError) as context:
            status.clean()

        self.assertIn("is_available", context.exception.message_dict)

    def test_clean_accepts_terminal_status_not_available(self):
        status = PaymentProviderStatusFactory.build(
            is_terminal=True,
            is_available=False,
        )

        status.full_clean()

    def test_clean_accepts_available_non_terminal_status(self):
        status = PaymentProviderStatusFactory.build(
            is_terminal=False,
            is_available=True,
        )

        status.full_clean()

    def test_clean_rejects_multiple_invalid_fields(self):
        status = PaymentProviderStatusFactory.build(
            code="   ",
            name="   ",
            status="INVALID",
            metadata=[],
            is_terminal=True,
            is_available=True,
        )

        with self.assertRaises(ValidationError) as context:
            status.clean()

        self.assertEqual(
            set(context.exception.message_dict),
            {"code", "name", "status", "metadata", "is_available"},
        )

    def test_full_clean_rejects_invalid_status_choice(self):
        status = PaymentProviderStatusFactory.build(status="INVALID")

        with self.assertRaises(ValidationError):
            status.full_clean()

    def test_full_clean_rejects_non_dictionary_metadata(self):
        status = PaymentProviderStatusFactory.build(metadata="invalid")

        with self.assertRaises(ValidationError):
            status.full_clean()

    def test_full_clean_rejects_terminal_available_combination(self):
        status = PaymentProviderStatusFactory.build(
            is_terminal=True,
            is_available=True,
        )

        with self.assertRaises(ValidationError):
            status.full_clean()

    def test_code_must_be_unique(self):
        PaymentProviderStatusFactory(code="duplicate-code")

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                PaymentProviderStatusFactory(code="duplicate-code")

    def test_name_must_be_unique(self):
        PaymentProviderStatusFactory(name="Duplicate Name")

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                PaymentProviderStatusFactory(name="Duplicate Name")

    def test_status_choice_must_be_unique(self):
        PaymentProviderStatusFactory(
            status=PaymentProviderStatus.StatusChoices.ACTIVE,
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                PaymentProviderStatusFactory(
                    status=PaymentProviderStatus.StatusChoices.ACTIVE,
                )

    def test_database_rejects_empty_code(self):
        status = PaymentProviderStatusFactory()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                PaymentProviderStatus.objects.filter(pk=status.pk).update(
                    code="",
                )

    def test_database_rejects_empty_name(self):
        status = PaymentProviderStatusFactory()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                PaymentProviderStatus.objects.filter(pk=status.pk).update(
                    name="",
                )

    def test_database_rejects_terminal_available_combination(self):
        status = PaymentProviderStatusFactory()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                PaymentProviderStatus.objects.filter(pk=status.pk).update(
                    is_terminal=True,
                    is_available=True,
                )

    def test_database_accepts_terminal_unavailable_combination(self):
        status = PaymentProviderStatusFactory(
            is_terminal=True,
            is_available=False,
        )

        status.refresh_from_db()

        self.assertTrue(status.is_terminal)
        self.assertFalse(status.is_available)

    def test_database_accepts_available_non_terminal_combination(self):
        status = PaymentProviderStatusFactory(
            is_terminal=False,
            is_available=True,
        )

        status.refresh_from_db()

        self.assertFalse(status.is_terminal)
        self.assertTrue(status.is_available)

    def test_created_at_is_set_on_creation(self):
        status = PaymentProviderStatusFactory()

        self.assertIsNotNone(status.created_at)

    def test_updated_at_is_set_on_creation(self):
        status = PaymentProviderStatusFactory()

        self.assertIsNotNone(status.updated_at)

    def test_updated_at_changes_when_saved(self):
        status = PaymentProviderStatusFactory()
        original_updated_at = status.updated_at

        status.name = "Updated Provider Status"
        status.save()

        status.refresh_from_db()

        self.assertGreaterEqual(
            status.updated_at,
            original_updated_at,
        )

    def test_created_at_does_not_change_on_update(self):
        status = PaymentProviderStatusFactory()
        original_created_at = status.created_at

        status.name = "Updated Provider Status"
        status.save()

        status.refresh_from_db()

        self.assertEqual(status.created_at, original_created_at)

    def test_model_ordering_uses_display_order_then_name(self):
        later = PaymentProviderStatusFactory(
            display_order=2,
            name="Zulu Status",
        )
        earlier_name = PaymentProviderStatusFactory(
            display_order=1,
            name="Beta Status",
        )
        same_order_first = PaymentProviderStatusFactory(
            display_order=1,
            name="Alpha Status",
        )

        statuses = list(PaymentProviderStatus.objects.all())

        self.assertEqual(
            [item.pk for item in statuses],
            [
                same_order_first.pk,
                earlier_name.pk,
                later.pk,
            ],
        )

    def test_model_verbose_names(self):
        self.assertEqual(
            PaymentProviderStatus._meta.verbose_name,
            "Payment Provider Status",
        )
        self.assertEqual(
            PaymentProviderStatus._meta.verbose_name_plural,
            "Payment Provider Statuses",
        )

    def test_model_has_expected_indexes(self):
        index_names = {
            index.name
            for index in PaymentProviderStatus._meta.indexes
        }

        self.assertEqual(
            index_names,
            {
                "pp_status_active_order_idx",
                "pp_status_system_active_idx",
                "pp_status_available_idx",
            },
        )

    def test_model_has_expected_database_constraints(self):
        constraint_names = {
            constraint.name
            for constraint in PaymentProviderStatus._meta.constraints
        }

        self.assertEqual(
            constraint_names,
            {
                "pp_status_code_not_empty",
                "pp_status_name_not_empty",
                "pp_status_terminal_not_available",
            },
        )

    def test_model_primary_key_is_uuid(self):
        status = PaymentProviderStatusFactory()

        self.assertIsInstance(status.pk, uuid.UUID)

    def test_model_status_choices_are_available(self):
        expected_values = {
            "PENDING",
            "UNDER_REVIEW",
            "ACTIVE",
            "INACTIVE",
            "SUSPENDED",
            "DISABLED",
            "MAINTENANCE",
            "DEGRADED",
            "UNAVAILABLE",
            "DEPRECATED",
            "FAILED",
            "RETIRED",
            "OTHER",
        }

        self.assertEqual(
            set(PaymentProviderStatus.StatusChoices.values),
            expected_values,
        )

    def test_status_records_can_be_filtered_by_active_flag(self):
        active = PaymentProviderStatusFactory(is_active=True)
        inactive = PaymentProviderStatusFactory(is_active=False)

        active_records = PaymentProviderStatus.objects.filter(is_active=True)
        inactive_records = PaymentProviderStatus.objects.filter(is_active=False)

        self.assertIn(active, active_records)
        self.assertNotIn(inactive, active_records)
        self.assertIn(inactive, inactive_records)
        self.assertNotIn(active, inactive_records)

    def test_status_records_can_be_filtered_by_system_flag(self):
        system = PaymentProviderStatusFactory(is_system=True)
        custom = PaymentProviderStatusFactory(is_system=False)

        system_records = PaymentProviderStatus.objects.filter(is_system=True)
        custom_records = PaymentProviderStatus.objects.filter(is_system=False)

        self.assertIn(system, system_records)
        self.assertNotIn(custom, system_records)
        self.assertIn(custom, custom_records)
        self.assertNotIn(system, custom_records)

    def test_status_records_can_be_filtered_by_availability(self):
        available = PaymentProviderStatusFactory(is_available=True)
        unavailable = PaymentProviderStatusFactory(is_available=False)

        available_records = PaymentProviderStatus.objects.filter(
            is_available=True,
        )
        unavailable_records = PaymentProviderStatus.objects.filter(
            is_available=False,
        )

        self.assertIn(available, available_records)
        self.assertNotIn(unavailable, available_records)
        self.assertIn(unavailable, unavailable_records)
        self.assertNotIn(available, unavailable_records)

    def test_status_records_can_be_filtered_by_terminal_flag(self):
        terminal = PaymentProviderStatusFactory(terminal=True)
        non_terminal = PaymentProviderStatusFactory(is_terminal=False)

        terminal_records = PaymentProviderStatus.objects.filter(
            is_terminal=True,
        )

        self.assertIn(terminal, terminal_records)
        self.assertNotIn(non_terminal, terminal_records)