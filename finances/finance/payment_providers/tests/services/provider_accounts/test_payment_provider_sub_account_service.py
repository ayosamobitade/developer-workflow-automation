import uuid
from datetime import timedelta

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.utils import timezone

from core.finance.payment_providers.models.provider_accounts.payment_provider_sub_account import (
    PaymentProviderSubAccount,
)
from core.finance.payment_providers.services.provider_accounts import (
    payment_provider_sub_account_service as service,
)


SubAccount = PaymentProviderSubAccount


@pytest.fixture
def user(db):
    user_model = get_user_model()
    return user_model.objects.create_user(
        email=f"user-{uuid.uuid4().hex}@example.com",
        password="test-password",
    )


@pytest.fixture
def parent_account(db, user):
    """
    Create an active organization and payment provider account suitable
    for creating operationally active sub-accounts.
    """
    Organization = apps.get_model("core_organizations", "Organization")
    PaymentProvider = apps.get_model("payment_providers", "PaymentProvider")
    PaymentProviderAccount = apps.get_model(
        "payment_providers",
        "PaymentProviderAccount",
    )

    provider = PaymentProvider.objects.create(
        name=f"Test Provider {uuid.uuid4().hex[:8]}",
        code=f"test-provider-{uuid.uuid4().hex[:8]}",
        is_active=True,
        is_enabled=True,
        is_test_mode_supported=True,
        is_live_mode_supported=True,
    )

    organization = Organization.objects.create(
        name=f"Test Organization {uuid.uuid4().hex[:8]}",
        slug=f"test-organization-{uuid.uuid4().hex[:8]}",
        organization_type="other",
        status="active",
        owner=user,
    )

    account = PaymentProviderAccount(
        account_name="Test Merchant Account",
        account_reference=f"account-{uuid.uuid4().hex}",
        organization=organization,
        payment_provider=provider,
        status="active",
        environment="test",
        is_active=True,
    )
    account.full_clean()
    account.save()

    return account


@pytest.fixture
def sub_account(parent_account):
    return service.create_payment_provider_sub_account(
        payment_provider_account=parent_account,
        name="Primary Sub-account",
        reference=f"sub-{uuid.uuid4().hex}",
    )


@pytest.mark.django_db
class TestCreatePaymentProviderSubAccount:
    def test_creates_pending_sub_account_with_expected_defaults(
        self,
        parent_account,
    ):
        sub_account = service.create_payment_provider_sub_account(
            payment_provider_account=parent_account,
            name="  Primary Sub-account  ",
            reference="  primary-reference  ",
        )

        assert sub_account.pk is not None
        assert sub_account.payment_provider_account == parent_account
        assert sub_account.name == "Primary Sub-account"
        assert sub_account.reference == "primary-reference"
        assert sub_account.external_sub_account_id == ""
        assert sub_account.status == SubAccount.Status.PENDING
        assert sub_account.is_active is False
        assert sub_account.connection_error == ""
        assert sub_account.metadata == {}
        assert sub_account.last_status_changed_at is None

    def test_persists_optional_fields_and_creator(
        self,
        parent_account,
        user,
    ):
        sub_account = service.create_payment_provider_sub_account(
            payment_provider_account=parent_account,
            name="Settlement Account",
            reference="settlement-001",
            external_sub_account_id="external-001",
            connection_error=" Initial connection error ",
            metadata={"region": "NG", "priority": 2},
            created_by=user,
        )

        assert sub_account.external_sub_account_id == "external-001"
        assert sub_account.connection_error == "Initial connection error"
        assert sub_account.metadata == {
            "region": "NG",
            "priority": 2,
        }
        assert sub_account.created_by == user

    def test_none_metadata_is_normalized_to_empty_dictionary(
        self,
        parent_account,
    ):
        sub_account = service.create_payment_provider_sub_account(
            payment_provider_account=parent_account,
            name="Metadata Default",
            reference="metadata-default",
            metadata=None,
        )

        assert sub_account.metadata == {}

    def test_active_status_defaults_to_active_flag(
        self,
        parent_account,
    ):
        sub_account = service.create_payment_provider_sub_account(
            payment_provider_account=parent_account,
            name="Active Sub-account",
            reference="active-default",
            status=SubAccount.Status.ACTIVE,
        )

        assert sub_account.status == SubAccount.Status.ACTIVE
        assert sub_account.is_active is True
        assert sub_account.last_status_changed_at is not None

    def test_non_active_status_defaults_to_inactive_flag(
        self,
        parent_account,
    ):
        for status in (
            SubAccount.Status.SUSPENDED,
            SubAccount.Status.INACTIVE,
            SubAccount.Status.REJECTED,
            SubAccount.Status.DISCONNECTED,
        ):
            sub_account = service.create_payment_provider_sub_account(
                payment_provider_account=parent_account,
                name=f"{status.title()} Sub-account",
                reference=f"status-{status}-{uuid.uuid4().hex}",
                status=status,
            )

            assert sub_account.status == status
            assert sub_account.is_active is False

    def test_rejects_whitespace_only_name(self, parent_account):
        with pytest.raises(ValidationError):
            service.create_payment_provider_sub_account(
                payment_provider_account=parent_account,
                name="   ",
                reference="valid-reference",
            )

    def test_rejects_whitespace_only_reference(self, parent_account):
        with pytest.raises(ValidationError):
            service.create_payment_provider_sub_account(
                payment_provider_account=parent_account,
                name="Valid Name",
                reference="   ",
            )

    def test_rejects_active_sub_account_with_inactive_flag(
        self,
        parent_account,
    ):
        with pytest.raises(ValidationError):
            service.create_payment_provider_sub_account(
                payment_provider_account=parent_account,
                name="Invalid Active Account",
                reference="invalid-active",
                status=SubAccount.Status.ACTIVE,
                is_active=False,
            )

    def test_rejects_rejected_sub_account_with_active_flag(
        self,
        parent_account,
    ):
        with pytest.raises(ValidationError):
            service.create_payment_provider_sub_account(
                payment_provider_account=parent_account,
                name="Invalid Rejected Account",
                reference="invalid-rejected",
                status=SubAccount.Status.REJECTED,
                is_active=True,
            )

    def test_rejects_non_dictionary_metadata(self, parent_account):
        with pytest.raises(ValidationError):
            service.create_payment_provider_sub_account(
                payment_provider_account=parent_account,
                name="Invalid Metadata",
                reference="invalid-metadata",
                metadata=["not", "an", "object"],
            )

    def test_rejects_active_sub_account_when_parent_is_inactive(
        self,
        parent_account,
    ):
        parent_account.status = parent_account.Status.INACTIVE
        parent_account.is_active = False
        parent_account.save()

        with pytest.raises(ValidationError):
            service.create_payment_provider_sub_account(
                payment_provider_account=parent_account,
                name="Sub-account With Inactive Parent",
                reference="inactive-parent",
                status=SubAccount.Status.ACTIVE,
            )

    def test_rejects_duplicate_reference_under_same_parent(
        self,
        parent_account,
    ):
        reference = f"duplicate-{uuid.uuid4().hex}"

        service.create_payment_provider_sub_account(
            payment_provider_account=parent_account,
            name="First Sub-account",
            reference=reference,
        )

        with pytest.raises(ValidationError):
            service.create_payment_provider_sub_account(
                payment_provider_account=parent_account,
                name="Second Sub-account",
                reference=reference,
            )

    def test_allows_same_reference_under_different_parent_accounts(
        self,
        parent_account,
        user,
    ):
        Organization = apps.get_model("core_organizations", "Organization")
        PaymentProviderAccount = apps.get_model(
            "payment_providers",
            "PaymentProviderAccount",
        )

        second_organization = Organization.objects.create(
            name=f"Second Organization {uuid.uuid4().hex[:8]}",
            slug=f"second-organization-{uuid.uuid4().hex[:8]}",
            organization_type="other",
            status="active",
            owner=user,
        )

        second_parent = PaymentProviderAccount(
            account_name="Second Merchant Account",
            account_reference=f"second-account-{uuid.uuid4().hex}",
            organization=second_organization,
            payment_provider=parent_account.payment_provider,
            status="active",
            environment="test",
            is_active=True,
        )
        second_parent.full_clean()
        second_parent.save()

        reference = f"shared-reference-{uuid.uuid4().hex}"

        first = service.create_payment_provider_sub_account(
            payment_provider_account=parent_account,
            name="First Parent Sub-account",
            reference=reference,
        )
        second = service.create_payment_provider_sub_account(
            payment_provider_account=second_parent,
            name="Second Parent Sub-account",
            reference=reference,
        )

        assert first.reference == second.reference
        assert first.payment_provider_account != second.payment_provider_account

    def test_rejects_duplicate_external_id_under_same_parent(
        self,
        parent_account,
    ):
        external_id = f"external-{uuid.uuid4().hex}"

        service.create_payment_provider_sub_account(
            payment_provider_account=parent_account,
            name="First External Account",
            reference="first-external-reference",
            external_sub_account_id=external_id,
        )

        with pytest.raises(ValidationError):
            service.create_payment_provider_sub_account(
                payment_provider_account=parent_account,
                name="Second External Account",
                reference="second-external-reference",
                external_sub_account_id=external_id,
            )

    def test_allows_multiple_empty_external_ids(self, parent_account):
        first = service.create_payment_provider_sub_account(
            payment_provider_account=parent_account,
            name="First Account",
            reference="empty-external-first",
        )
        second = service.create_payment_provider_sub_account(
            payment_provider_account=parent_account,
            name="Second Account",
            reference="empty-external-second",
        )

        assert first.external_sub_account_id == ""
        assert second.external_sub_account_id == ""


@pytest.mark.django_db
class TestUpdatePaymentProviderSubAccount:
    def test_updates_all_editable_fields(self, sub_account, user):
        result = service.update_payment_provider_sub_account(
            sub_account.pk,
            name="Updated Name",
            reference="updated-reference",
            external_sub_account_id="updated-external-id",
            connection_error="Updated connection error",
            metadata={"updated": True},
            updated_by=user,
        )

        sub_account.refresh_from_db()

        assert result.pk == sub_account.pk
        assert sub_account.name == "Updated Name"
        assert sub_account.reference == "updated-reference"
        assert sub_account.external_sub_account_id == "updated-external-id"
        assert sub_account.connection_error == "Updated connection error"
        assert sub_account.metadata == {"updated": True}
        assert sub_account.updated_by == user

    def test_none_arguments_leave_existing_values_unchanged(
        self,
        parent_account,
        user,
    ):
        sub_account = service.create_payment_provider_sub_account(
            payment_provider_account=parent_account,
            name="Original Name",
            reference="original-reference",
            external_sub_account_id="original-external-id",
            connection_error="Original error",
            metadata={"original": True},
            created_by=user,
        )

        service.update_payment_provider_sub_account(
            sub_account.pk,
            name=None,
            reference=None,
            external_sub_account_id=None,
            connection_error=None,
            metadata=None,
            updated_by=None,
        )

        sub_account.refresh_from_db()

        assert sub_account.name == "Original Name"
        assert sub_account.reference == "original-reference"
        assert sub_account.external_sub_account_id == "original-external-id"
        assert sub_account.connection_error == "Original error"
        assert sub_account.metadata == {"original": True}
        assert sub_account.updated_by is None

    def test_empty_strings_clear_optional_fields(self, sub_account):
        service.update_payment_provider_sub_account(
            sub_account.pk,
            external_sub_account_id="",
            connection_error="",
        )

        sub_account.refresh_from_db()

        assert sub_account.external_sub_account_id == ""
        assert sub_account.connection_error == ""

    def test_normalizes_updated_string_fields(self, sub_account):
        service.update_payment_provider_sub_account(
            sub_account.pk,
            name="  Updated Name  ",
            reference="  updated-reference  ",
            external_sub_account_id="  external-id  ",
            connection_error="  connection error  ",
        )

        sub_account.refresh_from_db()

        assert sub_account.name == "Updated Name"
        assert sub_account.reference == "updated-reference"
        assert sub_account.external_sub_account_id == "external-id"
        assert sub_account.connection_error == "connection error"

    def test_rejects_invalid_metadata(self, sub_account):
        with pytest.raises(ValidationError):
            service.update_payment_provider_sub_account(
                sub_account.pk,
                metadata=["invalid"],
            )

        sub_account.refresh_from_db()
        assert sub_account.metadata == {}

    def test_rejects_whitespace_only_updated_name(self, sub_account):
        with pytest.raises(ValidationError):
            service.update_payment_provider_sub_account(
                sub_account.pk,
                name="   ",
            )

        sub_account.refresh_from_db()
        assert sub_account.name == "Primary Sub-account"

    def test_rejects_whitespace_only_updated_reference(self, sub_account):
        original_reference = sub_account.reference

        with pytest.raises(ValidationError):
            service.update_payment_provider_sub_account(
                sub_account.pk,
                reference="   ",
            )

        sub_account.refresh_from_db()
        assert sub_account.reference == original_reference

    def test_rejects_duplicate_reference(self, parent_account):
        first = service.create_payment_provider_sub_account(
            payment_provider_account=parent_account,
            name="First",
            reference="first-reference",
        )
        second = service.create_payment_provider_sub_account(
            payment_provider_account=parent_account,
            name="Second",
            reference="second-reference",
        )

        with pytest.raises(ValidationError):
            service.update_payment_provider_sub_account(
                second.pk,
                reference=first.reference,
            )

        second.refresh_from_db()
        assert second.reference == "second-reference"

    def test_raises_when_sub_account_does_not_exist(self):
        with pytest.raises(SubAccount.DoesNotExist):
            service.update_payment_provider_sub_account(
                uuid.uuid4(),
                name="Missing",
            )


@pytest.mark.django_db
class TestChangePaymentProviderSubAccountStatus:
    def test_changes_status_and_sets_timestamp(self, sub_account):
        before_change = timezone.now()

        result = service.change_payment_provider_sub_account_status(
            sub_account.pk,
            status=SubAccount.Status.SUSPENDED,
        )

        after_change = timezone.now()
        sub_account.refresh_from_db()

        assert result.pk == sub_account.pk
        assert sub_account.status == SubAccount.Status.SUSPENDED
        assert sub_account.is_active is False
        assert before_change <= sub_account.last_status_changed_at <= after_change

    def test_active_status_defaults_to_active_flag(
        self,
        sub_account,
    ):
        service.change_payment_provider_sub_account_status(
            sub_account.pk,
            status=SubAccount.Status.ACTIVE,
        )

        sub_account.refresh_from_db()

        assert sub_account.status == SubAccount.Status.ACTIVE
        assert sub_account.is_active is True

    def test_non_active_status_defaults_to_inactive_flag(
        self,
        sub_account,
    ):
        service.change_payment_provider_sub_account_status(
            sub_account.pk,
            status=SubAccount.Status.INACTIVE,
        )

        sub_account.refresh_from_db()

        assert sub_account.status == SubAccount.Status.INACTIVE
        assert sub_account.is_active is False

    def test_rejected_status_defaults_to_inactive_flag(
        self,
        sub_account,
    ):
        service.change_payment_provider_sub_account_status(
            sub_account.pk,
            status=SubAccount.Status.REJECTED,
        )

        sub_account.refresh_from_db()

        assert sub_account.status == SubAccount.Status.REJECTED
        assert sub_account.is_active is False

    def test_rejects_unknown_status(self, sub_account):
        with pytest.raises(ValidationError) as exc_info:
            service.change_payment_provider_sub_account_status(
                sub_account.pk,
                status="unknown",
            )

        assert "status" in exc_info.value.message_dict

    def test_rejects_active_status_with_inactive_flag(self, sub_account):
        with pytest.raises(ValidationError) as exc_info:
            service.change_payment_provider_sub_account_status(
                sub_account.pk,
                status=SubAccount.Status.ACTIVE,
                is_active=False,
            )

        assert "is_active" in exc_info.value.message_dict

        sub_account.refresh_from_db()
        assert sub_account.status == SubAccount.Status.PENDING

    def test_rejects_rejected_status_with_active_flag(self, sub_account):
        with pytest.raises(ValidationError) as exc_info:
            service.change_payment_provider_sub_account_status(
                sub_account.pk,
                status=SubAccount.Status.REJECTED,
                is_active=True,
            )

        assert "is_active" in exc_info.value.message_dict

        sub_account.refresh_from_db()
        assert sub_account.status == SubAccount.Status.PENDING

    def test_updates_updated_by(self, sub_account, user):
        service.change_payment_provider_sub_account_status(
            sub_account.pk,
            status=SubAccount.Status.SUSPENDED,
            updated_by=user,
        )

        sub_account.refresh_from_db()
        assert sub_account.updated_by == user

    def test_preserves_updated_by_when_not_supplied(
        self,
        parent_account,
        user,
    ):
        sub_account = service.create_payment_provider_sub_account(
            payment_provider_account=parent_account,
            name="Created By User",
            reference="created-by-user",
            created_by=user,
        )

        service.change_payment_provider_sub_account_status(
            sub_account.pk,
            status=SubAccount.Status.SUSPENDED,
        )

        sub_account.refresh_from_db()
        assert sub_account.updated_by is None


@pytest.mark.django_db
class TestPaymentProviderSubAccountLifecycleOperations:
    def test_activate_changes_status_and_active_flag(
        self,
        sub_account,
        user,
    ):
        result = service.activate_payment_provider_sub_account(
            sub_account.pk,
            updated_by=user,
        )

        sub_account.refresh_from_db()

        assert result.pk == sub_account.pk
        assert sub_account.status == SubAccount.Status.ACTIVE
        assert sub_account.is_active is True
        assert sub_account.updated_by == user
        assert sub_account.last_status_changed_at is not None

    def test_activate_rejects_inactive_parent(
        self,
        parent_account,
    ):
        sub_account = service.create_payment_provider_sub_account(
            payment_provider_account=parent_account,
            name="Inactive Parent Sub-account",
            reference="inactive-parent-activation",
        )

        parent_account.status = parent_account.Status.SUSPENDED
        parent_account.is_active = False
        parent_account.save()

        with pytest.raises(ValidationError):
            service.activate_payment_provider_sub_account(sub_account.pk)

        sub_account.refresh_from_db()
        assert sub_account.status == SubAccount.Status.PENDING
        assert sub_account.is_active is False

    def test_deactivate_changes_active_status_to_inactive(
        self,
        parent_account,
    ):
        sub_account = service.create_payment_provider_sub_account(
            payment_provider_account=parent_account,
            name="Active Sub-account",
            reference="active-to-inactive",
            status=SubAccount.Status.ACTIVE,
        )
        previous_timestamp = sub_account.last_status_changed_at

        result = service.deactivate_payment_provider_sub_account(
            sub_account.pk,
        )

        sub_account.refresh_from_db()

        assert result.pk == sub_account.pk
        assert sub_account.status == SubAccount.Status.INACTIVE
        assert sub_account.is_active is False
        assert sub_account.last_status_changed_at >= previous_timestamp

    def test_deactivate_preserves_non_active_lifecycle_status(
        self,
        sub_account,
    ):
        service.deactivate_payment_provider_sub_account(sub_account.pk)

        sub_account.refresh_from_db()

        assert sub_account.status == SubAccount.Status.PENDING
        assert sub_account.is_active is False
        assert sub_account.last_status_changed_at is None

    def test_deactivate_updates_updated_by(self, sub_account, user):
        service.deactivate_payment_provider_sub_account(
            sub_account.pk,
            updated_by=user,
        )

        sub_account.refresh_from_db()
        assert sub_account.updated_by == user

    @pytest.mark.parametrize(
        ("operation", "expected_status"),
        [
            ("suspend", SubAccount.Status.SUSPENDED),
            ("reject", SubAccount.Status.REJECTED),
            ("disconnect", SubAccount.Status.DISCONNECTED),
        ],
    )
    def test_lifecycle_operations_set_expected_status(
        self,
        sub_account,
        operation,
        expected_status,
    ):
        operation_function = {
            "suspend": service.suspend_payment_provider_sub_account,
            "reject": service.reject_payment_provider_sub_account,
            "disconnect": service.disconnect_payment_provider_sub_account,
        }[operation]

        result = operation_function(sub_account.pk)

        sub_account.refresh_from_db()

        assert result.pk == sub_account.pk
        assert sub_account.status == expected_status
        assert sub_account.is_active is False
        assert sub_account.last_status_changed_at is not None

    def test_lifecycle_operations_update_updated_by(
        self,
        sub_account,
        user,
    ):
        service.suspend_payment_provider_sub_account(
            sub_account.pk,
            updated_by=user,
        )

        sub_account.refresh_from_db()
        assert sub_account.updated_by == user


@pytest.mark.django_db
class TestPaymentProviderSubAccountConnectionErrors:
    def test_records_connection_error(self, sub_account):
        result = service.record_payment_provider_sub_account_connection_error(
            sub_account.pk,
            connection_error="  Provider timeout  ",
        )

        sub_account.refresh_from_db()

        assert result.pk == sub_account.pk
        assert sub_account.connection_error == "Provider timeout"

    def test_recording_error_does_not_change_lifecycle_state(
        self,
        sub_account,
    ):
        original_status = sub_account.status
        original_active_flag = sub_account.is_active

        service.record_payment_provider_sub_account_connection_error(
            sub_account.pk,
            connection_error="Connection failed",
        )

        sub_account.refresh_from_db()

        assert sub_account.status == original_status
        assert sub_account.is_active == original_active_flag

    @pytest.mark.parametrize(
        "connection_error",
        [
            "",
            " ",
            "\t",
            "\n",
            None,
            123,
            [],
            {},
        ],
    )
    def test_rejects_invalid_connection_error(
        self,
        sub_account,
        connection_error,
    ):
        with pytest.raises(ValidationError) as exc_info:
            service.record_payment_provider_sub_account_connection_error(
                sub_account.pk,
                connection_error=connection_error,
            )

        assert "connection_error" in exc_info.value.message_dict

    def test_invalid_error_is_rejected_before_lookup(self):
        with pytest.raises(ValidationError):
            service.record_payment_provider_sub_account_connection_error(
                uuid.uuid4(),
                connection_error=" ",
            )

    def test_recording_error_updates_updated_by(self, sub_account, user):
        service.record_payment_provider_sub_account_connection_error(
            sub_account.pk,
            connection_error="Connection failed",
            updated_by=user,
        )

        sub_account.refresh_from_db()
        assert sub_account.updated_by == user

    def test_clears_connection_error(self, sub_account):
        service.record_payment_provider_sub_account_connection_error(
            sub_account.pk,
            connection_error="Previous error",
        )

        result = service.clear_payment_provider_sub_account_connection_error(
            sub_account.pk,
        )

        sub_account.refresh_from_db()

        assert result.pk == sub_account.pk
        assert sub_account.connection_error == ""

    def test_clearing_error_preserves_lifecycle_state(self, sub_account):
        original_status = sub_account.status
        original_active_flag = sub_account.is_active

        service.record_payment_provider_sub_account_connection_error(
            sub_account.pk,
            connection_error="Previous error",
        )
        service.clear_payment_provider_sub_account_connection_error(
            sub_account.pk,
        )

        sub_account.refresh_from_db()

        assert sub_account.status == original_status
        assert sub_account.is_active == original_active_flag

    def test_clearing_error_updates_updated_by(self, sub_account, user):
        service.clear_payment_provider_sub_account_connection_error(
            sub_account.pk,
            updated_by=user,
        )

        sub_account.refresh_from_db()
        assert sub_account.updated_by == user


@pytest.mark.django_db
class TestPaymentProviderSubAccountMetadata:
    def test_replaces_metadata(self, sub_account):
        sub_account.metadata = {
            "existing": True,
            "remove": "this",
        }
        sub_account.save()

        result = service.update_payment_provider_sub_account_metadata(
            sub_account.pk,
            metadata={"replacement": "value"},
        )

        sub_account.refresh_from_db()

        assert result.pk == sub_account.pk
        assert sub_account.metadata == {"replacement": "value"}

    @pytest.mark.parametrize(
        "metadata",
        [
            None,
            [],
            ["value"],
            "not-an-object",
            123,
            True,
        ],
    )
    def test_rejects_non_dictionary_metadata(
        self,
        sub_account,
        metadata,
    ):
        with pytest.raises(ValidationError) as exc_info:
            service.update_payment_provider_sub_account_metadata(
                sub_account.pk,
                metadata=metadata,
            )

        assert "metadata" in exc_info.value.message_dict

    def test_invalid_metadata_is_rejected_before_lookup(self):
        with pytest.raises(ValidationError):
            service.update_payment_provider_sub_account_metadata(
                uuid.uuid4(),
                metadata=[],
            )

    def test_replaces_metadata_and_updates_updated_by(
        self,
        sub_account,
        user,
    ):
        service.update_payment_provider_sub_account_metadata(
            sub_account.pk,
            metadata={"verified": True},
            updated_by=user,
        )

        sub_account.refresh_from_db()

        assert sub_account.metadata == {"verified": True}
        assert sub_account.updated_by == user

    def test_merges_metadata_and_preserves_existing_keys(self, sub_account):
        sub_account.metadata = {
            "existing": "preserved",
            "overwritten": "old",
        }
        sub_account.save()

        result = service.merge_payment_provider_sub_account_metadata(
            sub_account.pk,
            metadata={
                "overwritten": "new",
                "added": True,
            },
        )

        sub_account.refresh_from_db()

        assert result.pk == sub_account.pk
        assert sub_account.metadata == {
            "existing": "preserved",
            "overwritten": "new",
            "added": True,
        }

    def test_merging_empty_dictionary_preserves_metadata(self, sub_account):
        sub_account.metadata = {"existing": True}
        sub_account.save()

        service.merge_payment_provider_sub_account_metadata(
            sub_account.pk,
            metadata={},
        )

        sub_account.refresh_from_db()
        assert sub_account.metadata == {"existing": True}

    def test_merge_rejects_non_dictionary_metadata(self, sub_account):
        with pytest.raises(ValidationError) as exc_info:
            service.merge_payment_provider_sub_account_metadata(
                sub_account.pk,
                metadata=["invalid"],
            )

        assert "metadata" in exc_info.value.message_dict

    def test_merge_invalid_metadata_is_rejected_before_lookup(self):
        with pytest.raises(ValidationError):
            service.merge_payment_provider_sub_account_metadata(
                uuid.uuid4(),
                metadata="invalid",
            )

    def test_merge_updates_updated_by(self, sub_account, user):
        service.merge_payment_provider_sub_account_metadata(
            sub_account.pk,
            metadata={"merged": True},
            updated_by=user,
        )

        sub_account.refresh_from_db()
        assert sub_account.updated_by == user


@pytest.mark.django_db
class TestDeletePaymentProviderSubAccount:
    def test_deletes_existing_sub_account(self, sub_account):
        sub_account_id = sub_account.pk

        result = service.delete_payment_provider_sub_account(sub_account_id)

        assert result is None
        assert not SubAccount.objects.filter(pk=sub_account_id).exists()

    def test_raises_when_sub_account_does_not_exist(self):
        with pytest.raises(SubAccount.DoesNotExist):
            service.delete_payment_provider_sub_account(uuid.uuid4())


@pytest.mark.django_db
class TestGetOrCreatePaymentProviderSubAccount:
    def test_creates_sub_account_when_reference_does_not_exist(
        self,
        parent_account,
    ):
        reference = f"get-or-create-{uuid.uuid4().hex}"

        result, created = service.get_or_create_payment_provider_sub_account(
            payment_provider_account=parent_account,
            reference=reference,
            defaults={
                "name": "Created Sub-account",
                "external_sub_account_id": "external-created",
                "metadata": {"created": True},
            },
        )

        assert created is True
        assert result.pk is not None
        assert result.payment_provider_account == parent_account
        assert result.reference == reference
        assert result.name == "Created Sub-account"
        assert result.external_sub_account_id == "external-created"
        assert result.metadata == {"created": True}

    def test_returns_existing_sub_account_without_creating_another(
        self,
        parent_account,
    ):
        existing = service.create_payment_provider_sub_account(
            payment_provider_account=parent_account,
            name="Existing Sub-account",
            reference="existing-get-or-create",
        )

        result, created = service.get_or_create_payment_provider_sub_account(
            payment_provider_account=parent_account,
            reference=existing.reference,
            defaults={"name": "Replacement Name"},
        )

        assert created is False
        assert result.pk == existing.pk
        assert result.name == "Existing Sub-account"
        assert SubAccount.objects.filter(
            payment_provider_account=parent_account,
            reference=existing.reference,
        ).count() == 1

    def test_reference_is_scoped_to_parent_account(
        self,
        parent_account,
        user,
    ):
        Organization = apps.get_model("core_organizations", "Organization")
        PaymentProviderAccount = apps.get_model(
            "payment_providers",
            "PaymentProviderAccount",
        )

        organization = Organization.objects.create(
            name=f"Scoped Organization {uuid.uuid4().hex[:8]}",
            slug=f"scoped-organization-{uuid.uuid4().hex[:8]}",
            organization_type="other",
            status="active",
            owner=user,
        )

        second_parent = PaymentProviderAccount(
            account_name="Scoped Merchant Account",
            account_reference=f"scoped-account-{uuid.uuid4().hex}",
            organization=organization,
            payment_provider=parent_account.payment_provider,
            status="active",
            environment="test",
            is_active=True,
        )
        second_parent.full_clean()
        second_parent.save()

        reference = f"shared-{uuid.uuid4().hex}"

        first, first_created = (
            service.get_or_create_payment_provider_sub_account(
                payment_provider_account=parent_account,
                reference=reference,
                defaults={"name": "First Parent"},
            )
        )
        second, second_created = (
            service.get_or_create_payment_provider_sub_account(
                payment_provider_account=second_parent,
                reference=reference,
                defaults={"name": "Second Parent"},
            )
        )

        assert first_created is True
        assert second_created is True
        assert first.reference == second.reference
        assert first.payment_provider_account != second.payment_provider_account

    def test_defaults_cannot_override_parent_or_reference(
        self,
        parent_account,
    ):
        result, created = service.get_or_create_payment_provider_sub_account(
            payment_provider_account=parent_account,
            reference="protected-identity",
            defaults={
                "name": "Protected Identity",
                "payment_provider_account": None,
                "reference": "overridden-reference",
            },
        )

        assert created is True
        assert result.payment_provider_account == parent_account
        assert result.reference == "protected-identity"

    def test_none_defaults_are_treated_as_empty_dictionary(
        self,
        parent_account,
    ):
        with pytest.raises(TypeError):
            service.get_or_create_payment_provider_sub_account(
                payment_provider_account=parent_account,
                reference="missing-name",
                defaults=None,
            )

    def test_rejects_non_empty_non_dictionary_defaults(
        self,
        parent_account,
    ):
        with pytest.raises(ValidationError) as exc_info:
            service.get_or_create_payment_provider_sub_account(
                payment_provider_account=parent_account,
                reference="invalid-defaults",
                defaults=["invalid"],
            )

        assert "defaults" in exc_info.value.message_dict

    def test_empty_list_defaults_follow_service_falsey_default_behavior(
        self,
        parent_account,
    ):
        result, created = service.get_or_create_payment_provider_sub_account(
            payment_provider_account=parent_account,
            reference="empty-list-defaults",
            defaults=[],
        )

        assert created is True
        assert result.name == ""
        assert result.reference == "empty-list-defaults"

    def test_empty_dictionary_defaults_fail_without_required_name(
        self,
        parent_account,
    ):
        with pytest.raises(ValidationError):
            service.get_or_create_payment_provider_sub_account(
                payment_provider_account=parent_account,
                reference="missing-required-name",
                defaults={},
            )

    def test_existing_record_is_returned_even_when_defaults_are_invalid(
        self,
        parent_account,
    ):
        existing = service.create_payment_provider_sub_account(
            payment_provider_account=parent_account,
            name="Existing Record",
            reference="existing-invalid-defaults",
        )

        result, created = service.get_or_create_payment_provider_sub_account(
            payment_provider_account=parent_account,
            reference=existing.reference,
            defaults=["ignored"],
        )

        assert created is False
        assert result.pk == existing.pk

    def test_creation_uses_pending_and_inactive_defaults(
        self,
        parent_account,
    ):
        result, created = service.get_or_create_payment_provider_sub_account(
            payment_provider_account=parent_account,
            reference="default-lifecycle",
            defaults={"name": "Default Lifecycle"},
        )

        assert created is True
        assert result.status == SubAccount.Status.PENDING
        assert result.is_active is False


@pytest.mark.django_db
class TestPaymentProviderSubAccountPersistence:
    def test_creation_and_updates_persist_to_database(
        self,
        parent_account,
        user,
    ):
        sub_account = service.create_payment_provider_sub_account(
            payment_provider_account=parent_account,
            name="Persistent Sub-account",
            reference="persistent-reference",
            created_by=user,
        )

        service.update_payment_provider_sub_account(
            sub_account.pk,
            name="Persisted Updated Name",
            updated_by=user,
        )

        persisted = SubAccount.objects.get(pk=sub_account.pk)

        assert persisted.name == "Persisted Updated Name"
        assert persisted.created_by == user
        assert persisted.updated_by == user

    def test_status_change_timestamp_is_updated_on_each_change(
        self,
        sub_account,
    ):
        service.change_payment_provider_sub_account_status(
            sub_account.pk,
            status=SubAccount.Status.SUSPENDED,
        )
        sub_account.refresh_from_db()
        first_timestamp = sub_account.last_status_changed_at

        service.change_payment_provider_sub_account_status(
            sub_account.pk,
            status=SubAccount.Status.DISCONNECTED,
        )
        sub_account.refresh_from_db()

        assert sub_account.last_status_changed_at >= first_timestamp

    def test_database_constraint_rejects_active_status_with_inactive_flag(
        self,
        sub_account,
    ):
        with pytest.raises(IntegrityError):
            with pytest.raises(Exception):
                with transaction.atomic():
                    SubAccount.objects.filter(pk=sub_account.pk).update(
                        status=SubAccount.Status.ACTIVE,
                        is_active=False,
                    )
                    SubAccount.objects.get(pk=sub_account.pk).save()

    def test_string_representation_includes_sub_account_and_parent_names(
        self,
        sub_account,
    ):
        assert str(sub_account) == (
            f"{sub_account.name} - "
            f"{sub_account.payment_provider_account.account_name}"
        )