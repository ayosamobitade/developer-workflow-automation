from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import UUID

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_links.models.distribution.payment_link_distribution import (
    PaymentLinkDistribution,
)
from core.finance.payment_links.tests.factories.payment_link_distribution_factory import (
    PaymentLinkDistributionFactory,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def share():
    """
    Supply a lightweight related-object stand-in for in-memory model tests.

    Database-backed tests should pass a persisted PaymentLinkShare instance
    from the project's existing fixtures or factories.
    """
    return SimpleNamespace(pk=UUID("00000000-0000-0000-0000-000000000001"))


@pytest.fixture
def distribution(share):
    return PaymentLinkDistributionFactory.build(share=share)


class TestPaymentLinkDistributionChoices:
    def test_status_choices_contain_all_supported_statuses(self):
        assert {value for value, _ in PaymentLinkDistribution.Status.choices} == {
            "pending",
            "queued",
            "processing",
            "sent",
            "delivered",
            "failed",
            "cancelled",
        }

    def test_distribution_type_choices_contain_all_supported_types(self):
        assert {
            value
            for value, _ in PaymentLinkDistribution.DistributionType.choices
        } == {
            "direct",
            "automated",
            "bulk",
            "scheduled",
            "retry",
        }

    def test_default_status_is_pending(self, distribution):
        assert distribution.status == PaymentLinkDistribution.Status.PENDING

    def test_default_distribution_type_is_direct(self, distribution):
        assert (
            distribution.distribution_type
            == PaymentLinkDistribution.DistributionType.DIRECT
        )


class TestPaymentLinkDistributionFactory:
    def test_factory_builds_distribution_with_supplied_share(self, share):
        instance = PaymentLinkDistributionFactory.build(share=share)

        assert isinstance(instance, PaymentLinkDistribution)
        assert instance.share is share

    def test_factory_populates_expected_defaults(self, share):
        instance = PaymentLinkDistributionFactory.build(share=share)

        assert instance.status == PaymentLinkDistribution.Status.PENDING
        assert (
            instance.distribution_type
            == PaymentLinkDistribution.DistributionType.DIRECT
        )
        assert instance.attempt_number >= 1
        assert instance.provider == "test-provider"
        assert isinstance(instance.response_data, dict)
        assert isinstance(instance.metadata, dict)

    def test_factory_requires_share_for_build(self):
        with pytest.raises(ValueError, match="requires a PaymentLinkShare"):
            PaymentLinkDistributionFactory.build()

    def test_factory_generates_distinct_idempotency_keys(self, share):
        first = PaymentLinkDistributionFactory.build(share=share)
        second = PaymentLinkDistributionFactory.build(share=share)

        assert first.idempotency_key != second.idempotency_key

    def test_factory_status_helpers_set_required_timestamps(self, share):
        now = timezone.now()

        sent = PaymentLinkDistributionFactory.sent(
            share=share,
            started_at=now,
            sent_at=now,
        )
        delivered = PaymentLinkDistributionFactory.delivered(
            share=share,
            started_at=now,
            sent_at=now,
            delivered_at=now,
        )
        failed = PaymentLinkDistributionFactory.failed(
            share=share,
            started_at=now,
            failed_at=now,
        )
        cancelled = PaymentLinkDistributionFactory.cancelled(
            share=share,
            cancelled_at=now,
        )

        assert sent.sent_at is not None
        assert delivered.delivered_at is not None
        assert failed.failed_at is not None
        assert cancelled.cancelled_at is not None


class TestPaymentLinkDistributionRepresentation:
    def test_string_representation_includes_id_status_and_attempt(
        self,
        distribution,
    ):
        result = str(distribution)

        assert str(distribution.id) in result
        assert distribution.get_status_display() in result
        assert str(distribution.attempt_number) in result

    def test_uuid_primary_key_is_generated(self, distribution):
        assert isinstance(distribution.id, UUID)


class TestPaymentLinkDistributionProperties:
    @pytest.mark.parametrize(
        ("status", "expected"),
        [
            (PaymentLinkDistribution.Status.PENDING, True),
            (PaymentLinkDistribution.Status.QUEUED, False),
            (PaymentLinkDistribution.Status.PROCESSING, False),
            (PaymentLinkDistribution.Status.SENT, False),
            (PaymentLinkDistribution.Status.DELIVERED, False),
            (PaymentLinkDistribution.Status.FAILED, False),
            (PaymentLinkDistribution.Status.CANCELLED, False),
        ],
    )
    def test_is_pending(self, distribution, status, expected):
        distribution.status = status

        assert distribution.is_pending is expected

    @pytest.mark.parametrize(
        "status",
        [
            PaymentLinkDistribution.Status.QUEUED,
            PaymentLinkDistribution.Status.PROCESSING,
        ],
    )
    def test_is_processing_for_active_processing_statuses(
        self,
        distribution,
        status,
    ):
        distribution.status = status

        assert distribution.is_processing is True

    @pytest.mark.parametrize(
        "status",
        [
            PaymentLinkDistribution.Status.PENDING,
            PaymentLinkDistribution.Status.SENT,
            PaymentLinkDistribution.Status.DELIVERED,
            PaymentLinkDistribution.Status.FAILED,
            PaymentLinkDistribution.Status.CANCELLED,
        ],
    )
    def test_is_processing_false_for_other_statuses(
        self,
        distribution,
        status,
    ):
        distribution.status = status

        assert distribution.is_processing is False

    def test_is_sent_depends_on_sent_timestamp(self, distribution):
        assert distribution.is_sent is False

        distribution.sent_at = timezone.now()

        assert distribution.is_sent is True

    def test_is_delivered_requires_status_and_timestamp(self, distribution):
        distribution.status = PaymentLinkDistribution.Status.DELIVERED
        assert distribution.is_delivered is False

        distribution.delivered_at = timezone.now()
        assert distribution.is_delivered is True

    def test_is_failed(self, distribution):
        distribution.status = PaymentLinkDistribution.Status.FAILED

        assert distribution.is_failed is True

    def test_is_cancelled(self, distribution):
        distribution.status = PaymentLinkDistribution.Status.CANCELLED

        assert distribution.is_cancelled is True

    @pytest.mark.parametrize(
        "status",
        [
            PaymentLinkDistribution.Status.DELIVERED,
            PaymentLinkDistribution.Status.FAILED,
            PaymentLinkDistribution.Status.CANCELLED,
        ],
    )
    def test_is_terminal_for_terminal_statuses(self, distribution, status):
        distribution.status = status

        assert distribution.is_terminal is True

    @pytest.mark.parametrize(
        "status",
        [
            PaymentLinkDistribution.Status.PENDING,
            PaymentLinkDistribution.Status.QUEUED,
            PaymentLinkDistribution.Status.PROCESSING,
            PaymentLinkDistribution.Status.SENT,
        ],
    )
    def test_is_not_terminal_for_nonterminal_statuses(
        self,
        distribution,
        status,
    ):
        distribution.status = status

        assert distribution.is_terminal is False

    def test_can_be_retried_only_when_failed(self, distribution):
        distribution.status = PaymentLinkDistribution.Status.FAILED
        assert distribution.can_be_retried is True

        distribution.status = PaymentLinkDistribution.Status.SENT
        assert distribution.can_be_retried is False


class TestPaymentLinkDistributionValidation:
    def test_clean_accepts_valid_pending_distribution(self, distribution):
        distribution.full_clean()

    def test_clean_rejects_zero_attempt_number(self, distribution):
        distribution.attempt_number = 0

        with pytest.raises(ValidationError) as exc_info:
            distribution.full_clean()

        assert "attempt_number" in exc_info.value.message_dict

    def test_clean_rejects_delivery_without_sent_timestamp(self, distribution):
        distribution.delivered_at = timezone.now()

        with pytest.raises(ValidationError) as exc_info:
            distribution.full_clean()

        assert "delivered_at" in exc_info.value.message_dict

    def test_clean_rejects_sent_before_processing_started(self, distribution):
        now = timezone.now()
        distribution.started_at = now
        distribution.sent_at = now - timedelta(seconds=1)

        with pytest.raises(ValidationError) as exc_info:
            distribution.full_clean()

        assert "sent_at" in exc_info.value.message_dict

    def test_clean_rejects_delivery_before_sent(self, distribution):
        now = timezone.now()
        distribution.started_at = now - timedelta(minutes=2)
        distribution.sent_at = now
        distribution.delivered_at = now - timedelta(seconds=1)

        with pytest.raises(ValidationError) as exc_info:
            distribution.full_clean()

        assert "delivered_at" in exc_info.value.message_dict

    def test_clean_rejects_failure_before_processing_started(self, distribution):
        now = timezone.now()
        distribution.started_at = now
        distribution.failed_at = now - timedelta(seconds=1)

        with pytest.raises(ValidationError) as exc_info:
            distribution.full_clean()

        assert "failed_at" in exc_info.value.message_dict

    def test_clean_requires_delivered_timestamp_for_delivered_status(
        self,
        distribution,
    ):
        distribution.status = PaymentLinkDistribution.Status.DELIVERED

        with pytest.raises(ValidationError) as exc_info:
            distribution.full_clean()

        assert "delivered_at" in exc_info.value.message_dict

    def test_clean_requires_failed_timestamp_for_failed_status(
        self,
        distribution,
    ):
        distribution.status = PaymentLinkDistribution.Status.FAILED

        with pytest.raises(ValidationError) as exc_info:
            distribution.full_clean()

        assert "failed_at" in exc_info.value.message_dict

    def test_clean_requires_cancelled_timestamp_for_cancelled_status(
        self,
        distribution,
    ):
        distribution.status = PaymentLinkDistribution.Status.CANCELLED

        with pytest.raises(ValidationError) as exc_info:
            distribution.full_clean()

        assert "cancelled_at" in exc_info.value.message_dict

    @pytest.mark.parametrize("invalid_value", [None, [], "invalid", 42])
    def test_clean_rejects_non_dictionary_response_data(
        self,
        distribution,
        invalid_value,
    ):
        distribution.response_data = invalid_value

        with pytest.raises(ValidationError) as exc_info:
            distribution.full_clean()

        assert "response_data" in exc_info.value.message_dict

    @pytest.mark.parametrize("invalid_value", [None, [], "invalid", 42])
    def test_clean_rejects_non_dictionary_metadata(
        self,
        distribution,
        invalid_value,
    ):
        distribution.metadata = invalid_value

        with pytest.raises(ValidationError) as exc_info:
            distribution.full_clean()

        assert "metadata" in exc_info.value.message_dict

    def test_clean_accepts_valid_delivered_distribution(self, distribution):
        now = timezone.now()
        distribution.status = PaymentLinkDistribution.Status.DELIVERED
        distribution.started_at = now - timedelta(minutes=2)
        distribution.sent_at = now - timedelta(minutes=1)
        distribution.delivered_at = now

        distribution.full_clean()

    def test_clean_accepts_valid_failed_distribution(self, distribution):
        now = timezone.now()
        distribution.status = PaymentLinkDistribution.Status.FAILED
        distribution.started_at = now - timedelta(minutes=1)
        distribution.failed_at = now

        distribution.full_clean()


class TestPaymentLinkDistributionTransitions:
    def test_mark_as_queued_updates_status_and_schedule(
        self,
        distribution,
    ):
        scheduled_at = timezone.now() + timedelta(hours=1)

        distribution.mark_as_queued(
            scheduled_at=scheduled_at,
            save=False,
        )

        assert distribution.status == PaymentLinkDistribution.Status.QUEUED
        assert distribution.scheduled_at == scheduled_at

    def test_mark_as_queued_preserves_schedule_when_not_supplied(
        self,
        distribution,
    ):
        scheduled_at = timezone.now() + timedelta(hours=1)
        distribution.scheduled_at = scheduled_at

        distribution.mark_as_queued(save=False)

        assert distribution.scheduled_at == scheduled_at

    def test_mark_as_processing_sets_status_and_timestamp(
        self,
        distribution,
    ):
        distribution.mark_as_processing(save=False)

        assert (
            distribution.status
            == PaymentLinkDistribution.Status.PROCESSING
        )
        assert distribution.started_at is not None

    def test_mark_as_processing_uses_supplied_timestamp(
        self,
        distribution,
    ):
        started_at = timezone.now() - timedelta(minutes=1)

        distribution.mark_as_processing(
            started_at=started_at,
            save=False,
        )

        assert distribution.started_at == started_at

    def test_mark_as_sent_updates_status_and_fields(self, distribution):
        now = timezone.now()
        distribution.started_at = now - timedelta(minutes=1)
        distribution.failed_at = now
        distribution.error_code = "old_error"
        distribution.error_message = "Old error"

        distribution.mark_as_sent(
            sent_at=now,
            provider_reference="provider-ref-123",
            save=False,
        )

        assert distribution.status == PaymentLinkDistribution.Status.SENT
        assert distribution.sent_at == now
        assert distribution.failed_at is None
        assert distribution.error_code == ""
        assert distribution.error_message == ""
        assert distribution.provider_reference == "provider-ref-123"

    def test_mark_as_sent_preserves_provider_reference_when_omitted(
        self,
        distribution,
    ):
        distribution.provider_reference = "existing-reference"

        distribution.mark_as_sent(save=False)

        assert distribution.provider_reference == "existing-reference"

    def test_mark_as_delivered_requires_sent_timestamp(self, distribution):
        with pytest.raises(ValidationError) as exc_info:
            distribution.mark_as_delivered(save=False)

        assert "sent_at" in exc_info.value.message_dict

    def test_mark_as_delivered_updates_status_and_timestamp(
        self,
        distribution,
    ):
        now = timezone.now()
        distribution.sent_at = now - timedelta(minutes=1)

        distribution.mark_as_delivered(
            delivered_at=now,
            save=False,
        )

        assert (
            distribution.status
            == PaymentLinkDistribution.Status.DELIVERED
        )
        assert distribution.delivered_at == now

    def test_mark_as_failed_updates_error_details(self, distribution):
        failed_at = timezone.now()

        distribution.mark_as_failed(
            error_code="provider_timeout",
            error_message="Provider request timed out.",
            failed_at=failed_at,
            save=False,
        )

        assert distribution.status == PaymentLinkDistribution.Status.FAILED
        assert distribution.failed_at == failed_at
        assert distribution.error_code == "provider_timeout"
        assert distribution.error_message == "Provider request timed out."

    def test_cancel_updates_status_and_timestamp(self, distribution):
        cancelled_at = timezone.now()

        distribution.cancel(
            cancelled_at=cancelled_at,
            save=False,
        )

        assert (
            distribution.status
            == PaymentLinkDistribution.Status.CANCELLED
        )
        assert distribution.cancelled_at == cancelled_at

    @pytest.mark.parametrize(
        "status",
        [
            PaymentLinkDistribution.Status.DELIVERED,
            PaymentLinkDistribution.Status.FAILED,
            PaymentLinkDistribution.Status.CANCELLED,
        ],
    )
    def test_cancel_rejects_terminal_distribution(
        self,
        distribution,
        status,
    ):
        distribution.status = status

        with pytest.raises(ValidationError) as exc_info:
            distribution.cancel(save=False)

        assert "status" in exc_info.value.message_dict


class TestPaymentLinkDistributionModelMetadata:
    def test_database_table_name(self):
        assert (
            PaymentLinkDistribution._meta.db_table
            == "finance_payment_link_distributions"
        )

    def test_verbose_names(self):
        assert (
            PaymentLinkDistribution._meta.verbose_name
            == "Payment Link Distribution"
        )
        assert (
            PaymentLinkDistribution._meta.verbose_name_plural
            == "Payment Link Distributions"
        )

    def test_default_ordering(self):
        assert PaymentLinkDistribution._meta.ordering == ["-created_at"]

    def test_share_relationship_configuration(self):
        field = PaymentLinkDistribution._meta.get_field("share")

        assert field.remote_field.model._meta.model_name == "paymentlinkshare"
        assert field.remote_field.related_name == "distributions"

    def test_unique_idempotency_key(self):
        field = PaymentLinkDistribution._meta.get_field("idempotency_key")

        assert field.unique is True
        assert field.null is True
        assert field.blank is True

    def test_expected_database_constraints_are_declared(self):
        constraint_names = {
            constraint.name
            for constraint in PaymentLinkDistribution._meta.constraints
        }

        assert constraint_names == {
            "pld_attempt_number_positive",
            "pld_share_attempt_unique",
            "pld_delivery_requires_sent",
            "pld_delivered_requires_timestamp",
            "pld_failed_requires_timestamp",
            "pld_cancelled_requires_timestamp",
        }

    def test_expected_indexes_are_declared(self):
        index_names = {
            index.name
            for index in PaymentLinkDistribution._meta.indexes
        }

        assert index_names == {
            "pld_share_status_idx",
            "pld_share_created_idx",
            "pld_status_scheduled_idx",
            "pld_provider_ref_idx",
            "pld_type_status_idx",
        }