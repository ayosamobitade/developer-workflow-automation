from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from core.finance.payment_providers.models.provider_monitoring.payment_provider_health_check import (
    PaymentProviderHealthCheck,
)
from core.finance.payment_providers.tests.factories.payment_provider_health_check_factory import (
    PaymentProviderHealthCheckFactory,
)


class PaymentProviderHealthCheckModelTests(TestCase):
    def setUp(self):
        self.health_check = PaymentProviderHealthCheckFactory()

    def test_factory_creates_valid_health_check(self):
        self.assertIsInstance(
            self.health_check,
            PaymentProviderHealthCheck,
        )
        self.assertIsNotNone(self.health_check.pk)
        self.assertIsNotNone(self.health_check.provider_id)
        self.assertEqual(
            self.health_check.status,
            PaymentProviderHealthCheck.Status.HEALTHY,
        )
        self.assertTrue(self.health_check.is_successful)

    def test_uuid_primary_key_is_generated(self):
        self.assertIsNotNone(self.health_check.pk)
        self.assertEqual(self.health_check.pk.version, 4)

    def test_default_field_values(self):
        check = PaymentProviderHealthCheckFactory(
            response_status_code=None,
            response_time_ms=None,
            timeout_ms=None,
            completed_at=None,
            endpoint="",
            description="",
            metadata={},
        )

        self.assertEqual(
            check.check_type,
            PaymentProviderHealthCheck.CheckType.API,
        )
        self.assertEqual(
            check.status,
            PaymentProviderHealthCheck.Status.HEALTHY,
        )
        self.assertEqual(
            check.environment,
            PaymentProviderHealthCheck.Environment.LIVE,
        )
        self.assertTrue(check.is_successful)
        self.assertTrue(check.is_active)
        self.assertEqual(check.metadata, {})

    def test_string_representation_uses_name(self):
        self.health_check.name = "API Availability"
        self.health_check.save()

        self.assertEqual(
            str(self.health_check),
            (
                f"{self.health_check.provider_id}: "
                f"API Availability ({self.health_check.status})"
            ),
        )

    def test_string_representation_uses_check_type_when_name_is_empty(self):
        self.health_check.name = ""
        self.health_check.check_type = (
            PaymentProviderHealthCheck.CheckType.CONNECTIVITY
        )
        self.health_check.save()

        self.assertEqual(
            str(self.health_check),
            (
                f"{self.health_check.provider_id}: "
                f"Connectivity ({self.health_check.status})"
            ),
        )

    def test_related_name_returns_provider_health_checks(self):
        self.assertIn(
            self.health_check,
            self.health_check.provider.health_checks.all(),
        )

    def test_provider_deletion_cascades_to_health_checks(self):
        provider = self.health_check.provider
        health_check_id = self.health_check.pk

        provider.delete()

        self.assertFalse(
            PaymentProviderHealthCheck.objects.filter(
                pk=health_check_id
            ).exists()
        )

    def test_model_table_name(self):
        self.assertEqual(
            PaymentProviderHealthCheck._meta.db_table,
            "payment_provider_health_checks",
        )

    def test_model_ordering(self):
        self.assertEqual(
            PaymentProviderHealthCheck._meta.ordering,
            ["-checked_at", "-created_at"],
        )

    def test_model_app_label(self):
        self.assertEqual(
            PaymentProviderHealthCheck._meta.app_label,
            "payment_providers",
        )

    def test_created_and_updated_timestamps_are_set(self):
        self.assertIsNotNone(self.health_check.created_at)
        self.assertIsNotNone(self.health_check.updated_at)

    def test_updated_at_changes_when_record_is_saved(self):
        previous_updated_at = self.health_check.updated_at

        self.health_check.name = "Updated Health Check"
        self.health_check.save()

        self.assertGreaterEqual(
            self.health_check.updated_at,
            previous_updated_at,
        )

    def test_name_is_trimmed_on_save(self):
        self.health_check.name = "  API Health Check  "
        self.health_check.save()

        self.assertEqual(
            self.health_check.name,
            "API Health Check",
        )

    def test_endpoint_is_trimmed_on_save(self):
        self.health_check.endpoint = "  https://api.example.com/health  "
        self.health_check.save()

        self.assertEqual(
            self.health_check.endpoint,
            "https://api.example.com/health",
        )

    def test_description_is_trimmed_on_save(self):
        self.health_check.description = "  Provider is available.  "
        self.health_check.save()

        self.assertEqual(
            self.health_check.description,
            "Provider is available.",
        )

    def test_error_code_is_trimmed_on_save(self):
        check = PaymentProviderHealthCheckFactory(
            error_code="  PROVIDER_ERROR  ",
            status=PaymentProviderHealthCheck.Status.ERROR,
        )

        self.assertEqual(check.error_code, "PROVIDER_ERROR")

    def test_error_message_is_trimmed_on_save(self):
        check = PaymentProviderHealthCheckFactory(
            error_message="  Provider unavailable.  ",
            status=PaymentProviderHealthCheck.Status.ERROR,
        )

        self.assertEqual(
            check.error_message,
            "Provider unavailable.",
        )

    def test_response_summary_is_trimmed_on_save(self):
        self.health_check.response_summary = "  Request successful.  "
        self.health_check.save()

        self.assertEqual(
            self.health_check.response_summary,
            "Request successful.",
        )

    def test_none_metadata_is_normalized_to_empty_dictionary(self):
        self.health_check.metadata = None
        self.health_check.save()

        self.assertEqual(self.health_check.metadata, {})

    def test_metadata_must_be_a_dictionary(self):
        self.health_check.metadata = ["invalid"]

        with self.assertRaises(ValidationError) as context:
            self.health_check.full_clean()

        self.assertIn("metadata", context.exception.message_dict)

    def test_metadata_accepts_nested_json_values(self):
        self.health_check.metadata = {
            "monitor": {
                "version": "2.0",
                "enabled": True,
            },
            "attempts": [1, 2, 3],
        }
        self.health_check.save()

        self.health_check.refresh_from_db()

        self.assertEqual(
            self.health_check.metadata["monitor"]["version"],
            "2.0",
        )
        self.assertEqual(
            self.health_check.metadata["attempts"],
            [1, 2, 3],
        )

    def test_response_time_is_optional(self):
        check = PaymentProviderHealthCheckFactory(
            response_time_ms=None,
        )

        self.assertIsNone(check.response_time_ms)

    def test_timeout_is_optional(self):
        check = PaymentProviderHealthCheckFactory(
            timeout_ms=None,
        )

        self.assertIsNone(check.timeout_ms)

    def test_response_status_code_is_optional(self):
        check = PaymentProviderHealthCheckFactory(
            response_status_code=None,
        )

        self.assertIsNone(check.response_status_code)

    def test_completed_at_is_optional(self):
        check = PaymentProviderHealthCheckFactory(
            completed_at=None,
        )

        self.assertIsNone(check.completed_at)
        self.assertFalse(check.is_completed)

    def test_negative_response_time_fails_validation(self):
        self.health_check.response_time_ms = -1

        with self.assertRaises(ValidationError) as context:
            self.health_check.full_clean()

        self.assertIn(
            "response_time_ms",
            context.exception.message_dict,
        )

    def test_zero_timeout_fails_validation(self):
        self.health_check.timeout_ms = 0

        with self.assertRaises(ValidationError) as context:
            self.health_check.full_clean()

        self.assertIn("timeout_ms", context.exception.message_dict)

    def test_response_status_code_above_599_fails_validation(self):
        self.health_check.response_status_code = 600

        with self.assertRaises(ValidationError) as context:
            self.health_check.full_clean()

        self.assertIn(
            "response_status_code",
            context.exception.message_dict,
        )

    def test_completion_before_check_time_fails_validation(self):
        self.health_check.completed_at = (
            self.health_check.checked_at - timedelta(seconds=1)
        )

        with self.assertRaises(ValidationError) as context:
            self.health_check.full_clean()

        self.assertIn(
            "completed_at",
            context.exception.message_dict,
        )

    def test_completion_equal_to_check_time_is_valid(self):
        self.health_check.completed_at = self.health_check.checked_at
        self.health_check.save()

        self.assertEqual(
            self.health_check.completed_at,
            self.health_check.checked_at,
        )

    def test_healthy_status_sets_successful_true_on_save(self):
        self.health_check.status = PaymentProviderHealthCheck.Status.HEALTHY
        self.health_check.is_successful = False
        self.health_check.save()

        self.assertTrue(self.health_check.is_successful)

    def test_non_healthy_status_sets_successful_false_on_save(self):
        for status in (
            PaymentProviderHealthCheck.Status.DEGRADED,
            PaymentProviderHealthCheck.Status.UNHEALTHY,
            PaymentProviderHealthCheck.Status.ERROR,
            PaymentProviderHealthCheck.Status.SKIPPED,
        ):
            with self.subTest(status=status):
                check = PaymentProviderHealthCheckFactory(
                    status=status,
                    is_successful=True,
                )

                self.assertFalse(check.is_successful)

    def test_healthy_status_with_unsuccessful_flag_fails_clean(self):
        self.health_check.is_successful = False

        with self.assertRaises(ValidationError) as context:
            self.health_check.clean()

        self.assertIn(
            "is_successful",
            context.exception.message_dict,
        )

    def test_degraded_status_with_successful_flag_fails_clean(self):
        self.health_check.status = PaymentProviderHealthCheck.Status.DEGRADED
        self.health_check.is_successful = True

        with self.assertRaises(ValidationError) as context:
            self.health_check.clean()

        self.assertIn(
            "is_successful",
            context.exception.message_dict,
        )

    def test_unhealthy_status_with_successful_flag_fails_clean(self):
        self.health_check.status = PaymentProviderHealthCheck.Status.UNHEALTHY
        self.health_check.is_successful = True

        with self.assertRaises(ValidationError) as context:
            self.health_check.clean()

        self.assertIn(
            "is_successful",
            context.exception.message_dict,
        )

    def test_timeout_status_requires_error_message(self):
        self.health_check.status = PaymentProviderHealthCheck.Status.TIMEOUT
        self.health_check.is_successful = False
        self.health_check.error_message = ""

        with self.assertRaises(ValidationError) as context:
            self.health_check.clean()

        self.assertIn(
            "error_message",
            context.exception.message_dict,
        )

    def test_timeout_factory_trait_creates_valid_record(self):
        check = PaymentProviderHealthCheckFactory(timeout=True)

        self.assertEqual(
            check.status,
            PaymentProviderHealthCheck.Status.TIMEOUT,
        )
        self.assertFalse(check.is_successful)
        self.assertTrue(check.error_message)

    def test_degraded_factory_trait_creates_valid_record(self):
        check = PaymentProviderHealthCheckFactory(degraded=True)

        self.assertEqual(
            check.status,
            PaymentProviderHealthCheck.Status.DEGRADED,
        )
        self.assertFalse(check.is_successful)
        self.assertTrue(check.has_error)

    def test_unhealthy_factory_trait_creates_valid_record(self):
        check = PaymentProviderHealthCheckFactory(unhealthy=True)

        self.assertEqual(
            check.status,
            PaymentProviderHealthCheck.Status.UNHEALTHY,
        )
        self.assertFalse(check.is_successful)
        self.assertTrue(check.is_unhealthy)

    def test_error_factory_trait_creates_valid_record(self):
        check = PaymentProviderHealthCheckFactory(error=True)

        self.assertEqual(
            check.status,
            PaymentProviderHealthCheck.Status.ERROR,
        )
        self.assertFalse(check.is_successful)
        self.assertTrue(check.has_error)

    def test_skipped_factory_trait_creates_valid_record(self):
        check = PaymentProviderHealthCheckFactory(skipped=True)

        self.assertEqual(
            check.status,
            PaymentProviderHealthCheck.Status.SKIPPED,
        )
        self.assertFalse(check.is_successful)

    def test_test_environment_trait(self):
        check = PaymentProviderHealthCheckFactory(
            test_environment=True,
        )

        self.assertEqual(
            check.environment,
            PaymentProviderHealthCheck.Environment.TEST,
        )

    def test_unknown_environment_trait(self):
        check = PaymentProviderHealthCheckFactory(
            unknown_environment=True,
        )

        self.assertEqual(
            check.environment,
            PaymentProviderHealthCheck.Environment.UNKNOWN,
        )

    def test_inactive_trait(self):
        check = PaymentProviderHealthCheckFactory(inactive=True)

        self.assertFalse(check.is_active)

    def test_without_response_trait(self):
        check = PaymentProviderHealthCheckFactory(
            without_response=True,
        )

        self.assertIsNone(check.response_status_code)
        self.assertIsNone(check.response_time_ms)
        self.assertIsNone(check.completed_at)

    def test_with_metadata_trait(self):
        check = PaymentProviderHealthCheckFactory(
            with_metadata=True,
        )

        self.assertEqual(
            check.metadata["source"],
            "automated_monitor",
        )
        self.assertEqual(check.metadata["attempt"], 1)

    def test_duration_ms_prefers_response_time(self):
        self.health_check.response_time_ms = 125
        self.health_check.checked_at = timezone.now()
        self.health_check.completed_at = (
            self.health_check.checked_at + timedelta(seconds=5)
        )

        self.assertEqual(self.health_check.duration_ms, 125)

    def test_duration_ms_uses_timestamps_when_response_time_is_missing(self):
        self.health_check.response_time_ms = None
        self.health_check.checked_at = timezone.now()
        self.health_check.completed_at = (
            self.health_check.checked_at + timedelta(milliseconds=350)
        )

        self.assertEqual(self.health_check.duration_ms, 350)

    def test_duration_ms_returns_none_without_response_or_completion(self):
        self.health_check.response_time_ms = None
        self.health_check.completed_at = None

        self.assertIsNone(self.health_check.duration_ms)

    def test_is_healthy_returns_true_for_successful_healthy_check(self):
        self.assertTrue(self.health_check.is_healthy)

    def test_is_healthy_returns_false_for_non_healthy_check(self):
        check = PaymentProviderHealthCheckFactory(degraded=True)

        self.assertFalse(check.is_healthy)

    def test_is_unhealthy_returns_true_for_unhealthy_statuses(self):
        for status in (
            PaymentProviderHealthCheck.Status.UNHEALTHY,
            PaymentProviderHealthCheck.Status.TIMEOUT,
            PaymentProviderHealthCheck.Status.ERROR,
        ):
            with self.subTest(status=status):
                check = PaymentProviderHealthCheckFactory(
                    status=status,
                    is_successful=False,
                    error_message="Health check failed.",
                )

                self.assertTrue(check.is_unhealthy)

    def test_is_unhealthy_returns_false_for_degraded_status(self):
        check = PaymentProviderHealthCheckFactory(degraded=True)

        self.assertFalse(check.is_unhealthy)

    def test_is_unhealthy_returns_false_for_healthy_status(self):
        self.assertFalse(self.health_check.is_unhealthy)

    def test_has_error_returns_true_when_error_code_exists(self):
        self.health_check.error_code = "PROVIDER_ERROR"

        self.assertTrue(self.health_check.has_error)

    def test_has_error_returns_true_when_error_message_exists(self):
        self.health_check.error_message = "Provider unavailable."

        self.assertTrue(self.health_check.has_error)

    def test_has_error_returns_false_without_error_details(self):
        self.health_check.error_code = ""
        self.health_check.error_message = ""

        self.assertFalse(self.health_check.has_error)

    def test_is_completed_returns_true_when_completed_at_exists(self):
        self.assertTrue(self.health_check.is_completed)

    def test_is_completed_returns_false_without_completed_at(self):
        self.health_check.completed_at = None

        self.assertFalse(self.health_check.is_completed)

    def test_check_type_choices_are_available(self):
        expected_values = {
            "api",
            "connectivity",
            "authentication",
            "payment_initialization",
            "payment_verification",
            "webhook",
            "database",
            "custom",
        }

        self.assertEqual(
            {value for value, _ in PaymentProviderHealthCheck.CheckType.choices},
            expected_values,
        )

    def test_status_choices_are_available(self):
        expected_values = {
            "healthy",
            "degraded",
            "unhealthy",
            "timeout",
            "error",
            "skipped",
        }

        self.assertEqual(
            {value for value, _ in PaymentProviderHealthCheck.Status.choices},
            expected_values,
        )

    def test_environment_choices_are_available(self):
        expected_values = {"test", "live", "unknown"}

        self.assertEqual(
            {
                value
                for value, _ in PaymentProviderHealthCheck.Environment.choices
            },
            expected_values,
        )

    def test_invalid_check_type_fails_validation(self):
        self.health_check.check_type = "invalid"

        with self.assertRaises(ValidationError) as context:
            self.health_check.full_clean()

        self.assertIn("check_type", context.exception.message_dict)

    def test_invalid_status_fails_validation(self):
        self.health_check.status = "invalid"

        with self.assertRaises(ValidationError) as context:
            self.health_check.full_clean()

        self.assertIn("status", context.exception.message_dict)

    def test_invalid_environment_fails_validation(self):
        self.health_check.environment = "invalid"

        with self.assertRaises(ValidationError) as context:
            self.health_check.full_clean()

        self.assertIn("environment", context.exception.message_dict)

    def test_blank_endpoint_is_valid(self):
        self.health_check.endpoint = ""
        self.health_check.save()

        self.assertEqual(self.health_check.endpoint, "")

    def test_endpoint_accepts_valid_https_url(self):
        self.health_check.endpoint = "https://api.example.com/health"
        self.health_check.save()

        self.assertEqual(
            self.health_check.endpoint,
            "https://api.example.com/health",
        )

    def test_database_constraint_rejects_zero_timeout(self):
        self.health_check.timeout_ms = 0

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self.health_check.save_base(
                    raw=False,
                    force_insert=False,
                    force_update=True,
                )

    def test_database_constraint_rejects_invalid_completion_order(self):
        invalid_check = PaymentProviderHealthCheckFactory.build(
            provider=self.health_check.provider,
            checked_at=timezone.now(),
            completed_at=timezone.now() - timedelta(seconds=5),
        )

        with self.assertRaises(ValidationError):
            invalid_check.save()

    def test_multiple_checks_can_belong_to_same_provider(self):
        second_check = PaymentProviderHealthCheckFactory(
            provider=self.health_check.provider,
        )

        self.assertEqual(
            self.health_check.provider.health_checks.count(),
            2,
        )
        self.assertIn(
            second_check,
            self.health_check.provider.health_checks.all(),
        )

    def test_checks_are_ordered_by_checked_at_descending(self):
        older_time = timezone.now() - timedelta(hours=2)
        newer_time = timezone.now() - timedelta(hours=1)

        older_check = PaymentProviderHealthCheckFactory(
            provider=self.health_check.provider,
            checked_at=older_time,
            completed_at=older_time + timedelta(milliseconds=100),
        )
        newer_check = PaymentProviderHealthCheckFactory(
            provider=self.health_check.provider,
            checked_at=newer_time,
            completed_at=newer_time + timedelta(milliseconds=100),
        )

        checks = list(
            PaymentProviderHealthCheck.objects.filter(
                provider=self.health_check.provider,
            )
        )

        self.assertEqual(checks[0].pk, newer_check.pk)
        self.assertEqual(checks[1].pk, older_check.pk)