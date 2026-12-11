import pytest
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from datetime import timedelta
from unittest.mock import patch

from core.finance.payment_providers.models.provider_accounts.payment_provider_account import (
    PaymentProviderAccount,
)
from core.finance.payment_providers.models.provider_accounts.payment_provider_account_status_history import (
    PaymentProviderAccountStatusHistory,
)
from core.finance.payment_providers.services.provider_accounts import (
    payment_provider_account_status_history_service as service,
)
from tests.factories.payment_provider_account_factory import (
    PaymentProviderAccountFactory,
)


pytestmark = pytest.mark.django_db


History = PaymentProviderAccountStatusHistory
Account = PaymentProviderAccount
ChangeSource = History.ChangeSource
AccountStatus = Account.Status


def create_account(**kwargs):
    return PaymentProviderAccountFactory(**kwargs)


def transition(account, new_status, **kwargs):
    return service.transition_payment_provider_account_status(
        payment_provider_account_id=account.pk,
        new_status=new_status,
        **kwargs,
    )


class TestTransitionPaymentProviderAccountStatus:
    def test_transitions_account_and_creates_history(self):
        account = create_account(status=AccountStatus.PENDING)

        history = transition(
            account,
            AccountStatus.ACTIVE,
            change_source=ChangeSource.ADMIN,
            change_reason="Account approved",
        )

        account.refresh_from_db()

        assert history.payment_provider_account_id == account.pk
        assert history.previous_status == AccountStatus.PENDING
        assert history.new_status == AccountStatus.ACTIVE
        assert history.change_source == ChangeSource.ADMIN
        assert history.change_reason == "Account approved"
        assert account.status == AccountStatus.ACTIVE
        assert account.is_active is True
        assert account.is_default is not True

    def test_rejects_invalid_new_status(self):
        account = create_account(status=AccountStatus.PENDING)

        with pytest.raises(ValidationError):
            transition(
                account,
                "not-a-valid-status",
                change_source=ChangeSource.SYSTEM,
            )

        account.refresh_from_db()
        assert account.status == AccountStatus.PENDING
        assert not account.status_history.exists()

    def test_rejects_invalid_change_source(self):
        account = create_account(status=AccountStatus.PENDING)

        with pytest.raises(ValidationError):
            transition(
                account,
                AccountStatus.ACTIVE,
                change_source="invalid-source",
            )

        account.refresh_from_db()
        assert account.status == AccountStatus.PENDING
        assert not account.status_history.exists()

    def test_rejects_transition_to_current_status(self):
        account = create_account(status=AccountStatus.PENDING)

        with pytest.raises(ValidationError):
            transition(
                account,
                AccountStatus.PENDING,
                change_source=ChangeSource.SYSTEM,
            )

        account.refresh_from_db()
        assert account.status == AccountStatus.PENDING
        assert not account.status_history.exists()

    def test_rejects_mismatched_expected_previous_status(self):
        account = create_account(status=AccountStatus.PENDING)

        with pytest.raises(ValidationError):
            transition(
                account,
                AccountStatus.ACTIVE,
                change_source=ChangeSource.SYSTEM,
                expected_previous_status=AccountStatus.SUSPENDED,
            )

        account.refresh_from_db()
        assert account.status == AccountStatus.PENDING
        assert not account.status_history.exists()

    def test_rejects_future_transition_timestamp(self):
        account = create_account(status=AccountStatus.PENDING)

        with pytest.raises(ValidationError):
            transition(
                account,
                AccountStatus.ACTIVE,
                change_source=ChangeSource.SYSTEM,
                changed_at=timezone.now() + timedelta(minutes=5),
            )

        account.refresh_from_db()
        assert account.status == AccountStatus.PENDING
        assert not account.status_history.exists()

    def test_rejects_system_generated_transition_with_actor(self):
        account = create_account(status=AccountStatus.PENDING)

        with pytest.raises(ValidationError):
            transition(
                account,
                AccountStatus.ACTIVE,
                change_source=ChangeSource.SYSTEM,
                changed_by_id=None,
                is_system_generated=True,
                changed_by=account.created_by,
            )

        account.refresh_from_db()
        assert account.status == AccountStatus.PENDING
        assert not account.status_history.exists()

    def test_rejects_non_dictionary_metadata(self):
        account = create_account(status=AccountStatus.PENDING)

        with pytest.raises(ValidationError):
            transition(
                account,
                AccountStatus.ACTIVE,
                change_source=ChangeSource.SYSTEM,
                metadata=["not", "an", "object"],
            )

        account.refresh_from_db()
        assert account.status == AccountStatus.PENDING
        assert not account.status_history.exists()

    def test_normalizes_reason_and_external_reference(self):
        account = create_account(status=AccountStatus.PENDING)

        history = transition(
            account,
            AccountStatus.ACTIVE,
            change_source=ChangeSource.SYSTEM,
            change_reason="  Approved after review  ",
            external_reference="  approval-001  ",
        )

        assert history.change_reason == "Approved after review"
        assert history.external_reference == "approval-001"

    def test_external_reference_is_idempotent_for_same_transition(self):
        account = create_account(status=AccountStatus.PENDING)

        first = transition(
            account,
            AccountStatus.ACTIVE,
            change_source=ChangeSource.PROVIDER_WEBHOOK,
            external_reference="provider-event-001",
        )

        second = transition(
            account,
            AccountStatus.ACTIVE,
            change_source=ChangeSource.PROVIDER_WEBHOOK,
            external_reference="provider-event-001",
        )

        assert first.pk == second.pk
        assert account.status_history.count() == 1

    def test_rejects_external_reference_reuse_for_different_transition(self):
        account = create_account(status=AccountStatus.PENDING)

        transition(
            account,
            AccountStatus.ACTIVE,
            change_source=ChangeSource.PROVIDER_WEBHOOK,
            external_reference="provider-event-002",
        )

        with pytest.raises(ValidationError):
            transition(
                account,
                AccountStatus.SUSPENDED,
                change_source=ChangeSource.PROVIDER_WEBHOOK,
                external_reference="provider-event-002",
            )

        account.refresh_from_db()
        assert account.status == AccountStatus.ACTIVE
        assert account.status_history.count() == 1

    def test_rolls_back_account_update_when_history_creation_fails(self):
        account = create_account(status=AccountStatus.PENDING)

        with patch.object(
            service,
            "_create_status_history",
            side_effect=RuntimeError("History persistence failed"),
        ):
            with pytest.raises(RuntimeError):
                transition(
                    account,
                    AccountStatus.ACTIVE,
                    change_source=ChangeSource.SYSTEM,
                )

        account.refresh_from_db()
        assert account.status == AccountStatus.PENDING
        assert not account.status_history.exists()


class TestRecordInitialPaymentProviderAccountStatus:
    def test_records_initial_status_without_changing_account(self):
        account = create_account(status=AccountStatus.PENDING)

        history = service.record_initial_payment_provider_account_status(
            payment_provider_account_id=account.pk,
            new_status=AccountStatus.PENDING,
            change_source=ChangeSource.MIGRATION,
            change_reason="Initial account status",
        )

        account.refresh_from_db()

        assert history.payment_provider_account_id == account.pk
        assert history.previous_status is None
        assert history.new_status == AccountStatus.PENDING
        assert history.change_source == ChangeSource.MIGRATION
        assert account.status == AccountStatus.PENDING
        assert account.status_history.count() == 1

    def test_rejects_duplicate_initial_status_record(self):
        account = create_account(status=AccountStatus.PENDING)

        service.record_initial_payment_provider_account_status(
            payment_provider_account_id=account.pk,
            new_status=AccountStatus.PENDING,
            change_source=ChangeSource.MIGRATION,
        )

        with pytest.raises(ValidationError):
            service.record_initial_payment_provider_account_status(
                payment_provider_account_id=account.pk,
                new_status=AccountStatus.PENDING,
                change_source=ChangeSource.MIGRATION,
            )

        assert account.status_history.count() == 1

    def test_rejects_initial_record_when_history_already_exists(self):
        account = create_account(status=AccountStatus.PENDING)

        service.transition_payment_provider_account_status(
            payment_provider_account_id=account.pk,
            new_status=AccountStatus.ACTIVE,
            change_source=ChangeSource.SYSTEM,
        )

        with pytest.raises(ValidationError):
            service.record_initial_payment_provider_account_status(
                payment_provider_account_id=account.pk,
                new_status=AccountStatus.PENDING,
                change_source=ChangeSource.MIGRATION,
            )

        assert account.status_history.count() == 1


class TestRecordPaymentProviderAccountStatusEvent:
    def test_records_provider_event(self):
        account = create_account(status=AccountStatus.PENDING)

        history = service.record_payment_provider_account_status_event(
            payment_provider_account_id=account.pk,
            new_status=AccountStatus.UNDER_REVIEW,
            change_source=ChangeSource.PROVIDER_WEBHOOK,
            external_reference="webhook-event-001",
            metadata={"event": "account.review_started"},
        )

        account.refresh_from_db()

        assert history.previous_status == AccountStatus.PENDING
        assert history.new_status == AccountStatus.UNDER_REVIEW
        assert history.change_source == ChangeSource.PROVIDER_WEBHOOK
        assert history.external_reference == "webhook-event-001"
        assert history.metadata == {"event": "account.review_started"}
        assert account.status == AccountStatus.UNDER_REVIEW


class TestPaymentProviderAccountStatusConvenienceServices:
    def test_verification_service_marks_account_verified(self):
        account = create_account(status=AccountStatus.UNDER_REVIEW)

        history = service.record_payment_provider_account_verification(
            payment_provider_account_id=account.pk,
            change_source=ChangeSource.VERIFICATION,
            external_reference="verification-001",
        )

        account.refresh_from_db()

        assert history.previous_status == AccountStatus.UNDER_REVIEW
        assert history.new_status == AccountStatus.VERIFIED
        assert account.status == AccountStatus.VERIFIED
        assert account.verified_at is not None

    def test_activate_service_transitions_account_to_active(self):
        account = create_account(status=AccountStatus.PENDING)

        history = service.activate_payment_provider_account(
            payment_provider_account_id=account.pk,
            change_source=ChangeSource.ADMIN,
            change_reason="Activation approved",
        )

        account.refresh_from_db()

        assert history.new_status == AccountStatus.ACTIVE
        assert account.status == AccountStatus.ACTIVE
        assert account.is_active is True

    def test_suspend_service_transitions_account_to_suspended(self):
        account = create_account(status=AccountStatus.ACTIVE)

        history = service.suspend_payment_provider_account(
            payment_provider_account_id=account.pk,
            change_source=ChangeSource.ADMIN,
            change_reason="Suspended for review",
        )

        account.refresh_from_db()

        assert history.new_status == AccountStatus.SUSPENDED
        assert account.status == AccountStatus.SUSPENDED
        assert account.is_active is False
        assert account.is_default is False

    def test_deactivate_service_transitions_account_to_inactive(self):
        account = create_account(status=AccountStatus.ACTIVE)

        history = service.deactivate_payment_provider_account(
            payment_provider_account_id=account.pk,
            change_source=ChangeSource.ADMIN,
            change_reason="Account deactivated",
        )

        account.refresh_from_db()

        assert history.new_status == AccountStatus.INACTIVE
        assert account.status == AccountStatus.INACTIVE
        assert account.is_active is False

    def test_reject_service_transitions_account_to_rejected(self):
        account = create_account(status=AccountStatus.UNDER_REVIEW)

        history = service.reject_payment_provider_account(
            payment_provider_account_id=account.pk,
            change_source=ChangeSource.ADMIN,
            change_reason="Provider rejected the application",
        )

        account.refresh_from_db()

        assert history.new_status == AccountStatus.REJECTED
        assert account.status == AccountStatus.REJECTED
        assert account.is_active is False

    def test_reject_service_requires_a_reason(self):
        account = create_account(status=AccountStatus.UNDER_REVIEW)

        with pytest.raises(ValidationError):
            service.reject_payment_provider_account(
                payment_provider_account_id=account.pk,
                change_source=ChangeSource.ADMIN,
                change_reason="",
            )

        account.refresh_from_db()
        assert account.status == AccountStatus.UNDER_REVIEW
        assert not account.status_history.exists()

    def test_disconnect_service_transitions_account_to_disconnected(self):
        account = create_account(status=AccountStatus.ACTIVE)

        history = service.disconnect_payment_provider_account(
            payment_provider_account_id=account.pk,
            change_source=ChangeSource.PROVIDER_API,
            change_reason="Provider connection removed",
        )

        account.refresh_from_db()

        assert history.new_status == AccountStatus.DISCONNECTED
        assert account.status == AccountStatus.DISCONNECTED
        assert account.is_active is False


class TestPaymentProviderAccountStatusHistoryReadServices:
    def test_get_history_by_id(self):
        account = create_account(status=AccountStatus.PENDING)
        history = transition(
            account,
            AccountStatus.ACTIVE,
            change_source=ChangeSource.SYSTEM,
        )

        result = service.get_payment_provider_account_status_history(
            history.pk
        )

        assert result.pk == history.pk

    def test_get_history_or_raise_returns_record(self):
        account = create_account(status=AccountStatus.PENDING)
        history = transition(
            account,
            AccountStatus.ACTIVE,
            change_source=ChangeSource.SYSTEM,
        )

        result = service.get_payment_provider_account_status_history_or_raise(
            history.pk
        )

        assert result.pk == history.pk

    def test_get_history_or_raise_rejects_unknown_id(self):
        with pytest.raises(History.DoesNotExist):
            service.get_payment_provider_account_status_history_or_raise(
                "00000000-0000-0000-0000-000000000000"
            )

    def test_get_account_history_returns_records(self):
        account = create_account(status=AccountStatus.PENDING)

        first = transition(
            account,
            AccountStatus.ACTIVE,
            change_source=ChangeSource.SYSTEM,
        )
        second = transition(
            account,
            AccountStatus.SUSPENDED,
            change_source=ChangeSource.ADMIN,
        )

        result = service.get_account_status_history(account.pk)

        assert set(result.values_list("pk", flat=True)) == {
            first.pk,
            second.pk,
        }

    def test_get_latest_account_history_returns_latest_transition(self):
        account = create_account(status=AccountStatus.PENDING)

        transition(
            account,
            AccountStatus.ACTIVE,
            change_source=ChangeSource.SYSTEM,
            changed_at=timezone.now() - timedelta(minutes=10),
        )
        latest = transition(
            account,
            AccountStatus.SUSPENDED,
            change_source=ChangeSource.ADMIN,
        )

        result = service.get_latest_account_status_history(account.pk)

        assert result.pk == latest.pk

    def test_get_current_status_from_history_returns_latest_status(self):
        account = create_account(status=AccountStatus.PENDING)

        transition(
            account,
            AccountStatus.ACTIVE,
            change_source=ChangeSource.SYSTEM,
        )
        transition(
            account,
            AccountStatus.SUSPENDED,
            change_source=ChangeSource.ADMIN,
        )

        result = service.get_account_current_status_from_history(account.pk)

        assert result == AccountStatus.SUSPENDED

    def test_current_status_from_history_returns_none_without_history(self):
        account = create_account(status=AccountStatus.PENDING)

        result = service.get_account_current_status_from_history(account.pk)

        assert result is None


class TestSynchronizePaymentProviderAccountStatusHistory:
    def test_synchronizes_missing_current_status_history(self):
        account = create_account(status=AccountStatus.ACTIVE)

        result = service.synchronize_payment_provider_account_status_history(
            payment_provider_account_id=account.pk,
        )

        account.refresh_from_db()

        assert result is not None
        assert result.payment_provider_account_id == account.pk
        assert result.previous_status is None
        assert result.new_status == AccountStatus.ACTIVE
        assert account.status == AccountStatus.ACTIVE
        assert account.status_history.count() == 1

    def test_does_not_duplicate_matching_latest_history(self):
        account = create_account(status=AccountStatus.ACTIVE)

        first = service.record_initial_payment_provider_account_status(
            payment_provider_account_id=account.pk,
            new_status=AccountStatus.ACTIVE,
            change_source=ChangeSource.MIGRATION,
        )

        result = service.synchronize_payment_provider_account_status_history(
            payment_provider_account_id=account.pk,
        )

        assert result.pk == first.pk
        assert account.status_history.count() == 1


class TestPaymentProviderAccountStatusHistoryModelInvariants:
    def test_history_records_are_immutable(self):
        account = create_account(status=AccountStatus.PENDING)
        history = transition(
            account,
            AccountStatus.ACTIVE,
            change_source=ChangeSource.SYSTEM,
        )

        history.change_reason = "Modified historical reason"

        with pytest.raises(ValidationError):
            history.save()

    def test_history_records_cannot_be_deleted_individually(self):
        account = create_account(status=AccountStatus.PENDING)
        history = transition(
            account,
            AccountStatus.ACTIVE,
            change_source=ChangeSource.SYSTEM,
        )

        with pytest.raises(ValidationError):
            history.delete()

        assert History.objects.filter(pk=history.pk).exists()

    def test_model_rejects_identical_previous_and_new_status(self):
        account = create_account(status=AccountStatus.ACTIVE)

        history = History(
            payment_provider_account=account,
            previous_status=AccountStatus.ACTIVE,
            new_status=AccountStatus.ACTIVE,
            change_source=ChangeSource.SYSTEM,
        )

        with pytest.raises(ValidationError):
            history.full_clean()

    def test_model_rejects_invalid_metadata(self):
        account = create_account(status=AccountStatus.ACTIVE)

        history = History(
            payment_provider_account=account,
            previous_status=AccountStatus.PENDING,
            new_status=AccountStatus.ACTIVE,
            change_source=ChangeSource.SYSTEM,
            metadata=["invalid"],
        )

        with pytest.raises(ValidationError):
            history.full_clean()

    def test_model_rejects_future_changed_at(self):
        account = create_account(status=AccountStatus.ACTIVE)

        history = History(
            payment_provider_account=account,
            previous_status=AccountStatus.PENDING,
            new_status=AccountStatus.ACTIVE,
            change_source=ChangeSource.SYSTEM,
            changed_at=timezone.now() + timedelta(minutes=1),
        )

        with pytest.raises(ValidationError):
            history.full_clean()

    def test_model_rejects_system_generated_history_with_actor(self):
        account = create_account(status=AccountStatus.ACTIVE)

        history = History(
            payment_provider_account=account,
            previous_status=AccountStatus.PENDING,
            new_status=AccountStatus.ACTIVE,
            change_source=ChangeSource.SYSTEM,
            is_system_generated=True,
            changed_by=account.created_by,
        )

        with pytest.raises(ValidationError):
            history.full_clean()

    def test_model_str_representation_contains_transition(self):
        account = create_account(status=AccountStatus.PENDING)
        history = transition(
            account,
            AccountStatus.ACTIVE,
            change_source=ChangeSource.SYSTEM,
        )

        representation = str(history)

        assert account.account_name in representation
        assert AccountStatus.PENDING in representation
        assert AccountStatus.ACTIVE in representation