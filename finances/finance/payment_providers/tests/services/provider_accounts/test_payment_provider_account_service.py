from datetime import timedelta
from unittest.mock import patch

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from core.finance.payment_providers.models.provider_accounts.payment_provider_account import (
    PaymentProviderAccount,
)
from core.finance.payment_providers.services.provider_accounts.payment_provider_account_service import (
    activate_payment_provider_account,
    change_payment_provider_account_status,
    create_payment_provider_account,
    deactivate_payment_provider_account,
    delete_payment_provider_account,
    disconnect_payment_provider_account,
    get_default_payment_provider_account_for_organization_service_record,
    get_default_payment_provider_account_service_record,
    get_latest_payment_provider_account_service_record,
    get_payment_provider_account_service_count,
    get_payment_provider_account_service_queryset,
    get_payment_provider_account_service_record,
    get_payment_provider_account_service_record_by_external_id,
    get_payment_provider_account_service_record_by_reference,
    get_payment_provider_account_service_record_for_organization,
    get_payment_provider_account_service_record_for_provider,
    list_active_payment_provider_accounts,
    list_payment_provider_accounts,
    list_payment_provider_accounts_connected_since,
    list_payment_provider_accounts_for_organization,
    list_payment_provider_accounts_for_provider,
    list_payment_provider_accounts_requiring_attention,
    list_payment_provider_accounts_with_connection_errors,
    list_payment_provider_accounts_with_recent_transactions,
    mark_payment_provider_account_inactive,
    mark_payment_provider_account_under_review,
    record_payment_provider_account_connection,
    record_payment_provider_account_connection_error,
    record_payment_provider_account_successful_transaction,
    reject_payment_provider_account,
    set_default_payment_provider_account,
    suspend_payment_provider_account,
    unset_default_payment_provider_account,
    update_payment_provider_account,
    update_payment_provider_account_metadata,
    verify_payment_provider_account,
)
from tests.factories.payment_provider_account_factory import (
    PaymentProviderAccountFactory,
)


pytestmark = pytest.mark.django_db


Account = PaymentProviderAccount


def make_account(**kwargs):
    """Create an account using the project's standard account factory."""
    return PaymentProviderAccountFactory(**kwargs)


def make_active_account(**kwargs):
    """Create an account that satisfies the active lifecycle invariants."""
    return make_account(
        status=Account.Status.ACTIVE,
        is_active=True,
        is_default=False,
        **kwargs,
    )


class TestCreatePaymentProviderAccount:
    def test_creates_account_with_default_values(self):
        source = make_account()

        account = create_payment_provider_account(
            organization=source.organization,
            payment_provider=source.payment_provider,
            account_name="Primary Gateway",
            account_reference="primary-gateway",
        )

        assert account.pk is not None
        assert account.organization == source.organization
        assert account.payment_provider == source.payment_provider
        assert account.account_name == "Primary Gateway"
        assert account.account_reference == "primary-gateway"
        assert account.status == Account.Status.PENDING
        assert account.environment == Account.Environment.TEST
        assert account.is_active is True
        assert account.is_default is False
        assert account.metadata == ""

    def test_creates_account_with_supplied_values(self):
        source = make_account()
        connected_at = timezone.now() - timedelta(hours=2)
        transaction_at = timezone.now() - timedelta(hours=1)

        account = create_payment_provider_account(
            organization=source.organization,
            payment_provider=source.payment_provider,
            account_name=" Live Gateway ",
            account_reference=" live-reference ",
            external_account_id=" external-123 ",
            environment=Account.Environment.LIVE,
            status=Account.Status.ACTIVE,
            is_active=True,
            connection_error=" temporary connection issue ",
            last_connected_at=connected_at,
            last_successful_transaction_at=transaction_at,
            metadata={"region": "west"},
        )

        assert account.account_name == "Live Gateway"
        assert account.account_reference == "live-reference"
        assert account.external_account_id == "external-123"
        assert account.environment == Account.Environment.LIVE
        assert account.status == Account.Status.ACTIVE
        assert account.is_active is True
        assert account.connection_error == "temporary connection issue"
        assert account.last_connected_at == connected_at
        assert account.last_successful_transaction_at == transaction_at
        assert account.metadata == {"region": "west"}
        assert account.last_status_changed_at is not None

    def test_creates_verified_account_with_verification_timestamp(self):
        source = make_account()

        account = create_payment_provider_account(
            organization=source.organization,
            payment_provider=source.payment_provider,
            account_name="Verified Gateway",
            account_reference="verified-reference",
            status=Account.Status.VERIFIED,
        )

        assert account.status == Account.Status.VERIFIED
        assert account.verified_at is not None

    def test_creates_default_account(self):
        source = make_account()

        account = create_payment_provider_account(
            organization=source.organization,
            payment_provider=source.payment_provider,
            account_name="Default Gateway",
            account_reference="default-reference",
            status=Account.Status.ACTIVE,
            is_active=True,
            is_default=True,
        )

        assert account.is_default is True
        assert account.status == Account.Status.ACTIVE
        assert account.is_active is True

    def test_new_default_replaces_existing_default(self):
        existing = make_active_account(is_default=True)

        replacement = create_payment_provider_account(
            organization=existing.organization,
            payment_provider=existing.payment_provider,
            account_name="Replacement Gateway",
            account_reference="replacement-reference",
            status=Account.Status.ACTIVE,
            is_active=True,
            is_default=True,
        )

        existing.refresh_from_db()
        replacement.refresh_from_db()

        assert existing.is_default is False
        assert replacement.is_default is True

    @pytest.mark.parametrize(
        ("status", "is_active"),
        [
            (Account.Status.PENDING, True),
            (Account.Status.VERIFIED, True),
            (Account.Status.SUSPENDED, False),
            (Account.Status.REJECTED, False),
        ],
    )
    def test_creates_non_default_accounts_for_valid_lifecycle_states(
        self,
        status,
        is_active,
    ):
        source = make_account()

        account = create_payment_provider_account(
            organization=source.organization,
            payment_provider=source.payment_provider,
            account_name=f"Gateway {status}",
            account_reference=f"reference-{status}",
            status=status,
            is_active=is_active,
        )

        assert account.status == status
        assert account.is_active is is_active
        assert account.is_default is False

    def test_rejects_invalid_status(self):
        source = make_account()

        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_account(
                organization=source.organization,
                payment_provider=source.payment_provider,
                account_name="Invalid Gateway",
                account_reference="invalid-status",
                status="unknown",
            )

        assert "status" in exc_info.value.message_dict

    def test_rejects_invalid_environment(self):
        source = make_account()

        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_account(
                organization=source.organization,
                payment_provider=source.payment_provider,
                account_name="Invalid Gateway",
                account_reference="invalid-environment",
                environment="staging",
            )

        assert "environment" in exc_info.value.message_dict

    def test_rejects_non_dictionary_metadata(self):
        source = make_account()

        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_account(
                organization=source.organization,
                payment_provider=source.payment_provider,
                account_name="Invalid Metadata Gateway",
                account_reference="invalid-metadata",
                metadata=["not", "a", "dictionary"],
            )

        assert "metadata" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        ("status", "is_active"),
        [
            (Account.Status.PENDING, True),
            (Account.Status.ACTIVE, False),
            (Account.Status.REJECTED, True),
        ],
    )
    def test_rejects_invalid_default_account_lifecycle(
        self,
        status,
        is_active,
    ):
        source = make_account()

        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_account(
                organization=source.organization,
                payment_provider=source.payment_provider,
                account_name="Invalid Default",
                account_reference=f"invalid-default-{status}",
                status=status,
                is_active=is_active,
                is_default=True,
            )

        assert "is_default" in exc_info.value.message_dict

    def test_rejects_duplicate_account_reference(self):
        existing = make_account()

        with pytest.raises(ValidationError):
            create_payment_provider_account(
                organization=existing.organization,
                payment_provider=existing.payment_provider,
                account_name="Duplicate Reference",
                account_reference=existing.account_reference,
            )


class TestUpdatePaymentProviderAccount:
    def test_updates_account_fields_using_model_instance(self):
        account = make_account()

        updated = update_payment_provider_account(
            account,
            account_name=" Updated Account ",
            account_reference=" updated-reference ",
            external_account_id=" external-updated ",
            connection_error=" connection failed ",
            metadata={"region": "north"},
        )

        account.refresh_from_db()

        assert updated.pk == account.pk
        assert account.account_name == "Updated Account"
        assert account.account_reference == "updated-reference"
        assert account.external_account_id == "external-updated"
        assert account.connection_error == "connection failed"
        assert account.metadata == {"region": "north"}

    def test_updates_account_using_primary_key(self):
        account = make_account()

        updated = update_payment_provider_account(
            account.pk,
            account_name="Updated Through ID",
        )

        assert updated.pk == account.pk
        assert updated.account_name == "Updated Through ID"

    def test_none_values_leave_existing_values_unchanged(self):
        account = make_account(
            account_name="Original Account",
            external_account_id="original-external-id",
            connection_error="original error",
            metadata={"existing": True},
        )

        updated = update_payment_provider_account(
            account.pk,
            account_name=None,
            external_account_id=None,
            connection_error=None,
            metadata=None,
        )

        assert updated.account_name == "Original Account"
        assert updated.external_account_id == "original-external-id"
        assert updated.connection_error == "original error"
        assert updated.metadata == {"existing": True}

    def test_updates_environment_and_status(self):
        account = make_account()

        updated = update_payment_provider_account(
            account.pk,
            environment=Account.Environment.LIVE,
            status=Account.Status.ACTIVE,
            is_active=True,
        )

        assert updated.environment == Account.Environment.LIVE
        assert updated.status == Account.Status.ACTIVE
        assert updated.is_active is True
        assert updated.last_status_changed_at is not None

    def test_rejects_invalid_status(self):
        account = make_account()

        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_account(
                account.pk,
                status="invalid",
            )

        assert "status" in exc_info.value.message_dict

    def test_rejects_invalid_environment(self):
        account = make_account()

        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_account(
                account.pk,
                environment="invalid",
            )

        assert "environment" in exc_info.value.message_dict

    def test_rejects_invalid_metadata(self):
        account = make_account()

        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_account(
                account.pk,
                metadata=["invalid"],
            )

        assert "metadata" in exc_info.value.message_dict

    def test_rejects_setting_default_on_non_active_account(self):
        account = make_account(status=Account.Status.PENDING)

        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_account(
                account.pk,
                is_default=True,
            )

        assert "is_default" in exc_info.value.message_dict

    def test_setting_default_clears_previous_default(self):
        existing_default = make_active_account(is_default=True)
        replacement = make_active_account(
            organization=existing_default.organization,
            payment_provider=existing_default.payment_provider,
        )

        updated = update_payment_provider_account(
            replacement.pk,
            is_default=True,
        )

        existing_default.refresh_from_db()

        assert updated.is_default is True
        assert existing_default.is_default is False

    def test_can_unset_default_account(self):
        account = make_active_account(is_default=True)

        updated = update_payment_provider_account(
            account.pk,
            is_default=False,
        )

        assert updated.is_default is False

    def test_scopes_update_to_organization(self):
        account = make_account()
        another_account = make_account()

        with pytest.raises(Account.DoesNotExist):
            update_payment_provider_account(
                account.pk,
                organization=another_account.organization,
                account_name="Should Not Update",
            )

        account.refresh_from_db()
        assert account.account_name != "Should Not Update"


class TestPaymentProviderAccountStatusLifecycle:
    def test_changes_status_and_updates_timestamp(self):
        account = make_account(status=Account.Status.PENDING)
        previous_timestamp = timezone.now() - timedelta(days=1)

        Account.objects.filter(pk=account.pk).update(
            last_status_changed_at=previous_timestamp,
        )

        updated = change_payment_provider_account_status(
            account.pk,
            status=Account.Status.ACTIVE,
        )

        assert updated.status == Account.Status.ACTIVE
        assert updated.is_active is True
        assert updated.last_status_changed_at > previous_timestamp

    def test_keeps_existing_status_timestamp_when_status_does_not_change(self):
        account = make_account(status=Account.Status.PENDING)
        previous_timestamp = timezone.now() - timedelta(days=1)

        Account.objects.filter(pk=account.pk).update(
            last_status_changed_at=previous_timestamp,
        )

        updated = change_payment_provider_account_status(
            account.pk,
            status=Account.Status.PENDING,
        )

        assert updated.last_status_changed_at == previous_timestamp

    def test_explicit_is_active_value_is_respected(self):
        account = make_account(status=Account.Status.PENDING)

        updated = change_payment_provider_account_status(
            account.pk,
            status=Account.Status.PENDING,
            is_active=False,
        )

        assert updated.is_active is False

    def test_non_active_status_clears_default_flag(self):
        account = make_active_account(is_default=True)

        updated = change_payment_provider_account_status(
            account.pk,
            status=Account.Status.SUSPENDED,
        )

        assert updated.status == Account.Status.SUSPENDED
        assert updated.is_active is False
        assert updated.is_default is False

    def test_rejects_invalid_status(self):
        account = make_account()

        with pytest.raises(ValidationError) as exc_info:
            change_payment_provider_account_status(
                account.pk,
                status="invalid",
            )

        assert "status" in exc_info.value.message_dict

    def test_activate_account(self):
        account = make_account(
            status=Account.Status.SUSPENDED,
            is_active=False,
        )

        updated = activate_payment_provider_account(account.pk)

        assert updated.status == Account.Status.ACTIVE
        assert updated.is_active is True

    def test_deactivate_account_preserves_lifecycle_status(self):
        account = make_active_account(is_default=True)

        updated = deactivate_payment_provider_account(account.pk)

        assert updated.status == Account.Status.ACTIVE
        assert updated.is_active is False
        assert updated.is_default is False

    def test_verify_account_sets_verification_timestamp(self):
        account = make_account(status=Account.Status.PENDING)

        updated = verify_payment_provider_account(account.pk)

        assert updated.status == Account.Status.VERIFIED
        assert updated.verified_at is not None
        assert updated.is_default is False
        assert updated.last_status_changed_at is not None

    def test_verify_account_uses_supplied_timestamp(self):
        account = make_account()
        verified_at = timezone.now() - timedelta(days=2)

        updated = verify_payment_provider_account(
            account.pk,
            verified_at=verified_at,
        )

        assert updated.verified_at == verified_at

    def test_suspend_account(self):
        account = make_active_account(is_default=True)

        updated = suspend_payment_provider_account(
            account.pk,
            connection_error="Provider temporarily unavailable",
        )

        assert updated.status == Account.Status.SUSPENDED
        assert updated.is_active is False
        assert updated.is_default is False
        assert updated.connection_error == "Provider temporarily unavailable"

    def test_reject_account(self):
        account = make_active_account(is_default=True)

        updated = reject_payment_provider_account(
            account.pk,
            connection_error="Account verification failed",
        )

        assert updated.status == Account.Status.REJECTED
        assert updated.is_active is False
        assert updated.is_default is False
        assert updated.connection_error == "Account verification failed"

    def test_disconnect_account(self):
        account = make_active_account(is_default=True)

        updated = disconnect_payment_provider_account(
            account.pk,
            connection_error="Provider disconnected",
        )

        assert updated.status == Account.Status.DISCONNECTED
        assert updated.is_active is False
        assert updated.is_default is False
        assert updated.connection_error == "Provider disconnected"

    def test_mark_account_under_review(self):
        account = make_active_account()

        updated = mark_payment_provider_account_under_review(account.pk)

        assert updated.status == Account.Status.UNDER_REVIEW
        assert updated.is_active is False

    def test_mark_account_inactive(self):
        account = make_active_account()

        updated = mark_payment_provider_account_inactive(account.pk)

        assert updated.status == Account.Status.INACTIVE
        assert updated.is_active is False


class TestPaymentProviderAccountDefaultManagement:
    def test_sets_default_account(self):
        account = make_active_account()

        updated = set_default_payment_provider_account(account.pk)

        assert updated.is_default is True

    def test_replaces_existing_default(self):
        existing_default = make_active_account(is_default=True)
        replacement = make_active_account(
            organization=existing_default.organization,
            payment_provider=existing_default.payment_provider,
        )

        updated = set_default_payment_provider_account(replacement.pk)

        existing_default.refresh_from_db()

        assert updated.is_default is True
        assert existing_default.is_default is False

    def test_rejects_setting_default_for_pending_account(self):
        account = make_account(status=Account.Status.PENDING)

        with pytest.raises(ValidationError) as exc_info:
            set_default_payment_provider_account(account.pk)

        assert "is_default" in exc_info.value.message_dict

    def test_rejects_setting_default_for_inactive_account(self):
        account = make_account(
            status=Account.Status.ACTIVE,
            is_active=False,
        )

        with pytest.raises(ValidationError):
            set_default_payment_provider_account(account.pk)

    def test_unsets_default_account(self):
        account = make_active_account(is_default=True)

        updated = unset_default_payment_provider_account(account.pk)

        assert updated.is_default is False


class TestPaymentProviderAccountOperationalRecords:
    def test_records_successful_connection(self):
        account = make_account(connection_error="Previous connection error")
        connected_at = timezone.now() - timedelta(minutes=10)

        updated = record_payment_provider_account_connection(
            account.pk,
            connected_at=connected_at,
        )

        assert updated.last_connected_at == connected_at
        assert updated.connection_error == ""

    def test_records_connection_using_current_time_by_default(self):
        account = make_account()

        before = timezone.now()
        updated = record_payment_provider_account_connection(account.pk)
        after = timezone.now()

        assert before <= updated.last_connected_at <= after

    def test_can_preserve_connection_error_when_recording_connection(self):
        account = make_account(connection_error="Existing error")

        updated = record_payment_provider_account_connection(
            account.pk,
            clear_connection_error=False,
        )

        assert updated.connection_error == "Existing error"
        assert updated.last_connected_at is not None

    def test_records_connection_error(self):
        account = make_account()

        updated = record_payment_provider_account_connection_error(
            account.pk,
            connection_error="  Gateway timeout  ",
        )

        assert updated.connection_error == "Gateway timeout"

    @pytest.mark.parametrize("connection_error", ["", "   ", None, 123])
    def test_rejects_empty_or_invalid_connection_error(self, connection_error):
        account = make_account()

        with pytest.raises(ValidationError) as exc_info:
            record_payment_provider_account_connection_error(
                account.pk,
                connection_error=connection_error,
            )

        assert "connection_error" in exc_info.value.message_dict

    def test_records_successful_transaction(self):
        account = make_account()
        transaction_at = timezone.now() - timedelta(minutes=5)

        updated = record_payment_provider_account_successful_transaction(
            account.pk,
            transaction_at=transaction_at,
        )

        assert updated.last_successful_transaction_at == transaction_at

    def test_records_successful_transaction_using_current_time(self):
        account = make_account()

        before = timezone.now()
        updated = record_payment_provider_account_successful_transaction(
            account.pk,
        )
        after = timezone.now()

        assert before <= updated.last_successful_transaction_at <= after

    def test_updates_metadata_by_merging_keys(self):
        account = make_account(metadata={"region": "west", "currency": "NGN"})

        updated = update_payment_provider_account_metadata(
            account.pk,
            metadata={"region": "east", "mode": "test"},
        )

        assert updated.metadata == {
            "region": "east",
            "currency": "NGN",
            "mode": "test",
        }

    def test_replaces_metadata_when_merge_is_false(self):
        account = make_account(metadata={"region": "west", "currency": "NGN"})

        updated = update_payment_provider_account_metadata(
            account.pk,
            metadata={"mode": "live"},
            merge=False,
        )

        assert updated.metadata == {"mode": "live"}

    def test_rejects_non_dictionary_metadata(self):
        account = make_account()

        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_account_metadata(
                account.pk,
                metadata=["invalid"],
            )

        assert "metadata" in exc_info.value.message_dict

    def test_rejects_none_metadata(self):
        account = make_account()

        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_account_metadata(
                account.pk,
                metadata=None,
            )

        assert "metadata" in exc_info.value.message_dict


class TestPaymentProviderAccountRetrieval:
    def test_gets_account_by_id(self):
        account = make_account()

        result = get_payment_provider_account_service_record(account.pk)

        assert result.pk == account.pk

    def test_get_by_id_raises_for_missing_account(self):
        with pytest.raises(Account.DoesNotExist):
            get_payment_provider_account_service_record(
                "00000000-0000-0000-0000-000000000000",
            )

    def test_gets_account_for_organization(self):
        account = make_account()

        result = get_payment_provider_account_service_record_for_organization(
            account.organization,
            account.pk,
        )

        assert result.pk == account.pk

    def test_organization_scoped_lookup_returns_none_for_wrong_organization(
        self,
    ):
        account = make_account()
        another_account = make_account()

        result = get_payment_provider_account_service_record_for_organization(
            another_account.organization,
            account.pk,
        )

        assert result is None

    def test_gets_account_for_provider(self):
        account = make_account()

        result = get_payment_provider_account_service_record_for_provider(
            account.payment_provider,
            account.pk,
        )

        assert result.pk == account.pk

    def test_provider_scoped_lookup_returns_none_for_wrong_provider(self):
        account = make_account()
        another_account = make_account()

        result = get_payment_provider_account_service_record_for_provider(
            another_account.payment_provider,
            account.pk,
        )

        assert result is None

    def test_gets_account_by_case_insensitive_reference(self):
        account = make_account(account_reference="My-Reference")

        result = get_payment_provider_account_service_record_by_reference(
            organization=account.organization,
            payment_provider=account.payment_provider,
            account_reference="my-reference",
        )

        assert result.pk == account.pk

    def test_reference_lookup_is_scoped_to_organization_and_provider(self):
        account = make_account()

        result = get_payment_provider_account_service_record_by_reference(
            organization=account.organization,
            payment_provider=account.payment_provider,
            account_reference="missing-reference",
        )

        assert result is None

    def test_gets_account_by_external_id(self):
        account = make_account(external_account_id="external-123")

        result = get_payment_provider_account_service_record_by_external_id(
            payment_provider=account.payment_provider,
            external_account_id="EXTERNAL-123",
        )

        assert result.pk == account.pk

    def test_external_id_lookup_returns_none_for_missing_identifier(self):
        account = make_account(external_account_id="")

        result = get_payment_provider_account_service_record_by_external_id(
            payment_provider=account.payment_provider,
            external_account_id="",
        )

        assert result is None

    def test_gets_default_account_for_provider(self):
        account = make_active_account(is_default=True)

        result = get_default_payment_provider_account_service_record(
            account.organization,
            account.payment_provider,
        )

        assert result.pk == account.pk

    def test_default_provider_lookup_returns_none_when_unconfigured(self):
        account = make_account()

        result = get_default_payment_provider_account_service_record(
            account.organization,
            account.payment_provider,
        )

        assert result is None

    def test_gets_default_account_for_organization(self):
        account = make_active_account(is_default=True)

        result = (
            get_default_payment_provider_account_for_organization_service_record(
                account.organization,
            )
        )

        assert result.pk == account.pk

    def test_gets_latest_matching_account(self):
        first = make_account()
        second = make_account(
            organization=first.organization,
            payment_provider=first.payment_provider,
        )

        Account.objects.filter(pk=first.pk).update(
            created_at=timezone.now() - timedelta(days=2),
        )
        Account.objects.filter(pk=second.pk).update(
            created_at=timezone.now() - timedelta(days=1),
        )

        result = get_latest_payment_provider_account_service_record(
            organization=first.organization,
            payment_provider=first.payment_provider,
        )

        assert result.pk == second.pk

    def test_latest_lookup_returns_none_when_no_accounts_match(self):
        result = get_latest_payment_provider_account_service_record(
            status="nonexistent-status",
        )

        assert result is None


class TestPaymentProviderAccountListing:
    def test_lists_accounts_with_general_filters(self):
        first = make_account(
            account_name="First Gateway",
            status=Account.Status.PENDING,
        )
        second = make_account(
            organization=first.organization,
            payment_provider=first.payment_provider,
            account_name="Second Gateway",
            account_reference="second-reference",
            status=Account.Status.ACTIVE,
            is_active=True,
        )

        results = list_payment_provider_accounts(
            organization=first.organization,
            payment_provider=first.payment_provider,
        )

        assert set(results) == {first, second}

    def test_general_listing_supports_search(self):
        account = make_account(account_name="Unique Search Gateway")

        results = list_payment_provider_accounts(
            search="Unique Search Gateway",
        )

        assert account in results

    def test_lists_accounts_for_organization(self):
        account = make_account()
        another_account = make_account()

        results = list_payment_provider_accounts_for_organization(
            account.organization,
        )

        assert account in results
        assert another_account not in results

    def test_organization_listing_applies_filters(self):
        first = make_account()
        active = make_active_account(
            organization=first.organization,
            payment_provider=first.payment_provider,
        )

        results = list_payment_provider_accounts_for_organization(
            first.organization,
            status=Account.Status.ACTIVE,
            is_active=True,
        )

        assert list(results) == [active]

    def test_lists_accounts_for_provider(self):
        account = make_account()
        another_account = make_account()

        results = list_payment_provider_accounts_for_provider(
            account.payment_provider,
        )

        assert account in results
        assert another_account not in results

    def test_provider_listing_can_be_scoped_to_organization(self):
        first = make_account()
        second = make_account(
            organization=first.organization,
            payment_provider=first.payment_provider,
        )

        results = list_payment_provider_accounts_for_provider(
            first.payment_provider,
            organization=first.organization,
        )

        assert first in results
        assert second in results

    def test_lists_only_active_accounts(self):
        active = make_active_account()
        inactive = make_account(
            organization=active.organization,
            payment_provider=active.payment_provider,
            status=Account.Status.SUSPENDED,
            is_active=False,
        )

        results = list_active_payment_provider_accounts(
            organization=active.organization,
        )

        assert active in results
        assert inactive not in results

    def test_active_listing_supports_environment_filter(self):
        test_account = make_active_account(
            environment=Account.Environment.TEST,
        )
        live_account = make_active_account(
            organization=test_account.organization,
            payment_provider=test_account.payment_provider,
            environment=Account.Environment.LIVE,
        )

        results = list_active_payment_provider_accounts(
            organization=test_account.organization,
            environment=Account.Environment.LIVE,
        )

        assert live_account in results
        assert test_account not in results

    def test_lists_accounts_requiring_attention(self):
        pending = make_account(status=Account.Status.PENDING)
        active = make_active_account(
            organization=pending.organization,
            payment_provider=pending.payment_provider,
        )

        results = list_payment_provider_accounts_requiring_attention(
            organization=pending.organization,
        )

        assert pending in results
        assert active not in results

    def test_lists_accounts_with_connection_errors(self):
        errored = make_account(connection_error="Gateway timeout")
        healthy = make_account(
            organization=errored.organization,
            payment_provider=errored.payment_provider,
        )

        results = list_payment_provider_accounts_with_connection_errors(
            organization=errored.organization,
        )

        assert errored in results
        assert healthy not in results

    def test_lists_accounts_connected_since_timestamp(self):
        timestamp = timezone.now()
        recent = make_account(last_connected_at=timestamp)
        old = make_account(
            organization=recent.organization,
            payment_provider=recent.payment_provider,
            account_reference="old-connection",
            last_connected_at=timestamp - timedelta(days=1),
        )

        results = list_payment_provider_accounts_connected_since(
            timestamp,
            organization=recent.organization,
        )

        assert recent in results
        assert old not in results

    def test_lists_accounts_with_recent_transactions(self):
        timestamp = timezone.now()
        recent = make_account(last_successful_transaction_at=timestamp)
        old = make_account(
            organization=recent.organization,
            payment_provider=recent.payment_provider,
            account_reference="old-transaction",
            last_successful_transaction_at=timestamp - timedelta(days=1),
        )

        results = list_payment_provider_accounts_with_recent_transactions(
            timestamp,
            organization=recent.organization,
        )

        assert recent in results
        assert old not in results

    def test_recent_transaction_listing_defaults_to_current_time(self):
        future = timezone.now() + timedelta(minutes=5)
        recent = make_account(last_successful_transaction_at=future)
        old = make_account(
            organization=recent.organization,
            payment_provider=recent.payment_provider,
            account_reference="past-transaction",
            last_successful_transaction_at=timezone.now()
            - timedelta(days=1),
        )

        results = list_payment_provider_accounts_with_recent_transactions()

        assert recent in results
        assert old not in results

    def test_returns_optimized_queryset(self):
        account = make_account()

        queryset = get_payment_provider_account_service_queryset()

        assert account in queryset
        assert queryset.query.select_related == {
            "organization": {},
            "payment_provider": {},
            "created_by": {},
            "updated_by": {},
        }

    def test_service_queryset_can_be_composed(self):
        account = make_account(status=Account.Status.PENDING)
        make_active_account(
            organization=account.organization,
            payment_provider=account.payment_provider,
        )

        queryset = get_payment_provider_account_service_queryset().filter(
            status=Account.Status.PENDING,
        )

        assert list(queryset) == [account]

    def test_counts_all_accounts(self):
        first = make_account()
        make_account(
            organization=first.organization,
            payment_provider=first.payment_provider,
        )

        assert get_payment_provider_account_service_count() == 2

    def test_counts_accounts_using_filters(self):
        first = make_account()
        make_active_account(
            organization=first.organization,
            payment_provider=first.payment_provider,
        )

        assert (
            get_payment_provider_account_service_count(
                organization=first.organization,
                status=Account.Status.ACTIVE,
                is_active=True,
            )
            == 1
        )


class TestPaymentProviderAccountDeletion:
    def test_deletes_account_by_instance(self):
        account = make_account()
        account_id = account.pk

        deleted_id = delete_payment_provider_account(account)

        assert deleted_id == account_id
        assert not Account.objects.filter(pk=account_id).exists()

    def test_deletes_account_by_primary_key(self):
        account = make_account()
        account_id = account.pk

        deleted_id = delete_payment_provider_account(account_id)

        assert deleted_id == account_id
        assert not Account.objects.filter(pk=account_id).exists()

    def test_deletion_can_be_scoped_to_organization(self):
        account = make_account()
        another_account = make_account()

        with pytest.raises(Account.DoesNotExist):
            delete_payment_provider_account(
                account.pk,
                organization=another_account.organization,
            )

        assert Account.objects.filter(pk=account.pk).exists()

    def test_deleting_missing_account_raises_does_not_exist(self):
        with pytest.raises(Account.DoesNotExist):
            delete_payment_provider_account(
                "00000000-0000-0000-0000-000000000000",
            )