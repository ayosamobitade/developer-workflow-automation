from __future__ import annotations

from datetime import date, timedelta
from uuid import uuid4

import pytest
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from core.finance.payment_links.models.core.payment_link import PaymentLink
from core.finance.payment_links.models.core.payment_link_status_history import (
    PaymentLinkStatusHistory,
)
from core.finance.payment_links.services.core.payment_link_status_history_service import (
    count_payment_link_status_history_service,
    create_payment_link_status_history,
    delete_payment_link_status_history,
    get_first_payment_link_status_history_service,
    get_latest_payment_link_status_by_status_service,
    get_latest_payment_link_status_history_for_organization_service,
    get_latest_payment_link_status_history_service,
    get_payment_link_status_history_for_update_service,
    get_payment_link_status_history_service,
    list_initial_payment_link_status_history_service,
    list_payment_link_status_changes_service,
    list_payment_link_status_histories_service,
    list_payment_link_status_history_before_service,
    list_payment_link_status_history_by_actor_service,
    list_payment_link_status_history_by_source_service,
    list_payment_link_status_history_by_status_service,
    list_payment_link_status_history_by_transition_service,
    list_payment_link_status_history_changed_between_service,
    list_payment_link_status_history_created_between_service,
    list_payment_link_status_history_for_context_service,
    list_payment_link_status_history_for_date_service,
    list_payment_link_status_history_for_payment_link_service,
    list_payment_link_status_history_for_payment_links_service,
    list_payment_link_status_history_for_source_service,
    list_payment_link_status_history_for_status_pair_service,
    list_payment_link_status_history_for_organization_service,
    list_payment_link_status_history_since_service,
    list_payment_link_status_history_with_metadata_service,
    list_payment_link_status_history_without_actor_service,
    list_recent_payment_link_status_history_service,
    payment_link_status_history_exists_service,
    record_external_payment_link_status_transition,
    record_payment_link_initial_status,
    record_payment_link_status_transition,
)
from core.finance.payment_links.tests.factories.payment_link_factory import (
    PaymentLinkFactory,
)


pytestmark = pytest.mark.django_db


def create_payment_link(
    *,
    status: str = PaymentLink.Status.DRAFT,
    organization_id=None,
    context_id=None,
    **kwargs,
) -> PaymentLink:
    return PaymentLinkFactory(
        status=status,
        organization_id=organization_id or uuid4(),
        context_id=context_id or uuid4(),
        **kwargs,
    )


def create_transition(
    payment_link: PaymentLink,
    *,
    new_status: str = PaymentLink.Status.ACTIVE,
    previous_status: str | None = PaymentLink.Status.DRAFT,
    changed_by_id=None,
    change_source: str = PaymentLinkStatusHistory.ChangeSource.USER,
    reason: str = "Status changed for testing.",
    metadata: dict | None = None,
    changed_at=None,
) -> PaymentLinkStatusHistory:
    return PaymentLinkStatusHistory.objects.create(
        payment_link=payment_link,
        previous_status=previous_status,
        new_status=new_status,
        changed_by_id=changed_by_id,
        change_source=change_source,
        reason=reason,
        metadata=metadata or {},
        changed_at=changed_at or timezone.now(),
    )


class TestCreatePaymentLinkStatusHistory:
    def test_creates_history_and_updates_payment_link_by_default(self):
        payment_link = create_payment_link()
        actor_id = uuid4()
        changed_at = timezone.now() - timedelta(minutes=5)
        metadata = {"source_reference": "gateway-123"}

        history = create_payment_link_status_history(
            payment_link_id=payment_link.pk,
            new_status=PaymentLink.Status.ACTIVE,
            changed_by_id=actor_id,
            change_source=PaymentLinkStatusHistory.ChangeSource.API,
            reason="Activated after verification.",
            metadata=metadata,
            changed_at=changed_at,
        )

        payment_link.refresh_from_db()
        history.refresh_from_db()

        assert history.payment_link_id == payment_link.pk
        assert history.previous_status == PaymentLink.Status.DRAFT
        assert history.new_status == PaymentLink.Status.ACTIVE
        assert history.changed_by_id == actor_id
        assert history.change_source == PaymentLinkStatusHistory.ChangeSource.API
        assert history.reason == "Activated after verification."
        assert history.metadata == metadata
        assert history.changed_at == changed_at
        assert payment_link.status == PaymentLink.Status.ACTIVE

    def test_can_record_history_without_updating_payment_link(self):
        payment_link = create_payment_link()

        history = create_payment_link_status_history(
            payment_link_id=payment_link.pk,
            new_status=PaymentLink.Status.ACTIVE,
            update_payment_link=False,
        )

        payment_link.refresh_from_db()

        assert history.previous_status == PaymentLink.Status.DRAFT
        assert history.new_status == PaymentLink.Status.ACTIVE
        assert payment_link.status == PaymentLink.Status.DRAFT

    def test_accepts_organization_and_context_scope(self):
        organization_id = uuid4()
        context_id = uuid4()
        payment_link = create_payment_link(
            organization_id=organization_id,
            context_id=context_id,
        )

        history = create_payment_link_status_history(
            payment_link_id=payment_link.pk,
            new_status=PaymentLink.Status.ACTIVE,
            organization_id=organization_id,
            context_id=context_id,
        )

        assert history.payment_link_id == payment_link.pk

    def test_rejects_payment_link_outside_organization_scope(self):
        payment_link = create_payment_link()

        with pytest.raises(PaymentLink.DoesNotExist):
            create_payment_link_status_history(
                payment_link_id=payment_link.pk,
                new_status=PaymentLink.Status.ACTIVE,
                organization_id=uuid4(),
            )

        payment_link.refresh_from_db()
        assert payment_link.status == PaymentLink.Status.DRAFT
        assert not PaymentLinkStatusHistory.objects.filter(
            payment_link=payment_link
        ).exists()

    def test_rejects_payment_link_outside_context_scope(self):
        payment_link = create_payment_link()

        with pytest.raises(PaymentLink.DoesNotExist):
            create_payment_link_status_history(
                payment_link_id=payment_link.pk,
                new_status=PaymentLink.Status.ACTIVE,
                context_id=uuid4(),
            )

        assert not PaymentLinkStatusHistory.objects.filter(
            payment_link=payment_link
        ).exists()

    @pytest.mark.parametrize("invalid_status", ["unknown", "", "published"])
    def test_rejects_invalid_new_status(self, invalid_status):
        payment_link = create_payment_link()

        with pytest.raises(ValidationError) as exc_info:
            create_payment_link_status_history(
                payment_link_id=payment_link.pk,
                new_status=invalid_status,
            )

        assert "new_status" in exc_info.value.message_dict
        payment_link.refresh_from_db()
        assert payment_link.status == PaymentLink.Status.DRAFT
        assert not PaymentLinkStatusHistory.objects.filter(
            payment_link=payment_link
        ).exists()

    def test_rejects_invalid_change_source(self):
        payment_link = create_payment_link()

        with pytest.raises(ValidationError) as exc_info:
            create_payment_link_status_history(
                payment_link_id=payment_link.pk,
                new_status=PaymentLink.Status.ACTIVE,
                change_source="unknown",
            )

        assert "change_source" in exc_info.value.message_dict
        payment_link.refresh_from_db()
        assert payment_link.status == PaymentLink.Status.DRAFT

    @pytest.mark.parametrize("metadata", ["not-a-dict", [], 123, True])
    def test_rejects_non_dictionary_metadata(self, metadata):
        payment_link = create_payment_link()

        with pytest.raises(ValidationError) as exc_info:
            create_payment_link_status_history(
                payment_link_id=payment_link.pk,
                new_status=PaymentLink.Status.ACTIVE,
                metadata=metadata,
            )

        assert "metadata" in exc_info.value.message_dict
        assert not PaymentLinkStatusHistory.objects.filter(
            payment_link=payment_link
        ).exists()

    def test_rejects_transition_to_current_status(self):
        payment_link = create_payment_link(status=PaymentLink.Status.ACTIVE)

        with pytest.raises(ValidationError) as exc_info:
            create_payment_link_status_history(
                payment_link_id=payment_link.pk,
                new_status=PaymentLink.Status.ACTIVE,
            )

        assert "new_status" in exc_info.value.message_dict
        assert not PaymentLinkStatusHistory.objects.filter(
            payment_link=payment_link
        ).exists()

    def test_rejects_invalid_expected_previous_status(self):
        payment_link = create_payment_link()

        with pytest.raises(ValidationError) as exc_info:
            create_payment_link_status_history(
                payment_link_id=payment_link.pk,
                new_status=PaymentLink.Status.ACTIVE,
                expected_previous_status="invalid",
            )

        assert "expected_previous_status" in exc_info.value.message_dict

    def test_rejects_stale_expected_previous_status(self):
        payment_link = create_payment_link()

        with pytest.raises(ValidationError) as exc_info:
            create_payment_link_status_history(
                payment_link_id=payment_link.pk,
                new_status=PaymentLink.Status.ACTIVE,
                expected_previous_status=PaymentLink.Status.PAUSED,
            )

        assert "expected_previous_status" in exc_info.value.message_dict
        payment_link.refresh_from_db()
        assert payment_link.status == PaymentLink.Status.DRAFT
        assert not PaymentLinkStatusHistory.objects.filter(
            payment_link=payment_link
        ).exists()

    def test_accepts_matching_expected_previous_status(self):
        payment_link = create_payment_link()

        history = create_payment_link_status_history(
            payment_link_id=payment_link.pk,
            new_status=PaymentLink.Status.ACTIVE,
            expected_previous_status=PaymentLink.Status.DRAFT,
        )

        payment_link.refresh_from_db()
        assert history.previous_status == PaymentLink.Status.DRAFT
        assert payment_link.status == PaymentLink.Status.ACTIVE

    def test_missing_payment_link_raises_does_not_exist(self):
        with pytest.raises(PaymentLink.DoesNotExist):
            create_payment_link_status_history(
                payment_link_id=999999999,
                new_status=PaymentLink.Status.ACTIVE,
            )


class TestRecordPaymentLinkInitialStatus:
    def test_records_current_status_without_changing_payment_link(self):
        payment_link = create_payment_link(status=PaymentLink.Status.PAUSED)
        actor_id = uuid4()
        changed_at = timezone.now() - timedelta(days=1)
        metadata = {"initial_capture": True}

        history = record_payment_link_initial_status(
            payment_link_id=payment_link.pk,
            changed_by_id=actor_id,
            change_source=PaymentLinkStatusHistory.ChangeSource.SYSTEM,
            reason="Initial history capture.",
            metadata=metadata,
            changed_at=changed_at,
        )

        payment_link.refresh_from_db()

        assert history.payment_link_id == payment_link.pk
        assert history.previous_status is None
        assert history.new_status == PaymentLink.Status.PAUSED
        assert history.changed_by_id == actor_id
        assert history.change_source == PaymentLinkStatusHistory.ChangeSource.SYSTEM
        assert history.reason == "Initial history capture."
        assert history.metadata == metadata
        assert history.changed_at == changed_at
        assert payment_link.status == PaymentLink.Status.PAUSED
        assert history.is_initial_status is True

    def test_rejects_a_second_initial_record(self):
        payment_link = create_payment_link()
        changed_at = timezone.now()

        record_payment_link_initial_status(
            payment_link_id=payment_link.pk,
            changed_at=changed_at,
        )

        with pytest.raises(ValidationError) as exc_info:
            record_payment_link_initial_status(
                payment_link_id=payment_link.pk,
                changed_at=changed_at + timedelta(seconds=1),
            )

        assert "payment_link" in exc_info.value.message_dict
        assert PaymentLinkStatusHistory.objects.filter(
            payment_link=payment_link,
            previous_status__isnull=True,
        ).count() == 1

    def test_rejects_invalid_change_source(self):
        payment_link = create_payment_link()

        with pytest.raises(ValidationError) as exc_info:
            record_payment_link_initial_status(
                payment_link_id=payment_link.pk,
                change_source="invalid",
                changed_at=timezone.now(),
            )

        assert "change_source" in exc_info.value.message_dict

    def test_rejects_invalid_metadata(self):
        payment_link = create_payment_link()

        with pytest.raises(ValidationError) as exc_info:
            record_payment_link_initial_status(
                payment_link_id=payment_link.pk,
                metadata=["invalid"],
                changed_at=timezone.now(),
            )

        assert "metadata" in exc_info.value.message_dict

    def test_rejects_payment_link_outside_requested_scope(self):
        payment_link = create_payment_link()

        with pytest.raises(PaymentLink.DoesNotExist):
            record_payment_link_initial_status(
                payment_link_id=payment_link.pk,
                organization_id=uuid4(),
                changed_at=timezone.now(),
            )

        assert not PaymentLinkStatusHistory.objects.filter(
            payment_link=payment_link
        ).exists()


class TestRecordPaymentLinkStatusTransition:
    def test_records_and_applies_transition(self):
        payment_link = create_payment_link()
        changed_at = timezone.now() - timedelta(minutes=10)

        history = record_payment_link_status_transition(
            payment_link_id=payment_link.pk,
            new_status=PaymentLink.Status.ACTIVE,
            changed_at=changed_at,
            reason="Approved.",
        )

        payment_link.refresh_from_db()

        assert history.previous_status == PaymentLink.Status.DRAFT
        assert history.new_status == PaymentLink.Status.ACTIVE
        assert history.changed_at == changed_at
        assert payment_link.status == PaymentLink.Status.ACTIVE

    def test_forwards_actor_source_and_metadata(self):
        payment_link = create_payment_link()
        actor_id = uuid4()
        metadata = {"request_id": "req-456"}

        history = record_payment_link_status_transition(
            payment_link_id=payment_link.pk,
            new_status=PaymentLink.Status.ACTIVE,
            changed_by_id=actor_id,
            change_source=PaymentLinkStatusHistory.ChangeSource.API,
            metadata=metadata,
        )

        assert history.changed_by_id == actor_id
        assert history.change_source == PaymentLinkStatusHistory.ChangeSource.API
        assert history.metadata == metadata

    def test_rejects_same_status_transition(self):
        payment_link = create_payment_link()

        with pytest.raises(ValidationError):
            record_payment_link_status_transition(
                payment_link_id=payment_link.pk,
                new_status=PaymentLink.Status.DRAFT,
            )

        payment_link.refresh_from_db()
        assert payment_link.status == PaymentLink.Status.DRAFT
        assert not PaymentLinkStatusHistory.objects.filter(
            payment_link=payment_link
        ).exists()

    def test_rejects_stale_expected_previous_status(self):
        payment_link = create_payment_link()

        with pytest.raises(ValidationError):
            record_payment_link_status_transition(
                payment_link_id=payment_link.pk,
                new_status=PaymentLink.Status.ACTIVE,
                expected_previous_status=PaymentLink.Status.PAUSED,
            )

        payment_link.refresh_from_db()
        assert payment_link.status == PaymentLink.Status.DRAFT


class TestRecordExternalPaymentLinkStatusTransition:
    def test_records_external_transition_without_synchronizing_by_default(self):
        payment_link = create_payment_link()
        changed_at = timezone.now() - timedelta(minutes=3)
        actor_id = uuid4()
        metadata = {"provider": "external-gateway"}

        history = record_external_payment_link_status_transition(
            payment_link_id=payment_link.pk,
            previous_status=PaymentLink.Status.DRAFT,
            new_status=PaymentLink.Status.ACTIVE,
            changed_by_id=actor_id,
            reason="Gateway reported activation.",
            metadata=metadata,
            changed_at=changed_at,
        )

        payment_link.refresh_from_db()

        assert history.previous_status == PaymentLink.Status.DRAFT
        assert history.new_status == PaymentLink.Status.ACTIVE
        assert history.changed_by_id == actor_id
        assert history.change_source == PaymentLinkStatusHistory.ChangeSource.PAYMENT
        assert history.reason == "Gateway reported activation."
        assert history.metadata == metadata
        assert history.changed_at == changed_at
        assert payment_link.status == PaymentLink.Status.DRAFT

    def test_synchronizes_payment_link_when_requested(self):
        payment_link = create_payment_link()

        history = record_external_payment_link_status_transition(
            payment_link_id=payment_link.pk,
            previous_status=PaymentLink.Status.DRAFT,
            new_status=PaymentLink.Status.ACTIVE,
            synchronize_payment_link=True,
        )

        payment_link.refresh_from_db()

        assert history.new_status == PaymentLink.Status.ACTIVE
        assert payment_link.status == PaymentLink.Status.ACTIVE

    def test_rejects_invalid_new_status(self):
        payment_link = create_payment_link()

        with pytest.raises(ValidationError) as exc_info:
            record_external_payment_link_status_transition(
                payment_link_id=payment_link.pk,
                previous_status=PaymentLink.Status.DRAFT,
                new_status="invalid",
            )

        assert "new_status" in exc_info.value.message_dict

    def test_rejects_invalid_previous_status(self):
        payment_link = create_payment_link()

        with pytest.raises(ValidationError) as exc_info:
            record_external_payment_link_status_transition(
                payment_link_id=payment_link.pk,
                previous_status="invalid",
                new_status=PaymentLink.Status.ACTIVE,
            )

        assert "previous_status" in exc_info.value.message_dict

    def test_rejects_identical_previous_and_new_status(self):
        payment_link = create_payment_link()

        with pytest.raises(ValidationError) as exc_info:
            record_external_payment_link_status_transition(
                payment_link_id=payment_link.pk,
                previous_status=PaymentLink.Status.DRAFT,
                new_status=PaymentLink.Status.DRAFT,
            )

        assert "new_status" in exc_info.value.message_dict

    def test_rejects_previous_status_that_does_not_match_current_status(self):
        payment_link = create_payment_link()

        with pytest.raises(ValidationError) as exc_info:
            record_external_payment_link_status_transition(
                payment_link_id=payment_link.pk,
                previous_status=PaymentLink.Status.PAUSED,
                new_status=PaymentLink.Status.ACTIVE,
            )

        assert "previous_status" in exc_info.value.message_dict
        payment_link.refresh_from_db()
        assert payment_link.status == PaymentLink.Status.DRAFT
        assert not PaymentLinkStatusHistory.objects.filter(
            payment_link=payment_link
        ).exists()

    def test_rejects_invalid_change_source(self):
        payment_link = create_payment_link()

        with pytest.raises(ValidationError) as exc_info:
            record_external_payment_link_status_transition(
                payment_link_id=payment_link.pk,
                previous_status=PaymentLink.Status.DRAFT,
                new_status=PaymentLink.Status.ACTIVE,
                change_source="invalid",
            )

        assert "change_source" in exc_info.value.message_dict

    def test_rejects_invalid_metadata(self):
        payment_link = create_payment_link()

        with pytest.raises(ValidationError) as exc_info:
            record_external_payment_link_status_transition(
                payment_link_id=payment_link.pk,
                previous_status=PaymentLink.Status.DRAFT,
                new_status=PaymentLink.Status.ACTIVE,
                metadata="invalid",
            )

        assert "metadata" in exc_info.value.message_dict


class TestDeletePaymentLinkStatusHistory:
    def test_deletes_history_record(self):
        payment_link = create_payment_link()
        history = create_transition(payment_link)

        result = delete_payment_link_status_history(history.pk)

        assert result is True
        assert not PaymentLinkStatusHistory.objects.filter(pk=history.pk).exists()

    def test_returns_false_for_missing_history(self):
        assert delete_payment_link_status_history(999999999) is False

    def test_deletes_only_with_matching_payment_link_scope(self):
        payment_link = create_payment_link()
        other_payment_link = create_payment_link()
        history = create_transition(payment_link)

        result = delete_payment_link_status_history(
            history.pk,
            payment_link_id=other_payment_link.pk,
        )

        assert result is False
        assert PaymentLinkStatusHistory.objects.filter(pk=history.pk).exists()

    def test_deletes_only_with_matching_organization_scope(self):
        payment_link = create_payment_link()
        history = create_transition(payment_link)

        result = delete_payment_link_status_history(
            history.pk,
            organization_id=uuid4(),
        )

        assert result is False
        assert PaymentLinkStatusHistory.objects.filter(pk=history.pk).exists()

    def test_deletes_only_with_matching_context_scope(self):
        payment_link = create_payment_link()
        history = create_transition(payment_link)

        result = delete_payment_link_status_history(
            history.pk,
            context_id=uuid4(),
        )

        assert result is False
        assert PaymentLinkStatusHistory.objects.filter(pk=history.pk).exists()


class TestGetPaymentLinkStatusHistoryService:
    def test_returns_history_by_primary_key(self):
        payment_link = create_payment_link()
        history = create_transition(payment_link)

        result = get_payment_link_status_history_service(history.pk)

        assert result == history

    def test_returns_none_for_missing_history(self):
        assert get_payment_link_status_history_service(999999999) is None

    def test_applies_payment_link_scope(self):
        payment_link = create_payment_link()
        other_payment_link = create_payment_link()
        history = create_transition(payment_link)

        assert (
            get_payment_link_status_history_service(
                history.pk,
                payment_link_id=other_payment_link.pk,
            )
            is None
        )

    def test_applies_organization_scope(self):
        payment_link = create_payment_link()
        history = create_transition(payment_link)

        assert (
            get_payment_link_status_history_service(
                history.pk,
                organization_id=uuid4(),
            )
            is None
        )

    def test_applies_context_scope(self):
        payment_link = create_payment_link()
        history = create_transition(payment_link)

        assert (
            get_payment_link_status_history_service(
                history.pk,
                context_id=uuid4(),
            )
            is None
        )


class TestListPaymentLinkStatusHistoriesService:
    def test_lists_all_history_records(self):
        first_link = create_payment_link()
        second_link = create_payment_link()
        first = create_transition(first_link)
        second = create_transition(
            second_link,
            new_status=PaymentLink.Status.PAUSED,
        )

        result = list_payment_link_status_histories_service()

        assert set(result) == {first, second}

    def test_filters_by_payment_link_id(self):
        first_link = create_payment_link()
        second_link = create_payment_link()
        first = create_transition(first_link)
        create_transition(second_link)

        result = list_payment_link_status_histories_service(
            payment_link_id=first_link.pk
        )

        assert list(result) == [first]

    def test_filters_by_multiple_payment_link_ids(self):
        first_link = create_payment_link()
        second_link = create_payment_link()
        third_link = create_payment_link()
        first = create_transition(first_link)
        second = create_transition(
            second_link,
            new_status=PaymentLink.Status.PAUSED,
        )
        create_transition(third_link)

        result = list_payment_link_status_history_for_payment_links_service(
            [first_link.pk, second_link.pk]
        )

        assert set(result) == {first, second}

    def test_filters_by_organization_and_context(self):
        organization_id = uuid4()
        context_id = uuid4()
        matching_link = create_payment_link(
            organization_id=organization_id,
            context_id=context_id,
        )
        other_context_link = create_payment_link(
            organization_id=organization_id,
        )
        other_organization_link = create_payment_link(context_id=context_id)

        matching = create_transition(matching_link)
        create_transition(other_context_link)
        create_transition(other_organization_link)

        result = list_payment_link_status_histories_service(
            organization_id=organization_id,
            context_id=context_id,
        )

        assert list(result) == [matching]

    def test_filters_by_previous_and_new_status(self):
        payment_link = create_payment_link()
        matching = create_transition(payment_link)
        create_transition(
            payment_link,
            previous_status=PaymentLink.Status.ACTIVE,
            new_status=PaymentLink.Status.PAUSED,
        )

        result = list_payment_link_status_histories_service(
            previous_status=PaymentLink.Status.DRAFT,
            new_status=PaymentLink.Status.ACTIVE,
        )

        assert list(result) == [matching]

    def test_status_alias_filters_by_new_status(self):
        payment_link = create_payment_link()
        matching = create_transition(payment_link)
        create_transition(
            payment_link,
            previous_status=PaymentLink.Status.ACTIVE,
            new_status=PaymentLink.Status.PAUSED,
        )

        result = list_payment_link_status_histories_service(
            status=PaymentLink.Status.ACTIVE
        )

        assert list(result) == [matching]

    def test_filters_by_change_source(self):
        payment_link = create_payment_link()
        matching = create_transition(
            payment_link,
            change_source=PaymentLinkStatusHistory.ChangeSource.PAYMENT,
        )
        create_transition(payment_link)

        result = list_payment_link_status_histories_service(
            change_source=PaymentLinkStatusHistory.ChangeSource.PAYMENT
        )

        assert list(result) == [matching]

    def test_filters_by_actor_and_actor_alias(self):
        payment_link = create_payment_link()
        actor_id = uuid4()
        matching = create_transition(
            payment_link,
            changed_by_id=actor_id,
        )
        create_transition(payment_link, changed_by_id=uuid4())

        assert list(
            list_payment_link_status_histories_service(
                changed_by_id=actor_id
            )
        ) == [matching]
        assert list(
            list_payment_link_status_histories_service(actor_id=actor_id)
        ) == [matching]

    def test_filters_initial_records_and_actual_changes(self):
        payment_link = create_payment_link()
        initial = PaymentLinkStatusHistory.objects.create(
            payment_link=payment_link,
            previous_status=None,
            new_status=PaymentLink.Status.DRAFT,
            changed_at=timezone.now() - timedelta(minutes=2),
        )
        change = create_transition(payment_link)

        assert list(
            list_payment_link_status_histories_service(
                is_initial_status=True
            )
        ) == [initial]
        assert list(
            list_payment_link_status_histories_service(
                is_status_change=True
            )
        ) == [change]
        assert list(
            list_payment_link_status_histories_service(
                is_status_change=False
            )
        ) == [initial]

    def test_filters_records_with_and_without_actor(self):
        payment_link = create_payment_link()
        actor_id = uuid4()
        with_actor = create_transition(
            payment_link,
            changed_by_id=actor_id,
        )
        without_actor = create_transition(
            payment_link,
            previous_status=PaymentLink.Status.ACTIVE,
            new_status=PaymentLink.Status.PAUSED,
            changed_by_id=None,
        )

        assert list(
            list_payment_link_status_histories_service(has_actor=True)
        ) == [with_actor]
        assert list(
            list_payment_link_status_histories_service(has_actor=False)
        ) == [without_actor]

    def test_searches_reason_and_payment_link_fields(self):
        payment_link = create_payment_link(
            name="Research Payment Link",
            title="Research Subscription",
            description="Special research access",
            slug="research-subscription",
        )
        matching = create_transition(
            payment_link,
            reason="Approved by the finance team.",
        )
        unrelated_link = create_payment_link()
        create_transition(unrelated_link, reason="Unrelated transition.")

        assert list(
            list_payment_link_status_histories_service(
                search="finance team"
            )
        ) == [matching]
        assert list(
            list_payment_link_status_histories_service(
                search="Research Subscription"
            )
        ) == [matching]
        assert list(
            list_payment_link_status_histories_service(
                search="research-subscription"
            )
        ) == [matching]

    def test_filters_changed_and_created_datetime_bounds(self):
        payment_link = create_payment_link()
        now = timezone.now()
        matching = create_transition(
            payment_link,
            changed_at=now,
        )
        create_transition(
            payment_link,
            previous_status=PaymentLink.Status.ACTIVE,
            new_status=PaymentLink.Status.PAUSED,
            changed_at=now - timedelta(days=2),
        )

        assert list(
            list_payment_link_status_histories_service(
                changed_after=now - timedelta(minutes=1),
                changed_before=now + timedelta(minutes=1),
            )
        ) == [matching]

        assert list(
            list_payment_link_status_histories_service(
                created_after=matching.created_at - timedelta(seconds=1),
                created_before=matching.created_at + timedelta(seconds=1),
            )
        ) == [matching]

    def test_applies_valid_ordering(self):
        payment_link = create_payment_link()
        earlier = create_transition(
            payment_link,
            changed_at=timezone.now() - timedelta(hours=1),
        )
        later = create_transition(
            payment_link,
            previous_status=PaymentLink.Status.ACTIVE,
            new_status=PaymentLink.Status.PAUSED,
            changed_at=timezone.now(),
        )

        result = list(
            list_payment_link_status_histories_service(
                payment_link_id=payment_link.pk,
                ordering="changed_at",
            )
        )

        assert result == [earlier, later]

    def test_ignores_unsupported_ordering(self):
        payment_link = create_payment_link()
        earlier = create_transition(
            payment_link,
            changed_at=timezone.now() - timedelta(hours=1),
        )
        later = create_transition(
            payment_link,
            previous_status=PaymentLink.Status.ACTIVE,
            new_status=PaymentLink.Status.PAUSED,
            changed_at=timezone.now(),
        )

        result = list(
            list_payment_link_status_histories_service(
                payment_link_id=payment_link.pk,
                ordering="payment_link__name",
            )
        )

        assert result == [later, earlier]

    def test_lists_history_for_one_payment_link(self):
        payment_link = create_payment_link()
        history = create_transition(payment_link)
        create_transition(create_payment_link())

        result = list_payment_link_status_history_for_payment_link_service(
            payment_link.pk
        )

        assert list(result) == [history]

    def test_returns_queryset_with_payment_link_selected(self):
        payment_link = create_payment_link()
        history = create_transition(payment_link)

        result = list_payment_link_status_histories_service(
            payment_link_id=payment_link.pk
        )

        assert result.query.select_related.get("payment_link") is not None
        assert list(result) == [history]


class TestScopedAndSpecializedListServices:
    def test_lists_history_for_organization(self):
        organization_id = uuid4()
        matching_link = create_payment_link(
            organization_id=organization_id,
        )
        create_transition(matching_link)
        create_transition(create_payment_link())

        result = list_payment_link_status_history_for_organization_service(
            organization_id
        )

        assert result.count() == 1
        assert result.first().payment_link.organization_id == organization_id

    def test_lists_history_for_context(self):
        organization_id = uuid4()
        context_id = uuid4()
        matching_link = create_payment_link(
            organization_id=organization_id,
            context_id=context_id,
        )
        create_transition(matching_link)
        create_transition(
            create_payment_link(organization_id=organization_id)
        )

        result = list_payment_link_status_history_for_context_service(
            organization_id,
            context_id,
        )

        assert result.count() == 1
        assert result.first().payment_link.context_id == context_id

    def test_lists_history_by_actor(self):
        actor_id = uuid4()
        payment_link = create_payment_link()
        matching = create_transition(
            payment_link,
            changed_by_id=actor_id,
        )
        create_transition(payment_link, changed_by_id=uuid4())

        result = list_payment_link_status_history_by_actor_service(actor_id)

        assert list(result) == [matching]

    def test_lists_history_by_status(self):
        payment_link = create_payment_link()
        matching = create_transition(payment_link)
        create_transition(
            payment_link,
            previous_status=PaymentLink.Status.ACTIVE,
            new_status=PaymentLink.Status.PAUSED,
        )

        result = list_payment_link_status_history_by_status_service(
            PaymentLink.Status.ACTIVE
        )

        assert list(result) == [matching]

    def test_rejects_invalid_status_in_status_list_service(self):
        with pytest.raises(ValidationError) as exc_info:
            list_payment_link_status_history_by_status_service("invalid")

        assert "new_status" in exc_info.value.message_dict

    def test_lists_history_by_source(self):
        payment_link = create_payment_link()
        matching = create_transition(
            payment_link,
            change_source=PaymentLinkStatusHistory.ChangeSource.AUTOMATION,
        )
        create_transition(payment_link)

        result = list_payment_link_status_history_by_source_service(
            PaymentLinkStatusHistory.ChangeSource.AUTOMATION
        )

        assert list(result) == [matching]

    def test_rejects_invalid_source_in_source_list_service(self):
        with pytest.raises(ValidationError) as exc_info:
            list_payment_link_status_history_by_source_service("invalid")

        assert "change_source" in exc_info.value.message_dict

    def test_lists_initial_status_history(self):
        payment_link = create_payment_link()
        initial = PaymentLinkStatusHistory.objects.create(
            payment_link=payment_link,
            previous_status=None,
            new_status=PaymentLink.Status.DRAFT,
            changed_at=timezone.now(),
        )
        create_transition(payment_link)

        result = list_initial_payment_link_status_history_service(
            payment_link_id=payment_link.pk
        )

        assert list(result) == [initial]

    def test_lists_actual_status_changes(self):
        payment_link = create_payment_link()
        change = create_transition(payment_link)
        PaymentLinkStatusHistory.objects.create(
            payment_link=payment_link,
            previous_status=None,
            new_status=PaymentLink.Status.DRAFT,
            changed_at=timezone.now() - timedelta(minutes=1),
        )

        result = list_payment_link_status_changes_service(
            payment_link_id=payment_link.pk
        )

        assert list(result) == [change]

    def test_filters_actual_changes_by_status_pair(self):
        payment_link = create_payment_link()
        matching = create_transition(payment_link)
        create_transition(
            payment_link,
            previous_status=PaymentLink.Status.ACTIVE,
            new_status=PaymentLink.Status.PAUSED,
        )

        result = list_payment_link_status_changes_service(
            previous_status=PaymentLink.Status.DRAFT,
            new_status=PaymentLink.Status.ACTIVE,
        )

        assert list(result) == [matching]

    def test_rejects_invalid_status_filters_for_changes(self):
        with pytest.raises(ValidationError):
            list_payment_link_status_changes_service(
                previous_status="invalid"
            )

        with pytest.raises(ValidationError):
            list_payment_link_status_changes_service(new_status="invalid")

    def test_lists_records_for_exact_transition(self):
        payment_link = create_payment_link()
        matching = create_transition(payment_link)
        create_transition(
            payment_link,
            previous_status=PaymentLink.Status.ACTIVE,
            new_status=PaymentLink.Status.PAUSED,
        )

        result = list_payment_link_status_history_by_transition_service(
            PaymentLink.Status.DRAFT,
            PaymentLink.Status.ACTIVE,
            payment_link_id=payment_link.pk,
        )

        assert list(result) == [matching]

    def test_rejects_invalid_transition_statuses(self):
        with pytest.raises(ValidationError):
            list_payment_link_status_history_by_transition_service(
                "invalid",
                PaymentLink.Status.ACTIVE,
            )

        with pytest.raises(ValidationError):
            list_payment_link_status_history_by_transition_service(
                PaymentLink.Status.DRAFT,
                "invalid",
            )

    def test_rejects_identical_transition_statuses(self):
        with pytest.raises(ValidationError) as exc_info:
            list_payment_link_status_history_by_transition_service(
                PaymentLink.Status.DRAFT,
                PaymentLink.Status.DRAFT,
            )

        assert "new_status" in exc_info.value.message_dict

    def test_lists_records_for_status_pair(self):
        payment_link = create_payment_link()
        matching = create_transition(payment_link)

        result = list_payment_link_status_history_for_status_pair_service(
            PaymentLink.Status.DRAFT,
            PaymentLink.Status.ACTIVE,
        )

        assert list(result) == [matching]

    def test_rejects_identical_status_pair(self):
        with pytest.raises(ValidationError):
            list_payment_link_status_history_for_status_pair_service(
                PaymentLink.Status.DRAFT,
                PaymentLink.Status.DRAFT,
            )

    def test_lists_records_with_metadata(self):
        payment_link = create_payment_link()
        matching = create_transition(
            payment_link,
            metadata={"gateway": "example"},
        )
        create_transition(
            payment_link,
            previous_status=PaymentLink.Status.ACTIVE,
            new_status=PaymentLink.Status.PAUSED,
            metadata={},
        )

        result = list_payment_link_status_history_with_metadata_service(
            payment_link_id=payment_link.pk
        )

        assert list(result) == [matching]

    def test_lists_records_without_actor(self):
        payment_link = create_payment_link()
        matching = create_transition(
            payment_link,
            changed_by_id=None,
        )
        create_transition(
            payment_link,
            previous_status=PaymentLink.Status.ACTIVE,
            new_status=PaymentLink.Status.PAUSED,
            changed_by_id=uuid4(),
        )

        result = list_payment_link_status_history_without_actor_service(
            payment_link_id=payment_link.pk
        )

        assert list(result) == [matching]

    def test_lists_records_for_source_with_optional_scope(self):
        organization_id = uuid4()
        payment_link = create_payment_link(
            organization_id=organization_id
        )
        matching = create_transition(
            payment_link,
            change_source=PaymentLinkStatusHistory.ChangeSource.PAYMENT,
        )
        create_transition(
            create_payment_link(),
            change_source=PaymentLinkStatusHistory.ChangeSource.PAYMENT,
        )

        result = list_payment_link_status_history_for_source_service(
            PaymentLinkStatusHistory.ChangeSource.PAYMENT,
            organization_id=organization_id,
        )

        assert list(result) == [matching]

    def test_lists_records_for_a_date(self):
        payment_link = create_payment_link()
        now = timezone.now()
        matching = create_transition(payment_link, changed_at=now)
        create_transition(
            payment_link,
            previous_status=PaymentLink.Status.ACTIVE,
            new_status=PaymentLink.Status.PAUSED,
            changed_at=now - timedelta(days=2),
        )

        result = list_payment_link_status_history_for_date_service(
            now.date(),
            payment_link_id=payment_link.pk,
        )

        assert list(result) == [matching]

    def test_lists_records_since_datetime_inclusively(self):
        payment_link = create_payment_link()
        now = timezone.now()
        matching = create_transition(
            payment_link,
            changed_at=now,
        )
        create_transition(
            payment_link,
            previous_status=PaymentLink.Status.ACTIVE,
            new_status=PaymentLink.Status.PAUSED,
            changed_at=now - timedelta(days=1),
        )

        result = list_payment_link_status_history_since_service(
            now,
            payment_link_id=payment_link.pk,
        )

        assert list(result) == [matching]

    def test_lists_records_before_datetime_inclusively(self):
        payment_link = create_payment_link()
        now = timezone.now()
        matching = create_transition(
            payment_link,
            changed_at=now,
        )
        create_transition(
            payment_link,
            previous_status=PaymentLink.Status.ACTIVE,
            new_status=PaymentLink.Status.PAUSED,
            changed_at=now + timedelta(days=1),
        )

        result = list_payment_link_status_history_before_service(
            now,
            payment_link_id=payment_link.pk,
        )

        assert list(result) == [matching]


class TestLatestAndEarliestHistoryServices:
    def test_returns_latest_history_for_payment_link(self):
        payment_link = create_payment_link()
        earlier = create_transition(
            payment_link,
            changed_at=timezone.now() - timedelta(hours=1),
        )
        later = create_transition(
            payment_link,
            previous_status=PaymentLink.Status.ACTIVE,
            new_status=PaymentLink.Status.PAUSED,
            changed_at=timezone.now(),
        )

        assert (
            get_latest_payment_link_status_history_service(payment_link.pk)
            == later
        )
        assert earlier != later

    def test_returns_none_when_payment_link_has_no_history(self):
        payment_link = create_payment_link()

        assert (
            get_latest_payment_link_status_history_service(payment_link.pk)
            is None
        )

    def test_returns_latest_history_within_organization(self):
        organization_id = uuid4()
        payment_link = create_payment_link(
            organization_id=organization_id
        )
        latest = create_transition(
            payment_link,
            changed_at=timezone.now(),
        )
        create_transition(
            payment_link,
            previous_status=PaymentLink.Status.ACTIVE,
            new_status=PaymentLink.Status.PAUSED,
            changed_at=timezone.now() - timedelta(hours=1),
        )

        assert (
            get_latest_payment_link_status_history_for_organization_service(
                payment_link.pk,
                organization_id,
            )
            == latest
        )

    def test_latest_history_returns_none_for_wrong_organization(self):
        payment_link = create_payment_link()
        create_transition(payment_link)

        assert (
            get_latest_payment_link_status_history_for_organization_service(
                payment_link.pk,
                uuid4(),
            )
            is None
        )

    def test_returns_latest_history_for_a_status(self):
        first_link = create_payment_link()
        second_link = create_payment_link()
        create_transition(
            first_link,
            changed_at=timezone.now() - timedelta(hours=1),
        )
        latest = create_transition(
            second_link,
            changed_at=timezone.now(),
        )

        result = get_latest_payment_link_status_by_status_service(
            PaymentLink.Status.ACTIVE
        )

        assert result == latest

    def test_rejects_invalid_status_for_latest_by_status(self):
        with pytest.raises(ValidationError):
            get_latest_payment_link_status_by_status_service("invalid")

    def test_returns_first_history_record(self):
        payment_link = create_payment_link()
        earliest = create_transition(
            payment_link,
            changed_at=timezone.now() - timedelta(days=2),
        )
        create_transition(
            payment_link,
            previous_status=PaymentLink.Status.ACTIVE,
            new_status=PaymentLink.Status.PAUSED,
            changed_at=timezone.now(),
        )

        assert (
            get_first_payment_link_status_history_service(payment_link.pk)
            == earliest
        )

    def test_returns_none_when_no_first_history_exists(self):
        payment_link = create_payment_link()

        assert (
            get_first_payment_link_status_history_service(payment_link.pk)
            is None
        )


class TestCountAndExistsServices:
    def test_counts_all_status_history_records(self):
        first_link = create_payment_link()
        second_link = create_payment_link()
        create_transition(first_link)
        create_transition(second_link)

        assert count_payment_link_status_history_service() == 2

    def test_counts_by_payment_link(self):
        first_link = create_payment_link()
        second_link = create_payment_link()
        create_transition(first_link)
        create_transition(first_link)
        create_transition(second_link)

        assert (
            count_payment_link_status_history_service(
                payment_link_id=first_link.pk
            )
            == 2
        )

    def test_counts_by_organization_and_context(self):
        organization_id = uuid4()
        context_id = uuid4()
        matching_link = create_payment_link(
            organization_id=organization_id,
            context_id=context_id,
        )
        create_transition(matching_link)
        create_transition(
            create_payment_link(organization_id=organization_id)
        )
        create_transition(create_payment_link(context_id=context_id))

        assert (
            count_payment_link_status_history_service(
                organization_id=organization_id,
                context_id=context_id,
            )
            == 1
        )

    def test_counts_by_status_source_and_actor(self):
        payment_link = create_payment_link()
        actor_id = uuid4()
        create_transition(
            payment_link,
            changed_by_id=actor_id,
            change_source=PaymentLinkStatusHistory.ChangeSource.PAYMENT,
        )
        create_transition(
            payment_link,
            previous_status=PaymentLink.Status.ACTIVE,
            new_status=PaymentLink.Status.PAUSED,
            changed_by_id=uuid4(),
            change_source=PaymentLinkStatusHistory.ChangeSource.USER,
        )

        assert (
            count_payment_link_status_history_service(
                new_status=PaymentLink.Status.ACTIVE,
            )
            == 1
        )
        assert (
            count_payment_link_status_history_service(
                change_source=PaymentLinkStatusHistory.ChangeSource.PAYMENT,
            )
            == 1
        )
        assert (
            count_payment_link_status_history_service(
                changed_by_id=actor_id,
            )
            == 1
        )

    def test_rejects_invalid_status_for_count(self):
        with pytest.raises(ValidationError):
            count_payment_link_status_history_service(new_status="invalid")

    def test_rejects_invalid_source_for_count(self):
        with pytest.raises(ValidationError):
            count_payment_link_status_history_service(
                change_source="invalid"
            )

    def test_exists_returns_true_for_matching_history_id(self):
        history = create_transition(create_payment_link())

        assert payment_link_status_history_exists_service(
            history_id=history.pk
        ) is True

    def test_exists_returns_true_for_matching_payment_link(self):
        payment_link = create_payment_link()
        create_transition(payment_link)

        assert payment_link_status_history_exists_service(
            payment_link_id=payment_link.pk
        ) is True

    def test_exists_returns_true_for_matching_actor(self):
        actor_id = uuid4()
        create_transition(
            create_payment_link(),
            changed_by_id=actor_id,
        )

        assert payment_link_status_history_exists_service(
            changed_by_id=actor_id
        ) is True

    def test_exists_returns_true_for_matching_status_and_source(self):
        create_transition(
            create_payment_link(),
            change_source=PaymentLinkStatusHistory.ChangeSource.PAYMENT,
        )

        assert payment_link_status_history_exists_service(
            new_status=PaymentLink.Status.ACTIVE
        ) is True
        assert payment_link_status_history_exists_service(
            change_source=PaymentLinkStatusHistory.ChangeSource.PAYMENT
        ) is True

    def test_exists_returns_false_for_non_matching_criteria(self):
        assert payment_link_status_history_exists_service(
            history_id=999999999
        ) is False

    def test_exists_returns_false_without_any_criteria(self):
        assert payment_link_status_history_exists_service() is False

    def test_exists_rejects_invalid_status(self):
        with pytest.raises(ValidationError):
            payment_link_status_history_exists_service(
                new_status="invalid"
            )

    def test_exists_rejects_invalid_source(self):
        with pytest.raises(ValidationError):
            payment_link_status_history_exists_service(
                change_source="invalid"
            )


class TestDateRangeAndRecentHistoryServices:
    def test_lists_records_changed_between_inclusively(self):
        payment_link = create_payment_link()
        now = timezone.now()
        start = now - timedelta(hours=1)
        end = now + timedelta(hours=1)
        matching = create_transition(
            payment_link,
            changed_at=now,
        )
        create_transition(
            payment_link,
            previous_status=PaymentLink.Status.ACTIVE,
            new_status=PaymentLink.Status.PAUSED,
            changed_at=start - timedelta(seconds=1),
        )

        result = list_payment_link_status_history_changed_between_service(
            start,
            end,
            payment_link_id=payment_link.pk,
        )

        assert list(result) == [matching]

    def test_rejects_reversed_changed_datetime_range(self):
        now = timezone.now()

        with pytest.raises(ValidationError) as exc_info:
            list_payment_link_status_history_changed_between_service(
                now,
                now - timedelta(seconds=1),
            )

        assert "end" in exc_info.value.message_dict

    def test_lists_records_created_between_inclusively(self):
        payment_link = create_payment_link()
        history = create_transition(payment_link)
        start = history.created_at - timedelta(seconds=1)
        end = history.created_at + timedelta(seconds=1)

        result = list_payment_link_status_history_created_between_service(
            start,
            end,
            payment_link_id=payment_link.pk,
        )

        assert list(result) == [history]

    def test_rejects_reversed_created_datetime_range(self):
        now = timezone.now()

        with pytest.raises(ValidationError) as exc_info:
            list_payment_link_status_history_created_between_service(
                now,
                now - timedelta(seconds=1),
            )

        assert "end" in exc_info.value.message_dict

    def test_lists_recent_records_with_default_limit(self):
        payment_link = create_payment_link()
        histories = []

        for index in range(12):
            histories.append(
                create_transition(
                    payment_link,
                    previous_status=(
                        PaymentLink.Status.DRAFT
                        if index == 0
                        else PaymentLink.Status.ACTIVE
                    ),
                    new_status=(
                        PaymentLink.Status.ACTIVE
                        if index == 0
                        else PaymentLink.Status.PAUSED
                    ),
                    changed_at=timezone.now() + timedelta(seconds=index),
                )
            )

        result = list_recent_payment_link_status_history_service(
            payment_link_id=payment_link.pk
        )

        assert len(result) == 10
        assert result[0] == histories[-1]

    def test_lists_recent_records_with_custom_limit(self):
        payment_link = create_payment_link()

        for index in range(5):
            create_transition(
                payment_link,
                previous_status=(
                    PaymentLink.Status.DRAFT
                    if index == 0
                    else PaymentLink.Status.ACTIVE
                ),
                new_status=(
                    PaymentLink.Status.ACTIVE
                    if index == 0
                    else PaymentLink.Status.PAUSED
                ),
                changed_at=timezone.now() + timedelta(seconds=index),
            )

        result = list_recent_payment_link_status_history_service(
            payment_link_id=payment_link.pk,
            limit=2,
        )

        assert len(result) == 2

    def test_zero_limit_returns_empty_queryset(self):
        payment_link = create_payment_link()
        create_transition(payment_link)

        result = list_recent_payment_link_status_history_service(
            payment_link_id=payment_link.pk,
            limit=0,
        )

        assert list(result) == []

    def test_rejects_negative_limit(self):
        with pytest.raises(ValidationError) as exc_info:
            list_recent_payment_link_status_history_service(limit=-1)

        assert "limit" in exc_info.value.message_dict


class TestPaymentLinkStatusHistoryForUpdateService:
    def test_returns_history_scoped_to_payment_link_and_organization(self):
        organization_id = uuid4()
        payment_link = create_payment_link(
            organization_id=organization_id
        )
        matching = create_transition(payment_link)
        other_link = create_payment_link(
            organization_id=organization_id
        )
        create_transition(other_link)

        with transaction.atomic():
            result = list(
                get_payment_link_status_history_for_update_service(
                    payment_link_id=payment_link.pk,
                    organization_id=organization_id,
                )
            )

        assert result == [matching]

    def test_returns_empty_queryset_for_wrong_organization(self):
        payment_link = create_payment_link()
        create_transition(payment_link)

        with transaction.atomic():
            result = list(
                get_payment_link_status_history_for_update_service(
                    payment_link_id=payment_link.pk,
                    organization_id=uuid4(),
                )
            )

        assert result == []


class TestServiceTransactionBehavior:
    def test_failed_transition_does_not_partially_update_payment_link(self):
        payment_link = create_payment_link()

        with pytest.raises(ValidationError):
            record_payment_link_status_transition(
                payment_link_id=payment_link.pk,
                new_status=PaymentLink.Status.ACTIVE,
                expected_previous_status=PaymentLink.Status.PAUSED,
            )

        payment_link.refresh_from_db()

        assert payment_link.status == PaymentLink.Status.DRAFT
        assert PaymentLinkStatusHistory.objects.filter(
            payment_link=payment_link
        ).count() == 0

    def test_failed_external_transition_does_not_create_history(self):
        payment_link = create_payment_link()

        with pytest.raises(ValidationError):
            record_external_payment_link_status_transition(
                payment_link_id=payment_link.pk,
                previous_status=PaymentLink.Status.PAUSED,
                new_status=PaymentLink.Status.ACTIVE,
                synchronize_payment_link=True,
            )

        payment_link.refresh_from_db()

        assert payment_link.status == PaymentLink.Status.DRAFT
        assert PaymentLinkStatusHistory.objects.filter(
            payment_link=payment_link
        ).count() == 0