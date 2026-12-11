from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from core.finance.payment_providers.models.provider_monitoring.payment_provider_health_incident import (
    PaymentProviderHealthIncident,
)
from core.finance.payment_providers.services.provider_monitoring.payment_provider_health_incident_service import (
    PaymentProviderHealthIncidentService,
)
from core.finance.payment_providers.tests.factories.payment_provider_health_incident_factory import (
    PaymentProviderHealthIncidentFactory,
)


class TestPaymentProviderHealthIncidentService(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.incident = PaymentProviderHealthIncidentFactory()
        cls.provider = cls.incident.provider

    def setUp(self):
        self.incident = PaymentProviderHealthIncidentFactory(
            provider=self.provider,
        )

    def test_create_incident_with_required_fields(self):
        incident = PaymentProviderHealthIncidentService.create_incident(
            provider=self.provider,
            title="Payment API unavailable",
        )

        self.assertIsInstance(incident, PaymentProviderHealthIncident)
        self.assertEqual(incident.provider, self.provider)
        self.assertEqual(incident.title, "Payment API unavailable")
        self.assertEqual(
            incident.incident_type,
            PaymentProviderHealthIncident.IncidentType.OTHER,
        )
        self.assertEqual(
            incident.severity,
            PaymentProviderHealthIncident.Severity.MEDIUM,
        )
        self.assertEqual(
            incident.status,
            PaymentProviderHealthIncident.Status.OPEN,
        )
        self.assertEqual(
            incident.environment,
            PaymentProviderHealthIncident.Environment.UNKNOWN,
        )
        self.assertTrue(incident.is_active)
        self.assertEqual(incident.occurrence_count, 1)
        self.assertTrue(
            PaymentProviderHealthIncident.objects.filter(pk=incident.pk).exists()
        )

    def test_create_incident_preserves_supplied_fields(self):
        started_at = timezone.now() - timedelta(minutes=10)
        detected_at = started_at + timedelta(minutes=1)

        incident = PaymentProviderHealthIncidentService.create_incident(
            provider=self.provider,
            title="  Gateway outage  ",
            incident_type=PaymentProviderHealthIncident.IncidentType.OUTAGE,
            severity=PaymentProviderHealthIncident.Severity.CRITICAL,
            status=PaymentProviderHealthIncident.Status.OPEN,
            environment=PaymentProviderHealthIncident.Environment.LIVE,
            description="  Requests are failing.  ",
            affected_services=["card_payments", "transfers"],
            affected_regions=["west_africa"],
            affected_countries=["NG"],
            impact_summary="Payments cannot be completed.",
            root_cause="Upstream gateway failure.",
            remediation_steps=["Restart connection", "Verify gateway"],
            external_reference="  INC-1001  ",
            source="  MONITORING  ",
            metadata={"gateway": "primary"},
            started_at=started_at,
            detected_at=detected_at,
            occurrence_count=3,
            is_customer_visible=True,
        )

        self.assertEqual(incident.title, "Gateway outage")
        self.assertEqual(incident.description, "Requests are failing.")
        self.assertEqual(incident.source, "monitoring")
        self.assertEqual(incident.external_reference, "INC-1001")
        self.assertEqual(incident.affected_services, ["card_payments", "transfers"])
        self.assertEqual(incident.affected_regions, ["west_africa"])
        self.assertEqual(incident.affected_countries, ["NG"])
        self.assertEqual(incident.remediation_steps, ["Restart connection", "Verify gateway"])
        self.assertEqual(incident.metadata, {"gateway": "primary"})
        self.assertEqual(incident.occurrence_count, 3)
        self.assertTrue(incident.is_customer_visible)
        self.assertEqual(incident.started_at, started_at)
        self.assertEqual(incident.detected_at, detected_at)

    def test_create_incident_rejects_missing_provider(self):
        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.create_incident(
                provider=None,
                title="Gateway outage",
            )

    def test_create_incident_rejects_invalid_provider(self):
        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.create_incident(
                provider="not-a-uuid",
                title="Gateway outage",
            )

    def test_create_incident_rejects_unsaved_provider(self):
        unsaved_provider = type("UnsavedProvider", (), {"pk": None})()

        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.create_incident(
                provider=unsaved_provider,
                title="Gateway outage",
            )

    def test_create_incident_rejects_invalid_choice(self):
        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.create_incident(
                provider=self.provider,
                title="Gateway outage",
                severity="urgent",
            )

    def test_create_incident_rejects_invalid_metadata(self):
        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.create_incident(
                provider=self.provider,
                title="Gateway outage",
                metadata=["invalid"],
            )

    def test_create_incident_rejects_invalid_json_list_field(self):
        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.create_incident(
                provider=self.provider,
                title="Gateway outage",
                affected_services={"service": "payments"},
            )

    def test_create_incident_rejects_occurrence_count_below_one(self):
        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.create_incident(
                provider=self.provider,
                title="Gateway outage",
                occurrence_count=0,
            )

    def test_create_incident_rejects_timestamp_before_start(self):
        started_at = timezone.now()
        detected_at = started_at - timedelta(minutes=1)

        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.create_incident(
                provider=self.provider,
                title="Gateway outage",
                started_at=started_at,
                detected_at=detected_at,
            )

    def test_create_incident_sets_lifecycle_timestamps_for_resolved_status(self):
        incident = PaymentProviderHealthIncidentService.create_incident(
            provider=self.provider,
            title="Resolved gateway outage",
            status=PaymentProviderHealthIncident.Status.RESOLVED,
        )

        self.assertIsNotNone(incident.resolved_at)
        self.assertFalse(incident.is_active)
        self.assertTrue(incident.is_resolved)

    def test_record_incident_delegates_to_create_incident(self):
        with patch.object(
            PaymentProviderHealthIncidentService,
            "create_incident",
            return_value=self.incident,
        ) as create_incident:
            result = PaymentProviderHealthIncidentService.record_incident(
                provider=self.provider,
                title="Recorded outage",
            )

        self.assertEqual(result, self.incident)
        create_incident.assert_called_once_with(
            provider=self.provider,
            title="Recorded outage",
        )

    def test_update_incident_changes_supported_fields(self):
        updated = PaymentProviderHealthIncidentService.update_incident(
            self.incident.pk,
            title="Updated incident title",
            description="Updated description",
            severity=PaymentProviderHealthIncident.Severity.HIGH,
            is_customer_visible=True,
        )

        self.incident.refresh_from_db()

        self.assertEqual(updated.pk, self.incident.pk)
        self.assertEqual(self.incident.title, "Updated incident title")
        self.assertEqual(self.incident.description, "Updated description")
        self.assertEqual(
            self.incident.severity,
            PaymentProviderHealthIncident.Severity.HIGH,
        )
        self.assertTrue(self.incident.is_customer_visible)

    def test_update_incident_can_change_provider(self):
        other_provider = PaymentProviderHealthIncidentFactory().provider

        updated = PaymentProviderHealthIncidentService.update_incident(
            self.incident.pk,
            provider=other_provider,
        )

        self.assertEqual(updated.provider, other_provider)

    def test_update_incident_rejects_unsupported_fields(self):
        with self.assertRaises(ValidationError) as context:
            PaymentProviderHealthIncidentService.update_incident(
                self.incident.pk,
                id=uuid4(),
            )

        self.assertIn("id", context.exception.message_dict)

    def test_update_incident_rejects_unknown_fields(self):
        with self.assertRaises(ValidationError) as context:
            PaymentProviderHealthIncidentService.update_incident(
                self.incident.pk,
                unsupported_field="value",
            )

        self.assertIn("unsupported_field", context.exception.message_dict)

    def test_update_incident_rejects_invalid_provider(self):
        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.update_incident(
                self.incident.pk,
                provider="invalid-provider",
            )

    def test_update_incident_rejects_invalid_model_state(self):
        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.update_incident(
                self.incident.pk,
                metadata=["invalid"],
            )

    def test_update_incident_raises_for_missing_incident(self):
        with self.assertRaises(PaymentProviderHealthIncident.DoesNotExist):
            PaymentProviderHealthIncidentService.update_incident(uuid4(), title="Missing")

    def test_delete_incident_deletes_record(self):
        incident_id = self.incident.pk

        result = PaymentProviderHealthIncidentService.delete_incident(incident_id)

        self.assertTrue(result)
        self.assertFalse(
            PaymentProviderHealthIncident.objects.filter(pk=incident_id).exists()
        )

    def test_delete_incident_raises_for_missing_record(self):
        with self.assertRaises(PaymentProviderHealthIncident.DoesNotExist):
            PaymentProviderHealthIncidentService.delete_incident(uuid4())

    def test_delete_incidents_for_provider_deletes_only_provider_records(self):
        other_incident = PaymentProviderHealthIncidentFactory()
        other_provider_id = other_incident.provider_id

        deleted_count = (
            PaymentProviderHealthIncidentService.delete_incidents_for_provider(
                self.provider.pk
            )
        )

        self.assertGreaterEqual(deleted_count, 1)
        self.assertFalse(
            PaymentProviderHealthIncident.objects.filter(
                provider=self.provider
            ).exists()
        )
        self.assertTrue(
            PaymentProviderHealthIncident.objects.filter(
                provider_id=other_provider_id
            ).exists()
        )

    def test_delete_incidents_for_provider_rejects_invalid_provider_id(self):
        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.delete_incidents_for_provider(
                "invalid-uuid"
            )

    def test_bulk_record_incidents_creates_multiple_records(self):
        incidents = PaymentProviderHealthIncidentService.bulk_record_incidents(
            [
                {
                    "provider": self.provider,
                    "title": "First outage",
                },
                {
                    "provider": self.provider,
                    "title": "Second outage",
                    "severity": PaymentProviderHealthIncident.Severity.HIGH,
                },
            ]
        )

        self.assertEqual(len(incidents), 2)
        self.assertEqual(
            PaymentProviderHealthIncident.objects.filter(
                provider=self.provider,
                title__in=["First outage", "Second outage"],
            ).count(),
            2,
        )

    def test_bulk_record_incidents_returns_empty_list_for_empty_input(self):
        result = PaymentProviderHealthIncidentService.bulk_record_incidents([])

        self.assertEqual(result, [])

    def test_bulk_record_incidents_rejects_non_iterable_input(self):
        for invalid_input in ("invalid", b"invalid", {"provider": self.provider}):
            with self.subTest(invalid_input=invalid_input):
                with self.assertRaises(ValidationError):
                    PaymentProviderHealthIncidentService.bulk_record_incidents(
                        invalid_input
                    )

    def test_bulk_record_incidents_rejects_non_dictionary_item(self):
        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.bulk_record_incidents(
                [
                    {
                        "provider": self.provider,
                        "title": "Valid incident",
                    },
                    "invalid",
                ]
            )

    def test_bulk_record_incidents_requires_provider(self):
        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.bulk_record_incidents(
                [{"title": "Missing provider"}]
            )

    def test_bulk_record_incidents_requires_title(self):
        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.bulk_record_incidents(
                [{"provider": self.provider}]
            )

    def test_bulk_record_incidents_rolls_back_when_an_item_is_invalid(self):
        initial_count = PaymentProviderHealthIncident.objects.count()

        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.bulk_record_incidents(
                [
                    {
                        "provider": self.provider,
                        "title": "Valid incident",
                    },
                    {
                        "provider": self.provider,
                        "title": "Invalid incident",
                        "severity": "invalid-severity",
                    },
                ]
            )

        self.assertEqual(
            PaymentProviderHealthIncident.objects.count(),
            initial_count,
        )

    def test_acknowledge_incident_updates_status_and_timestamp(self):
        acknowledged = PaymentProviderHealthIncidentService.acknowledge_incident(
            self.incident.pk
        )

        self.assertEqual(
            acknowledged.status,
            PaymentProviderHealthIncident.Status.ACKNOWLEDGED,
        )
        self.assertIsNotNone(acknowledged.acknowledged_at)
        self.assertTrue(acknowledged.is_active)

    def test_acknowledge_incident_rejects_resolved_incident(self):
        resolved = PaymentProviderHealthIncidentFactory(
            provider=self.provider,
            status=PaymentProviderHealthIncident.Status.RESOLVED,
        )

        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.acknowledge_incident(resolved.pk)

    def test_acknowledge_incident_rejects_closed_incident(self):
        closed = PaymentProviderHealthIncidentFactory(
            provider=self.provider,
            status=PaymentProviderHealthIncident.Status.CLOSED,
        )

        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.acknowledge_incident(closed.pk)

    def test_resolve_incident_sets_resolution_fields(self):
        resolved = PaymentProviderHealthIncidentService.resolve_incident(
            self.incident.pk,
            resolution_summary="Gateway connection restored.",
        )

        self.assertEqual(
            resolved.status,
            PaymentProviderHealthIncident.Status.RESOLVED,
        )
        self.assertEqual(
            resolved.resolution_summary,
            "Gateway connection restored.",
        )
        self.assertIsNotNone(resolved.resolved_at)
        self.assertFalse(resolved.is_active)
        self.assertTrue(resolved.is_resolved)

    def test_resolve_incident_normalizes_resolution_summary(self):
        resolved = PaymentProviderHealthIncidentService.resolve_incident(
            self.incident.pk,
            resolution_summary="  Connection restored.  ",
        )

        self.assertEqual(resolved.resolution_summary, "Connection restored.")

    def test_resolve_incident_rejects_closed_incident(self):
        closed = PaymentProviderHealthIncidentFactory(
            provider=self.provider,
            status=PaymentProviderHealthIncident.Status.CLOSED,
        )

        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.resolve_incident(closed.pk)

    def test_close_incident_sets_closed_status_and_timestamps(self):
        closed = PaymentProviderHealthIncidentService.close_incident(
            self.incident.pk
        )

        self.assertEqual(
            closed.status,
            PaymentProviderHealthIncident.Status.CLOSED,
        )
        self.assertIsNotNone(closed.resolved_at)
        self.assertIsNotNone(closed.closed_at)
        self.assertFalse(closed.is_active)

    def test_close_incident_rejects_already_closed_incident(self):
        closed = PaymentProviderHealthIncidentFactory(
            provider=self.provider,
            status=PaymentProviderHealthIncident.Status.CLOSED,
        )

        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.close_incident(closed.pk)

    def test_reopen_incident_reopens_resolved_incident(self):
        resolved = PaymentProviderHealthIncidentFactory(
            provider=self.provider,
            status=PaymentProviderHealthIncident.Status.RESOLVED,
        )

        reopened = PaymentProviderHealthIncidentService.reopen_incident(
            resolved.pk
        )

        self.assertEqual(
            reopened.status,
            PaymentProviderHealthIncident.Status.REOPENED,
        )
        self.assertIsNone(reopened.resolved_at)
        self.assertIsNone(reopened.closed_at)
        self.assertTrue(reopened.is_active)

    def test_reopen_incident_reopens_closed_incident(self):
        closed = PaymentProviderHealthIncidentFactory(
            provider=self.provider,
            status=PaymentProviderHealthIncident.Status.CLOSED,
        )

        reopened = PaymentProviderHealthIncidentService.reopen_incident(
            closed.pk
        )

        self.assertEqual(
            reopened.status,
            PaymentProviderHealthIncident.Status.REOPENED,
        )
        self.assertTrue(reopened.is_active)

    def test_reopen_incident_rejects_unresolved_incident(self):
        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.reopen_incident(
                self.incident.pk
            )

    def test_update_incident_status_supports_acknowledged(self):
        updated = PaymentProviderHealthIncidentService.update_incident_status(
            self.incident.pk,
            PaymentProviderHealthIncident.Status.ACKNOWLEDGED,
        )

        self.assertEqual(
            updated.status,
            PaymentProviderHealthIncident.Status.ACKNOWLEDGED,
        )
        self.assertIsNotNone(updated.acknowledged_at)

    def test_update_incident_status_supports_resolved(self):
        updated = PaymentProviderHealthIncidentService.update_incident_status(
            self.incident.pk,
            PaymentProviderHealthIncident.Status.RESOLVED,
            resolution_summary="Resolved through status update.",
        )

        self.assertEqual(
            updated.status,
            PaymentProviderHealthIncident.Status.RESOLVED,
        )
        self.assertEqual(
            updated.resolution_summary,
            "Resolved through status update.",
        )
        self.assertIsNotNone(updated.resolved_at)

    def test_update_incident_status_supports_closed(self):
        updated = PaymentProviderHealthIncidentService.update_incident_status(
            self.incident.pk,
            PaymentProviderHealthIncident.Status.CLOSED,
            resolution_summary="Closed through status update.",
        )

        self.assertEqual(
            updated.status,
            PaymentProviderHealthIncident.Status.CLOSED,
        )
        self.assertEqual(
            updated.resolution_summary,
            "Closed through status update.",
        )
        self.assertIsNotNone(updated.closed_at)
        self.assertIsNotNone(updated.resolved_at)

    def test_update_incident_status_supports_reopened(self):
        resolved = PaymentProviderHealthIncidentFactory(
            provider=self.provider,
            status=PaymentProviderHealthIncident.Status.RESOLVED,
        )

        updated = PaymentProviderHealthIncidentService.update_incident_status(
            resolved.pk,
            PaymentProviderHealthIncident.Status.REOPENED,
        )

        self.assertEqual(
            updated.status,
            PaymentProviderHealthIncident.Status.REOPENED,
        )
        self.assertTrue(updated.is_active)

    def test_update_incident_status_supports_other_unresolved_statuses(self):
        updated = PaymentProviderHealthIncidentService.update_incident_status(
            self.incident.pk,
            PaymentProviderHealthIncident.Status.INVESTIGATING,
        )

        self.assertEqual(
            updated.status,
            PaymentProviderHealthIncident.Status.INVESTIGATING,
        )

    def test_update_incident_status_rejects_invalid_status(self):
        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.update_incident_status(
                self.incident.pk,
                "invalid-status",
            )

    def test_update_incident_status_requires_reopening_before_unresolved_status(self):
        resolved = PaymentProviderHealthIncidentFactory(
            provider=self.provider,
            status=PaymentProviderHealthIncident.Status.RESOLVED,
        )

        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.update_incident_status(
                resolved.pk,
                PaymentProviderHealthIncident.Status.INVESTIGATING,
            )

    def test_update_incident_severity_changes_severity(self):
        updated = PaymentProviderHealthIncidentService.update_incident_severity(
            self.incident.pk,
            PaymentProviderHealthIncident.Severity.CRITICAL,
        )

        self.assertEqual(
            updated.severity,
            PaymentProviderHealthIncident.Severity.CRITICAL,
        )

    def test_update_incident_severity_rejects_invalid_value(self):
        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.update_incident_severity(
                self.incident.pk,
                "urgent",
            )

    def test_update_customer_visibility_changes_visibility(self):
        updated = PaymentProviderHealthIncidentService.update_customer_visibility(
            self.incident.pk,
            True,
        )

        self.assertTrue(updated.is_customer_visible)

    def test_update_customer_visibility_rejects_non_boolean_value(self):
        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.update_customer_visibility(
                self.incident.pk,
                "yes",
            )

    def test_record_occurrence_increments_count_and_updates_timestamp(self):
        occurred_at = timezone.now() + timedelta(minutes=1)

        updated = PaymentProviderHealthIncidentService.record_occurrence(
            self.incident.pk,
            occurred_at=occurred_at,
            increment=2,
        )

        self.assertEqual(updated.occurrence_count, self.incident.occurrence_count + 2)
        self.assertEqual(updated.last_occurred_at, occurred_at)

    def test_record_occurrence_uses_current_time_when_not_supplied(self):
        before = timezone.now()

        updated = PaymentProviderHealthIncidentService.record_occurrence(
            self.incident.pk
        )

        self.assertGreaterEqual(updated.last_occurred_at, before)
        self.assertEqual(updated.occurrence_count, self.incident.occurrence_count + 1)

    def test_record_occurrence_does_not_move_last_occurrence_backwards(self):
        latest = timezone.now() + timedelta(minutes=10)
        self.incident.last_occurred_at = latest
        self.incident.save()

        earlier = timezone.now() + timedelta(minutes=1)
        updated = PaymentProviderHealthIncidentService.record_occurrence(
            self.incident.pk,
            occurred_at=earlier,
        )

        self.assertEqual(updated.last_occurred_at, latest)

    def test_record_occurrence_reopens_resolved_incident(self):
        resolved = PaymentProviderHealthIncidentFactory(
            provider=self.provider,
            status=PaymentProviderHealthIncident.Status.RESOLVED,
        )

        updated = PaymentProviderHealthIncidentService.record_occurrence(
            resolved.pk
        )

        self.assertEqual(
            updated.status,
            PaymentProviderHealthIncident.Status.REOPENED,
        )
        self.assertTrue(updated.is_active)
        self.assertIsNone(updated.resolved_at)

    def test_record_occurrence_rejects_invalid_increment(self):
        for increment in (0, -1, True, 1.5):
            with self.subTest(increment=increment):
                with self.assertRaises(ValidationError):
                    PaymentProviderHealthIncidentService.record_occurrence(
                        self.incident.pk,
                        increment=increment,
                    )

    def test_record_occurrence_rejects_invalid_datetime(self):
        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.record_occurrence(
                self.incident.pk,
                occurred_at="not-a-datetime",
            )

    def test_record_occurrence_rejects_timestamp_before_start(self):
        occurred_at = self.incident.started_at - timedelta(minutes=1)

        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.record_occurrence(
                self.incident.pk,
                occurred_at=occurred_at,
            )

    def test_update_incident_metadata_merges_by_default(self):
        self.incident.metadata = {"existing": "value", "replace": "old"}
        self.incident.save()

        updated = PaymentProviderHealthIncidentService.update_incident_metadata(
            self.incident.pk,
            {"new": "value", "replace": "new"},
        )

        self.assertEqual(
            updated.metadata,
            {
                "existing": "value",
                "replace": "new",
                "new": "value",
            },
        )

    def test_update_incident_metadata_can_replace_existing_metadata(self):
        self.incident.metadata = {"existing": "value"}
        self.incident.save()

        updated = PaymentProviderHealthIncidentService.update_incident_metadata(
            self.incident.pk,
            {"replacement": "value"},
            merge=False,
        )

        self.assertEqual(updated.metadata, {"replacement": "value"})

    def test_update_incident_metadata_rejects_non_dictionary(self):
        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.update_incident_metadata(
                self.incident.pk,
                ["invalid"],
            )

    def test_remove_incident_metadata_key_removes_existing_key(self):
        self.incident.metadata = {"remove": "value", "keep": "value"}
        self.incident.save()

        updated = PaymentProviderHealthIncidentService.remove_incident_metadata_key(
            self.incident.pk,
            "remove",
        )

        self.assertEqual(updated.metadata, {"keep": "value"})

    def test_remove_incident_metadata_key_rejects_blank_key(self):
        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.remove_incident_metadata_key(
                self.incident.pk,
                "   ",
            )

    def test_add_remediation_step_appends_step(self):
        self.incident.remediation_steps = ["Initial check"]
        self.incident.save()

        updated = PaymentProviderHealthIncidentService.add_remediation_step(
            self.incident.pk,
            "Restart gateway connection",
        )

        self.assertEqual(
            updated.remediation_steps,
            ["Initial check", "Restart gateway connection"],
        )

    def test_add_remediation_step_rejects_empty_step(self):
        for step in (None, ""):
            with self.subTest(step=step):
                with self.assertRaises(ValidationError):
                    PaymentProviderHealthIncidentService.add_remediation_step(
                        self.incident.pk,
                        step,
                    )

    def test_set_remediation_steps_replaces_steps(self):
        updated = PaymentProviderHealthIncidentService.set_remediation_steps(
            self.incident.pk,
            ["Check gateway", "Restore connection"],
        )

        self.assertEqual(
            updated.remediation_steps,
            ["Check gateway", "Restore connection"],
        )

    def test_set_remediation_steps_rejects_non_list(self):
        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.set_remediation_steps(
                self.incident.pk,
                "not-a-list",
            )

    def test_get_incident_delegates_to_selector(self):
        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_by_id",
            return_value=self.incident,
            create=True,
        ) as selector_method:
            result = PaymentProviderHealthIncidentService.get_incident(
                self.incident.pk
            )

        self.assertEqual(result, self.incident)
        selector_method.assert_called_once_with(self.incident.pk)

    def test_get_incident_or_raise_delegates_to_selector(self):
        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_by_id_or_raise",
            return_value=self.incident,
            create=True,
        ) as selector_method:
            result = PaymentProviderHealthIncidentService.get_incident_or_raise(
                self.incident.pk
            )

        self.assertEqual(result, self.incident)
        selector_method.assert_called_once_with(self.incident.pk)

    def test_get_all_incidents_delegates_to_selector(self):
        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_all",
            return_value=[self.incident],
        ) as selector_method:
            result = PaymentProviderHealthIncidentService.get_all_incidents()

        self.assertEqual(result, [self.incident])
        selector_method.assert_called_once_with()

    def test_get_provider_incidents_validates_provider_id_and_delegates(self):
        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_for_provider",
            return_value=[self.incident],
            create=True,
        ) as selector_method:
            result = PaymentProviderHealthIncidentService.get_provider_incidents(
                str(self.provider.pk),
                limit=10,
            )

        self.assertEqual(result, [self.incident])
        selector_method.assert_called_once_with(self.provider.pk, limit=10)

    def test_get_provider_incidents_rejects_invalid_provider_id(self):
        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.get_provider_incidents(
                "invalid-provider-id"
            )

    def test_get_provider_incidents_by_status_validates_and_delegates(self):
        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_for_provider_and_status",
            return_value=[self.incident],
            create=True,
        ) as selector_method:
            result = (
                PaymentProviderHealthIncidentService.get_provider_incidents_by_status(
                    self.provider.pk,
                    PaymentProviderHealthIncident.Status.OPEN,
                    limit=5,
                )
            )

        self.assertEqual(result, [self.incident])
        selector_method.assert_called_once_with(
            self.provider.pk,
            PaymentProviderHealthIncident.Status.OPEN,
            limit=5,
        )

    def test_get_provider_incidents_by_status_rejects_invalid_status(self):
        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.get_provider_incidents_by_status(
                self.provider.pk,
                "invalid-status",
            )

    def test_get_provider_incidents_by_severity_delegates(self):
        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_for_provider_and_severity",
            return_value=[self.incident],
            create=True,
        ) as selector_method:
            result = (
                PaymentProviderHealthIncidentService.get_provider_incidents_by_severity(
                    self.provider.pk,
                    PaymentProviderHealthIncident.Severity.MEDIUM,
                )
            )

        self.assertEqual(result, [self.incident])
        selector_method.assert_called_once()

    def test_get_provider_incidents_by_type_delegates(self):
        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_for_provider_and_type",
            return_value=[self.incident],
            create=True,
        ) as selector_method:
            result = (
                PaymentProviderHealthIncidentService.get_provider_incidents_by_type(
                    self.provider.pk,
                    PaymentProviderHealthIncident.IncidentType.API_FAILURE,
                )
            )

        self.assertEqual(result, [self.incident])
        selector_method.assert_called_once()

    def test_get_latest_provider_incident_delegates(self):
        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_latest_for_provider",
            return_value=self.incident,
            create=True,
        ) as selector_method:
            result = (
                PaymentProviderHealthIncidentService.get_latest_provider_incident(
                    self.provider.pk
                )
            )

        self.assertEqual(result, self.incident)
        selector_method.assert_called_once_with(self.provider.pk)

    def test_get_latest_provider_incident_by_type_delegates(self):
        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_latest_for_provider_and_type",
            return_value=self.incident,
            create=True,
        ) as selector_method:
            result = (
                PaymentProviderHealthIncidentService.get_latest_provider_incident_by_type(
                    self.provider.pk,
                    PaymentProviderHealthIncident.IncidentType.API_FAILURE,
                )
            )

        self.assertEqual(result, self.incident)
        selector_method.assert_called_once()

    def test_get_latest_provider_incident_by_status_delegates(self):
        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_latest_for_provider_and_status",
            return_value=self.incident,
            create=True,
        ) as selector_method:
            result = (
                PaymentProviderHealthIncidentService.get_latest_provider_incident_by_status(
                    self.provider.pk,
                    PaymentProviderHealthIncident.Status.OPEN,
                )
            )

        self.assertEqual(result, self.incident)
        selector_method.assert_called_once()

    def test_get_latest_incidents_for_providers_normalizes_ids(self):
        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_latest_for_providers",
            return_value=[self.incident],
            create=True,
        ) as selector_method:
            result = (
                PaymentProviderHealthIncidentService.get_latest_incidents_for_providers(
                    [str(self.provider.pk), self.provider.pk]
                )
            )

        self.assertEqual(result, [self.incident])
        selector_method.assert_called_once_with([self.provider.pk], limit=None)

    def test_get_latest_incidents_for_providers_returns_empty_queryset_for_empty_ids(self):
        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_queryset",
        ) as queryset_method:
            queryset_method.return_value.none.return_value = []
            result = (
                PaymentProviderHealthIncidentService.get_latest_incidents_for_providers(
                    []
                )
            )

        queryset_method.assert_called_once_with()
        queryset_method.return_value.none.assert_called_once_with()
        self.assertEqual(result, [])

    def test_get_latest_incidents_delegates_to_selector(self):
        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_latest_across_providers",
            return_value=[self.incident],
            create=True,
        ) as selector_method:
            result = PaymentProviderHealthIncidentService.get_latest_incidents(
                limit=10
            )

        self.assertEqual(result, [self.incident])
        selector_method.assert_called_once_with(limit=10)

    def test_get_incidents_by_type_validates_and_delegates(self):
        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_by_incident_type",
            return_value=[self.incident],
            create=True,
        ) as selector_method:
            result = PaymentProviderHealthIncidentService.get_incidents_by_type(
                PaymentProviderHealthIncident.IncidentType.API_FAILURE
            )

        self.assertEqual(result, [self.incident])
        selector_method.assert_called_once_with(
            PaymentProviderHealthIncident.IncidentType.API_FAILURE,
            limit=None,
        )

    def test_get_incidents_by_types_normalizes_values(self):
        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_by_incident_types",
            return_value=[self.incident],
            create=True,
        ) as selector_method:
            result = PaymentProviderHealthIncidentService.get_incidents_by_types(
                [
                    PaymentProviderHealthIncident.IncidentType.API_FAILURE,
                    PaymentProviderHealthIncident.IncidentType.API_FAILURE,
                ]
            )

        self.assertEqual(result, [self.incident])
        selector_method.assert_called_once_with(
            [PaymentProviderHealthIncident.IncidentType.API_FAILURE],
            limit=None,
        )

    def test_get_incidents_by_severity_delegates(self):
        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_by_severity",
            return_value=[self.incident],
            create=True,
        ) as selector_method:
            result = PaymentProviderHealthIncidentService.get_incidents_by_severity(
                PaymentProviderHealthIncident.Severity.MEDIUM
            )

        self.assertEqual(result, [self.incident])
        selector_method.assert_called_once()

    def test_get_incidents_by_severities_delegates(self):
        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_by_severities",
            return_value=[self.incident],
            create=True,
        ) as selector_method:
            result = PaymentProviderHealthIncidentService.get_incidents_by_severities(
                [PaymentProviderHealthIncident.Severity.MEDIUM]
            )

        self.assertEqual(result, [self.incident])
        selector_method.assert_called_once()

    def test_get_incidents_by_status_delegates(self):
        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_by_status",
            return_value=[self.incident],
            create=True,
        ) as selector_method:
            result = PaymentProviderHealthIncidentService.get_incidents_by_status(
                PaymentProviderHealthIncident.Status.OPEN
            )

        self.assertEqual(result, [self.incident])
        selector_method.assert_called_once()

    def test_get_incidents_by_statuses_delegates(self):
        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_by_statuses",
            return_value=[self.incident],
            create=True,
        ) as selector_method:
            result = PaymentProviderHealthIncidentService.get_incidents_by_statuses(
                [PaymentProviderHealthIncident.Status.OPEN]
            )

        self.assertEqual(result, [self.incident])
        selector_method.assert_called_once()

    def test_get_incidents_by_environment_delegates(self):
        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_by_environment",
            return_value=[self.incident],
            create=True,
        ) as selector_method:
            result = PaymentProviderHealthIncidentService.get_incidents_by_environment(
                PaymentProviderHealthIncident.Environment.LIVE
            )

        self.assertEqual(result, [self.incident])
        selector_method.assert_called_once()

    def test_get_incidents_by_environments_delegates(self):
        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_by_environments",
            return_value=[self.incident],
            create=True,
        ) as selector_method:
            result = (
                PaymentProviderHealthIncidentService.get_incidents_by_environments(
                    [PaymentProviderHealthIncident.Environment.LIVE]
                )
            )

        self.assertEqual(result, [self.incident])
        selector_method.assert_called_once()

    def test_get_active_incidents_delegates(self):
        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_active_incidents",
            return_value=[self.incident],
            create=True,
        ) as selector_method:
            result = PaymentProviderHealthIncidentService.get_active_incidents(
                provider_id=self.provider.pk,
                limit=10,
            )

        self.assertEqual(result, [self.incident])
        selector_method.assert_called_once_with(
            provider_id=self.provider.pk,
            limit=10,
        )

    def test_get_inactive_incidents_delegates(self):
        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_inactive_incidents",
            return_value=[],
            create=True,
        ) as selector_method:
            result = PaymentProviderHealthIncidentService.get_inactive_incidents(
                provider_id=self.provider.pk
            )

        self.assertEqual(result, [])
        selector_method.assert_called_once_with(
            provider_id=self.provider.pk,
            limit=None,
        )

    def test_get_customer_visible_incidents_delegates(self):
        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_customer_visible_incidents",
            return_value=[self.incident],
            create=True,
        ) as selector_method:
            result = PaymentProviderHealthIncidentService.get_customer_visible_incidents(
                provider_id=self.provider.pk
            )

        self.assertEqual(result, [self.incident])
        selector_method.assert_called_once()

    def test_get_internal_incidents_delegates(self):
        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_internal_incidents",
            return_value=[self.incident],
            create=True,
        ) as selector_method:
            result = PaymentProviderHealthIncidentService.get_internal_incidents(
                provider_id=self.provider.pk
            )

        self.assertEqual(result, [self.incident])
        selector_method.assert_called_once()

    def test_get_open_incidents_delegates(self):
        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_open_incidents",
            return_value=[self.incident],
            create=True,
        ) as selector_method:
            result = PaymentProviderHealthIncidentService.get_open_incidents(
                provider_id=self.provider.pk
            )

        self.assertEqual(result, [self.incident])
        selector_method.assert_called_once()

    def test_get_resolved_incidents_delegates(self):
        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_resolved_incidents",
            return_value=[],
            create=True,
        ) as selector_method:
            result = PaymentProviderHealthIncidentService.get_resolved_incidents(
                provider_id=self.provider.pk
            )

        self.assertEqual(result, [])
        selector_method.assert_called_once()

    def test_get_critical_incidents_delegates(self):
        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_critical_incidents",
            return_value=[self.incident],
            create=True,
        ) as selector_method:
            result = PaymentProviderHealthIncidentService.get_critical_incidents(
                provider_id=self.provider.pk,
                active_only=True,
                limit=5,
            )

        self.assertEqual(result, [self.incident])
        selector_method.assert_called_once_with(
            provider_id=self.provider.pk,
            active_only=True,
            limit=5,
        )

    def test_get_incidents_by_source_normalizes_source(self):
        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_by_source",
            return_value=[self.incident],
            create=True,
        ) as selector_method:
            result = PaymentProviderHealthIncidentService.get_incidents_by_source(
                "  MONITORING  "
            )

        self.assertEqual(result, [self.incident])
        selector_method.assert_called_once_with("monitoring", limit=None)

    def test_get_incidents_by_source_rejects_blank_source(self):
        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.get_incidents_by_source("  ")

    def test_get_incidents_by_external_reference_normalizes_reference(self):
        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_by_external_reference",
            return_value=[self.incident],
            create=True,
        ) as selector_method:
            result = (
                PaymentProviderHealthIncidentService.get_incidents_by_external_reference(
                    "  INC-1001  "
                )
            )

        self.assertEqual(result, [self.incident])
        selector_method.assert_called_once_with("INC-1001")

    def test_get_incidents_by_external_reference_rejects_blank_reference(self):
        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.get_incidents_by_external_reference(
                " "
            )

    def test_get_incidents_by_title_delegates_with_exact_option(self):
        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_by_title",
            return_value=[self.incident],
            create=True,
        ) as selector_method:
            result = PaymentProviderHealthIncidentService.get_incidents_by_title(
                "  Gateway outage  ",
                exact=False,
                limit=3,
            )

        self.assertEqual(result, [self.incident])
        selector_method.assert_called_once_with(
            "Gateway outage",
            exact=False,
            limit=3,
        )

    def test_get_incidents_by_title_rejects_blank_title(self):
        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.get_incidents_by_title(" ")

    def test_search_incidents_delegates_to_selector(self):
        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "search",
            return_value=[self.incident],
            create=True,
        ) as selector_method:
            result = PaymentProviderHealthIncidentService.search_incidents(
                "gateway",
                provider_id=self.provider.pk,
                limit=10,
            )

        self.assertEqual(result, [self.incident])
        selector_method.assert_called_once_with(
            "gateway",
            provider_id=self.provider.pk,
            limit=10,
        )

    def test_search_incidents_rejects_blank_term(self):
        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.search_incidents(" ")

    def test_search_incidents_rejects_invalid_provider_id(self):
        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.search_incidents(
                "gateway",
                provider_id="invalid-provider",
            )

    def test_get_incidents_started_between_delegates(self):
        start = timezone.now() - timedelta(days=2)
        end = timezone.now()

        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_started_between",
            return_value=[self.incident],
            create=True,
        ) as selector_method:
            result = PaymentProviderHealthIncidentService.get_incidents_started_between(
                start,
                end,
                provider_id=self.provider.pk,
            )

        self.assertEqual(result, [self.incident])
        selector_method.assert_called_once_with(
            start,
            end,
            provider_id=self.provider.pk,
        )

    def test_get_incidents_started_between_rejects_reversed_range(self):
        start = timezone.now()
        end = start - timedelta(hours=1)

        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.get_incidents_started_between(
                start,
                end,
            )

    def test_get_incidents_started_since_delegates(self):
        start = timezone.now() - timedelta(hours=1)

        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_started_since",
            return_value=[self.incident],
            create=True,
        ) as selector_method:
            result = PaymentProviderHealthIncidentService.get_incidents_started_since(
                start
            )

        self.assertEqual(result, [self.incident])
        selector_method.assert_called_once_with(start, provider_id=None)

    def test_get_incidents_started_before_delegates(self):
        end = timezone.now()

        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_started_before",
            return_value=[self.incident],
            create=True,
        ) as selector_method:
            result = PaymentProviderHealthIncidentService.get_incidents_started_before(
                end
            )

        self.assertEqual(result, [self.incident])
        selector_method.assert_called_once_with(end, provider_id=None)

    def test_get_incidents_detected_between_delegates(self):
        start = timezone.now() - timedelta(days=1)
        end = timezone.now()

        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_detected_between",
            return_value=[self.incident],
            create=True,
        ) as selector_method:
            result = PaymentProviderHealthIncidentService.get_incidents_detected_between(
                start,
                end,
            )

        self.assertEqual(result, [self.incident])
        selector_method.assert_called_once_with(
            start,
            end,
            provider_id=None,
        )

    def test_get_incidents_resolved_between_delegates(self):
        start = timezone.now() - timedelta(days=1)
        end = timezone.now()

        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_resolved_between",
            return_value=[self.incident],
            create=True,
        ) as selector_method:
            result = PaymentProviderHealthIncidentService.get_incidents_resolved_between(
                start,
                end,
            )

        self.assertEqual(result, [self.incident])
        selector_method.assert_called_once_with(
            start,
            end,
            provider_id=None,
        )

    def test_get_recent_incidents_delegates(self):
        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_recent",
            return_value=[self.incident],
            create=True,
        ) as selector_method:
            result = PaymentProviderHealthIncidentService.get_recent_incidents(
                hours=12,
                provider_id=self.provider.pk,
                incident_type=PaymentProviderHealthIncident.IncidentType.API_FAILURE,
                active_only=True,
            )

        self.assertEqual(result, [self.incident])
        selector_method.assert_called_once_with(
            hours=12,
            provider_id=self.provider.pk,
            incident_type=PaymentProviderHealthIncident.IncidentType.API_FAILURE,
            active_only=True,
        )

    def test_get_recent_incidents_rejects_invalid_hours(self):
        for hours in (-1, True, 1.5):
            with self.subTest(hours=hours):
                with self.assertRaises(ValidationError):
                    PaymentProviderHealthIncidentService.get_recent_incidents(
                        hours=hours
                    )

    def test_get_recent_incidents_for_provider_delegates(self):
        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_recent_for_provider",
            return_value=[self.incident],
            create=True,
        ) as selector_method:
            result = (
                PaymentProviderHealthIncidentService.get_recent_incidents_for_provider(
                    self.provider.pk,
                    hours=48,
                    limit=10,
                )
            )

        self.assertEqual(result, [self.incident])
        selector_method.assert_called_once_with(
            self.provider.pk,
            hours=48,
            limit=10,
        )

    def test_get_stale_incidents_delegates(self):
        older_than = timezone.now() - timedelta(hours=3)

        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_stale_incidents",
            return_value=[self.incident],
            create=True,
        ) as selector_method:
            result = PaymentProviderHealthIncidentService.get_stale_incidents(
                older_than=older_than,
                provider_id=self.provider.pk,
                severity=PaymentProviderHealthIncident.Severity.HIGH,
            )

        self.assertEqual(result, [self.incident])
        selector_method.assert_called_once_with(
            older_than=older_than,
            hours=None,
            provider_id=self.provider.pk,
            severity=PaymentProviderHealthIncident.Severity.HIGH,
        )

    def test_get_stale_incidents_rejects_both_age_arguments(self):
        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.get_stale_incidents(
                older_than=timezone.now(),
                hours=2,
            )

    def test_filter_incidents_delegates_supported_filters(self):
        filters = {
            "provider_id": str(self.provider.pk),
            "severity": PaymentProviderHealthIncident.Severity.HIGH,
            "is_active": True,
            "title_contains": "gateway",
        }

        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "filter_incidents",
            return_value=[self.incident],
            create=True,
        ) as selector_method:
            result = PaymentProviderHealthIncidentService.filter_incidents(
                **filters
            )

        self.assertEqual(result, [self.incident])
        selector_method.assert_called_once_with(
            provider_id=self.provider.pk,
            severity=PaymentProviderHealthIncident.Severity.HIGH,
            is_active=True,
            title_contains="gateway",
        )

    def test_filter_incidents_rejects_unsupported_filter(self):
        with self.assertRaises(ValidationError) as context:
            PaymentProviderHealthIncidentService.filter_incidents(
                unsupported_filter="value"
            )

        self.assertIn("unsupported_filter", context.exception.message_dict)

    def test_filter_incidents_rejects_invalid_choice(self):
        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.filter_incidents(
                severity="urgent"
            )

    def test_filter_incidents_rejects_invalid_provider_id(self):
        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.filter_incidents(
                provider_id="invalid-provider"
            )

    def test_filter_incidents_rejects_invalid_provider_id_list(self):
        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.filter_incidents(
                provider_ids=[self.provider.pk, "invalid-provider"]
            )

    def test_filter_incidents_rejects_invalid_datetime(self):
        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.filter_incidents(
                started_from="not-a-datetime"
            )

    def test_filter_incidents_rejects_reversed_datetime_range(self):
        start = timezone.now()
        end = start - timedelta(hours=1)

        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.filter_incidents(
                started_from=start,
                started_to=end,
            )

    def test_filter_incidents_rejects_non_boolean_flag(self):
        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.filter_incidents(
                is_active="yes"
            )

    def test_filter_incidents_rejects_invalid_occurrence_count(self):
        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.filter_incidents(
                min_occurrence_count=0
            )

    def test_filter_incidents_rejects_reversed_occurrence_range(self):
        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.filter_incidents(
                min_occurrence_count=5,
                max_occurrence_count=2,
            )

    def test_filter_incidents_rejects_non_dictionary_metadata_filter(self):
        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.filter_incidents(
                metadata_contains=["invalid"]
            )

    def test_get_metadata_value_delegates_to_selector(self):
        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_metadata_value",
            return_value="primary",
            create=True,
        ) as selector_method:
            result = PaymentProviderHealthIncidentService.get_metadata_value(
                self.incident.pk,
                " gateway ",
            )

        self.assertEqual(result, "primary")
        selector_method.assert_called_once_with(self.incident.pk, "gateway")

    def test_get_metadata_value_rejects_blank_key(self):
        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.get_metadata_value(
                self.incident.pk,
                " ",
            )

    def test_get_incidents_by_metadata_delegates(self):
        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_by_metadata",
            return_value=[self.incident],
            create=True,
        ) as selector_method:
            result = PaymentProviderHealthIncidentService.get_incidents_by_metadata(
                " gateway ",
                "primary",
                provider_id=self.provider.pk,
            )

        self.assertEqual(result, [self.incident])
        selector_method.assert_called_once_with(
            "gateway",
            "primary",
            provider_id=self.provider.pk,
        )

    def test_get_incidents_with_metadata_delegates(self):
        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_with_metadata",
            return_value=[self.incident],
            create=True,
        ) as selector_method:
            result = PaymentProviderHealthIncidentService.get_incidents_with_metadata(
                provider_id=self.provider.pk
            )

        self.assertEqual(result, [self.incident])
        selector_method.assert_called_once_with(provider_id=self.provider.pk)

    def test_get_incidents_without_metadata_delegates(self):
        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_without_metadata",
            return_value=[],
            create=True,
        ) as selector_method:
            result = PaymentProviderHealthIncidentService.get_incidents_without_metadata(
                provider_id=self.provider.pk
            )

        self.assertEqual(result, [])
        selector_method.assert_called_once_with(provider_id=self.provider.pk)

    def test_get_provider_incident_counts_delegates(self):
        expected = [{"provider_id": self.provider.pk, "count": 1}]

        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_provider_incident_counts",
            return_value=expected,
            create=True,
        ) as selector_method:
            result = PaymentProviderHealthIncidentService.get_provider_incident_counts()

        self.assertEqual(result, expected)
        selector_method.assert_called_once_with()

    def test_get_incident_type_counts_delegates(self):
        expected = [{"incident_type": "api_failure", "count": 2}]

        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_incident_type_counts",
            return_value=expected,
            create=True,
        ) as selector_method:
            result = PaymentProviderHealthIncidentService.get_incident_type_counts(
                provider_id=self.provider.pk
            )

        self.assertEqual(result, expected)
        selector_method.assert_called_once_with(provider_id=self.provider.pk)

    def test_get_severity_counts_delegates(self):
        expected = [{"severity": "high", "count": 2}]

        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_severity_counts",
            return_value=expected,
            create=True,
        ) as selector_method:
            result = PaymentProviderHealthIncidentService.get_severity_counts(
                provider_id=self.provider.pk
            )

        self.assertEqual(result, expected)
        selector_method.assert_called_once_with(provider_id=self.provider.pk)

    def test_get_status_counts_delegates(self):
        expected = [{"status": "open", "count": 2}]

        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_status_counts",
            return_value=expected,
            create=True,
        ) as selector_method:
            result = PaymentProviderHealthIncidentService.get_status_counts(
                provider_id=self.provider.pk
            )

        self.assertEqual(result, expected)
        selector_method.assert_called_once_with(provider_id=self.provider.pk)

    def test_get_environment_counts_delegates(self):
        expected = [{"environment": "live", "count": 2}]

        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_environment_counts",
            return_value=expected,
            create=True,
        ) as selector_method:
            result = PaymentProviderHealthIncidentService.get_environment_counts(
                provider_id=self.provider.pk
            )

        self.assertEqual(result, expected)
        selector_method.assert_called_once_with(provider_id=self.provider.pk)

    def test_get_source_counts_delegates(self):
        expected = [{"source": "monitoring", "count": 2}]

        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_source_counts",
            return_value=expected,
            create=True,
        ) as selector_method:
            result = PaymentProviderHealthIncidentService.get_source_counts(
                provider_id=self.provider.pk
            )

        self.assertEqual(result, expected)
        selector_method.assert_called_once_with(provider_id=self.provider.pk)

    def test_get_aggregate_statistics_delegates(self):
        expected = {"total": 5}

        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_aggregate_statistics",
            return_value=expected,
            create=True,
        ) as selector_method:
            result = PaymentProviderHealthIncidentService.get_aggregate_statistics()

        self.assertEqual(result, expected)
        selector_method.assert_called_once_with(None)

    def test_get_aggregate_statistics_passes_queryset(self):
        queryset = PaymentProviderHealthIncident.objects.all()

        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_aggregate_statistics",
            return_value={},
            create=True,
        ) as selector_method:
            PaymentProviderHealthIncidentService.get_aggregate_statistics(queryset)

        selector_method.assert_called_once_with(queryset)

    def test_get_provider_statistics_delegates_filters(self):
        started_from = timezone.now() - timedelta(days=7)
        started_to = timezone.now()
        expected = {"total": 3}

        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_provider_statistics",
            return_value=expected,
            create=True,
        ) as selector_method:
            result = PaymentProviderHealthIncidentService.get_provider_statistics(
                self.provider.pk,
                severity=PaymentProviderHealthIncident.Severity.HIGH,
                started_from=started_from,
                started_to=started_to,
            )

        self.assertEqual(result, expected)
        selector_method.assert_called_once_with(
            self.provider.pk,
            incident_type=None,
            severity=PaymentProviderHealthIncident.Severity.HIGH,
            status=None,
            environment=None,
            started_from=started_from,
            started_to=started_to,
        )

    def test_get_provider_statistics_rejects_reversed_range(self):
        start = timezone.now()
        end = start - timedelta(hours=1)

        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.get_provider_statistics(
                self.provider.pk,
                started_from=start,
                started_to=end,
            )

    def test_get_incident_count_delegates_filters(self):
        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_incident_count",
            return_value=4,
            create=True,
        ) as selector_method:
            result = PaymentProviderHealthIncidentService.get_incident_count(
                provider_id=self.provider.pk,
                severity=PaymentProviderHealthIncident.Severity.HIGH,
                active_only=True,
            )

        self.assertEqual(result, 4)
        selector_method.assert_called_once_with(
            provider_id=self.provider.pk,
            incident_type=None,
            severity=PaymentProviderHealthIncident.Severity.HIGH,
            status=None,
            environment=None,
            active_only=True,
        )

    def test_get_incident_count_rejects_invalid_active_only(self):
        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.get_incident_count(
                active_only="yes"
            )

    def test_has_incidents_delegates_filters(self):
        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "has_incidents",
            return_value=True,
            create=True,
        ) as selector_method:
            result = PaymentProviderHealthIncidentService.has_incidents(
                self.provider.pk,
                incident_type=PaymentProviderHealthIncident.IncidentType.API_FAILURE,
                active_only=True,
            )

        self.assertTrue(result)
        selector_method.assert_called_once_with(
            self.provider.pk,
            incident_type=PaymentProviderHealthIncident.IncidentType.API_FAILURE,
            severity=None,
            active_only=True,
        )

    def test_has_incidents_rejects_invalid_provider_id(self):
        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.has_incidents("invalid-provider")

    def test_get_provider_incident_count_delegates(self):
        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_provider_incident_count",
            return_value=5,
            create=True,
        ) as selector_method:
            result = PaymentProviderHealthIncidentService.get_provider_incident_count(
                self.provider.pk
            )

        self.assertEqual(result, 5)
        selector_method.assert_called_once_with(self.provider.pk)

    def test_get_active_incident_count_delegates(self):
        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_active_incident_count",
            return_value=2,
            create=True,
        ) as selector_method:
            result = PaymentProviderHealthIncidentService.get_active_incident_count(
                provider_id=self.provider.pk,
                severity=PaymentProviderHealthIncident.Severity.HIGH,
            )

        self.assertEqual(result, 2)
        selector_method.assert_called_once_with(
            provider_id=self.provider.pk,
            severity=PaymentProviderHealthIncident.Severity.HIGH,
        )

    def test_get_critical_incident_count_delegates(self):
        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_critical_incident_count",
            return_value=1,
            create=True,
        ) as selector_method:
            result = PaymentProviderHealthIncidentService.get_critical_incident_count(
                provider_id=self.provider.pk,
                active_only=True,
            )

        self.assertEqual(result, 1)
        selector_method.assert_called_once_with(
            provider_id=self.provider.pk,
            active_only=True,
        )

    def test_get_critical_incident_count_rejects_non_boolean_active_only(self):
        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.get_critical_incident_count(
                active_only="yes"
            )

    def test_get_total_occurrence_count_delegates(self):
        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_total_occurrence_count",
            return_value=8,
            create=True,
        ) as selector_method:
            result = PaymentProviderHealthIncidentService.get_total_occurrence_count(
                provider_id=self.provider.pk,
                incident_type=PaymentProviderHealthIncident.IncidentType.API_FAILURE,
            )

        self.assertEqual(result, 8)
        selector_method.assert_called_once_with(
            provider_id=self.provider.pk,
            incident_type=PaymentProviderHealthIncident.IncidentType.API_FAILURE,
        )

    def test_get_average_incident_duration_delegates(self):
        expected = timedelta(minutes=30)

        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_average_incident_duration",
            return_value=expected,
            create=True,
        ) as selector_method:
            result = (
                PaymentProviderHealthIncidentService.get_average_incident_duration(
                    provider_id=self.provider.pk,
                    resolved_only=True,
                )
            )

        self.assertEqual(result, expected)
        selector_method.assert_called_once_with(
            provider_id=self.provider.pk,
            resolved_only=True,
        )

    def test_get_average_incident_duration_rejects_invalid_resolved_only(self):
        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.get_average_incident_duration(
                resolved_only="yes"
            )

    def test_get_longest_incidents_delegates(self):
        with patch.object(
            PaymentProviderHealthIncidentService.selector,
            "get_longest_incidents",
            return_value=[self.incident],
            create=True,
        ) as selector_method:
            result = PaymentProviderHealthIncidentService.get_longest_incidents(
                provider_id=self.provider.pk,
                limit=5,
                resolved_only=False,
            )

        self.assertEqual(result, [self.incident])
        selector_method.assert_called_once_with(
            provider_id=self.provider.pk,
            limit=5,
            resolved_only=False,
        )

    def test_get_longest_incidents_rejects_invalid_resolved_only(self):
        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService.get_longest_incidents(
                resolved_only="yes"
            )

    def test_validate_incident_id_normalizes_uuid(self):
        normalized = PaymentProviderHealthIncidentService._validate_incident_id(
            str(self.incident.pk)
        )

        self.assertEqual(normalized, self.incident.pk)

    def test_validate_incident_id_rejects_invalid_uuid(self):
        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService._validate_incident_id("invalid")

    def test_validate_provider_id_normalizes_uuid(self):
        normalized = PaymentProviderHealthIncidentService._validate_provider_id(
            str(self.provider.pk)
        )

        self.assertEqual(normalized, self.provider.pk)

    def test_validate_provider_id_rejects_invalid_uuid(self):
        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService._validate_provider_id("invalid")

    def test_normalize_uuid_returns_none_for_invalid_value(self):
        self.assertIsNone(
            PaymentProviderHealthIncidentService._normalize_uuid("invalid")
        )

    def test_normalize_uuid_list_removes_duplicates(self):
        result = PaymentProviderHealthIncidentService._normalize_uuid_list(
            [self.provider.pk, str(self.provider.pk)]
        )

        self.assertEqual(result, [self.provider.pk])

    def test_normalize_uuid_list_returns_empty_for_none(self):
        self.assertEqual(
            PaymentProviderHealthIncidentService._normalize_uuid_list(None),
            [],
        )

    def test_normalize_uuid_list_rejects_invalid_uuid(self):
        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService._normalize_uuid_list(
                [self.provider.pk, "invalid"]
            )

    def test_normalize_text_strips_whitespace(self):
        self.assertEqual(
            PaymentProviderHealthIncidentService._normalize_text("  value  "),
            "value",
        )

    def test_normalize_text_converts_none_to_empty_string(self):
        self.assertEqual(
            PaymentProviderHealthIncidentService._normalize_text(None),
            "",
        )

    def test_validate_choice_returns_normalized_value(self):
        result = PaymentProviderHealthIncidentService._validate_choice(
            "  high  ",
            PaymentProviderHealthIncident.Severity,
            "severity",
        )

        self.assertEqual(result, PaymentProviderHealthIncident.Severity.HIGH)

    def test_validate_choice_rejects_invalid_value(self):
        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService._validate_choice(
                "urgent",
                PaymentProviderHealthIncident.Severity,
                "severity",
            )

    def test_normalize_choice_list_removes_duplicates(self):
        result = PaymentProviderHealthIncidentService._normalize_choice_list(
            [
                PaymentProviderHealthIncident.Status.OPEN,
                PaymentProviderHealthIncident.Status.OPEN,
            ],
            PaymentProviderHealthIncident.Status,
            "statuses",
        )

        self.assertEqual(result, [PaymentProviderHealthIncident.Status.OPEN])

    def test_normalize_choice_list_rejects_invalid_choice(self):
        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService._normalize_choice_list(
                ["invalid"],
                PaymentProviderHealthIncident.Status,
                "statuses",
            )

    def test_validate_datetime_accepts_datetime(self):
        value = timezone.now()

        self.assertEqual(
            PaymentProviderHealthIncidentService._validate_datetime(
                value,
                "timestamp",
            ),
            value,
        )

    def test_validate_datetime_rejects_non_datetime(self):
        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService._validate_datetime(
                "not-a-datetime",
                "timestamp",
            )

    def test_validate_datetime_range_accepts_valid_range(self):
        start = timezone.now()
        end = start + timedelta(hours=1)

        self.assertEqual(
            PaymentProviderHealthIncidentService._validate_datetime_range(
                start,
                end,
            ),
            (start, end),
        )

    def test_validate_datetime_range_rejects_reversed_range(self):
        start = timezone.now()
        end = start - timedelta(hours=1)

        with self.assertRaises(ValidationError):
            PaymentProviderHealthIncidentService._validate_datetime_range(
                start,
                end,
            )

    def test_validate_hours_accepts_zero(self):
        self.assertEqual(
            PaymentProviderHealthIncidentService._validate_hours(0),
            0,
        )

    def test_validate_hours_rejects_invalid_values(self):
        for value in (-1, True, 1.5):
            with self.subTest(value=value):
                with self.assertRaises(ValidationError):
                    PaymentProviderHealthIncidentService._validate_hours(value)

    def test_validate_occurrence_count_accepts_positive_integer(self):
        self.assertEqual(
            PaymentProviderHealthIncidentService._validate_occurrence_count(
                3,
                "occurrence_count",
            ),
            3,
        )

    def test_validate_occurrence_count_rejects_invalid_values(self):
        for value in (0, -1, True, 1.5):
            with self.subTest(value=value):
                with self.assertRaises(ValidationError):
                    PaymentProviderHealthIncidentService._validate_occurrence_count(
                        value,
                        "occurrence_count",
                    )

    def test_lifecycle_mutations_raise_for_invalid_incident_id(self):
        operations = (
            PaymentProviderHealthIncidentService.acknowledge_incident,
            PaymentProviderHealthIncidentService.resolve_incident,
            PaymentProviderHealthIncidentService.close_incident,
            PaymentProviderHealthIncidentService.reopen_incident,
        )

        for operation in operations:
            with self.subTest(operation=operation.__name__):
                with self.assertRaises(ValidationError):
                    operation("invalid-uuid")

    def test_lifecycle_mutations_raise_for_missing_incident(self):
        operations = (
            PaymentProviderHealthIncidentService.acknowledge_incident,
            PaymentProviderHealthIncidentService.resolve_incident,
            PaymentProviderHealthIncidentService.close_incident,
            PaymentProviderHealthIncidentService.reopen_incident,
        )

        for operation in operations:
            with self.subTest(operation=operation.__name__):
                with self.assertRaises(PaymentProviderHealthIncident.DoesNotExist):
                    operation(uuid4())