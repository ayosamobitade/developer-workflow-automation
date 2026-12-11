from datetime import datetime, timedelta
from typing import Any, Iterable
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_monitoring.payment_provider_health_incident import (
    PaymentProviderHealthIncident,
)
from core.finance.payment_providers.selectors.provider_monitoring.payment_provider_health_incident_selector import (
    PaymentProviderHealthIncidentSelector,
)


class PaymentProviderHealthIncidentService:
    """
    Handles business operations for payment provider health incidents.

    Provides validated incident creation, updates, deletion, bulk recording,
    lifecycle transitions, metadata management, and access to incident
    statistics. Read operations are delegated to the corresponding selector.
    """

    model = PaymentProviderHealthIncident
    selector = PaymentProviderHealthIncidentSelector

    @classmethod
    @transaction.atomic
    def create_incident(
        cls,
        *,
        provider: Any,
        title: str,
        incident_type: str | None = None,
        severity: str | None = None,
        status: str | None = None,
        environment: str | None = None,
        description: str = "",
        affected_services: list | None = None,
        affected_regions: list | None = None,
        affected_countries: list | None = None,
        impact_summary: str = "",
        root_cause: str = "",
        resolution_summary: str = "",
        remediation_steps: list | None = None,
        external_reference: str = "",
        source: str = "",
        metadata: dict[str, Any] | None = None,
        started_at: datetime | None = None,
        detected_at: datetime | None = None,
        acknowledged_at: datetime | None = None,
        identified_at: datetime | None = None,
        resolved_at: datetime | None = None,
        closed_at: datetime | None = None,
        last_occurred_at: datetime | None = None,
        occurrence_count: int = 1,
        is_customer_visible: bool = False,
        is_active: bool = True,
    ) -> PaymentProviderHealthIncident:
        """Create and validate a payment provider health incident."""
        cls._validate_provider(provider)

        incident = cls.model(
            provider=provider,
            title=title,
            incident_type=incident_type or cls.model.IncidentType.OTHER,
            severity=severity or cls.model.Severity.MEDIUM,
            status=status or cls.model.Status.OPEN,
            environment=environment or cls.model.Environment.UNKNOWN,
            description=description,
            affected_services=(
                [] if affected_services is None else affected_services
            ),
            affected_regions=[] if affected_regions is None else affected_regions,
            affected_countries=(
                [] if affected_countries is None else affected_countries
            ),
            impact_summary=impact_summary,
            root_cause=root_cause,
            resolution_summary=resolution_summary,
            remediation_steps=(
                [] if remediation_steps is None else remediation_steps
            ),
            external_reference=external_reference,
            source=source,
            metadata={} if metadata is None else metadata,
            started_at=started_at or timezone.now(),
            detected_at=detected_at,
            acknowledged_at=acknowledged_at,
            identified_at=identified_at,
            resolved_at=resolved_at,
            closed_at=closed_at,
            last_occurred_at=last_occurred_at,
            occurrence_count=occurrence_count,
            is_customer_visible=is_customer_visible,
            is_active=is_active,
        )

        incident.full_clean()
        incident.save()

        return incident

    @classmethod
    @transaction.atomic
    def record_incident(
        cls,
        **incident_data: Any,
    ) -> PaymentProviderHealthIncident:
        """
        Record one health incident.

        This is an alias for create_incident intended for monitoring and
        incident-ingestion workflows.
        """
        return cls.create_incident(**incident_data)

    @classmethod
    @transaction.atomic
    def update_incident(
        cls,
        incident_id: UUID | str,
        *,
        updated_by: Any = None,
        **changes: Any,
    ) -> PaymentProviderHealthIncident:
        """
        Update an incident and validate the resulting model state.

        Only explicitly supported model fields can be changed. Lifecycle
        timestamps and active state are managed by the model's lifecycle
        methods and save behavior.
        """
        incident = cls.get_incident_or_raise(incident_id)

        allowed_fields = {
            "provider",
            "incident_type",
            "severity",
            "status",
            "environment",
            "title",
            "description",
            "affected_services",
            "affected_regions",
            "affected_countries",
            "impact_summary",
            "root_cause",
            "resolution_summary",
            "remediation_steps",
            "external_reference",
            "source",
            "metadata",
            "started_at",
            "detected_at",
            "acknowledged_at",
            "identified_at",
            "last_occurred_at",
            "occurrence_count",
            "is_customer_visible",
        }

        invalid_fields = set(changes) - allowed_fields

        if invalid_fields:
            raise ValidationError(
                {
                    field: (
                        "This field cannot be updated through the "
                        "health incident service."
                    )
                    for field in sorted(invalid_fields)
                }
            )

        if "provider" in changes:
            cls._validate_provider(changes["provider"])

        for field, value in changes.items():
            setattr(incident, field, value)

        incident.full_clean()
        incident.save()

        return incident

    @classmethod
    @transaction.atomic
    def delete_incident(
        cls,
        incident_id: UUID | str,
    ) -> bool:
        """Delete an incident by ID and return whether it was deleted."""
        incident = cls.get_incident_or_raise(incident_id)
        incident.delete()
        return True

    @classmethod
    @transaction.atomic
    def delete_incidents_for_provider(
        cls,
        provider_id: UUID | str,
    ) -> int:
        """Delete all health incidents belonging to a provider."""
        normalized_provider_id = cls._validate_provider_id(provider_id)

        deleted_count, _ = cls.model.objects.filter(
            provider_id=normalized_provider_id
        ).delete()

        return deleted_count

    @classmethod
    @transaction.atomic
    def bulk_record_incidents(
        cls,
        incidents: Iterable[dict[str, Any]],
    ) -> list[PaymentProviderHealthIncident]:
        """
        Validate and record multiple incidents atomically.

        Each item must contain provider and title. Individual model saves are
        used so that model lifecycle behavior and validation are preserved.
        """
        if isinstance(incidents, (str, bytes, dict)):
            raise ValidationError(
                {
                    "incidents": (
                        "Incidents must be an iterable of incident dictionaries."
                    )
                }
            )

        try:
            incident_data = list(incidents)
        except TypeError as exc:
            raise ValidationError(
                {
                    "incidents": (
                        "Incidents must be an iterable of incident dictionaries."
                    )
                }
            ) from exc

        if not incident_data:
            return []

        created_incidents = []

        for index, data in enumerate(incident_data):
            if not isinstance(data, dict):
                raise ValidationError(
                    {
                        "incidents": (
                            f"Incident at index {index} must be a dictionary."
                        )
                    }
                )

            item = dict(data)

            if "provider" not in item:
                raise ValidationError(
                    {
                        "incidents": (
                            f"Incident at index {index} requires a provider."
                        )
                    }
                )

            if "title" not in item:
                raise ValidationError(
                    {
                        "incidents": (
                            f"Incident at index {index} requires a title."
                        )
                    }
                )

            try:
                incident = cls.create_incident(**item)
            except ValidationError as exc:
                raise ValidationError(
                    {
                        "incidents": {
                            index: (
                                exc.message_dict
                                if hasattr(exc, "message_dict")
                                else exc.messages
                            )
                        }
                    }
                ) from exc

            created_incidents.append(incident)

        return created_incidents

    @classmethod
    @transaction.atomic
    def acknowledge_incident(
        cls,
        incident_id: UUID | str,
    ) -> PaymentProviderHealthIncident:
        """Acknowledge an incident and persist its lifecycle transition."""
        incident = cls._get_incident_for_update(incident_id)

        if incident.status in {cls.model.Status.RESOLVED, cls.model.Status.CLOSED}:
            raise ValidationError(
                {"status": "A resolved or closed incident cannot be acknowledged."}
            )

        incident.acknowledge()
        return incident

    @classmethod
    @transaction.atomic
    def resolve_incident(
        cls,
        incident_id: UUID | str,
        *,
        resolution_summary: str = "",
    ) -> PaymentProviderHealthIncident:
        """Resolve an incident and record its resolution summary."""
        normalized_summary = cls._normalize_text(resolution_summary)
        incident = cls._get_incident_for_update(incident_id)

        if incident.status == cls.model.Status.CLOSED:
            raise ValidationError(
                {"status": "A closed incident cannot be resolved again."}
            )

        incident.resolve(resolution_summary=normalized_summary)
        return incident

    @classmethod
    @transaction.atomic
    def close_incident(
        cls,
        incident_id: UUID | str,
    ) -> PaymentProviderHealthIncident:
        """Close an incident, recording resolution and closure timestamps."""
        incident = cls._get_incident_for_update(incident_id)

        if incident.status == cls.model.Status.CLOSED:
            raise ValidationError(
                {"status": "The incident is already closed."}
            )

        incident.close()
        return incident

    @classmethod
    @transaction.atomic
    def reopen_incident(
        cls,
        incident_id: UUID | str,
    ) -> PaymentProviderHealthIncident:
        """Reopen a resolved or closed incident."""
        incident = cls._get_incident_for_update(incident_id)

        if incident.status not in {
            cls.model.Status.RESOLVED,
            cls.model.Status.CLOSED,
        }:
            raise ValidationError(
                {"status": "Only resolved or closed incidents can be reopened."}
            )

        incident.reopen()
        return incident

    @classmethod
    @transaction.atomic
    def update_incident_status(
        cls,
        incident_id: UUID | str,
        status: str,
        *,
        resolution_summary: str | None = None,
    ) -> PaymentProviderHealthIncident:
        """
        Change incident status through supported lifecycle operations.

        Direct status assignment is intentionally avoided for transitions
        that require lifecycle timestamps or active-state changes.
        """
        normalized_status = cls._validate_choice(
            status,
            cls.model.Status,
            "status",
        )

        if normalized_status == cls.model.Status.ACKNOWLEDGED:
            return cls.acknowledge_incident(incident_id)

        if normalized_status == cls.model.Status.RESOLVED:
            return cls.resolve_incident(
                incident_id,
                resolution_summary=resolution_summary or "",
            )

        if normalized_status == cls.model.Status.CLOSED:
            incident = cls._get_incident_for_update(incident_id)

            if resolution_summary is not None:
                incident.resolution_summary = cls._normalize_text(
                    resolution_summary
                )

            incident.close()
            return incident

        if normalized_status == cls.model.Status.REOPENED:
            return cls.reopen_incident(incident_id)

        incident = cls._get_incident_for_update(incident_id)

        if incident.status in {
            cls.model.Status.RESOLVED,
            cls.model.Status.CLOSED,
        }:
            raise ValidationError(
                {
                    "status": (
                        "A resolved or closed incident must be reopened "
                        "before moving to an unresolved status."
                    )
                }
            )

        incident.status = normalized_status
        incident.full_clean()
        incident.save()

        return incident

    @classmethod
    @transaction.atomic
    def update_incident_severity(
        cls,
        incident_id: UUID | str,
        severity: str,
    ) -> PaymentProviderHealthIncident:
        """Change the severity of an incident."""
        normalized_severity = cls._validate_choice(
            severity,
            cls.model.Severity,
            "severity",
        )
        return cls.update_incident(
            incident_id,
            severity=normalized_severity,
        )

    @classmethod
    @transaction.atomic
    def update_customer_visibility(
        cls,
        incident_id: UUID | str,
        is_customer_visible: bool,
    ) -> PaymentProviderHealthIncident:
        """Set whether an incident is visible to customers."""
        if not isinstance(is_customer_visible, bool):
            raise ValidationError(
                {"is_customer_visible": "A boolean value is required."}
            )

        return cls.update_incident(
            incident_id,
            is_customer_visible=is_customer_visible,
        )

    @classmethod
    @transaction.atomic
    def record_occurrence(
        cls,
        incident_id: UUID | str,
        *,
        occurred_at: datetime | None = None,
        increment: int = 1,
    ) -> PaymentProviderHealthIncident:
        """
        Record another occurrence of an existing incident.

        The occurrence count is incremented and last_occurred_at is updated.
        """
        if (
            isinstance(increment, bool)
            or not isinstance(increment, int)
            or increment < 1
        ):
            raise ValidationError(
                {"increment": "Increment must be a positive integer."}
            )

        if occurred_at is not None:
            cls._validate_datetime(occurred_at, "occurred_at")

        incident = cls._get_incident_for_update(incident_id)
        occurrence_time = occurred_at or timezone.now()

        if occurrence_time < incident.started_at:
            raise ValidationError(
                {
                    "occurred_at": (
                        "An occurrence cannot precede the incident start."
                    )
                }
            )

        incident.occurrence_count += increment

        if (
            incident.last_occurred_at is None
            or occurrence_time > incident.last_occurred_at
        ):
            incident.last_occurred_at = occurrence_time

        if incident.status in {
            cls.model.Status.RESOLVED,
            cls.model.Status.CLOSED,
        }:
            incident.reopen()

        incident.full_clean()
        incident.save()

        return incident

    @classmethod
    @transaction.atomic
    def update_incident_metadata(
        cls,
        incident_id: UUID | str,
        metadata: dict[str, Any],
        *,
        merge: bool = True,
    ) -> PaymentProviderHealthIncident:
        """Replace or merge an incident's metadata dictionary."""
        if not isinstance(metadata, dict):
            raise ValidationError(
                {"metadata": "Incident metadata must be a dictionary."}
            )

        incident = cls.get_incident_or_raise(incident_id)

        if merge:
            existing_metadata = (
                incident.metadata if isinstance(incident.metadata, dict) else {}
            )
            incident.metadata = {**existing_metadata, **metadata}
        else:
            incident.metadata = metadata

        incident.full_clean()
        incident.save()

        return incident

    @classmethod
    @transaction.atomic
    def remove_incident_metadata_key(
        cls,
        incident_id: UUID | str,
        key: str,
    ) -> PaymentProviderHealthIncident:
        """Remove a top-level metadata key from an incident."""
        normalized_key = cls._normalize_text(key)

        if not normalized_key:
            raise ValidationError({"key": "A metadata key is required."})

        incident = cls.get_incident_or_raise(incident_id)
        metadata = dict(incident.metadata or {})
        metadata.pop(normalized_key, None)
        incident.metadata = metadata
        incident.full_clean()
        incident.save()

        return incident

    @classmethod
    @transaction.atomic
    def add_remediation_step(
        cls,
        incident_id: UUID | str,
        step: Any,
    ) -> PaymentProviderHealthIncident:
        """Append a remediation step to an incident."""
        if step is None or step == "":
            raise ValidationError(
                {"step": "A non-empty remediation step is required."}
            )

        incident = cls.get_incident_or_raise(incident_id)
        steps = list(incident.remediation_steps or [])
        steps.append(step)
        incident.remediation_steps = steps
        incident.full_clean()
        incident.save()

        return incident

    @classmethod
    @transaction.atomic
    def set_remediation_steps(
        cls,
        incident_id: UUID | str,
        steps: list,
    ) -> PaymentProviderHealthIncident:
        """Replace the remediation steps for an incident."""
        if not isinstance(steps, list):
            raise ValidationError(
                {"remediation_steps": "Remediation steps must be a list."}
            )

        incident = cls.get_incident_or_raise(incident_id)
        incident.remediation_steps = steps
        incident.full_clean()
        incident.save()

        return incident

    @classmethod
    def get_incident(
        cls,
        incident_id: UUID | str,
    ) -> PaymentProviderHealthIncident | None:
        """Retrieve an incident by UUID, returning None when it does not exist."""
        return cls.selector.get_by_id(incident_id)

    @classmethod
    def get_incident_or_raise(
        cls,
        incident_id: UUID | str,
    ) -> PaymentProviderHealthIncident:
        """Retrieve an incident by UUID or raise DoesNotExist."""
        return cls.selector.get_by_id_or_raise(incident_id)

    @classmethod
    def get_all_incidents(cls):
        """Return all health incidents."""
        return cls.selector.get_all()

    @classmethod
    def get_provider_incidents(
        cls,
        provider_id: UUID | str,
        *,
        limit: int | None = None,
    ):
        """Retrieve incidents belonging to one provider."""
        cls._validate_provider_id(provider_id)
        return cls.selector.get_for_provider(provider_id, limit=limit)

    @classmethod
    def get_provider_incidents_by_status(
        cls,
        provider_id: UUID | str,
        status: str,
        *,
        limit: int | None = None,
    ):
        """Retrieve a provider's incidents with a specific status."""
        cls._validate_provider_id(provider_id)
        cls._validate_choice(status, cls.model.Status, "status")

        return cls.selector.get_for_provider_and_status(
            provider_id,
            status,
            limit=limit,
        )

    @classmethod
    def get_provider_incidents_by_severity(
        cls,
        provider_id: UUID | str,
        severity: str,
        *,
        limit: int | None = None,
    ):
        """Retrieve a provider's incidents with a specific severity."""
        cls._validate_provider_id(provider_id)
        cls._validate_choice(severity, cls.model.Severity, "severity")

        return cls.selector.get_for_provider_and_severity(
            provider_id,
            severity,
            limit=limit,
        )

    @classmethod
    def get_provider_incidents_by_type(
        cls,
        provider_id: UUID | str,
        incident_type: str,
        *,
        limit: int | None = None,
    ):
        """Retrieve a provider's incidents of a specific type."""
        cls._validate_provider_id(provider_id)
        cls._validate_choice(
            incident_type,
            cls.model.IncidentType,
            "incident_type",
        )

        return cls.selector.get_for_provider_and_type(
            provider_id,
            incident_type,
            limit=limit,
        )

    @classmethod
    def get_latest_provider_incident(
        cls,
        provider_id: UUID | str,
    ) -> PaymentProviderHealthIncident | None:
        """Retrieve the latest incident recorded for a provider."""
        cls._validate_provider_id(provider_id)
        return cls.selector.get_latest_for_provider(provider_id)

    @classmethod
    def get_latest_provider_incident_by_type(
        cls,
        provider_id: UUID | str,
        incident_type: str,
    ) -> PaymentProviderHealthIncident | None:
        """Retrieve the latest provider incident for a specific incident type."""
        cls._validate_provider_id(provider_id)
        cls._validate_choice(
            incident_type,
            cls.model.IncidentType,
            "incident_type",
        )

        return cls.selector.get_latest_for_provider_and_type(
            provider_id,
            incident_type,
        )

    @classmethod
    def get_latest_provider_incident_by_status(
        cls,
        provider_id: UUID | str,
        status: str,
    ) -> PaymentProviderHealthIncident | None:
        """Retrieve the latest provider incident with a specific status."""
        cls._validate_provider_id(provider_id)
        cls._validate_choice(status, cls.model.Status, "status")

        return cls.selector.get_latest_for_provider_and_status(
            provider_id,
            status,
        )

    @classmethod
    def get_latest_incidents_for_providers(
        cls,
        provider_ids: Iterable[UUID | str],
        *,
        limit: int | None = None,
    ):
        """Retrieve incidents belonging to multiple providers."""
        normalized_ids = cls._normalize_uuid_list(provider_ids)

        if not normalized_ids:
            return cls.selector.get_queryset().none()

        return cls.selector.get_latest_for_providers(
            normalized_ids,
            limit=limit,
        )

    @classmethod
    def get_latest_incidents(
        cls,
        *,
        limit: int | None = None,
    ):
        """
        Retrieve the latest incidents across providers.

        This returns matching incident records globally; it does not return
        only one incident per provider.
        """
        return cls.selector.get_latest_across_providers(limit=limit)

    @classmethod
    def get_incidents_by_type(
        cls,
        incident_type: str,
        *,
        limit: int | None = None,
    ):
        """Retrieve incidents of a specific type."""
        cls._validate_choice(
            incident_type,
            cls.model.IncidentType,
            "incident_type",
        )
        return cls.selector.get_by_incident_type(
            incident_type,
            limit=limit,
        )

    @classmethod
    def get_incidents_by_types(
        cls,
        incident_types: Iterable[str],
        *,
        limit: int | None = None,
    ):
        """Retrieve incidents matching any supplied incident type."""
        normalized = cls._normalize_choice_list(
            incident_types,
            cls.model.IncidentType,
            "incident_types",
        )
        return cls.selector.get_by_incident_types(normalized, limit=limit)

    @classmethod
    def get_incidents_by_severity(
        cls,
        severity: str,
        *,
        limit: int | None = None,
    ):
        """Retrieve incidents with a specific severity."""
        cls._validate_choice(severity, cls.model.Severity, "severity")
        return cls.selector.get_by_severity(severity, limit=limit)

    @classmethod
    def get_incidents_by_severities(
        cls,
        severities: Iterable[str],
        *,
        limit: int | None = None,
    ):
        """Retrieve incidents matching any supplied severity."""
        normalized = cls._normalize_choice_list(
            severities,
            cls.model.Severity,
            "severities",
        )
        return cls.selector.get_by_severities(normalized, limit=limit)

    @classmethod
    def get_incidents_by_status(
        cls,
        status: str,
        *,
        limit: int | None = None,
    ):
        """Retrieve incidents with a specific status."""
        cls._validate_choice(status, cls.model.Status, "status")
        return cls.selector.get_by_status(status, limit=limit)

    @classmethod
    def get_incidents_by_statuses(
        cls,
        statuses: Iterable[str],
        *,
        limit: int | None = None,
    ):
        """Retrieve incidents matching any supplied status."""
        normalized = cls._normalize_choice_list(
            statuses,
            cls.model.Status,
            "statuses",
        )
        return cls.selector.get_by_statuses(normalized, limit=limit)

    @classmethod
    def get_incidents_by_environment(
        cls,
        environment: str,
        *,
        limit: int | None = None,
    ):
        """Retrieve incidents for a specific environment."""
        cls._validate_choice(
            environment,
            cls.model.Environment,
            "environment",
        )
        return cls.selector.get_by_environment(environment, limit=limit)

    @classmethod
    def get_incidents_by_environments(
        cls,
        environments: Iterable[str],
        *,
        limit: int | None = None,
    ):
        """Retrieve incidents matching any supplied environment."""
        normalized = cls._normalize_choice_list(
            environments,
            cls.model.Environment,
            "environments",
        )
        return cls.selector.get_by_environments(normalized, limit=limit)

    @classmethod
    def get_active_incidents(
        cls,
        *,
        provider_id: UUID | str | None = None,
        limit: int | None = None,
    ):
        """Retrieve active incidents, optionally restricted to a provider."""
        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        return cls.selector.get_active_incidents(
            provider_id=provider_id,
            limit=limit,
        )

    @classmethod
    def get_inactive_incidents(
        cls,
        *,
        provider_id: UUID | str | None = None,
        limit: int | None = None,
    ):
        """Retrieve inactive incidents, optionally restricted to a provider."""
        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        return cls.selector.get_inactive_incidents(
            provider_id=provider_id,
            limit=limit,
        )

    @classmethod
    def get_customer_visible_incidents(
        cls,
        *,
        provider_id: UUID | str | None = None,
        limit: int | None = None,
    ):
        """Retrieve incidents marked as visible to customers."""
        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        return cls.selector.get_customer_visible_incidents(
            provider_id=provider_id,
            limit=limit,
        )

    @classmethod
    def get_internal_incidents(
        cls,
        *,
        provider_id: UUID | str | None = None,
        limit: int | None = None,
    ):
        """Retrieve incidents not marked as customer-visible."""
        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        return cls.selector.get_internal_incidents(
            provider_id=provider_id,
            limit=limit,
        )

    @classmethod
    def get_open_incidents(
        cls,
        *,
        provider_id: UUID | str | None = None,
        limit: int | None = None,
    ):
        """Retrieve unresolved active incidents."""
        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        return cls.selector.get_open_incidents(
            provider_id=provider_id,
            limit=limit,
        )

    @classmethod
    def get_resolved_incidents(
        cls,
        *,
        provider_id: UUID | str | None = None,
        limit: int | None = None,
    ):
        """Retrieve resolved or closed incidents."""
        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        return cls.selector.get_resolved_incidents(
            provider_id=provider_id,
            limit=limit,
        )

    @classmethod
    def get_critical_incidents(
        cls,
        *,
        provider_id: UUID | str | None = None,
        active_only: bool = False,
        limit: int | None = None,
    ):
        """Retrieve critical-severity incidents."""
        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        return cls.selector.get_critical_incidents(
            provider_id=provider_id,
            active_only=active_only,
            limit=limit,
        )

    @classmethod
    def get_incidents_by_source(
        cls,
        source: str,
        *,
        limit: int | None = None,
    ):
        """Retrieve incidents reported by a specific source."""
        normalized_source = cls._normalize_text(source).lower()

        if not normalized_source:
            raise ValidationError({"source": "A source value is required."})

        return cls.selector.get_by_source(
            normalized_source,
            limit=limit,
        )

    @classmethod
    def get_incidents_by_external_reference(
        cls,
        external_reference: str,
    ):
        """Retrieve incidents associated with an external reference."""
        normalized_reference = cls._normalize_text(external_reference)

        if not normalized_reference:
            raise ValidationError(
                {"external_reference": "An external reference is required."}
            )

        return cls.selector.get_by_external_reference(normalized_reference)

    @classmethod
    def get_incidents_by_title(
        cls,
        title: str,
        *,
        exact: bool = True,
        limit: int | None = None,
    ):
        """Retrieve incidents by exact or partial title."""
        normalized_title = cls._normalize_text(title)

        if not normalized_title:
            raise ValidationError({"title": "A title is required."})

        return cls.selector.get_by_title(
            normalized_title,
            exact=exact,
            limit=limit,
        )

    @classmethod
    def search_incidents(
        cls,
        term: str,
        *,
        provider_id: UUID | str | None = None,
        limit: int | None = None,
    ):
        """Search incident titles, descriptions, references, and sources."""
        normalized_term = cls._normalize_text(term)

        if not normalized_term:
            raise ValidationError({"term": "A search term is required."})

        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        return cls.selector.search(
            normalized_term,
            provider_id=provider_id,
            limit=limit,
        )

    @classmethod
    def get_incidents_started_between(
        cls,
        start: datetime,
        end: datetime,
        *,
        provider_id: UUID | str | None = None,
    ):
        """Retrieve incidents whose start timestamps fall within a range."""
        cls._validate_datetime_range(start, end)

        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        return cls.selector.get_started_between(
            start,
            end,
            provider_id=provider_id,
        )

    @classmethod
    def get_incidents_started_since(
        cls,
        start: datetime,
        *,
        provider_id: UUID | str | None = None,
    ):
        """Retrieve incidents started on or after a timestamp."""
        cls._validate_datetime(start, "start")

        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        return cls.selector.get_started_since(
            start,
            provider_id=provider_id,
        )

    @classmethod
    def get_incidents_started_before(
        cls,
        end: datetime,
        *,
        provider_id: UUID | str | None = None,
    ):
        """Retrieve incidents started before a timestamp."""
        cls._validate_datetime(end, "end")

        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        return cls.selector.get_started_before(
            end,
            provider_id=provider_id,
        )

    @classmethod
    def get_incidents_detected_between(
        cls,
        start: datetime,
        end: datetime,
        *,
        provider_id: UUID | str | None = None,
    ):
        """Retrieve incidents detected within a timestamp range."""
        cls._validate_datetime_range(start, end)

        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        return cls.selector.get_detected_between(
            start,
            end,
            provider_id=provider_id,
        )

    @classmethod
    def get_incidents_resolved_between(
        cls,
        start: datetime,
        end: datetime,
        *,
        provider_id: UUID | str | None = None,
    ):
        """Retrieve incidents resolved within a timestamp range."""
        cls._validate_datetime_range(start, end)

        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        return cls.selector.get_resolved_between(
            start,
            end,
            provider_id=provider_id,
        )

    @classmethod
    def get_recent_incidents(
        cls,
        *,
        hours: int = 24,
        provider_id: UUID | str | None = None,
        incident_type: str | None = None,
        active_only: bool = False,
    ):
        """Retrieve incidents started within the most recent number of hours."""
        cls._validate_hours(hours)

        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        if incident_type is not None:
            cls._validate_choice(
                incident_type,
                cls.model.IncidentType,
                "incident_type",
            )

        return cls.selector.get_recent(
            hours=hours,
            provider_id=provider_id,
            incident_type=incident_type,
            active_only=active_only,
        )

    @classmethod
    def get_recent_incidents_for_provider(
        cls,
        provider_id: UUID | str,
        *,
        hours: int = 24,
        limit: int | None = None,
    ):
        """Retrieve recent incidents for one provider."""
        cls._validate_provider_id(provider_id)
        cls._validate_hours(hours)

        return cls.selector.get_recent_for_provider(
            provider_id,
            hours=hours,
            limit=limit,
        )

    @classmethod
    def get_stale_incidents(
        cls,
        *,
        older_than: datetime | None = None,
        hours: int | None = None,
        provider_id: UUID | str | None = None,
        severity: str | None = None,
    ):
        """Retrieve active incidents that have remained unresolved too long."""
        if older_than is not None:
            cls._validate_datetime(older_than, "older_than")

        if hours is not None:
            cls._validate_hours(hours)

        if older_than is not None and hours is not None:
            raise ValidationError(
                {
                    "hours": (
                        "Provide either older_than or hours, not both."
                    )
                }
            )

        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        if severity is not None:
            cls._validate_choice(severity, cls.model.Severity, "severity")

        return cls.selector.get_stale_incidents(
            older_than=older_than,
            hours=hours,
            provider_id=provider_id,
            severity=severity,
        )

    @classmethod
    def filter_incidents(cls, **filters: Any):
        """Retrieve incidents using the selector's supported filter options."""
        allowed_filters = {
            "provider_id",
            "provider_ids",
            "incident_type",
            "incident_types",
            "severity",
            "severities",
            "status",
            "statuses",
            "environment",
            "environments",
            "source",
            "source_contains",
            "title",
            "title_contains",
            "external_reference",
            "is_active",
            "is_customer_visible",
            "min_occurrence_count",
            "max_occurrence_count",
            "started_from",
            "started_to",
            "detected_from",
            "detected_to",
            "resolved_from",
            "resolved_to",
            "last_occurred_from",
            "last_occurred_to",
            "metadata_contains",
        }

        invalid_filters = set(filters) - allowed_filters

        if invalid_filters:
            raise ValidationError(
                {
                    field: "This filter is not supported."
                    for field in sorted(invalid_filters)
                }
            )

        normalized_filters = dict(filters)

        if "provider_id" in normalized_filters:
            normalized_filters["provider_id"] = cls._validate_provider_id(
                normalized_filters["provider_id"]
            )

        if "provider_ids" in normalized_filters:
            normalized_filters["provider_ids"] = cls._normalize_uuid_list(
                normalized_filters["provider_ids"]
            )

        for field, choices in (
            ("incident_type", cls.model.IncidentType),
            ("severity", cls.model.Severity),
            ("status", cls.model.Status),
            ("environment", cls.model.Environment),
        ):
            if field in normalized_filters:
                normalized_filters[field] = cls._validate_choice(
                    normalized_filters[field],
                    choices,
                    field,
                )

        for field, choices in (
            ("incident_types", cls.model.IncidentType),
            ("severities", cls.model.Severity),
            ("statuses", cls.model.Status),
            ("environments", cls.model.Environment),
        ):
            if field in normalized_filters:
                normalized_filters[field] = cls._normalize_choice_list(
                    normalized_filters[field],
                    choices,
                    field,
                )

        for field in (
            "started_from",
            "started_to",
            "detected_from",
            "detected_to",
            "resolved_from",
            "resolved_to",
            "last_occurred_from",
            "last_occurred_to",
        ):
            if field in normalized_filters:
                cls._validate_datetime(
                    normalized_filters[field],
                    field,
                )

        for lower_field, upper_field in (
            ("started_from", "started_to"),
            ("detected_from", "detected_to"),
            ("resolved_from", "resolved_to"),
            ("last_occurred_from", "last_occurred_to"),
        ):
            lower = normalized_filters.get(lower_field)
            upper = normalized_filters.get(upper_field)

            if lower is not None and upper is not None and lower > upper:
                raise ValidationError(
                    {
                        upper_field: (
                            "The end timestamp must not precede the start."
                        )
                    }
                )

        for field in ("source", "title", "external_reference"):
            if field in normalized_filters:
                normalized_filters[field] = cls._normalize_text(
                    normalized_filters[field]
                )

        for field in ("source_contains", "title_contains"):
            if field in normalized_filters:
                normalized_filters[field] = cls._normalize_text(
                    normalized_filters[field]
                )

        for field in ("is_active", "is_customer_visible"):
            if field in normalized_filters and not isinstance(
                normalized_filters[field],
                bool,
            ):
                raise ValidationError(
                    {field: "A boolean value is required."}
                )

        for field in ("min_occurrence_count", "max_occurrence_count"):
            if field in normalized_filters:
                normalized_filters[field] = cls._validate_occurrence_count(
                    normalized_filters[field],
                    field,
                )

        minimum = normalized_filters.get("min_occurrence_count")
        maximum = normalized_filters.get("max_occurrence_count")

        if minimum is not None and maximum is not None and minimum > maximum:
            raise ValidationError(
                {
                    "max_occurrence_count": (
                        "Maximum occurrence count cannot be less than minimum."
                    )
                }
            )

        if (
            "metadata_contains" in normalized_filters
            and not isinstance(normalized_filters["metadata_contains"], dict)
        ):
            raise ValidationError(
                {"metadata_contains": "Metadata filter must be a dictionary."}
            )

        return cls.selector.filter_incidents(**normalized_filters)

    @classmethod
    def get_metadata_value(
        cls,
        incident_id: UUID | str,
        key: str,
    ) -> Any:
        """Retrieve a top-level metadata value from an incident."""
        normalized_key = cls._normalize_text(key)

        if not normalized_key:
            raise ValidationError({"key": "A metadata key is required."})

        return cls.selector.get_metadata_value(incident_id, normalized_key)

    @classmethod
    def get_incidents_by_metadata(
        cls,
        key: str,
        value: Any,
        *,
        provider_id: UUID | str | None = None,
    ):
        """Retrieve incidents containing a metadata key-value pair."""
        normalized_key = cls._normalize_text(key)

        if not normalized_key:
            raise ValidationError({"key": "A metadata key is required."})

        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        return cls.selector.get_by_metadata(
            normalized_key,
            value,
            provider_id=provider_id,
        )

    @classmethod
    def get_incidents_with_metadata(
        cls,
        *,
        provider_id: UUID | str | None = None,
    ):
        """Retrieve incidents with non-empty metadata."""
        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        return cls.selector.get_with_metadata(provider_id=provider_id)

    @classmethod
    def get_incidents_without_metadata(
        cls,
        *,
        provider_id: UUID | str | None = None,
    ):
        """Retrieve incidents with empty metadata."""
        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        return cls.selector.get_without_metadata(provider_id=provider_id)

    @classmethod
    def get_provider_incident_counts(cls):
        """Return incident counts grouped by provider."""
        return cls.selector.get_provider_incident_counts()

    @classmethod
    def get_incident_type_counts(
        cls,
        *,
        provider_id: UUID | str | None = None,
    ):
        """Return incident counts grouped by incident type."""
        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        return cls.selector.get_incident_type_counts(
            provider_id=provider_id
        )

    @classmethod
    def get_severity_counts(
        cls,
        *,
        provider_id: UUID | str | None = None,
    ):
        """Return incident counts grouped by severity."""
        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        return cls.selector.get_severity_counts(provider_id=provider_id)

    @classmethod
    def get_status_counts(
        cls,
        *,
        provider_id: UUID | str | None = None,
    ):
        """Return incident counts grouped by status."""
        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        return cls.selector.get_status_counts(provider_id=provider_id)

    @classmethod
    def get_environment_counts(
        cls,
        *,
        provider_id: UUID | str | None = None,
    ):
        """Return incident counts grouped by environment."""
        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        return cls.selector.get_environment_counts(
            provider_id=provider_id
        )

    @classmethod
    def get_source_counts(
        cls,
        *,
        provider_id: UUID | str | None = None,
    ):
        """Return incident counts grouped by source."""
        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        return cls.selector.get_source_counts(provider_id=provider_id)

    @classmethod
    def get_aggregate_statistics(
        cls,
        queryset=None,
    ) -> dict[str, Any]:
        """Return aggregate statistics for an incident queryset."""
        return cls.selector.get_aggregate_statistics(queryset)

    @classmethod
    def get_provider_statistics(
        cls,
        provider_id: UUID | str,
        *,
        incident_type: str | None = None,
        severity: str | None = None,
        status: str | None = None,
        environment: str | None = None,
        started_from: datetime | None = None,
        started_to: datetime | None = None,
    ) -> dict[str, Any]:
        """Return aggregate health incident statistics for one provider."""
        cls._validate_provider_id(provider_id)

        for field, value, choices in (
            ("incident_type", incident_type, cls.model.IncidentType),
            ("severity", severity, cls.model.Severity),
            ("status", status, cls.model.Status),
            ("environment", environment, cls.model.Environment),
        ):
            if value is not None:
                cls._validate_choice(value, choices, field)

        if started_from is not None:
            cls._validate_datetime(started_from, "started_from")

        if started_to is not None:
            cls._validate_datetime(started_to, "started_to")

        if (
            started_from is not None
            and started_to is not None
            and started_from > started_to
        ):
            raise ValidationError(
                {"started_to": "The end timestamp must not precede the start."}
            )

        return cls.selector.get_provider_statistics(
            provider_id,
            incident_type=incident_type,
            severity=severity,
            status=status,
            environment=environment,
            started_from=started_from,
            started_to=started_to,
        )

    @classmethod
    def get_incident_count(
        cls,
        *,
        provider_id: UUID | str | None = None,
        incident_type: str | None = None,
        severity: str | None = None,
        status: str | None = None,
        environment: str | None = None,
        active_only: bool | None = None,
    ) -> int:
        """Return the number of incidents matching the supplied filters."""
        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        for field, value, choices in (
            ("incident_type", incident_type, cls.model.IncidentType),
            ("severity", severity, cls.model.Severity),
            ("status", status, cls.model.Status),
            ("environment", environment, cls.model.Environment),
        ):
            if value is not None:
                cls._validate_choice(value, choices, field)

        if active_only is not None and not isinstance(active_only, bool):
            raise ValidationError(
                {"active_only": "A boolean value is required."}
            )

        return cls.selector.get_incident_count(
            provider_id=provider_id,
            incident_type=incident_type,
            severity=severity,
            status=status,
            environment=environment,
            active_only=active_only,
        )

    @classmethod
    def has_incidents(
        cls,
        provider_id: UUID | str,
        *,
        incident_type: str | None = None,
        severity: str | None = None,
        active_only: bool | None = None,
    ) -> bool:
        """Check whether a provider has matching health incidents."""
        cls._validate_provider_id(provider_id)

        if incident_type is not None:
            cls._validate_choice(
                incident_type,
                cls.model.IncidentType,
                "incident_type",
            )

        if severity is not None:
            cls._validate_choice(severity, cls.model.Severity, "severity")

        if active_only is not None and not isinstance(active_only, bool):
            raise ValidationError(
                {"active_only": "A boolean value is required."}
            )

        return cls.selector.has_incidents(
            provider_id,
            incident_type=incident_type,
            severity=severity,
            active_only=active_only,
        )

    @classmethod
    def get_provider_incident_count(
        cls,
        provider_id: UUID | str,
    ) -> int:
        """Return the total number of incidents for a provider."""
        cls._validate_provider_id(provider_id)
        return cls.selector.get_provider_incident_count(provider_id)

    @classmethod
    def get_active_incident_count(
        cls,
        *,
        provider_id: UUID | str | None = None,
        severity: str | None = None,
    ) -> int:
        """Return the number of active incidents matching the filters."""
        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        if severity is not None:
            cls._validate_choice(severity, cls.model.Severity, "severity")

        return cls.selector.get_active_incident_count(
            provider_id=provider_id,
            severity=severity,
        )

    @classmethod
    def get_critical_incident_count(
        cls,
        *,
        provider_id: UUID | str | None = None,
        active_only: bool = False,
    ) -> int:
        """Return the number of critical incidents."""
        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        if not isinstance(active_only, bool):
            raise ValidationError(
                {"active_only": "A boolean value is required."}
            )

        return cls.selector.get_critical_incident_count(
            provider_id=provider_id,
            active_only=active_only,
        )

    @classmethod
    def get_total_occurrence_count(
        cls,
        *,
        provider_id: UUID | str | None = None,
        incident_type: str | None = None,
    ) -> int:
        """Return the sum of occurrence counts for matching incidents."""
        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        if incident_type is not None:
            cls._validate_choice(
                incident_type,
                cls.model.IncidentType,
                "incident_type",
            )

        return cls.selector.get_total_occurrence_count(
            provider_id=provider_id,
            incident_type=incident_type,
        )

    @classmethod
    def get_average_incident_duration(
        cls,
        *,
        provider_id: UUID | str | None = None,
        resolved_only: bool = True,
    ):
        """Return the average duration of matching incidents."""
        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        if not isinstance(resolved_only, bool):
            raise ValidationError(
                {"resolved_only": "A boolean value is required."}
            )

        return cls.selector.get_average_incident_duration(
            provider_id=provider_id,
            resolved_only=resolved_only,
        )

    @classmethod
    def get_longest_incidents(
        cls,
        *,
        provider_id: UUID | str | None = None,
        limit: int | None = None,
        resolved_only: bool | None = None,
    ):
        """Retrieve incidents ordered by their duration."""
        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        if resolved_only is not None and not isinstance(resolved_only, bool):
            raise ValidationError(
                {"resolved_only": "A boolean value is required."}
            )

        return cls.selector.get_longest_incidents(
            provider_id=provider_id,
            limit=limit,
            resolved_only=resolved_only,
        )

    @classmethod
    def _get_incident_for_update(
        cls,
        incident_id: UUID | str,
    ) -> PaymentProviderHealthIncident:
        """Retrieve and lock an incident for a lifecycle mutation."""
        normalized_id = cls._validate_incident_id(incident_id)

        try:
            return cls.model.objects.select_for_update().get(pk=normalized_id)
        except cls.model.DoesNotExist:
            raise

    @classmethod
    def _validate_incident_id(cls, incident_id: UUID | str) -> UUID:
        normalized_id = cls._normalize_uuid(incident_id)

        if normalized_id is None:
            raise ValidationError(
                {"incident_id": "A valid incident UUID is required."}
            )

        return normalized_id

    @classmethod
    def _validate_provider_id(cls, provider_id: UUID | str) -> UUID:
        normalized_id = cls._normalize_uuid(provider_id)

        if normalized_id is None:
            raise ValidationError(
                {"provider_id": "A valid provider UUID is required."}
            )

        return normalized_id

    @classmethod
    def _validate_provider(cls, provider: Any) -> None:
        """Validate a provider instance or provider UUID."""
        if provider is None:
            raise ValidationError({"provider": "A provider is required."})

        if hasattr(provider, "pk"):
            if provider.pk is None:
                raise ValidationError(
                    {"provider": "The provider must be saved before use."}
                )
            return

        if cls._normalize_uuid(provider) is None:
            raise ValidationError(
                {
                    "provider": (
                        "A saved provider instance or valid provider UUID is required."
                    )
                }
            )

    @staticmethod
    def _normalize_uuid(value: UUID | str | None) -> UUID | None:
        if value is None:
            return None

        if isinstance(value, UUID):
            return value

        try:
            return UUID(str(value).strip())
        except (ValueError, TypeError, AttributeError):
            return None

    @classmethod
    def _normalize_uuid_list(
        cls,
        values: Iterable[UUID | str] | None,
    ) -> list[UUID]:
        if values is None:
            return []

        if isinstance(values, (str, UUID)):
            values = [values]

        try:
            iterator = iter(values)
        except TypeError as exc:
            raise ValidationError(
                {"provider_ids": "Provider IDs must be an iterable of UUIDs."}
            ) from exc

        normalized = []

        for value in iterator:
            normalized_id = cls._normalize_uuid(value)

            if normalized_id is None:
                raise ValidationError(
                    {"provider_ids": "Every provider ID must be a valid UUID."}
                )

            normalized.append(normalized_id)

        return list(dict.fromkeys(normalized))

    @staticmethod
    def _normalize_text(value: str | None) -> str:
        if value is None:
            return ""

        return str(value).strip()

    @staticmethod
    def _validate_choice(
        value: str,
        choices: Any,
        field_name: str,
    ) -> str:
        normalized = str(value).strip() if value is not None else ""
        valid_values = {choice.value for choice in choices}

        if normalized not in valid_values:
            raise ValidationError(
                {
                    field_name: (
                        f"Invalid {field_name}. "
                        f"Expected one of: {', '.join(sorted(valid_values))}."
                    )
                }
            )

        return normalized

    @classmethod
    def _normalize_choice_list(
        cls,
        values: Iterable[str] | None,
        choices: Any,
        field_name: str,
    ) -> list[str]:
        if values is None:
            return []

        if isinstance(values, str):
            values = [values]

        try:
            iterator = iter(values)
        except TypeError as exc:
            raise ValidationError(
                {field_name: "This field must be an iterable of valid choices."}
            ) from exc

        normalized = []

        for value in iterator:
            normalized.append(
                cls._validate_choice(value, choices, field_name)
            )

        return list(dict.fromkeys(normalized))

    @staticmethod
    def _validate_datetime(
        value: datetime,
        field_name: str,
    ) -> datetime:
        if not isinstance(value, datetime):
            raise ValidationError(
                {field_name: "A valid datetime value is required."}
            )

        return value

    @classmethod
    def _validate_datetime_range(
        cls,
        start: datetime,
        end: datetime,
    ) -> tuple[datetime, datetime]:
        cls._validate_datetime(start, "start")
        cls._validate_datetime(end, "end")

        if start > end:
            raise ValidationError(
                {"end": "The end timestamp must not precede the start."}
            )

        return start, end

    @staticmethod
    def _validate_hours(hours: int) -> int:
        if isinstance(hours, bool) or not isinstance(hours, int) or hours < 0:
            raise ValidationError(
                {"hours": "Hours must be a non-negative integer."}
            )

        return hours

    @staticmethod
    def _validate_occurrence_count(
        value: int,
        field_name: str,
    ) -> int:
        if (
            isinstance(value, bool)
            or not isinstance(value, int)
            or value < 1
        ):
            raise ValidationError(
                {field_name: "Occurrence count must be a positive integer."}
            )

        return value