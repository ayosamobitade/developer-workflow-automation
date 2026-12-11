import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_accounts.payment_provider_merchant_account import (
    PaymentProviderMerchantAccount,
)
from core.finance.payment_providers.services.provider_accounts import (
    payment_provider_merchant_account_service as service,
)
from tests.factories.payment_provider_merchant_account_factory import (
    PaymentProviderMerchantAccountFactory,
)
from tests.factories.payment_provider_account_factory import (
    PaymentProviderAccountFactory,
)


MerchantAccount = PaymentProviderMerchantAccount


def make_merchant(**overrides):
    return PaymentProviderMerchantAccountFactory.create(**overrides)


def make_parent_account(**overrides):
    return PaymentProviderAccountFactory.create(**overrides)


def activate_parent_account(account):
    account.status = account.Status.ACTIVE
    account.is_active = True
    account.save()
    return account


@pytest.mark.django_db
class TestCreatePaymentProviderMerchantAccount:
    def test_creates_merchant_with_required_fields(self):
        parent = make_parent_account()

        merchant = service.create_payment_provider_merchant_account(
            payment_provider_account=parent,
            name="  Acme Limited  ",
            reference="  ACME-001  ",
        )

        assert merchant.pk is not None
        assert merchant.payment_provider_account == parent
        assert merchant.name == "Acme Limited"
        assert merchant.reference == "ACME-001"
        assert merchant.status == MerchantAccount.Status.PENDING
        assert merchant.is_active is False
        assert merchant.metadata == {}
        assert merchant.registered_address == {}

    def test_creates_merchant_with_supplied_details(self):
        parent = make_parent_account()
        address = {
            "street": "12 Broad Street",
            "city": "Lagos",
            "country": "NG",
        }
        metadata = {"industry": "retail", "merchant_code": "ACME"}

        merchant = service.create_payment_provider_merchant_account(
            payment_provider_account=parent,
            name="Acme Limited",
            reference="ACME-002",
            display_name="Acme",
            external_merchant_id="provider-acme-002",
            merchant_type=MerchantAccount.MerchantType.COMPANY,
            registration_number="RC123456",
            tax_identification_number="TIN123456",
            registered_country="ng",
            registered_address=address,
            contact_name="Jane Doe",
            contact_email="jane@example.com",
            contact_phone="+2348000000000",
            website_url="https://example.com",
            connection_error="",
            metadata=metadata,
        )

        assert merchant.display_name == "Acme"
        assert merchant.external_merchant_id == "provider-acme-002"
        assert merchant.merchant_type == MerchantAccount.MerchantType.COMPANY
        assert merchant.registration_number == "RC123456"
        assert merchant.tax_identification_number == "TIN123456"
        assert merchant.registered_country == "NG"
        assert merchant.registered_address == address
        assert merchant.contact_name == "Jane Doe"
        assert merchant.contact_email == "jane@example.com"
        assert merchant.contact_phone == "+2348000000000"
        assert merchant.website_url == "https://example.com"
        assert merchant.metadata == metadata

    def test_normalizes_optional_text_fields(self):
        parent = make_parent_account()

        merchant = service.create_payment_provider_merchant_account(
            payment_provider_account=parent,
            name="  Acme Limited  ",
            reference="  ACME-003  ",
            display_name="  Acme  ",
            external_merchant_id="  external-003  ",
            registration_number="  RC003  ",
            tax_identification_number="  TIN003  ",
            registered_country=" ng ",
            contact_name="  Jane Doe  ",
            contact_email="  jane@example.com  ",
            contact_phone="  +2348000000000  ",
            website_url="  https://example.com  ",
            connection_error="  Connection failed  ",
        )

        assert merchant.name == "Acme Limited"
        assert merchant.reference == "ACME-003"
        assert merchant.display_name == "Acme"
        assert merchant.external_merchant_id == "external-003"
        assert merchant.registration_number == "RC003"
        assert merchant.tax_identification_number == "TIN003"
        assert merchant.registered_country == "NG"
        assert merchant.contact_name == "Jane Doe"
        assert merchant.contact_email == "jane@example.com"
        assert merchant.contact_phone == "+2348000000000"
        assert merchant.website_url == "https://example.com"
        assert merchant.connection_error == "Connection failed"

    @pytest.mark.parametrize(
        "status",
        [
            MerchantAccount.Status.PENDING,
            MerchantAccount.Status.UNDER_REVIEW,
            MerchantAccount.Status.VERIFIED,
            MerchantAccount.Status.SUSPENDED,
            MerchantAccount.Status.INACTIVE,
            MerchantAccount.Status.REJECTED,
            MerchantAccount.Status.DISCONNECTED,
        ],
    )
    def test_creates_merchant_in_supported_non_active_status(self, status):
        parent = make_parent_account()

        merchant = service.create_payment_provider_merchant_account(
            payment_provider_account=parent,
            name=f"Merchant {status}",
            reference=f"REF-{status}",
            status=status,
        )

        assert merchant.status == status
        assert merchant.is_active is False

        if status == MerchantAccount.Status.VERIFIED:
            assert merchant.verified_at is not None
        else:
            assert merchant.verified_at is None

    def test_rejects_active_status_at_creation(self):
        parent = make_parent_account()

        with pytest.raises(ValidationError, match="verified before activation"):
            service.create_payment_provider_merchant_account(
                payment_provider_account=parent,
                name="Acme Limited",
                reference="ACME-ACTIVE",
                status=MerchantAccount.Status.ACTIVE,
            )

    def test_rejects_active_flag_at_creation(self):
        parent = make_parent_account()

        with pytest.raises(ValidationError, match="verified before activation"):
            service.create_payment_provider_merchant_account(
                payment_provider_account=parent,
                name="Acme Limited",
                reference="ACME-ACTIVE-FLAG",
                is_active=True,
            )

    def test_rejects_invalid_status(self):
        parent = make_parent_account()

        with pytest.raises(ValidationError):
            service.create_payment_provider_merchant_account(
                payment_provider_account=parent,
                name="Acme Limited",
                reference="ACME-INVALID-STATUS",
                status="unknown",
            )

    def test_rejects_invalid_merchant_type(self):
        parent = make_parent_account()

        with pytest.raises(ValidationError):
            service.create_payment_provider_merchant_account(
                payment_provider_account=parent,
                name="Acme Limited",
                reference="ACME-INVALID-TYPE",
                merchant_type="unknown",
            )

    @pytest.mark.parametrize("metadata", ["invalid", [], 12, True])
    def test_rejects_non_object_metadata(self, metadata):
        parent = make_parent_account()

        with pytest.raises(ValidationError):
            service.create_payment_provider_merchant_account(
                payment_provider_account=parent,
                name="Acme Limited",
                reference=f"ACME-METADATA-{str(metadata)}",
                metadata=metadata,
            )

    @pytest.mark.parametrize("address", ["invalid", [], 12, True])
    def test_rejects_non_object_registered_address(self, address):
        parent = make_parent_account()

        with pytest.raises(ValidationError):
            service.create_payment_provider_merchant_account(
                payment_provider_account=parent,
                name="Acme Limited",
                reference=f"ACME-ADDRESS-{str(address)}",
                registered_address=address,
            )

    def test_rejects_invalid_registered_country(self):
        parent = make_parent_account()

        with pytest.raises(ValidationError):
            service.create_payment_provider_merchant_account(
                payment_provider_account=parent,
                name="Acme Limited",
                reference="ACME-COUNTRY",
                registered_country="NGA",
            )

    def test_rejects_duplicate_reference_within_parent_account(self):
        parent = make_parent_account()
        make_merchant(
            payment_provider_account=parent,
            reference="DUPLICATE-REFERENCE",
        )

        with pytest.raises(ValidationError):
            service.create_payment_provider_merchant_account(
                payment_provider_account=parent,
                name="Another Merchant",
                reference="DUPLICATE-REFERENCE",
            )

    def test_rejects_duplicate_external_id_within_parent_account(self):
        parent = make_parent_account()
        make_merchant(
            payment_provider_account=parent,
            external_merchant_id="duplicate-external-id",
        )

        with pytest.raises(ValidationError):
            service.create_payment_provider_merchant_account(
                payment_provider_account=parent,
                name="Another Merchant",
                reference="ANOTHER-REFERENCE",
                external_merchant_id="duplicate-external-id",
            )

    def test_allows_same_reference_under_different_parent_accounts(self):
        first_parent = make_parent_account()
        second_parent = make_parent_account()

        first = service.create_payment_provider_merchant_account(
            payment_provider_account=first_parent,
            name="First Merchant",
            reference="SHARED-REFERENCE",
        )
        second = service.create_payment_provider_merchant_account(
            payment_provider_account=second_parent,
            name="Second Merchant",
            reference="SHARED-REFERENCE",
        )

        assert first.pk != second.pk


@pytest.mark.django_db
class TestUpdatePaymentProviderMerchantAccount:
    def test_updates_merchant_using_instance(self):
        merchant = make_merchant()

        updated = service.update_payment_provider_merchant_account(
            merchant,
            name="  Updated Merchant  ",
            display_name="  Updated Display  ",
            reference="UPDATED-REFERENCE",
            external_merchant_id="updated-external-id",
            registration_number="RC-UPDATED",
            tax_identification_number="TIN-UPDATED",
            registered_country=" gh ",
            contact_name="  Updated Contact  ",
            contact_email="  updated@example.com  ",
            contact_phone="  +233800000000  ",
            website_url="  https://updated.example.com  ",
            connection_error="  Updated connection error  ",
            metadata={"updated": True},
            registered_address={"city": "Accra"},
        )

        assert updated.pk == merchant.pk
        assert updated.name == "Updated Merchant"
        assert updated.display_name == "Updated Display"
        assert updated.reference == "UPDATED-REFERENCE"
        assert updated.external_merchant_id == "updated-external-id"
        assert updated.registration_number == "RC-UPDATED"
        assert updated.tax_identification_number == "TIN-UPDATED"
        assert updated.registered_country == "GH"
        assert updated.contact_name == "Updated Contact"
        assert updated.contact_email == "updated@example.com"
        assert updated.contact_phone == "+233800000000"
        assert updated.website_url == "https://updated.example.com"
        assert updated.connection_error == "Updated connection error"
        assert updated.metadata == {"updated": True}
        assert updated.registered_address == {"city": "Accra"}

    def test_updates_merchant_using_primary_key(self):
        merchant = make_merchant()

        updated = service.update_payment_provider_merchant_account(
            merchant.pk,
            name="Updated By ID",
        )

        assert updated.pk == merchant.pk
        assert updated.name == "Updated By ID"

    def test_none_values_leave_existing_values_unchanged(self):
        merchant = make_merchant(
            name="Original Name",
            display_name="Original Display",
            metadata={"existing": True},
        )

        updated = service.update_payment_provider_merchant_account(
            merchant,
            name=None,
            display_name=None,
            metadata=None,
            registered_address=None,
        )

        assert updated.name == "Original Name"
        assert updated.display_name == "Original Display"
        assert updated.metadata == {"existing": True}

    def test_empty_strings_clear_supported_text_fields(self):
        merchant = make_merchant(
            display_name="Existing Display",
            external_merchant_id="existing-external",
            registration_number="RC-OLD",
            connection_error="Previous error",
        )

        updated = service.update_payment_provider_merchant_account(
            merchant,
            display_name="",
            external_merchant_id="",
            registration_number="",
            connection_error="",
        )

        assert updated.display_name == ""
        assert updated.external_merchant_id == ""
        assert updated.registration_number == ""
        assert updated.connection_error == ""

    def test_empty_json_objects_clear_json_fields(self):
        merchant = make_merchant(
            metadata={"existing": True},
            registered_address={"city": "Lagos"},
        )

        updated = service.update_payment_provider_merchant_account(
            merchant,
            metadata={},
            registered_address={},
        )

        assert updated.metadata == {}
        assert updated.registered_address == {}

    def test_rejects_invalid_merchant_type(self):
        merchant = make_merchant()

        with pytest.raises(ValidationError):
            service.update_payment_provider_merchant_account(
                merchant,
                merchant_type="invalid-type",
            )

    def test_rejects_invalid_status(self):
        merchant = make_merchant()

        with pytest.raises(ValidationError):
            service.update_payment_provider_merchant_account(
                merchant,
                status="invalid-status",
            )

    def test_rejects_non_object_metadata(self):
        merchant = make_merchant()

        with pytest.raises(ValidationError):
            service.update_payment_provider_merchant_account(
                merchant,
                metadata=["not", "an", "object"],
            )

    def test_rejects_non_object_registered_address(self):
        merchant = make_merchant()

        with pytest.raises(ValidationError):
            service.update_payment_provider_merchant_account(
                merchant,
                registered_address="not-an-object",
            )

    def test_rejects_invalid_email(self):
        merchant = make_merchant()

        with pytest.raises(ValidationError):
            service.update_payment_provider_merchant_account(
                merchant,
                contact_email="not-an-email",
            )

    def test_rejects_invalid_website_url(self):
        merchant = make_merchant()

        with pytest.raises(ValidationError):
            service.update_payment_provider_merchant_account(
                merchant,
                website_url="not-a-url",
            )

    def test_rejects_update_scoped_to_wrong_parent_account(self):
        merchant = make_merchant()
        another_parent = make_parent_account()

        with pytest.raises(MerchantAccount.DoesNotExist):
            service.update_payment_provider_merchant_account(
                merchant,
                payment_provider_account=another_parent,
                name="Should Not Be Applied",
            )

        merchant.refresh_from_db()
        assert merchant.name != "Should Not Be Applied"

    def test_rejects_duplicate_reference(self):
        parent = make_parent_account()
        first = make_merchant(
            payment_provider_account=parent,
            reference="REFERENCE-ONE",
        )
        make_merchant(
            payment_provider_account=parent,
            reference="REFERENCE-TWO",
        )

        with pytest.raises(ValidationError):
            service.update_payment_provider_merchant_account(
                first,
                reference="REFERENCE-TWO",
            )

    def test_rejects_duplicate_external_id(self):
        parent = make_parent_account()
        first = make_merchant(
            payment_provider_account=parent,
            external_merchant_id="external-one",
        )
        make_merchant(
            payment_provider_account=parent,
            external_merchant_id="external-two",
        )

        with pytest.raises(ValidationError):
            service.update_payment_provider_merchant_account(
                first,
                external_merchant_id="external-two",
            )


@pytest.mark.django_db
class TestMerchantAccountLifecycle:
    def test_verifies_merchant_without_activating_it(self):
        merchant = make_merchant(status=MerchantAccount.Status.PENDING)
        verification_time = timezone.now()

        verified = service.verify_payment_provider_merchant_account(
            merchant,
            verified_at=verification_time,
        )

        assert verified.status == MerchantAccount.Status.VERIFIED
        assert verified.verified_at == verification_time
        assert verified.is_active is False
        assert verified.last_status_changed_at is not None

    def test_verification_uses_current_time_when_not_supplied(self):
        merchant = make_merchant()

        verified = service.verify_payment_provider_merchant_account(merchant)

        assert verified.status == MerchantAccount.Status.VERIFIED
        assert verified.verified_at is not None
        assert verified.is_active is False

    def test_activates_verified_merchant_with_active_parent(self):
        parent = activate_parent_account(make_parent_account())
        merchant = make_merchant(
            payment_provider_account=parent,
            status=MerchantAccount.Status.VERIFIED,
        )

        activated = service.activate_payment_provider_merchant_account(
            merchant,
        )

        assert activated.status == MerchantAccount.Status.ACTIVE
        assert activated.is_active is True
        assert activated.last_status_changed_at is not None

    def test_activation_accepts_merchant_primary_key(self):
        parent = activate_parent_account(make_parent_account())
        merchant = make_merchant(
            payment_provider_account=parent,
            status=MerchantAccount.Status.VERIFIED,
        )

        activated = service.activate_payment_provider_merchant_account(
            merchant.pk,
        )

        assert activated.pk == merchant.pk
        assert activated.status == MerchantAccount.Status.ACTIVE
        assert activated.is_active is True

    def test_rejects_activation_before_verification(self):
        merchant = make_merchant(status=MerchantAccount.Status.PENDING)

        with pytest.raises(ValidationError, match="Only a verified"):
            service.activate_payment_provider_merchant_account(merchant)

        merchant.refresh_from_db()
        assert merchant.status == MerchantAccount.Status.PENDING
        assert merchant.is_active is False

    def test_rejects_activation_when_parent_account_is_inactive(self):
        parent = make_parent_account()
        merchant = make_merchant(
            payment_provider_account=parent,
            status=MerchantAccount.Status.VERIFIED,
        )

        with pytest.raises(ValidationError):
            service.activate_payment_provider_merchant_account(merchant)

        merchant.refresh_from_db()
        assert merchant.status == MerchantAccount.Status.VERIFIED
        assert merchant.is_active is False

    def test_deactivates_merchant(self):
        merchant = make_merchant(
            status=MerchantAccount.Status.ACTIVE,
            is_active=True,
        )

        deactivated = service.deactivate_payment_provider_merchant_account(
            merchant,
        )

        assert deactivated.status == MerchantAccount.Status.INACTIVE
        assert deactivated.is_active is False
        assert deactivated.last_status_changed_at is not None

    def test_changes_status_and_disables_operational_use(self):
        merchant = make_merchant(
            status=MerchantAccount.Status.PENDING,
        )

        changed = service.change_payment_provider_merchant_account_status(
            merchant,
            status=MerchantAccount.Status.UNDER_REVIEW,
        )

        assert changed.status == MerchantAccount.Status.UNDER_REVIEW
        assert changed.is_active is False
        assert changed.last_status_changed_at is not None

    def test_rejects_invalid_status_change(self):
        merchant = make_merchant()

        with pytest.raises(ValidationError):
            service.change_payment_provider_merchant_account_status(
                merchant,
                status="invalid",
            )

    def test_rejects_activation_through_generic_status_change_before_verification(
        self,
    ):
        merchant = make_merchant(status=MerchantAccount.Status.PENDING)

        with pytest.raises(ValidationError, match="Only a verified"):
            service.change_payment_provider_merchant_account_status(
                merchant,
                status=MerchantAccount.Status.ACTIVE,
            )

    def test_generic_status_change_updates_connection_error(self):
        merchant = make_merchant()

        changed = service.change_payment_provider_merchant_account_status(
            merchant,
            status=MerchantAccount.Status.SUSPENDED,
            connection_error="  Provider suspended connection  ",
        )

        assert changed.status == MerchantAccount.Status.SUSPENDED
        assert changed.connection_error == "Provider suspended connection"

    def test_suspend_operation(self):
        merchant = make_merchant(
            status=MerchantAccount.Status.ACTIVE,
            is_active=True,
        )

        suspended = service.suspend_payment_provider_merchant_account(
            merchant,
            connection_error="Suspended by provider",
        )

        assert suspended.status == MerchantAccount.Status.SUSPENDED
        assert suspended.is_active is False
        assert suspended.connection_error == "Suspended by provider"

    def test_reject_operation(self):
        merchant = make_merchant()

        rejected = service.reject_payment_provider_merchant_account(
            merchant,
            connection_error="Merchant application rejected",
        )

        assert rejected.status == MerchantAccount.Status.REJECTED
        assert rejected.is_active is False
        assert rejected.connection_error == "Merchant application rejected"

    def test_disconnect_operation(self):
        merchant = make_merchant()

        disconnected = service.disconnect_payment_provider_merchant_account(
            merchant,
            connection_error="Provider connection lost",
        )

        assert disconnected.status == MerchantAccount.Status.DISCONNECTED
        assert disconnected.is_active is False
        assert disconnected.connection_error == "Provider connection lost"

    def test_mark_under_review_operation(self):
        merchant = make_merchant()

        reviewed = service.mark_payment_provider_merchant_account_under_review(
            merchant,
        )

        assert reviewed.status == MerchantAccount.Status.UNDER_REVIEW
        assert reviewed.is_active is False

    def test_mark_pending_operation(self):
        merchant = make_merchant(
            status=MerchantAccount.Status.SUSPENDED,
        )

        pending = service.mark_payment_provider_merchant_account_pending(
            merchant,
        )

        assert pending.status == MerchantAccount.Status.PENDING
        assert pending.is_active is False

    def test_mark_inactive_operation(self):
        merchant = make_merchant(
            status=MerchantAccount.Status.ACTIVE,
            is_active=True,
        )

        inactive = service.mark_payment_provider_merchant_account_inactive(
            merchant,
        )

        assert inactive.status == MerchantAccount.Status.INACTIVE
        assert inactive.is_active is False

    def test_status_change_can_be_scoped_to_parent_account(self):
        merchant = make_merchant()
        another_parent = make_parent_account()

        with pytest.raises(MerchantAccount.DoesNotExist):
            service.suspend_payment_provider_merchant_account(
                merchant,
                payment_provider_account=another_parent,
            )

        merchant.refresh_from_db()
        assert merchant.status == MerchantAccount.Status.PENDING


@pytest.mark.django_db
class TestMerchantAccountConnectionOperations:
    def test_records_connection_error(self):
        merchant = make_merchant()

        updated = service.record_payment_provider_merchant_account_connection_error(
            merchant,
            connection_error="  Connection timed out  ",
        )

        assert updated.connection_error == "Connection timed out"

    @pytest.mark.parametrize("connection_error", ["", "   ", None, 12, []])
    def test_rejects_invalid_connection_error(self, connection_error):
        merchant = make_merchant()

        with pytest.raises(ValidationError):
            service.record_payment_provider_merchant_account_connection_error(
                merchant,
                connection_error=connection_error,
            )

    def test_clears_connection_error(self):
        merchant = make_merchant(connection_error="Previous error")

        updated = service.clear_payment_provider_merchant_account_connection_error(
            merchant,
        )

        assert updated.connection_error == ""

    def test_records_successful_connection_without_changing_lifecycle(self):
        merchant = make_merchant(
            status=MerchantAccount.Status.PENDING,
            connection_error="Previous error",
        )

        updated = service.record_payment_provider_merchant_account_connection(
            merchant,
        )

        assert updated.connection_error == ""
        assert updated.status == MerchantAccount.Status.PENDING
        assert updated.is_active is False


@pytest.mark.django_db
class TestMerchantAccountMetadataOperations:
    def test_merges_metadata_by_default(self):
        merchant = make_merchant(
            metadata={
                "existing": True,
                "shared": "old",
            },
        )

        updated = service.update_payment_provider_merchant_account_metadata(
            merchant,
            metadata={
                "new": "value",
                "shared": "updated",
            },
        )

        assert updated.metadata == {
            "existing": True,
            "new": "value",
            "shared": "updated",
        }

    def test_replaces_metadata_when_merge_is_false(self):
        merchant = make_merchant(
            metadata={"existing": True},
        )

        updated = service.update_payment_provider_merchant_account_metadata(
            merchant,
            metadata={"replacement": True},
            merge=False,
        )

        assert updated.metadata == {"replacement": True}

    def test_empty_metadata_clears_existing_metadata(self):
        merchant = make_merchant(metadata={"existing": True})

        updated = service.update_payment_provider_merchant_account_metadata(
            merchant,
            metadata={},
            merge=False,
        )

        assert updated.metadata == {}

    def test_rejects_none_metadata(self):
        merchant = make_merchant()

        with pytest.raises(ValidationError):
            service.update_payment_provider_merchant_account_metadata(
                merchant,
                metadata=None,
            )

    @pytest.mark.parametrize("metadata", ["invalid", [], 10, True])
    def test_rejects_non_object_metadata(self, metadata):
        merchant = make_merchant()

        with pytest.raises(ValidationError):
            service.update_payment_provider_merchant_account_metadata(
                merchant,
                metadata=metadata,
            )


@pytest.mark.django_db
class TestMerchantAccountServiceRetrieval:
    def test_gets_service_record_by_id(self):
        merchant = make_merchant()

        result = service.get_payment_provider_merchant_account_service_record(
            merchant.pk,
        )

        assert result.pk == merchant.pk

    def test_gets_service_record_by_id_or_none(self):
        merchant = make_merchant()

        result = service.get_payment_provider_merchant_account_service_record_or_none(
            merchant.pk,
        )

        assert result.pk == merchant.pk

    def test_returns_none_for_missing_service_record(self):
        result = service.get_payment_provider_merchant_account_service_record_or_none(
            "00000000-0000-0000-0000-000000000000",
        )

        assert result is None

    def test_get_by_id_raises_for_missing_record(self):
        with pytest.raises(MerchantAccount.DoesNotExist):
            service.get_payment_provider_merchant_account_service_record(
                "00000000-0000-0000-0000-000000000000",
            )

    def test_gets_service_record_by_parent_scoped_reference(self):
        parent = make_parent_account()
        merchant = make_merchant(
            payment_provider_account=parent,
            reference="REFERENCE-LOOKUP",
        )

        result = (
            service.get_payment_provider_merchant_account_service_record_by_reference(
                payment_provider_account=parent,
                reference="REFERENCE-LOOKUP",
            )
        )

        assert result.pk == merchant.pk

    def test_gets_service_record_by_external_id(self):
        merchant = make_merchant(
            external_merchant_id="external-lookup-id",
        )

        result = (
            service.get_payment_provider_merchant_account_service_record_by_external_id(
                external_merchant_id="external-lookup-id",
            )
        )

        assert result.pk == merchant.pk

    def test_gets_service_record_by_registration_number(self):
        merchant = make_merchant(
            registration_number="RC-LOOKUP-001",
            registered_country="NG",
        )

        result = (
            service.get_payment_provider_merchant_account_service_record_by_registration_number(
                registration_number="RC-LOOKUP-001",
                registered_country="NG",
            )
        )

        assert result.pk == merchant.pk

    def test_service_record_reference_lookup_is_parent_scoped(self):
        first_parent = make_parent_account()
        second_parent = make_parent_account()
        make_merchant(
            payment_provider_account=first_parent,
            reference="SHARED-LOOKUP-REFERENCE",
        )
        second = make_merchant(
            payment_provider_account=second_parent,
            reference="SHARED-LOOKUP-REFERENCE",
        )

        result = (
            service.get_payment_provider_merchant_account_service_record_by_reference(
                payment_provider_account=second_parent,
                reference="SHARED-LOOKUP-REFERENCE",
            )
        )

        assert result.pk == second.pk


@pytest.mark.django_db
class TestMerchantAccountServiceListing:
    def test_lists_merchant_accounts_with_filters(self):
        parent = make_parent_account()
        matching = make_merchant(
            payment_provider_account=parent,
            status=MerchantAccount.Status.PENDING,
            merchant_type=MerchantAccount.MerchantType.COMPANY,
            registered_country="NG",
        )
        make_merchant(
            payment_provider_account=parent,
            status=MerchantAccount.Status.SUSPENDED,
            merchant_type=MerchantAccount.MerchantType.INDIVIDUAL,
            registered_country="GH",
        )

        results = service.list_payment_provider_merchant_accounts(
            payment_provider_account=parent,
            status=MerchantAccount.Status.PENDING,
            merchant_type=MerchantAccount.MerchantType.COMPANY,
            registered_country="NG",
        )

        assert list(results) == [matching]

    def test_lists_merchant_accounts_for_provider_account(self):
        parent = make_parent_account()
        matching = make_merchant(payment_provider_account=parent)
        make_merchant()

        results = service.list_payment_provider_merchant_accounts_for_provider_account(
            parent,
        )

        assert matching in results
        assert results.count() == 1

    def test_lists_merchant_accounts_for_provider(self):
        merchant = make_merchant()
        provider = merchant.payment_provider_account.payment_provider

        results = service.list_payment_provider_merchant_accounts_for_provider(
            provider,
        )

        assert merchant in results

    def test_lists_active_merchant_accounts(self):
        parent = activate_parent_account(make_parent_account())
        merchant = make_merchant(
            payment_provider_account=parent,
            status=MerchantAccount.Status.ACTIVE,
            is_active=True,
        )
        make_merchant(
            payment_provider_account=parent,
            status=MerchantAccount.Status.PENDING,
        )

        results = service.list_active_payment_provider_merchant_accounts(
            payment_provider_account=parent,
        )

        assert list(results) == [merchant]

    def test_lists_inactive_merchant_accounts(self):
        parent = make_parent_account()
        inactive = make_merchant(
            payment_provider_account=parent,
            status=MerchantAccount.Status.PENDING,
        )
        make_merchant(
            payment_provider_account=parent,
            status=MerchantAccount.Status.SUSPENDED,
        )

        results = service.list_inactive_payment_provider_merchant_accounts(
            payment_provider_account=parent,
            status=MerchantAccount.Status.PENDING,
        )

        assert list(results) == [inactive]

    def test_lists_pending_merchant_accounts(self):
        parent = make_parent_account()
        pending = make_merchant(
            payment_provider_account=parent,
            status=MerchantAccount.Status.PENDING,
        )
        make_merchant(
            payment_provider_account=parent,
            status=MerchantAccount.Status.UNDER_REVIEW,
        )

        results = service.list_pending_payment_provider_merchant_accounts(
            payment_provider_account=parent,
        )

        assert list(results) == [pending]

    def test_lists_merchant_accounts_under_review(self):
        parent = make_parent_account()
        reviewed = make_merchant(
            payment_provider_account=parent,
            status=MerchantAccount.Status.UNDER_REVIEW,
        )

        results = service.list_payment_provider_merchant_accounts_under_review(
            payment_provider_account=parent,
        )

        assert list(results) == [reviewed]

    def test_lists_verified_merchant_accounts(self):
        parent = make_parent_account()
        verified = make_merchant(
            payment_provider_account=parent,
            status=MerchantAccount.Status.VERIFIED,
        )
        make_merchant(
            payment_provider_account=parent,
            status=MerchantAccount.Status.PENDING,
        )

        results = service.list_verified_payment_provider_merchant_accounts(
            payment_provider_account=parent,
        )

        assert list(results) == [verified]

    def test_lists_unverified_merchant_accounts(self):
        parent = make_parent_account()
        unverified = make_merchant(
            payment_provider_account=parent,
            status=MerchantAccount.Status.PENDING,
        )
        make_merchant(
            payment_provider_account=parent,
            status=MerchantAccount.Status.VERIFIED,
        )

        results = service.list_unverified_payment_provider_merchant_accounts(
            payment_provider_account=parent,
        )

        assert unverified in results
        assert all(item.verified_at is None for item in results)

    def test_lists_suspended_merchant_accounts(self):
        parent = make_parent_account()
        suspended = make_merchant(
            payment_provider_account=parent,
            status=MerchantAccount.Status.SUSPENDED,
        )

        results = service.list_suspended_payment_provider_merchant_accounts(
            payment_provider_account=parent,
        )

        assert list(results) == [suspended]

    def test_lists_rejected_merchant_accounts(self):
        parent = make_parent_account()
        rejected = make_merchant(
            payment_provider_account=parent,
            status=MerchantAccount.Status.REJECTED,
        )

        results = service.list_rejected_payment_provider_merchant_accounts(
            payment_provider_account=parent,
        )

        assert list(results) == [rejected]

    def test_lists_disconnected_merchant_accounts(self):
        parent = make_parent_account()
        disconnected = make_merchant(
            payment_provider_account=parent,
            status=MerchantAccount.Status.DISCONNECTED,
        )

        results = service.list_disconnected_payment_provider_merchant_accounts(
            payment_provider_account=parent,
        )

        assert list(results) == [disconnected]

    def test_lists_merchant_accounts_with_connection_errors(self):
        parent = make_parent_account()
        with_error = make_merchant(
            payment_provider_account=parent,
            connection_error="Provider timeout",
        )
        make_merchant(
            payment_provider_account=parent,
            connection_error="",
        )

        results = service.list_payment_provider_merchant_accounts_with_connection_errors(
            payment_provider_account=parent,
        )

        assert list(results) == [with_error]

    def test_searches_merchant_accounts(self):
        parent = make_parent_account()
        matching = make_merchant(
            payment_provider_account=parent,
            name="Unique Search Merchant",
            contact_email="unique-search@example.com",
        )
        make_merchant(
            payment_provider_account=parent,
            name="Another Merchant",
        )

        results = service.search_payment_provider_merchant_account_service_records(
            "unique search",
            payment_provider_account=parent,
        )

        assert list(results) == [matching]

    def test_search_can_be_combined_with_status_filter(self):
        parent = make_parent_account()
        matching = make_merchant(
            payment_provider_account=parent,
            name="Searchable Merchant",
            status=MerchantAccount.Status.PENDING,
        )
        make_merchant(
            payment_provider_account=parent,
            name="Searchable Merchant Other",
            status=MerchantAccount.Status.SUSPENDED,
        )

        results = service.search_payment_provider_merchant_account_service_records(
            "Searchable",
            payment_provider_account=parent,
            status=MerchantAccount.Status.PENDING,
        )

        assert list(results) == [matching]

    def test_applies_composable_filters_to_supplied_queryset(self):
        parent = make_parent_account()
        matching = make_merchant(
            payment_provider_account=parent,
            status=MerchantAccount.Status.PENDING,
            merchant_type=MerchantAccount.MerchantType.COMPANY,
            registered_country="NG",
            name="Filter Target",
        )
        make_merchant(
            payment_provider_account=parent,
            status=MerchantAccount.Status.SUSPENDED,
            merchant_type=MerchantAccount.MerchantType.COMPANY,
            registered_country="NG",
            name="Filter Other",
        )

        results = service.filter_payment_provider_merchant_account_service_records(
            MerchantAccount.objects.all(),
            payment_provider_account=parent,
            statuses=[MerchantAccount.Status.PENDING],
            merchant_types=[MerchantAccount.MerchantType.COMPANY],
            registered_country="NG",
            search_term="Filter Target",
        )

        assert list(results) == [matching]

    def test_lists_accounts_by_status(self):
        parent = make_parent_account()
        matching = make_merchant(
            payment_provider_account=parent,
            status=MerchantAccount.Status.SUSPENDED,
        )
        make_merchant(
            payment_provider_account=parent,
            status=MerchantAccount.Status.PENDING,
        )

        results = service.list_payment_provider_merchant_accounts_by_status(
            MerchantAccount.Status.SUSPENDED,
            payment_provider_account=parent,
        )

        assert list(results) == [matching]

    def test_lists_accounts_by_merchant_type(self):
        parent = make_parent_account()
        matching = make_merchant(
            payment_provider_account=parent,
            merchant_type=MerchantAccount.MerchantType.PARTNERSHIP,
        )
        make_merchant(
            payment_provider_account=parent,
            merchant_type=MerchantAccount.MerchantType.COMPANY,
        )

        results = service.list_payment_provider_merchant_accounts_by_type(
            MerchantAccount.MerchantType.PARTNERSHIP,
            payment_provider_account=parent,
        )

        assert list(results) == [matching]

    def test_lists_accounts_by_country(self):
        parent = make_parent_account()
        matching = make_merchant(
            payment_provider_account=parent,
            registered_country="NG",
        )
        make_merchant(
            payment_provider_account=parent,
            registered_country="GH",
        )

        results = service.list_payment_provider_merchant_accounts_by_country(
            "ng",
            payment_provider_account=parent,
        )

        assert list(results) == [matching]

    def test_lists_recently_created_accounts_with_limit(self):
        parent = make_parent_account()
        first = make_merchant(
            payment_provider_account=parent,
            name="First Merchant",
        )
        second = make_merchant(
            payment_provider_account=parent,
            name="Second Merchant",
        )

        results = service.list_recently_created_payment_provider_merchant_accounts(
            payment_provider_account=parent,
            limit=1,
        )

        assert results.count() == 1
        assert results.first().pk in {first.pk, second.pk}

    def test_lists_recently_verified_accounts(self):
        parent = make_parent_account()
        verified = make_merchant(
            payment_provider_account=parent,
            status=MerchantAccount.Status.VERIFIED,
        )
        make_merchant(
            payment_provider_account=parent,
            status=MerchantAccount.Status.PENDING,
        )

        results = service.list_recently_verified_payment_provider_merchant_accounts(
            payment_provider_account=parent,
        )

        assert list(results) == [verified]

    def test_returns_optimized_service_queryset(self):
        merchant = make_merchant()

        queryset = service.get_payment_provider_merchant_account_service_queryset()

        assert isinstance(queryset, type(MerchantAccount.objects.all()))
        assert merchant in queryset

    def test_returns_export_queryset(self):
        parent = make_parent_account()
        matching = make_merchant(
            payment_provider_account=parent,
            status=MerchantAccount.Status.PENDING,
            registered_country="NG",
        )
        make_merchant(
            payment_provider_account=parent,
            status=MerchantAccount.Status.SUSPENDED,
            registered_country="NG",
        )

        queryset = (
            service.get_payment_provider_merchant_account_service_queryset_for_export(
                payment_provider_account=parent,
                statuses=[MerchantAccount.Status.PENDING],
                registered_country="NG",
            )
        )

        assert list(queryset) == [matching]


@pytest.mark.django_db
class TestMerchantAccountServiceCountsAndExistence:
    def test_counts_all_merchant_accounts(self):
        parent = make_parent_account()
        make_merchant(payment_provider_account=parent)
        make_merchant(payment_provider_account=parent)

        assert (
            service.get_payment_provider_merchant_account_service_count(
                payment_provider_account=parent,
            )
            == 2
        )

    def test_counts_using_filters(self):
        parent = make_parent_account()
        make_merchant(
            payment_provider_account=parent,
            status=MerchantAccount.Status.PENDING,
            merchant_type=MerchantAccount.MerchantType.COMPANY,
            registered_country="NG",
        )
        make_merchant(
            payment_provider_account=parent,
            status=MerchantAccount.Status.SUSPENDED,
            merchant_type=MerchantAccount.MerchantType.COMPANY,
            registered_country="NG",
        )

        count = service.get_payment_provider_merchant_account_service_count(
            payment_provider_account=parent,
            status=MerchantAccount.Status.PENDING,
            merchant_type=MerchantAccount.MerchantType.COMPANY,
            registered_country="NG",
        )

        assert count == 1

    def test_counts_accounts_by_parent(self):
        parent = make_parent_account()
        make_merchant(payment_provider_account=parent)
        make_merchant(payment_provider_account=parent)
        make_merchant()

        assert (
            service.get_payment_provider_merchant_account_service_count_by_parent(
                parent,
            )
            == 2
        )

    def test_counts_accounts_grouped_by_status(self):
        parent = make_parent_account()
        make_merchant(
            payment_provider_account=parent,
            status=MerchantAccount.Status.PENDING,
        )
        make_merchant(
            payment_provider_account=parent,
            status=MerchantAccount.Status.PENDING,
        )
        make_merchant(
            payment_provider_account=parent,
            status=MerchantAccount.Status.SUSPENDED,
        )

        results = list(
            service.get_payment_provider_merchant_account_service_counts_by_status(
                payment_provider_account=parent,
            )
        )

        counts = {item["status"]: item["total"] for item in results}

        assert counts == {
            MerchantAccount.Status.PENDING: 2,
            MerchantAccount.Status.SUSPENDED: 1,
        }

    def test_counts_accounts_grouped_by_merchant_type(self):
        parent = make_parent_account()
        make_merchant(
            payment_provider_account=parent,
            merchant_type=MerchantAccount.MerchantType.COMPANY,
        )
        make_merchant(
            payment_provider_account=parent,
            merchant_type=MerchantAccount.MerchantType.COMPANY,
        )
        make_merchant(
            payment_provider_account=parent,
            merchant_type=MerchantAccount.MerchantType.INDIVIDUAL,
        )

        results = list(
            service.get_payment_provider_merchant_account_service_counts_by_type(
                payment_provider_account=parent,
            )
        )

        counts = {
            item["merchant_type"]: item["total"]
            for item in results
        }

        assert counts == {
            MerchantAccount.MerchantType.COMPANY: 2,
            MerchantAccount.MerchantType.INDIVIDUAL: 1,
        }

    def test_checks_record_existence_by_reference(self):
        merchant = make_merchant()

        assert service.payment_provider_merchant_account_service_record_exists(
            payment_provider_account=merchant.payment_provider_account,
            reference=merchant.reference,
        )

    def test_checks_record_existence_by_external_id(self):
        merchant = make_merchant(external_merchant_id="existing-external-id")

        assert service.payment_provider_merchant_account_service_record_exists(
            payment_provider_account=merchant.payment_provider_account,
            external_merchant_id="existing-external-id",
        )

    def test_returns_false_for_nonexistent_record(self):
        parent = make_parent_account()

        assert not service.payment_provider_merchant_account_service_record_exists(
            payment_provider_account=parent,
            reference="MISSING-REFERENCE",
        )

    def test_excludes_current_record_from_existence_check(self):
        merchant = make_merchant()

        assert not service.payment_provider_merchant_account_service_record_exists(
            payment_provider_account=merchant.payment_provider_account,
            reference=merchant.reference,
            exclude_id=merchant.pk,
        )

    def test_checks_reference_uniqueness_for_parent(self):
        merchant = make_merchant()

        assert service.payment_provider_merchant_account_reference_exists_for_account(
            payment_provider_account=merchant.payment_provider_account,
            reference=merchant.reference,
        )

    def test_reference_existence_can_exclude_current_record(self):
        merchant = make_merchant()

        assert not service.payment_provider_merchant_account_reference_exists_for_account(
            payment_provider_account=merchant.payment_provider_account,
            reference=merchant.reference,
            exclude_id=merchant.pk,
        )

    def test_checks_external_id_uniqueness_for_parent(self):
        merchant = make_merchant(external_merchant_id="existing-external-id")

        assert service.payment_provider_merchant_account_external_id_exists_for_account(
            payment_provider_account=merchant.payment_provider_account,
            external_merchant_id="existing-external-id",
        )

    def test_empty_external_id_is_not_treated_as_existing(self):
        merchant = make_merchant(external_merchant_id="")

        assert not service.payment_provider_merchant_account_external_id_exists_for_account(
            payment_provider_account=merchant.payment_provider_account,
            external_merchant_id="",
        )

    def test_external_id_existence_can_exclude_current_record(self):
        merchant = make_merchant(external_merchant_id="existing-external-id")

        assert not service.payment_provider_merchant_account_external_id_exists_for_account(
            payment_provider_account=merchant.payment_provider_account,
            external_merchant_id="existing-external-id",
            exclude_id=merchant.pk,
        )


@pytest.mark.django_db
class TestDeletePaymentProviderMerchantAccount:
    def test_deletes_merchant_using_instance_and_returns_primary_key(self):
        merchant = make_merchant()
        merchant_id = merchant.pk

        deleted_id = service.delete_payment_provider_merchant_account(
            merchant,
        )

        assert deleted_id == merchant_id
        assert not MerchantAccount.objects.filter(pk=merchant_id).exists()

    def test_deletes_merchant_using_primary_key(self):
        merchant = make_merchant()
        merchant_id = merchant.pk

        deleted_id = service.delete_payment_provider_merchant_account(
            merchant_id,
        )

        assert deleted_id == merchant_id
        assert not MerchantAccount.objects.filter(pk=merchant_id).exists()

    def test_rejects_deletion_scoped_to_wrong_parent(self):
        merchant = make_merchant()
        another_parent = make_parent_account()

        with pytest.raises(MerchantAccount.DoesNotExist):
            service.delete_payment_provider_merchant_account(
                merchant,
                payment_provider_account=another_parent,
            )

        assert MerchantAccount.objects.filter(pk=merchant.pk).exists()

    def test_raises_for_missing_merchant(self):
        with pytest.raises(MerchantAccount.DoesNotExist):
            service.delete_payment_provider_merchant_account(
                "00000000-0000-0000-0000-000000000000",
            )