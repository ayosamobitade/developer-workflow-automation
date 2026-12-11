from __future__ import annotations

from datetime import timedelta
from uuid import uuid4

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from core.finance.payment_links.models.core.payment_link import PaymentLink
from core.finance.payment_links.models.distribution.payment_link_distribution import (
    PaymentLinkDistribution,
)
from core.finance.payment_links.models.distribution.payment_link_share import (
    PaymentLinkShare,
)
from core.finance.payment_links.services.distribution import (
    payment_link_distribution_service as service,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def payment_link():
    return PaymentLink.objects.create(
        organization_id=uuid4(),
        context_id=uuid4(),
        created_by_id=uuid4(),
        name="Test Payment Link",
        title="Test Payment Link",
        slug=f"test-payment-link-{uuid4().hex[:8]}",
    )


@pytest.fixture
def share(payment_link):
    return PaymentLinkShare.objects.create(
        payment_link=payment_link,
        channel=PaymentLinkShare.Channel.DIRECT,
    )


@pytest.fixture
def distribution(share):
    return service.create_distribution(
        share=share,
        destination="customer@example.com",
        provider="test-provider",
    )


@pytest.fixture
def failed_distribution(distribution):
    return service.mark_distribution_as_failed(
        distribution.pk,
        error_code="DELIVERY_FAILED",
        error_message="The provider could not deliver the message.",
    )


@pytest.fixture
def sent_distribution(distribution):
    started_at = timezone.now() - timedelta(minutes=2)
    service.start_distribution(distribution.pk, started_at=started_at)
    return service.mark_distribution_as_sent(
        distribution.pk,
        sent_at=started_at + timedelta(minutes=1),
        provider_reference="provider-reference-1",
    )


class TestDistributionRetrieval:
    def test_get_distribution_returns_distribution(self, distribution):
        result = service.get_distribution(distribution.pk)

        assert result.pk == distribution.pk

    def test_get_distribution_accepts_string_uuid(self, distribution):
        result = service.get_distribution(str(distribution.pk))

        assert result.pk == distribution.pk

    def test_get_distribution_filters_by_share(self, distribution, share):
        result = service.get_distribution(
            distribution.pk,
            share_id=share.pk,
        )

        assert result.pk == distribution.pk

    def test_get_distribution_rejects_wrong_share(self, distribution):
        with pytest.raises(ValidationError):
            service.get_distribution(
                distribution.pk,
                share_id=uuid4(),
            )

    def test_get_distribution_filters_by_organization(
        self,
        distribution,
        payment_link,
    ):
        result = service.get_distribution(
            distribution.pk,
            organization_id=payment_link.organization_id,
        )

        assert result.pk == distribution.pk

    def test_get_distribution_rejects_wrong_organization(self, distribution):
        with pytest.raises(ValidationError):
            service.get_distribution(
                distribution.pk,
                organization_id=uuid4(),
            )

    def test_get_distribution_filters_by_context(
        self,
        distribution,
        payment_link,
    ):
        result = service.get_distribution(
            distribution.pk,
            context_id=payment_link.context_id,
        )

        assert result.pk == distribution.pk

    def test_get_distribution_rejects_wrong_context(self, distribution):
        with pytest.raises(ValidationError):
            service.get_distribution(
                distribution.pk,
                context_id=uuid4(),
            )

    def test_get_distribution_rejects_missing_distribution(self):
        with pytest.raises(ValidationError):
            service.get_distribution(uuid4())

    def test_get_distribution_by_idempotency_key(self, share):
        created = service.create_distribution(
            share=share,
            idempotency_key="retrieve-by-idempotency",
        )

        result = service.get_distribution_by_idempotency_key(
            "retrieve-by-idempotency"
        )

        assert result.pk == created.pk

    def test_get_distribution_by_idempotency_key_returns_none_when_missing(self):
        assert (
            service.get_distribution_by_idempotency_key("unknown-idempotency")
            is None
        )

    def test_get_distribution_by_idempotency_key_requires_key(self):
        with pytest.raises(ValidationError):
            service.get_distribution_by_idempotency_key("")

    def test_get_distribution_by_provider_reference(self, sent_distribution):
        result = service.get_distribution_by_provider_reference(
            "provider-reference-1"
        )

        assert result.pk == sent_distribution.pk

    def test_get_distribution_by_provider_reference_filters_by_provider(
        self,
        sent_distribution,
    ):
        result = service.get_distribution_by_provider_reference(
            "provider-reference-1",
            provider="test-provider",
        )

        assert result.pk == sent_distribution.pk

    def test_get_distribution_by_provider_reference_returns_none_when_missing(
        self,
    ):
        assert (
            service.get_distribution_by_provider_reference("unknown-reference")
            is None
        )

    def test_get_distribution_by_provider_reference_requires_reference(self):
        with pytest.raises(ValidationError):
            service.get_distribution_by_provider_reference("")

    def test_list_distributions_returns_queryset(self, distribution):
        result = service.list_distributions()

        assert distribution in result

    def test_list_distributions_for_share(self, distribution, share):
        result = service.list_distributions_for_share(share.pk)

        assert distribution in result

    def test_count_distributions(self, distribution, share, payment_link):
        assert service.count_distributions() == 1
        assert service.count_distributions(share_id=share.pk) == 1
        assert (
            service.count_distributions(payment_link_id=payment_link.pk) == 1
        )
        assert (
            service.count_distributions(
                organization_id=payment_link.organization_id
            )
            == 1
        )
        assert (
            service.count_distributions(context_id=payment_link.context_id)
            == 1
        )
        assert (
            service.count_distributions(
                status=PaymentLinkDistribution.Status.PENDING
            )
            == 1
        )
        assert (
            service.count_distributions(
                distribution_type=PaymentLinkDistribution.DistributionType.DIRECT
            )
            == 1
        )

    def test_get_distribution_queryset_returns_queryset(self, distribution):
        result = service.get_distribution_queryset()

        assert distribution in result

    def test_distribution_exists_by_id(self, distribution):
        assert service.distribution_exists(distribution_id=distribution.pk)

    def test_distribution_exists_by_share(self, distribution, share):
        assert service.distribution_exists(share_id=share.pk)

    def test_distribution_exists_by_idempotency_key(self, share):
        service.create_distribution(
            share=share,
            idempotency_key="exists-idempotency",
        )

        assert service.distribution_exists(
            idempotency_key="exists-idempotency"
        )

    def test_distribution_exists_by_provider_reference(self, sent_distribution):
        assert service.distribution_exists(
            provider_reference="provider-reference-1"
        )

    def test_distribution_exists_returns_false_for_unknown_values(self):
        assert not service.distribution_exists(distribution_id=uuid4())

    def test_get_latest_distribution_attempt(self, share, distribution):
        result = service.get_latest_distribution_attempt(share.pk)

        assert result.pk == distribution.pk


class TestCreateDistribution:
    def test_create_distribution_uses_default_values(self, share):
        result = service.create_distribution(share=share)

        assert result.share_id == share.pk
        assert result.distribution_type == PaymentLinkDistribution.DistributionType.DIRECT
        assert result.status == PaymentLinkDistribution.Status.PENDING
        assert result.attempt_number == 1
        assert result.response_data == {}
        assert result.metadata == {}

    def test_create_distribution_saves_supplied_values(self, share):
        scheduled_at = timezone.now() + timedelta(hours=1)

        result = service.create_distribution(
            share=share,
            distribution_type=PaymentLinkDistribution.DistributionType.SCHEDULED,
            destination="customer@example.com",
            provider="email-provider",
            provider_reference="initial-reference",
            idempotency_key="create-distribution-key",
            scheduled_at=scheduled_at,
            response_data={"accepted": True},
            metadata={"source": "test"},
        )

        assert result.distribution_type == PaymentLinkDistribution.DistributionType.SCHEDULED
        assert result.destination == "customer@example.com"
        assert result.provider == "email-provider"
        assert result.provider_reference == "initial-reference"
        assert result.idempotency_key == "create-distribution-key"
        assert result.scheduled_at == scheduled_at
        assert result.response_data == {"accepted": True}
        assert result.metadata == {"source": "test"}

    @pytest.mark.parametrize(
        "distribution_type",
        [
            "invalid",
            "",
            "unknown",
        ],
    )
    def test_create_distribution_rejects_invalid_distribution_type(
        self,
        share,
        distribution_type,
    ):
        with pytest.raises(ValidationError):
            service.create_distribution(
                share=share,
                distribution_type=distribution_type,
            )

    @pytest.mark.parametrize(
        "status",
        [
            PaymentLinkDistribution.Status.QUEUED,
            PaymentLinkDistribution.Status.PROCESSING,
            PaymentLinkDistribution.Status.SENT,
            PaymentLinkDistribution.Status.DELIVERED,
            PaymentLinkDistribution.Status.FAILED,
            PaymentLinkDistribution.Status.CANCELLED,
        ],
    )
    def test_create_distribution_requires_pending_status(self, share, status):
        with pytest.raises(ValidationError):
            service.create_distribution(
                share=share,
                status=status,
            )

    def test_create_distribution_rejects_invalid_status(self, share):
        with pytest.raises(ValidationError):
            service.create_distribution(
                share=share,
                status="invalid",
            )

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("response_data", ["not", "a", "dictionary"]),
            ("metadata", "not-a-dictionary"),
        ],
    )
    def test_create_distribution_rejects_non_dictionary_json_fields(
        self,
        share,
        field,
        value,
    ):
        with pytest.raises(ValidationError):
            service.create_distribution(
                share=share,
                **{field: value},
            )

    def test_create_distribution_returns_existing_idempotent_record(self, share):
        original = service.create_distribution(
            share=share,
            idempotency_key="duplicate-create-key",
        )

        duplicate = service.create_distribution(
            share=share,
            idempotency_key="duplicate-create-key",
            destination="different@example.com",
        )

        assert duplicate.pk == original.pk
        assert duplicate.destination == original.destination
        assert PaymentLinkDistribution.objects.count() == 1

    def test_create_distribution_rejects_key_used_by_another_share(
        self,
        share,
        payment_link,
    ):
        original = service.create_distribution(
            share=share,
            idempotency_key="cross-share-key",
        )
        other_share = PaymentLinkShare.objects.create(
            payment_link=payment_link,
            channel=PaymentLinkShare.Channel.EMAIL,
        )

        with pytest.raises(ValidationError):
            service.create_distribution(
                share=other_share,
                idempotency_key="cross-share-key",
            )

        assert PaymentLinkDistribution.objects.count() == 1
        assert PaymentLinkDistribution.objects.get(pk=original.pk)

    def test_create_distribution_increments_attempt_number(self, share):
        first = service.create_distribution(share=share)
        service.mark_distribution_as_failed(first.pk)

        retry = service.retry_distribution(first.pk)

        assert first.attempt_number == 1
        assert retry.attempt_number == 2
        assert retry.share_id == share.pk


class TestUpdateDistribution:
    def test_update_distribution_changes_mutable_fields(self, distribution):
        scheduled_at = timezone.now() + timedelta(hours=2)

        result = service.update_distribution(
            distribution.pk,
            distribution_type=PaymentLinkDistribution.DistributionType.AUTOMATED,
            destination="updated@example.com",
            provider="updated-provider",
            provider_reference="updated-reference",
            idempotency_key="updated-idempotency",
            scheduled_at=scheduled_at,
            response_data={"updated": True},
            metadata={"updated": True},
        )

        assert result.distribution_type == PaymentLinkDistribution.DistributionType.AUTOMATED
        assert result.destination == "updated@example.com"
        assert result.provider == "updated-provider"
        assert result.provider_reference == "updated-reference"
        assert result.idempotency_key == "updated-idempotency"
        assert result.scheduled_at == scheduled_at
        assert result.response_data == {"updated": True}
        assert result.metadata == {"updated": True}

    def test_update_distribution_returns_unchanged_record_without_changes(
        self,
        distribution,
    ):
        result = service.update_distribution(distribution.pk)

        assert result.pk == distribution.pk
        assert result.destination == distribution.destination

    def test_update_distribution_rejects_unknown_fields(self, distribution):
        with pytest.raises(ValidationError):
            service.update_distribution(
                distribution.pk,
                unsupported_field="value",
            )

    def test_update_distribution_rejects_invalid_distribution_type(
        self,
        distribution,
    ):
        with pytest.raises(ValidationError):
            service.update_distribution(
                distribution.pk,
                distribution_type="invalid",
            )

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("metadata", ["invalid"]),
            ("response_data", "invalid"),
        ],
    )
    def test_update_distribution_rejects_invalid_json_fields(
        self,
        distribution,
        field,
        value,
    ):
        with pytest.raises(ValidationError):
            service.update_distribution(
                distribution.pk,
                **{field: value},
            )

    @pytest.mark.parametrize(
        "status",
        [
            PaymentLinkDistribution.Status.DELIVERED,
            PaymentLinkDistribution.Status.FAILED,
            PaymentLinkDistribution.Status.CANCELLED,
        ],
    )
    def test_update_distribution_rejects_terminal_distribution(
        self,
        share,
        status,
    ):
        distribution = service.create_distribution(share=share)

        if status == PaymentLinkDistribution.Status.DELIVERED:
            started_at = timezone.now() - timedelta(minutes=3)
            service.start_distribution(
                distribution.pk,
                started_at=started_at,
            )
            service.mark_distribution_as_sent(
                distribution.pk,
                sent_at=started_at + timedelta(minutes=1),
            )
            service.mark_distribution_as_delivered(
                distribution.pk,
                delivered_at=started_at + timedelta(minutes=2),
            )
        elif status == PaymentLinkDistribution.Status.FAILED:
            service.mark_distribution_as_failed(distribution.pk)
        else:
            service.cancel_distribution(distribution.pk)

        with pytest.raises(ValidationError):
            service.update_distribution(
                distribution.pk,
                destination="changed@example.com",
            )

    def test_update_distribution_rejects_missing_distribution(self):
        with pytest.raises(ValidationError):
            service.update_distribution(
                uuid4(),
                destination="missing@example.com",
            )

    def test_update_distribution_checks_share_scope(self, distribution):
        with pytest.raises(ValidationError):
            service.update_distribution(
                distribution.pk,
                share_id=uuid4(),
                destination="changed@example.com",
            )

    def test_update_distribution_checks_organization_scope(
        self,
        distribution,
        payment_link,
    ):
        with pytest.raises(ValidationError):
            service.update_distribution(
                distribution.pk,
                organization_id=uuid4(),
                destination="changed@example.com",
            )

    def test_update_distribution_checks_context_scope(
        self,
        distribution,
    ):
        with pytest.raises(ValidationError):
            service.update_distribution(
                distribution.pk,
                context_id=uuid4(),
                destination="changed@example.com",
            )


class TestDistributionStateTransitions:
    def test_queue_distribution(self, distribution):
        scheduled_at = timezone.now() + timedelta(hours=1)

        result = service.queue_distribution(
            distribution.pk,
            scheduled_at=scheduled_at,
        )

        assert result.status == PaymentLinkDistribution.Status.QUEUED
        assert result.scheduled_at == scheduled_at

    def test_queue_distribution_without_scheduled_time(self, distribution):
        result = service.queue_distribution(distribution.pk)

        assert result.status == PaymentLinkDistribution.Status.QUEUED
        assert result.scheduled_at is None

    def test_queue_distribution_rejects_non_pending_status(self, distribution):
        service.start_distribution(distribution.pk)

        with pytest.raises(ValidationError):
            service.queue_distribution(distribution.pk)

    def test_start_distribution_from_pending(self, distribution):
        started_at = timezone.now()

        result = service.start_distribution(
            distribution.pk,
            started_at=started_at,
        )

        assert result.status == PaymentLinkDistribution.Status.PROCESSING
        assert result.started_at == started_at

    def test_start_distribution_from_queued(self, distribution):
        scheduled_at = timezone.now() - timedelta(minutes=1)
        service.queue_distribution(
            distribution.pk,
            scheduled_at=scheduled_at,
        )
        started_at = timezone.now()

        result = service.start_distribution(
            distribution.pk,
            started_at=started_at,
        )

        assert result.status == PaymentLinkDistribution.Status.PROCESSING
        assert result.started_at == started_at

    def test_start_distribution_rejects_future_scheduled_time(
        self,
        distribution,
    ):
        scheduled_at = timezone.now() + timedelta(hours=1)
        service.queue_distribution(
            distribution.pk,
            scheduled_at=scheduled_at,
        )

        with pytest.raises(ValidationError):
            service.start_distribution(
                distribution.pk,
                started_at=timezone.now(),
            )

    def test_start_distribution_rejects_invalid_status(self, distribution):
        service.start_distribution(distribution.pk)

        with pytest.raises(ValidationError):
            service.start_distribution(distribution.pk)

    def test_mark_distribution_as_sent(self, distribution):
        started_at = timezone.now() - timedelta(minutes=1)
        service.start_distribution(
            distribution.pk,
            started_at=started_at,
        )
        sent_at = timezone.now()

        result = service.mark_distribution_as_sent(
            distribution.pk,
            sent_at=sent_at,
            provider_reference="sent-reference",
        )

        assert result.status == PaymentLinkDistribution.Status.SENT
        assert result.sent_at == sent_at
        assert result.provider_reference == "sent-reference"

    def test_mark_distribution_as_sent_rejects_timestamp_before_start(
        self,
        distribution,
    ):
        started_at = timezone.now()
        service.start_distribution(
            distribution.pk,
            started_at=started_at,
        )

        with pytest.raises(ValidationError):
            service.mark_distribution_as_sent(
                distribution.pk,
                sent_at=started_at - timedelta(seconds=1),
            )

    def test_mark_distribution_as_sent_rejects_invalid_status(
        self,
        distribution,
    ):
        with pytest.raises(ValidationError):
            service.mark_distribution_as_sent(distribution.pk)

    def test_mark_distribution_as_delivered(self, sent_distribution):
        delivered_at = timezone.now()

        result = service.mark_distribution_as_delivered(
            sent_distribution.pk,
            delivered_at=delivered_at,
            response_data={"delivered": True},
        )

        assert result.status == PaymentLinkDistribution.Status.DELIVERED
        assert result.delivered_at == delivered_at
        assert result.response_data == {"delivered": True}

    def test_mark_distribution_as_delivered_is_idempotent(
        self,
        sent_distribution,
    ):
        delivered = service.mark_distribution_as_delivered(
            sent_distribution.pk,
        )
        original_delivered_at = delivered.delivered_at

        repeated = service.mark_distribution_as_delivered(
            sent_distribution.pk,
            delivered_at=timezone.now() + timedelta(minutes=1),
        )

        assert repeated.pk == delivered.pk
        assert repeated.delivered_at == original_delivered_at

    def test_mark_distribution_as_delivered_rejects_timestamp_before_sent(
        self,
        sent_distribution,
    ):
        with pytest.raises(ValidationError):
            service.mark_distribution_as_delivered(
                sent_distribution.pk,
                delivered_at=sent_distribution.sent_at - timedelta(seconds=1),
            )

    def test_mark_distribution_as_delivered_rejects_non_dictionary_response(
        self,
        sent_distribution,
    ):
        with pytest.raises(ValidationError):
            service.mark_distribution_as_delivered(
                sent_distribution.pk,
                response_data=["invalid"],
            )

    def test_mark_distribution_as_delivered_rejects_invalid_status(
        self,
        distribution,
    ):
        with pytest.raises(ValidationError):
            service.mark_distribution_as_delivered(distribution.pk)

    def test_mark_distribution_as_failed(self, distribution):
        started_at = timezone.now() - timedelta(minutes=1)
        service.start_distribution(
            distribution.pk,
            started_at=started_at,
        )
        failed_at = timezone.now()

        result = service.mark_distribution_as_failed(
            distribution.pk,
            error_code="PROVIDER_ERROR",
            error_message="Provider request failed.",
            failed_at=failed_at,
            response_data={"error": "provider unavailable"},
        )

        assert result.status == PaymentLinkDistribution.Status.FAILED
        assert result.failed_at == failed_at
        assert result.error_code == "PROVIDER_ERROR"
        assert result.error_message == "Provider request failed."
        assert result.response_data == {"error": "provider unavailable"}

    def test_mark_distribution_as_failed_from_pending(self, distribution):
        result = service.mark_distribution_as_failed(distribution.pk)

        assert result.status == PaymentLinkDistribution.Status.FAILED
        assert result.failed_at is not None

    def test_mark_distribution_as_failed_rejects_timestamp_before_start(
        self,
        distribution,
    ):
        started_at = timezone.now()
        service.start_distribution(
            distribution.pk,
            started_at=started_at,
        )

        with pytest.raises(ValidationError):
            service.mark_distribution_as_failed(
                distribution.pk,
                failed_at=started_at - timedelta(seconds=1),
            )

    def test_mark_distribution_as_failed_rejects_non_dictionary_response(
        self,
        distribution,
    ):
        with pytest.raises(ValidationError):
            service.mark_distribution_as_failed(
                distribution.pk,
                response_data="invalid",
            )

    def test_mark_distribution_as_failed_rejects_terminal_status(
        self,
        failed_distribution,
    ):
        with pytest.raises(ValidationError):
            service.mark_distribution_as_failed(
                failed_distribution.pk,
            )

    def test_cancel_distribution(self, distribution):
        cancelled_at = timezone.now()

        result = service.cancel_distribution(
            distribution.pk,
            cancelled_at=cancelled_at,
        )

        assert result.status == PaymentLinkDistribution.Status.CANCELLED
        assert result.cancelled_at == cancelled_at

    def test_cancel_distribution_is_idempotent(self, distribution):
        cancelled = service.cancel_distribution(distribution.pk)
        original_cancelled_at = cancelled.cancelled_at

        repeated = service.cancel_distribution(
            distribution.pk,
            cancelled_at=timezone.now() + timedelta(minutes=1),
        )

        assert repeated.pk == cancelled.pk
        assert repeated.cancelled_at == original_cancelled_at

    def test_cancel_distribution_rejects_delivered_distribution(
        self,
        sent_distribution,
    ):
        service.mark_distribution_as_delivered(sent_distribution.pk)

        with pytest.raises(ValidationError):
            service.cancel_distribution(sent_distribution.pk)

    def test_cancel_distribution_rejects_failed_distribution(
        self,
        failed_distribution,
    ):
        with pytest.raises(ValidationError):
            service.cancel_distribution(failed_distribution.pk)


class TestRetryDistribution:
    def test_retry_distribution_creates_next_attempt(self, failed_distribution):
        result = service.retry_distribution(failed_distribution.pk)

        assert result.pk != failed_distribution.pk
        assert result.share_id == failed_distribution.share_id
        assert result.attempt_number == failed_distribution.attempt_number + 1
        assert result.status == PaymentLinkDistribution.Status.PENDING
        assert result.distribution_type == PaymentLinkDistribution.DistributionType.RETRY

    def test_retry_distribution_copies_original_values(self, failed_distribution):
        result = service.retry_distribution(failed_distribution.pk)

        assert result.destination == failed_distribution.destination
        assert result.provider == failed_distribution.provider
        assert result.metadata == failed_distribution.metadata
        assert result.response_data == {}

    def test_retry_distribution_accepts_overrides(self, failed_distribution):
        scheduled_at = timezone.now() + timedelta(hours=1)

        result = service.retry_distribution(
            failed_distribution.pk,
            distribution_type=PaymentLinkDistribution.DistributionType.SCHEDULED,
            destination="retry@example.com",
            provider="retry-provider",
            idempotency_key="retry-idempotency",
            scheduled_at=scheduled_at,
            metadata={"retry": True},
        )

        assert result.distribution_type == PaymentLinkDistribution.DistributionType.SCHEDULED
        assert result.destination == "retry@example.com"
        assert result.provider == "retry-provider"
        assert result.idempotency_key == "retry-idempotency"
        assert result.scheduled_at == scheduled_at
        assert result.metadata == {"retry": True}

    def test_retry_distribution_rejects_non_failed_distribution(
        self,
        distribution,
    ):
        with pytest.raises(ValidationError):
            service.retry_distribution(distribution.pk)

    def test_retry_distribution_rejects_invalid_distribution_type(
        self,
        failed_distribution,
    ):
        with pytest.raises(ValidationError):
            service.retry_distribution(
                failed_distribution.pk,
                distribution_type="invalid",
            )

    def test_retry_distribution_rejects_non_dictionary_metadata(
        self,
        failed_distribution,
    ):
        with pytest.raises(ValidationError):
            service.retry_distribution(
                failed_distribution.pk,
                metadata="invalid",
            )

    def test_retry_distribution_returns_existing_idempotent_record(
        self,
        failed_distribution,
    ):
        existing = service.create_distribution(
            share=failed_distribution.share,
            idempotency_key="existing-retry-key",
        )

        result = service.retry_distribution(
            failed_distribution.pk,
            idempotency_key="existing-retry-key",
        )

        assert result.pk == existing.pk

    def test_retry_distribution_rejects_key_owned_by_another_share(
        self,
        failed_distribution,
        payment_link,
    ):
        other_share = PaymentLinkShare.objects.create(
            payment_link=payment_link,
            channel=PaymentLinkShare.Channel.EMAIL,
        )
        service.create_distribution(
            share=other_share,
            idempotency_key="another-share-retry-key",
        )

        with pytest.raises(ValidationError):
            service.retry_distribution(
                failed_distribution.pk,
                idempotency_key="another-share-retry-key",
            )


class TestDistributionMetadataAndResponse:
    def test_update_distribution_metadata_merges_by_default(self, distribution):
        distribution.metadata = {"existing": True}
        distribution.save(update_fields=["metadata"])

        result = service.update_distribution_metadata(
            distribution.pk,
            {"new": True},
        )

        assert result.metadata == {"existing": True, "new": True}

    def test_update_distribution_metadata_replaces_when_merge_disabled(
        self,
        distribution,
    ):
        distribution.metadata = {"existing": True}
        distribution.save(update_fields=["metadata"])

        result = service.update_distribution_metadata(
            distribution.pk,
            {"replacement": True},
            merge=False,
        )

        assert result.metadata == {"replacement": True}

    def test_update_distribution_metadata_rejects_non_dictionary(
        self,
        distribution,
    ):
        with pytest.raises(ValidationError):
            service.update_distribution_metadata(
                distribution.pk,
                ["invalid"],
            )

    def test_update_distribution_response_merges_by_default(self, distribution):
        distribution.response_data = {"existing": True}
        distribution.save(update_fields=["response_data"])

        result = service.update_distribution_response(
            distribution.pk,
            {"new": True},
        )

        assert result.response_data == {"existing": True, "new": True}

    def test_update_distribution_response_replaces_when_merge_disabled(
        self,
        distribution,
    ):
        distribution.response_data = {"existing": True}
        distribution.save(update_fields=["response_data"])

        result = service.update_distribution_response(
            distribution.pk,
            {"replacement": True},
            merge=False,
        )

        assert result.response_data == {"replacement": True}

    def test_update_distribution_response_rejects_non_dictionary(
        self,
        distribution,
    ):
        with pytest.raises(ValidationError):
            service.update_distribution_response(
                distribution.pk,
                "invalid",
            )

    def test_update_distribution_provider_reference(self, distribution):
        result = service.update_distribution_provider_reference(
            distribution.pk,
            "new-provider-reference",
            provider="new-provider",
        )

        assert result.provider_reference == "new-provider-reference"
        assert result.provider == "new-provider"

    def test_update_distribution_provider_reference_without_provider(
        self,
        distribution,
    ):
        result = service.update_distribution_provider_reference(
            distribution.pk,
            "new-provider-reference",
        )

        assert result.provider_reference == "new-provider-reference"
        assert result.provider == distribution.provider

    def test_update_distribution_provider_reference_requires_reference(
        self,
        distribution,
    ):
        with pytest.raises(ValidationError):
            service.update_distribution_provider_reference(
                distribution.pk,
                "",
            )

    def test_update_distribution_provider_reference_rejects_missing_distribution(
        self,
    ):
        with pytest.raises(ValidationError):
            service.update_distribution_provider_reference(
                uuid4(),
                "provider-reference",
            )


class TestBulkCancelDistributions:
    def test_bulk_cancel_cancels_active_distributions(self, share):
        first = service.create_distribution(share=share)
        second = service.create_distribution(share=share)
        third = service.create_distribution(share=share)

        cancelled_at = timezone.now()

        result = service.bulk_cancel_distributions(
            [first.pk, second.pk, third.pk],
            cancelled_at=cancelled_at,
        )

        assert result == 3

        for distribution_id in (first.pk, second.pk, third.pk):
            distribution = PaymentLinkDistribution.objects.get(
                pk=distribution_id
            )
            assert distribution.status == PaymentLinkDistribution.Status.CANCELLED
            assert distribution.cancelled_at == cancelled_at

    def test_bulk_cancel_skips_terminal_distributions(self, share):
        pending = service.create_distribution(share=share)
        failed = service.create_distribution(share=share)
        delivered = service.create_distribution(share=share)

        service.mark_distribution_as_failed(failed.pk)

        started_at = timezone.now() - timedelta(minutes=2)
        service.start_distribution(
            delivered.pk,
            started_at=started_at,
        )
        service.mark_distribution_as_sent(
            delivered.pk,
            sent_at=started_at + timedelta(minutes=1),
        )
        service.mark_distribution_as_delivered(
            delivered.pk,
            delivered_at=started_at + timedelta(minutes=1, seconds=30),
        )

        result = service.bulk_cancel_distributions(
            [pending.pk, failed.pk, delivered.pk]
        )

        assert result == 1
        assert (
            PaymentLinkDistribution.objects.get(pk=pending.pk).status
            == PaymentLinkDistribution.Status.CANCELLED
        )
        assert (
            PaymentLinkDistribution.objects.get(pk=failed.pk).status
            == PaymentLinkDistribution.Status.FAILED
        )
        assert (
            PaymentLinkDistribution.objects.get(pk=delivered.pk).status
            == PaymentLinkDistribution.Status.DELIVERED
        )

    def test_bulk_cancel_returns_zero_for_empty_ids(self):
        assert service.bulk_cancel_distributions([]) == 0

    def test_bulk_cancel_respects_organization_scope(
        self,
        share,
        payment_link,
    ):
        distribution = service.create_distribution(share=share)

        result = service.bulk_cancel_distributions(
            [distribution.pk],
            organization_id=uuid4(),
        )

        assert result == 0
        distribution.refresh_from_db()
        assert distribution.status == PaymentLinkDistribution.Status.PENDING

    def test_bulk_cancel_ignores_unknown_ids(self, distribution):
        result = service.bulk_cancel_distributions(
            [distribution.pk, uuid4()]
        )

        assert result == 1
        distribution.refresh_from_db()
        assert distribution.status == PaymentLinkDistribution.Status.CANCELLED


class TestDistributionPersistence:
    def test_create_distribution_persists_record(self, share):
        result = service.create_distribution(
            share=share,
            destination="persisted@example.com",
        )

        persisted = PaymentLinkDistribution.objects.get(pk=result.pk)

        assert persisted.destination == "persisted@example.com"

    def test_update_distribution_persists_changes(self, distribution):
        service.update_distribution(
            distribution.pk,
            destination="persisted-update@example.com",
        )

        distribution.refresh_from_db()

        assert distribution.destination == "persisted-update@example.com"

    def test_state_transition_persists_changes(self, distribution):
        service.queue_distribution(distribution.pk)

        distribution.refresh_from_db()

        assert distribution.status == PaymentLinkDistribution.Status.QUEUED

    def test_metadata_update_persists_changes(self, distribution):
        service.update_distribution_metadata(
            distribution.pk,
            {"persisted": True},
        )

        distribution.refresh_from_db()

        assert distribution.metadata == {"persisted": True}

    def test_response_update_persists_changes(self, distribution):
        service.update_distribution_response(
            distribution.pk,
            {"persisted": True},
        )

        distribution.refresh_from_db()

        assert distribution.response_data == {"persisted": True}

    def test_provider_reference_update_persists_changes(self, distribution):
        service.update_distribution_provider_reference(
            distribution.pk,
            "persisted-reference",
        )

        distribution.refresh_from_db()

        assert distribution.provider_reference == "persisted-reference"

    def test_retry_does_not_modify_original_distribution(self, failed_distribution):
        original_destination = failed_distribution.destination
        original_status = failed_distribution.status

        retry = service.retry_distribution(
            failed_distribution.pk,
            destination="retry-destination@example.com",
        )

        failed_distribution.refresh_from_db()

        assert failed_distribution.destination == original_destination
        assert failed_distribution.status == original_status
        assert retry.destination == "retry-destination@example.com"

    def test_latest_attempt_returns_highest_attempt_number(self, share):
        first = service.create_distribution(share=share)
        service.mark_distribution_as_failed(first.pk)

        second = service.retry_distribution(first.pk)
        service.mark_distribution_as_failed(second.pk)

        third = service.retry_distribution(second.pk)

        latest = service.get_latest_distribution_attempt(share.pk)

        assert latest.pk == third.pk
        assert latest.attempt_number == 3