import uuid
from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_accounts.payment_provider_account_status_history import (
    PaymentProviderAccountStatusHistory,
)
from core.finance.payment_providers.tests.factories.payment_provider_account_factory import (
    PaymentProviderAccountFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_account_status_history_factory import (
    PaymentProviderAccountStatusHistoryFactory,
)


pytestmark = pytest.mark.django_db

User = get_user_model()


class TestPaymentProviderAccountStatusHistoryFactory:
    def test_factory_creates_valid_status_history(self):
        history = PaymentProviderAccountStatusHistoryFactory()

        assert isinstance(history, PaymentProviderAccountStatusHistory)
        assert history.pk is not None
        assert history.payment_provider_account_id is not None
        assert history.previous_status == "pending"
        assert history.new_status == "under_review"
        assert history.change_source == (
            PaymentProviderAccountStatusHistory.ChangeSource.SYSTEM
        )
        assert history.is_system_generated is True
        assert history.changed_by is None

    def test_factory_supports_custom_values(self):
        history = PaymentProviderAccountStatusHistoryFactory(
            previous_status="under_review",
            new_status="verified",
            change_source=PaymentProviderAccountStatusHistory.ChangeSource.VERIFICATION,
            change_reason="Verification completed successfully.",
            external_reference="verification-123",
            is_system_generated=True,
            metadata={"verification_id": "verification-123"},
        )

        assert history.previous_status == "under_review"
        assert history.new_status == "verified"
        assert history.change_source == "verification"
        assert history.change_reason == "Verification completed successfully."
        assert history.external_reference == "verification-123"
        assert history.metadata == {"verification_id": "verification-123"}

    def test_factory_can_use_an_existing_account(self):
        account = PaymentProviderAccountFactory()

        history = PaymentProviderAccountStatusHistoryFactory(
            payment_provider_account=account
        )

        assert history.payment_provider_account == account

    def test_factory_generates_unique_external_references(self):
        first = PaymentProviderAccountStatusHistoryFactory()
        second = PaymentProviderAccountStatusHistoryFactory()

        assert first.external_reference != second.external_reference


class TestPaymentProviderAccountStatusHistoryCreation:
    def test_creates_record_with_uuid_primary_key(self):
        history = PaymentProviderAccountStatusHistoryFactory()

        assert isinstance(history.id, uuid.UUID)

    def test_creates_record_with_default_values(self):
        history = PaymentProviderAccountStatusHistoryFactory()

        assert history.change_source == (
            PaymentProviderAccountStatusHistory.ChangeSource.SYSTEM
        )
        assert history.is_system_generated is True
        assert history.metadata is not None

    def test_allows_null_previous_status_for_initial_transition(self):
        history = PaymentProviderAccountStatusHistoryFactory(
            previous_status=None,
            new_status="pending",
        )

        assert history.previous_status is None
        assert history.new_status == "pending"

    def test_allows_null_changed_by(self):
        history = PaymentProviderAccountStatusHistoryFactory(changed_by=None)

        assert history.changed_by is None

    def test_persists_metadata(self):
        metadata = {
            "event_id": "event-123",
            "provider_response": {"status": "verified"},
        }

        history = PaymentProviderAccountStatusHistoryFactory(metadata=metadata)

        history.refresh_from_db()

        assert history.metadata == metadata

    def test_persists_timestamp_fields(self):
        history = PaymentProviderAccountStatusHistoryFactory()

        history.refresh_from_db()

        assert history.changed_at is not None
        assert history.created_at is not None

    def test_related_account_can_access_status_history(self):
        history = PaymentProviderAccountStatusHistoryFactory()

        assert history in history.payment_provider_account.status_history.all()


class TestPaymentProviderAccountStatusHistoryValidation:
    def test_rejects_identical_previous_and_new_status(self):
        history = PaymentProviderAccountStatusHistoryFactory.build(
            previous_status="pending",
            new_status="pending",
        )

        with pytest.raises(ValidationError) as exc_info:
            history.full_clean()

        assert "new_status" in exc_info.value.message_dict

    def test_rejects_invalid_previous_status(self):
        history = PaymentProviderAccountStatusHistoryFactory.build(
            previous_status="not_a_valid_status",
            new_status="active",
        )

        with pytest.raises(ValidationError) as exc_info:
            history.full_clean()

        assert "previous_status" in exc_info.value.message_dict

    def test_rejects_invalid_new_status(self):
        history = PaymentProviderAccountStatusHistoryFactory.build(
            previous_status="pending",
            new_status="not_a_valid_status",
        )

        with pytest.raises(ValidationError) as exc_info:
            history.full_clean()

        assert "new_status" in exc_info.value.message_dict

    def test_rejects_invalid_change_source(self):
        history = PaymentProviderAccountStatusHistoryFactory.build(
            change_source="invalid_source"
        )

        with pytest.raises(ValidationError) as exc_info:
            history.full_clean()

        assert "change_source" in exc_info.value.message_dict

    def test_rejects_non_dictionary_metadata(self):
        history = PaymentProviderAccountStatusHistoryFactory.build(
            metadata=["not", "a", "dictionary"]
        )

        with pytest.raises(ValidationError) as exc_info:
            history.full_clean()

        assert "metadata" in exc_info.value.message_dict

    def test_rejects_system_generated_transition_with_user_actor(self):
        user = User.objects.create_user(
            username="status-history-actor",
            password="test-password",
        )

        history = PaymentProviderAccountStatusHistoryFactory.build(
            changed_by=user,
            is_system_generated=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            history.full_clean()

        assert "changed_by" in exc_info.value.message_dict

    def test_allows_user_generated_transition_with_actor(self):
        user = User.objects.create_user(
            username="manual-status-actor",
            password="test-password",
        )

        history = PaymentProviderAccountStatusHistoryFactory.build(
            changed_by=user,
            is_system_generated=False,
            change_source=PaymentProviderAccountStatusHistory.ChangeSource.USER,
        )

        history.full_clean()

        assert history.changed_by == user

    def test_rejects_future_changed_at(self):
        history = PaymentProviderAccountStatusHistoryFactory.build(
            changed_at=timezone.now() + timedelta(minutes=5)
        )

        with pytest.raises(ValidationError) as exc_info:
            history.full_clean()

        assert "changed_at" in exc_info.value.message_dict

    def test_accepts_past_changed_at(self):
        timestamp = timezone.now() - timedelta(days=1)

        history = PaymentProviderAccountStatusHistoryFactory.build(
            changed_at=timestamp
        )

        history.full_clean()

        assert history.changed_at == timestamp

    def test_strips_change_reason_whitespace(self):
        history = PaymentProviderAccountStatusHistoryFactory.build(
            change_reason="  Account verified successfully.  "
        )

        history.full_clean()

        assert history.change_reason == "Account verified successfully."

    def test_strips_external_reference_whitespace(self):
        history = PaymentProviderAccountStatusHistoryFactory.build(
            external_reference="  provider-event-123  "
        )

        history.full_clean()

        assert history.external_reference == "provider-event-123"

    def test_rejects_empty_new_status(self):
        history = PaymentProviderAccountStatusHistoryFactory.build(
            new_status=""
        )

        with pytest.raises(ValidationError):
            history.full_clean()

    def test_allows_empty_previous_status_only_when_null(self):
        history = PaymentProviderAccountStatusHistoryFactory.build(
            previous_status=None,
            new_status="pending",
        )

        history.full_clean()

        assert history.previous_status is None


class TestPaymentProviderAccountStatusHistoryPersistence:
    def test_save_runs_validation(self):
        history = PaymentProviderAccountStatusHistoryFactory.build(
            previous_status="pending",
            new_status="pending",
        )

        with pytest.raises(ValidationError):
            history.save()

        assert not PaymentProviderAccountStatusHistory.objects.filter(
            pk=history.pk
        ).exists()

    def test_save_strips_reason_and_external_reference(self):
        history = PaymentProviderAccountStatusHistoryFactory.build(
            change_reason="  Account suspended.  ",
            external_reference="  event-456  ",
        )

        history.save()

        assert history.change_reason == "Account suspended."
        assert history.external_reference == "event-456"

    def test_rejects_update_of_existing_record(self):
        history = PaymentProviderAccountStatusHistoryFactory()

        history.change_reason = "Attempted modification."

        with pytest.raises(ValidationError, match="immutable"):
            history.save()

    def test_rejects_save_with_update_fields(self):
        history = PaymentProviderAccountStatusHistoryFactory()

        history.change_reason = "Attempted modification."

        with pytest.raises(ValidationError, match="immutable"):
            history.save(update_fields=["change_reason"])

    def test_rejects_individual_deletion(self):
        history = PaymentProviderAccountStatusHistoryFactory()

        with pytest.raises(ValidationError, match="cannot be deleted"):
            history.delete()

        assert PaymentProviderAccountStatusHistory.objects.filter(
            pk=history.pk
        ).exists()

    def test_changed_by_is_set_null_when_user_is_deleted(self):
        user = User.objects.create_user(
            username="deletable-status-actor",
            password="test-password",
        )

        history = PaymentProviderAccountStatusHistoryFactory(
            changed_by=user,
            is_system_generated=False,
            change_source=PaymentProviderAccountStatusHistory.ChangeSource.USER,
        )

        user.delete()
        history.refresh_from_db()

        assert history.changed_by is None

    def test_account_deletion_cascades_to_history_records(self):
        account = PaymentProviderAccountFactory()
        history = PaymentProviderAccountStatusHistoryFactory(
            payment_provider_account=account
        )

        account.delete()

        assert not PaymentProviderAccountStatusHistory.objects.filter(
            pk=history.pk
        ).exists()


class TestPaymentProviderAccountStatusHistoryDatabaseConstraints:
    def test_database_rejects_identical_statuses(self):
        history = PaymentProviderAccountStatusHistoryFactory.build(
            previous_status="active",
            new_status="active",
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderAccountStatusHistory.objects.bulk_create(
                    [history]
                )

    def test_database_rejects_empty_new_status(self):
        history = PaymentProviderAccountStatusHistoryFactory.build(
            new_status=""
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderAccountStatusHistory.objects.bulk_create(
                    [history]
                )

    def test_database_rejects_empty_non_null_previous_status(self):
        history = PaymentProviderAccountStatusHistoryFactory.build(
            previous_status="",
            new_status="active",
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderAccountStatusHistory.objects.bulk_create(
                    [history]
                )

    def test_database_allows_null_previous_status(self):
        history = PaymentProviderAccountStatusHistoryFactory.build(
            previous_status=None,
            new_status="pending",
        )

        PaymentProviderAccountStatusHistory.objects.bulk_create([history])

        assert PaymentProviderAccountStatusHistory.objects.filter(
            pk=history.pk
        ).exists()


class TestPaymentProviderAccountStatusHistoryQuerying:
    def test_default_ordering_is_newest_first(self):
        account = PaymentProviderAccountFactory()
        now = timezone.now()

        older = PaymentProviderAccountStatusHistoryFactory(
            payment_provider_account=account,
            changed_at=now - timedelta(hours=2),
        )
        newer = PaymentProviderAccountStatusHistoryFactory(
            payment_provider_account=account,
            previous_status="under_review",
            new_status="verified",
            changed_at=now - timedelta(hours=1),
        )

        records = list(
            PaymentProviderAccountStatusHistory.objects.filter(
                payment_provider_account=account
            )
        )

        assert records == [newer, older]

    def test_can_filter_history_by_new_status(self):
        account = PaymentProviderAccountFactory()

        verified = PaymentProviderAccountStatusHistoryFactory(
            payment_provider_account=account,
            previous_status="under_review",
            new_status="verified",
        )
        PaymentProviderAccountStatusHistoryFactory(
            payment_provider_account=account,
            previous_status="pending",
            new_status="under_review",
        )

        results = PaymentProviderAccountStatusHistory.objects.filter(
            payment_provider_account=account,
            new_status="verified",
        )

        assert list(results) == [verified]

    def test_can_filter_history_by_change_source(self):
        account = PaymentProviderAccountFactory()

        webhook_history = PaymentProviderAccountStatusHistoryFactory(
            payment_provider_account=account,
            change_source=(
                PaymentProviderAccountStatusHistory.ChangeSource.PROVIDER_WEBHOOK
            ),
            is_system_generated=True,
        )
        PaymentProviderAccountStatusHistoryFactory(
            payment_provider_account=account,
            change_source=PaymentProviderAccountStatusHistory.ChangeSource.ADMIN,
            is_system_generated=False,
        )

        results = PaymentProviderAccountStatusHistory.objects.filter(
            payment_provider_account=account,
            change_source=(
                PaymentProviderAccountStatusHistory.ChangeSource.PROVIDER_WEBHOOK
            ),
        )

        assert list(results) == [webhook_history]

    def test_can_filter_system_generated_transitions(self):
        account = PaymentProviderAccountFactory()

        system_history = PaymentProviderAccountStatusHistoryFactory(
            payment_provider_account=account,
            is_system_generated=True,
        )
        PaymentProviderAccountStatusHistoryFactory(
            payment_provider_account=account,
            previous_status="under_review",
            new_status="verified",
            is_system_generated=False,
            change_source=PaymentProviderAccountStatusHistory.ChangeSource.USER,
        )

        results = PaymentProviderAccountStatusHistory.objects.filter(
            payment_provider_account=account,
            is_system_generated=True,
        )

        assert list(results) == [system_history]


class TestPaymentProviderAccountStatusHistoryRepresentation:
    def test_string_representation_includes_account_and_transition(self):
        history = PaymentProviderAccountStatusHistoryFactory(
            previous_status="pending",
            new_status="under_review",
        )

        result = str(history)

        assert history.payment_provider_account.account_name in result
        assert "pending -> under_review" in result

    def test_string_representation_uses_initial_for_null_previous_status(self):
        history = PaymentProviderAccountStatusHistoryFactory(
            previous_status=None,
            new_status="pending",
        )

        result = str(history)

        assert "initial -> pending" in result


class TestPaymentProviderAccountStatusHistoryMetadata:
    def test_default_metadata_is_independent_between_records(self):
        first = PaymentProviderAccountStatusHistoryFactory()
        second = PaymentProviderAccountStatusHistoryFactory()

        first.metadata["custom"] = "value"
        first.save = first.save  # Keep this assertion focused on in-memory defaults.

        assert "custom" not in second.metadata

    def test_supports_empty_metadata(self):
        history = PaymentProviderAccountStatusHistoryFactory(metadata={})

        assert history.metadata == {}

    def test_supports_nested_metadata(self):
        metadata = {
            "provider": {
                "event": "account.updated",
                "details": {
                    "verification": "passed",
                },
            },
            "attempt": 2,
        }

        history = PaymentProviderAccountStatusHistoryFactory(
            metadata=metadata
        )

        history.refresh_from_db()

        assert history.metadata == metadata