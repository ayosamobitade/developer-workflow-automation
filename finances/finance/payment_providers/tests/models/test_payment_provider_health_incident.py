from datetime import timedelta

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from core.finance.payment_providers.models.provider_monitoring.payment_provider_health_incident import (
    PaymentProviderHealthIncident,
)
from core.finance.payment_providers.tests.factories.payment_provider_health_incident_factory import (
    PaymentProviderHealthIncidentFactory,
)


class PaymentProviderHealthIncidentModelTests(TestCase):
    def test_factory_creates_valid_incident(self):
        incident = PaymentProviderHealthIncidentFactory()

        self.assertIsInstance(incident, PaymentProviderHealthIncident)
        self.assertIsNotNone(incident.pk)
        self.assertIsNotNone(incident.provider_id)
        self.assertEqual(incident.status, PaymentProviderHealthIncident.Status.OPEN)
        self.assertEqual(incident.severity, PaymentProviderHealthIncident.Severity.MEDIUM)
        self.assertTrue(incident.is_active)

    def test_uuid_primary_key_is_generated(self):
        incident = PaymentProviderHealthIncidentFactory()

        self.assertIsNotNone(incident.pk)
        self.assertEqual(incident.pk.version, 4)

    def test_string_representation(self):
        incident = PaymentProviderHealthIncidentFactory()

        self.assertEqual(
            str(incident),
            f"{incident.title} ({incident.provider_id})",
        )

    def test_factory_defaults(self):
        incident = PaymentProviderHealthIncidentFactory(
            affected_services=[],
            affected_regions=[],
            affected_countries=[],
            remediation_steps=[],
            metadata={},
        )

        self.assertEqual(
            incident.incident_type,
            PaymentProviderHealthIncident.IncidentType.API_FAILURE,
        )
        self.assertEqual(
            incident.severity,
            PaymentProviderHealthIncident.Severity.MEDIUM,
        )
        self.assertEqual(incident.status, PaymentProviderHealthIncident.Status.OPEN)
        self.assertEqual(
            incident.environment,
            PaymentProviderHealthIncident.Environment.LIVE,
        )
        self.assertEqual(incident.occurrence_count, 1)
        self.assertFalse(incident.is_customer_visible)
        self.assertTrue(incident.is_active)
        self.assertEqual(incident.affected_services, [])
        self.assertEqual(incident.metadata, {})

    def test_model_table_name(self):
        self.assertEqual(
            PaymentProviderHealthIncident._meta.db_table,
            "payment_provider_health_incidents",
        )

    def test_model_ordering(self):
        older = PaymentProviderHealthIncidentFactory(
            started_at=timezone.now() - timedelta(hours=3)
        )
        newer = PaymentProviderHealthIncidentFactory(
            started_at=timezone.now() - timedelta(hours=1)
        )

        incidents = list(
            PaymentProviderHealthIncident.objects.filter(
                pk__in=[older.pk, newer.pk]
            )
        )

        self.assertEqual(incidents, [newer, older])

    def test_provider_related_name(self):
        incident = PaymentProviderHealthIncidentFactory()

        self.assertIn(
            incident,
            incident.provider.health_incidents.all(),
        )

    def test_deleting_provider_cascades_to_incidents(self):
        incident = PaymentProviderHealthIncidentFactory()
        provider = incident.provider
        incident_id = incident.pk

        provider.delete()

        self.assertFalse(
            PaymentProviderHealthIncident.objects.filter(pk=incident_id).exists()
        )

    def test_title_is_trimmed_on_save(self):
        incident = PaymentProviderHealthIncidentFactory.build(
            title="  Provider API unavailable  "
        )
        incident.save()

        self.assertEqual(incident.title, "Provider API unavailable")

    def test_whitespace_only_title_is_rejected(self):
        incident = PaymentProviderHealthIncidentFactory.build(title="   ")

        with self.assertRaises(ValidationError) as context:
            incident.full_clean()

        self.assertIn("title", context.exception.message_dict)

    def test_source_is_trimmed_and_lowercased(self):
        incident = PaymentProviderHealthIncidentFactory.build(
            source="  HEALTH_MONITOR  "
        )
        incident.save()

        self.assertEqual(incident.source, "health_monitor")

    def test_external_reference_is_trimmed(self):
        incident = PaymentProviderHealthIncidentFactory.build(
            external_reference="  EXT-123  "
        )
        incident.save()

        self.assertEqual(incident.external_reference, "EXT-123")

    def test_description_is_trimmed(self):
        incident = PaymentProviderHealthIncidentFactory.build(
            description="  Provider requests are failing.  "
        )
        incident.save()

        self.assertEqual(incident.description, "Provider requests are failing.")

    def test_none_metadata_is_normalized_to_empty_dictionary(self):
        incident = PaymentProviderHealthIncidentFactory.build(metadata=None)
        incident.save()

        self.assertEqual(incident.metadata, {})

    def test_non_dictionary_metadata_is_rejected(self):
        incident = PaymentProviderHealthIncidentFactory.build(metadata=["invalid"])

        with self.assertRaises(ValidationError) as context:
            incident.full_clean()

        self.assertIn("metadata", context.exception.message_dict)

    def test_none_affected_lists_are_normalized_to_empty_lists(self):
        incident = PaymentProviderHealthIncidentFactory.build(
            affected_services=None,
            affected_regions=None,
            affected_countries=None,
            remediation_steps=None,
        )
        incident.save()

        self.assertEqual(incident.affected_services, [])
        self.assertEqual(incident.affected_regions, [])
        self.assertEqual(incident.affected_countries, [])
        self.assertEqual(incident.remediation_steps, [])

    def test_non_list_affected_services_are_rejected(self):
        incident = PaymentProviderHealthIncidentFactory.build(
            affected_services="payments"
        )

        with self.assertRaises(ValidationError) as context:
            incident.full_clean()

        self.assertIn("affected_services", context.exception.message_dict)

    def test_non_list_affected_regions_are_rejected(self):
        incident = PaymentProviderHealthIncidentFactory.build(
            affected_regions="west_africa"
        )

        with self.assertRaises(ValidationError) as context:
            incident.full_clean()

        self.assertIn("affected_regions", context.exception.message_dict)

    def test_non_list_affected_countries_are_rejected(self):
        incident = PaymentProviderHealthIncidentFactory.build(
            affected_countries="NG"
        )

        with self.assertRaises(ValidationError) as context:
            incident.full_clean()

        self.assertIn("affected_countries", context.exception.message_dict)

    def test_non_list_remediation_steps_are_rejected(self):
        incident = PaymentProviderHealthIncidentFactory.build(
            remediation_steps="restart_service"
        )

        with self.assertRaises(ValidationError) as context:
            incident.full_clean()

        self.assertIn("remediation_steps", context.exception.message_dict)

    def test_occurrence_count_must_be_at_least_one(self):
        incident = PaymentProviderHealthIncidentFactory.build(occurrence_count=0)

        with self.assertRaises(ValidationError) as context:
            incident.full_clean()

        self.assertIn("occurrence_count", context.exception.message_dict)

    def test_detected_at_cannot_precede_started_at(self):
        started_at = timezone.now()
        incident = PaymentProviderHealthIncidentFactory.build(
            started_at=started_at,
            detected_at=started_at - timedelta(seconds=1),
        )

        with self.assertRaises(ValidationError) as context:
            incident.full_clean()

        self.assertIn("detected_at", context.exception.message_dict)

    def test_acknowledged_at_cannot_precede_started_at(self):
        started_at = timezone.now()
        incident = PaymentProviderHealthIncidentFactory.build(
            started_at=started_at,
            acknowledged_at=started_at - timedelta(seconds=1),
        )

        with self.assertRaises(ValidationError) as context:
            incident.full_clean()

        self.assertIn("acknowledged_at", context.exception.message_dict)

    def test_identified_at_cannot_precede_started_at(self):
        started_at = timezone.now()
        incident = PaymentProviderHealthIncidentFactory.build(
            started_at=started_at,
            identified_at=started_at - timedelta(seconds=1),
        )

        with self.assertRaises(ValidationError) as context:
            incident.full_clean()

        self.assertIn("identified_at", context.exception.message_dict)

    def test_resolved_at_cannot_precede_started_at(self):
        started_at = timezone.now()
        incident = PaymentProviderHealthIncidentFactory.build(
            started_at=started_at,
            status=PaymentProviderHealthIncident.Status.RESOLVED,
            resolved_at=started_at - timedelta(seconds=1),
        )

        with self.assertRaises(ValidationError) as context:
            incident.full_clean()

        self.assertIn("resolved_at", context.exception.message_dict)

    def test_closed_at_cannot_precede_started_at(self):
        started_at = timezone.now()
        incident = PaymentProviderHealthIncidentFactory.build(
            started_at=started_at,
            status=PaymentProviderHealthIncident.Status.CLOSED,
            resolved_at=started_at,
            closed_at=started_at - timedelta(seconds=1),
        )

        with self.assertRaises(ValidationError) as context:
            incident.full_clean()

        self.assertIn("closed_at", context.exception.message_dict)

    def test_last_occurred_at_cannot_precede_started_at(self):
        started_at = timezone.now()
        incident = PaymentProviderHealthIncidentFactory.build(
            started_at=started_at,
            last_occurred_at=started_at - timedelta(seconds=1),
        )

        with self.assertRaises(ValidationError) as context:
            incident.full_clean()

        self.assertIn("last_occurred_at", context.exception.message_dict)

    def test_resolved_at_requires_resolved_or_closed_status(self):
        incident = PaymentProviderHealthIncidentFactory.build(
            status=PaymentProviderHealthIncident.Status.INVESTIGATING,
            resolved_at=timezone.now(),
        )

        with self.assertRaises(ValidationError) as context:
            incident.full_clean()

        self.assertIn("resolved_at", context.exception.message_dict)

    def test_resolved_status_requires_resolved_at_during_full_clean(self):
        incident = PaymentProviderHealthIncidentFactory.build(
            status=PaymentProviderHealthIncident.Status.RESOLVED,
            resolved_at=None,
        )

        with self.assertRaises(ValidationError) as context:
            incident.full_clean()

        self.assertIn("resolved_at", context.exception.message_dict)

    def test_closed_status_requires_closed_at_during_full_clean(self):
        incident = PaymentProviderHealthIncidentFactory.build(
            status=PaymentProviderHealthIncident.Status.CLOSED,
            resolved_at=timezone.now(),
            closed_at=None,
        )

        with self.assertRaises(ValidationError) as context:
            incident.full_clean()

        self.assertIn("closed_at", context.exception.message_dict)

    def test_unresolved_status_rejects_resolved_at(self):
        incident = PaymentProviderHealthIncidentFactory.build(
            status=PaymentProviderHealthIncident.Status.OPEN,
            resolved_at=timezone.now(),
        )

        with self.assertRaises(ValidationError) as context:
            incident.full_clean()

        self.assertIn("resolved_at", context.exception.message_dict)

    def test_save_populates_acknowledged_at(self):
        incident = PaymentProviderHealthIncidentFactory.build(
            status=PaymentProviderHealthIncident.Status.ACKNOWLEDGED,
            acknowledged_at=None,
        )
        incident.save()

        self.assertIsNotNone(incident.acknowledged_at)

    def test_save_populates_identified_at(self):
        incident = PaymentProviderHealthIncidentFactory.build(
            status=PaymentProviderHealthIncident.Status.IDENTIFIED,
            identified_at=None,
        )
        incident.save()

        self.assertIsNotNone(incident.identified_at)

    def test_save_populates_resolved_at_and_deactivates_incident(self):
        incident = PaymentProviderHealthIncidentFactory.build(
            status=PaymentProviderHealthIncident.Status.RESOLVED,
            resolved_at=None,
            is_active=True,
        )
        incident.save()

        self.assertIsNotNone(incident.resolved_at)
        self.assertFalse(incident.is_active)

    def test_save_populates_closed_timestamps_and_deactivates_incident(self):
        incident = PaymentProviderHealthIncidentFactory.build(
            status=PaymentProviderHealthIncident.Status.CLOSED,
            resolved_at=None,
            closed_at=None,
            is_active=True,
        )
        incident.save()

        self.assertIsNotNone(incident.resolved_at)
        self.assertIsNotNone(incident.closed_at)
        self.assertFalse(incident.is_active)

    def test_save_reactivates_reopened_incident(self):
        incident = PaymentProviderHealthIncidentFactory.build(
            status=PaymentProviderHealthIncident.Status.REOPENED,
            is_active=False,
        )
        incident.save()

        self.assertTrue(incident.is_active)
        self.assertIsNone(incident.resolved_at)
        self.assertIsNone(incident.closed_at)

    def test_save_clears_resolution_timestamps_for_unresolved_status(self):
        incident = PaymentProviderHealthIncidentFactory(
            status=PaymentProviderHealthIncident.Status.RESOLVED,
        )
        incident.status = PaymentProviderHealthIncident.Status.INVESTIGATING
        incident.save()

        self.assertIsNone(incident.resolved_at)
        self.assertIsNone(incident.closed_at)

    def test_acknowledge_changes_status_and_persists_timestamp(self):
        incident = PaymentProviderHealthIncidentFactory()
        result = incident.acknowledge()

        self.assertIs(result, incident)
        self.assertEqual(
            incident.status,
            PaymentProviderHealthIncident.Status.ACKNOWLEDGED,
        )
        self.assertIsNotNone(incident.acknowledged_at)

        incident.refresh_from_db()
        self.assertEqual(
            incident.status,
            PaymentProviderHealthIncident.Status.ACKNOWLEDGED,
        )

    def test_acknowledge_can_skip_saving(self):
        incident = PaymentProviderHealthIncidentFactory()
        result = incident.acknowledge(save=False)

        self.assertIs(result, incident)
        self.assertEqual(
            incident.status,
            PaymentProviderHealthIncident.Status.ACKNOWLEDGED,
        )

        incident.refresh_from_db()
        self.assertEqual(incident.status, PaymentProviderHealthIncident.Status.OPEN)

    def test_resolve_changes_status_summary_and_active_state(self):
        incident = PaymentProviderHealthIncidentFactory()
        result = incident.resolve(resolution_summary="  Service restored.  ")

        self.assertIs(result, incident)
        self.assertEqual(
            incident.status,
            PaymentProviderHealthIncident.Status.RESOLVED,
        )
        self.assertEqual(incident.resolution_summary, "Service restored.")
        self.assertIsNotNone(incident.resolved_at)
        self.assertFalse(incident.is_active)

        incident.refresh_from_db()
        self.assertEqual(incident.resolution_summary, "Service restored.")

    def test_resolve_can_skip_saving(self):
        incident = PaymentProviderHealthIncidentFactory()
        result = incident.resolve(resolution_summary="Fixed.", save=False)

        self.assertIs(result, incident)
        self.assertEqual(
            incident.status,
            PaymentProviderHealthIncident.Status.RESOLVED,
        )

        incident.refresh_from_db()
        self.assertEqual(incident.status, PaymentProviderHealthIncident.Status.OPEN)

    def test_close_changes_status_and_sets_timestamps(self):
        incident = PaymentProviderHealthIncidentFactory()
        result = incident.close()

        self.assertIs(result, incident)
        self.assertEqual(
            incident.status,
            PaymentProviderHealthIncident.Status.CLOSED,
        )
        self.assertIsNotNone(incident.resolved_at)
        self.assertIsNotNone(incident.closed_at)
        self.assertFalse(incident.is_active)

        incident.refresh_from_db()
        self.assertEqual(
            incident.status,
            PaymentProviderHealthIncident.Status.CLOSED,
        )

    def test_close_can_skip_saving(self):
        incident = PaymentProviderHealthIncidentFactory()
        result = incident.close(save=False)

        self.assertIs(result, incident)
        self.assertEqual(
            incident.status,
            PaymentProviderHealthIncident.Status.CLOSED,
        )

        incident.refresh_from_db()
        self.assertEqual(incident.status, PaymentProviderHealthIncident.Status.OPEN)

    def test_reopen_clears_resolution_data_and_reactivates_incident(self):
        incident = PaymentProviderHealthIncidentFactory(resolved=True)
        result = incident.reopen()

        self.assertIs(result, incident)
        self.assertEqual(
            incident.status,
            PaymentProviderHealthIncident.Status.REOPENED,
        )
        self.assertIsNone(incident.resolved_at)
        self.assertIsNone(incident.closed_at)
        self.assertTrue(incident.is_active)

        incident.refresh_from_db()
        self.assertEqual(
            incident.status,
            PaymentProviderHealthIncident.Status.REOPENED,
        )

    def test_reopen_can_skip_saving(self):
        incident = PaymentProviderHealthIncidentFactory(resolved=True)
        result = incident.reopen(save=False)

        self.assertIs(result, incident)
        self.assertEqual(
            incident.status,
            PaymentProviderHealthIncident.Status.REOPENED,
        )

        incident.refresh_from_db()
        self.assertEqual(
            incident.status,
            PaymentProviderHealthIncident.Status.RESOLVED,
        )

    def test_is_resolved_is_false_for_open_incident(self):
        incident = PaymentProviderHealthIncidentFactory()

        self.assertFalse(incident.is_resolved)

    def test_is_resolved_is_true_for_resolved_incident(self):
        incident = PaymentProviderHealthIncidentFactory(resolved=True)

        self.assertTrue(incident.is_resolved)

    def test_is_resolved_is_true_for_closed_incident(self):
        incident = PaymentProviderHealthIncidentFactory(closed=True)

        self.assertTrue(incident.is_resolved)

    def test_is_critical_is_true_for_critical_severity(self):
        incident = PaymentProviderHealthIncidentFactory(
            severity=PaymentProviderHealthIncident.Severity.CRITICAL
        )

        self.assertTrue(incident.is_critical)

    def test_is_critical_is_false_for_non_critical_severity(self):
        incident = PaymentProviderHealthIncidentFactory(
            severity=PaymentProviderHealthIncident.Severity.HIGH
        )

        self.assertFalse(incident.is_critical)

    def test_is_open_is_true_for_active_unresolved_incident(self):
        incident = PaymentProviderHealthIncidentFactory()

        self.assertTrue(incident.is_open)

    def test_is_open_is_false_for_inactive_incident(self):
        incident = PaymentProviderHealthIncidentFactory(
            is_active=False,
            status=PaymentProviderHealthIncident.Status.INVESTIGATING,
        )

        self.assertFalse(incident.is_open)

    def test_is_open_is_false_for_resolved_incident(self):
        incident = PaymentProviderHealthIncidentFactory(resolved=True)

        self.assertFalse(incident.is_open)

    def test_duration_uses_current_time_for_unresolved_incident(self):
        started_at = timezone.now() - timedelta(minutes=5)
        incident = PaymentProviderHealthIncidentFactory(started_at=started_at)

        self.assertGreaterEqual(incident.duration.total_seconds(), 300)
        self.assertAlmostEqual(
            incident.duration_seconds,
            incident.duration.total_seconds(),
            places=3,
        )

    def test_duration_uses_resolved_at_for_resolved_incident(self):
        started_at = timezone.now() - timedelta(minutes=10)
        resolved_at = started_at + timedelta(minutes=4)
        incident = PaymentProviderHealthIncidentFactory(
            started_at=started_at,
            resolved=True,
            resolved_at=resolved_at,
        )

        self.assertEqual(incident.duration, timedelta(minutes=4))
        self.assertEqual(incident.duration_seconds, 240)

    def test_duration_uses_resolved_at_for_closed_incident(self):
        started_at = timezone.now() - timedelta(minutes=10)
        resolved_at = started_at + timedelta(minutes=6)
        incident = PaymentProviderHealthIncidentFactory(
            started_at=started_at,
            closed=True,
            resolved_at=resolved_at,
            closed_at=resolved_at + timedelta(minutes=1),
        )

        self.assertEqual(incident.duration, timedelta(minutes=6))

    def test_customer_visibility_is_persisted(self):
        incident = PaymentProviderHealthIncidentFactory(customer_visible=True)
        incident.refresh_from_db()

        self.assertTrue(incident.is_customer_visible)

    def test_metadata_is_persisted(self):
        metadata = {"alert_id": "alert-123", "automated": True}
        incident = PaymentProviderHealthIncidentFactory(metadata=metadata)
        incident.refresh_from_db()

        self.assertEqual(incident.metadata, metadata)

    def test_affected_lists_are_persisted(self):
        incident = PaymentProviderHealthIncidentFactory(
            affected_services=["payments"],
            affected_regions=["west_africa"],
            affected_countries=["NG"],
            remediation_steps=["restart", "verify"],
        )
        incident.refresh_from_db()

        self.assertEqual(incident.affected_services, ["payments"])
        self.assertEqual(incident.affected_regions, ["west_africa"])
        self.assertEqual(incident.affected_countries, ["NG"])
        self.assertEqual(incident.remediation_steps, ["restart", "verify"])

    def test_created_and_updated_timestamps_are_populated(self):
        incident = PaymentProviderHealthIncidentFactory()

        self.assertIsNotNone(incident.created_at)
        self.assertIsNotNone(incident.updated_at)

    def test_updated_at_is_refreshed_after_save(self):
        incident = PaymentProviderHealthIncidentFactory()
        previous_updated_at = incident.updated_at

        incident.title = "Updated incident title"
        incident.save()

        self.assertGreaterEqual(incident.updated_at, previous_updated_at)

    def test_multiple_incidents_can_belong_to_same_provider(self):
        first = PaymentProviderHealthIncidentFactory()
        second = PaymentProviderHealthIncidentFactory(provider=first.provider)

        self.assertEqual(first.provider_id, second.provider_id)
        self.assertEqual(first.provider.health_incidents.count(), 2)

    def test_incidents_support_different_environments(self):
        test_incident = PaymentProviderHealthIncidentFactory(test_environment=True)
        live_incident = PaymentProviderHealthIncidentFactory(
            environment=PaymentProviderHealthIncident.Environment.LIVE
        )
        unknown_incident = PaymentProviderHealthIncidentFactory(
            unknown_environment=True
        )

        self.assertEqual(
            test_incident.environment,
            PaymentProviderHealthIncident.Environment.TEST,
        )
        self.assertEqual(
            live_incident.environment,
            PaymentProviderHealthIncident.Environment.LIVE,
        )
        self.assertEqual(
            unknown_incident.environment,
            PaymentProviderHealthIncident.Environment.UNKNOWN,
        )

    def test_factory_outage_trait(self):
        incident = PaymentProviderHealthIncidentFactory(outage=True)

        self.assertEqual(
            incident.incident_type,
            PaymentProviderHealthIncident.IncidentType.OUTAGE,
        )
        self.assertEqual(
            incident.severity,
            PaymentProviderHealthIncident.Severity.CRITICAL,
        )
        self.assertTrue(incident.is_customer_visible)

    def test_factory_security_incident_trait(self):
        incident = PaymentProviderHealthIncidentFactory(security_incident=True)

        self.assertEqual(
            incident.incident_type,
            PaymentProviderHealthIncident.IncidentType.SECURITY_INCIDENT,
        )
        self.assertEqual(
            incident.severity,
            PaymentProviderHealthIncident.Severity.CRITICAL,
        )
        self.assertTrue(incident.is_customer_visible)

    def test_factory_recurring_trait(self):
        incident = PaymentProviderHealthIncidentFactory(recurring=True)

        self.assertEqual(incident.occurrence_count, 3)
        self.assertIsNotNone(incident.last_occurred_at)

    def test_factory_metadata_trait(self):
        incident = PaymentProviderHealthIncidentFactory(with_metadata=True)

        self.assertEqual(incident.metadata["monitor"], "automated")
        self.assertEqual(incident.metadata["alert_id"], "alert-123")

    def test_invalid_incident_type_is_rejected(self):
        incident = PaymentProviderHealthIncidentFactory.build(
            incident_type="invalid_type"
        )

        with self.assertRaises(ValidationError) as context:
            incident.full_clean()

        self.assertIn("incident_type", context.exception.message_dict)

    def test_invalid_severity_is_rejected(self):
        incident = PaymentProviderHealthIncidentFactory.build(severity="urgent")

        with self.assertRaises(ValidationError) as context:
            incident.full_clean()

        self.assertIn("severity", context.exception.message_dict)

    def test_invalid_status_is_rejected(self):
        incident = PaymentProviderHealthIncidentFactory.build(status="pending")

        with self.assertRaises(ValidationError) as context:
            incident.full_clean()

        self.assertIn("status", context.exception.message_dict)

    def test_invalid_environment_is_rejected(self):
        incident = PaymentProviderHealthIncidentFactory.build(environment="staging")

        with self.assertRaises(ValidationError) as context:
            incident.full_clean()

        self.assertIn("environment", context.exception.message_dict)