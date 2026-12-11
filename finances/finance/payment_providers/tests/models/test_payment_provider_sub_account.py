import uuid

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_accounts.payment_provider_sub_account import (
    PaymentProviderSubAccount,
)
from tests.factories.payment_provider_account_factory import (
    PaymentProviderAccountFactory,
)
from tests.factories.payment_provider_sub_account_factory import (
    PaymentProviderSubAccountFactory,
)


SubAccount = PaymentProviderSubAccount


@pytest.mark.django_db
class TestPaymentProviderSubAccountFactory:
    def test_factory_creates_valid_sub_account(self):
        sub_account = PaymentProviderSubAccountFactory.create()

        assert sub_account.pk is not None
        assert sub_account.payment_provider_account_id is not None
        assert sub_account.name
        assert sub_account.reference
        assert sub_account.status == SubAccount.Status.PENDING
        assert sub_account.is_active is False
        assert sub_account.metadata == {}

    def test_factory_generates_unique_references(self):
        first = PaymentProviderSubAccountFactory.create()
        second = PaymentProviderSubAccountFactory.create()

        assert first.reference != second.reference

    def test_factory_supports_overrides(self):
        parent = PaymentProviderAccountFactory.create()
        sub_account = PaymentProviderSubAccountFactory.create(
            payment_provider_account=parent,
            name="Custom Sub-account",
            reference="CUSTOM-SUB-001",
            external_sub_account_id="external-custom-001",
            metadata={"region": "west"},
        )

        assert sub_account.payment_provider_account == parent
        assert sub_account.name == "Custom Sub-account"
        assert sub_account.reference == "CUSTOM-SUB-001"
        assert sub_account.external_sub_account_id == "external-custom-001"
        assert sub_account.metadata == {"region": "west"}


@pytest.mark.django_db
class TestPaymentProviderSubAccountCreation:
    def test_creates_sub_account_with_required_fields(self):
        parent = PaymentProviderAccountFactory.create()

        sub_account = SubAccount.objects.create(
            payment_provider_account=parent,
            name="Acme Sub-account",
            reference="ACME-SUB-001",
            is_active=False,
        )

        assert sub_account.pk is not None
        assert sub_account.payment_provider_account == parent
        assert sub_account.name == "Acme Sub-account"
        assert sub_account.reference == "ACME-SUB-001"
        assert sub_account.status == SubAccount.Status.PENDING
        assert sub_account.is_active is False
        assert sub_account.metadata == {}

    def test_uses_uuid_primary_key(self):
        sub_account = PaymentProviderSubAccountFactory.create()

        assert isinstance(sub_account.pk, uuid.UUID)

    def test_persists_all_supported_fields(self):
        parent = PaymentProviderAccountFactory.create()
        created_at = timezone.now()

        sub_account = SubAccount.objects.create(
            payment_provider_account=parent,
            name="Acme Settlement",
            reference="ACME-SETTLEMENT-001",
            external_sub_account_id="provider-sub-001",
            status=SubAccount.Status.PENDING,
            is_active=False,
            connection_error="Provider response timeout",
            metadata={
                "settlement_region": "west",
                "supports_transfers": True,
            },
        )

        sub_account.refresh_from_db()

        assert sub_account.name == "Acme Settlement"
        assert sub_account.reference == "ACME-SETTLEMENT-001"
        assert sub_account.external_sub_account_id == "provider-sub-001"
        assert sub_account.status == SubAccount.Status.PENDING
        assert sub_account.is_active is False
        assert sub_account.connection_error == "Provider response timeout"
        assert sub_account.metadata == {
            "settlement_region": "west",
            "supports_transfers": True,
        }
        assert sub_account.created_at >= created_at
        assert sub_account.updated_at >= created_at

    def test_default_values(self):
        parent = PaymentProviderAccountFactory.create()

        sub_account = SubAccount.objects.create(
            payment_provider_account=parent,
            name="Default Sub-account",
            reference="DEFAULT-SUB-001",
            is_active=False,
        )

        assert sub_account.external_sub_account_id == ""
        assert sub_account.status == SubAccount.Status.PENDING
        assert sub_account.connection_error == ""
        assert sub_account.metadata == {}
        assert sub_account.last_status_changed_at is None

    @pytest.mark.parametrize(
        "status",
        [
            SubAccount.Status.PENDING,
            SubAccount.Status.ACTIVE,
            SubAccount.Status.SUSPENDED,
            SubAccount.Status.INACTIVE,
            SubAccount.Status.REJECTED,
            SubAccount.Status.DISCONNECTED,
        ],
    )
    def test_supports_all_declared_status_values(self, status):
        parent = PaymentProviderAccountFactory.create()
        is_active = status in {
            SubAccount.Status.ACTIVE,
        }

        sub_account = SubAccount.objects.create(
            payment_provider_account=parent,
            name=f"Merchant {status}",
            reference=f"STATUS-{status}",
            status=status,
            is_active=is_active,
        )

        assert sub_account.status == status

    def test_allows_blank_external_sub_account_id(self):
        parent = PaymentProviderAccountFactory.create()

        sub_account = SubAccount.objects.create(
            payment_provider_account=parent,
            name="No External ID",
            reference="NO-EXTERNAL-ID",
            external_sub_account_id="",
            is_active=False,
        )

        assert sub_account.external_sub_account_id == ""

    def test_allows_duplicate_blank_external_ids(self):
        parent = PaymentProviderAccountFactory.create()

        first = SubAccount.objects.create(
            payment_provider_account=parent,
            name="First Sub-account",
            reference="BLANK-EXTERNAL-001",
            external_sub_account_id="",
            is_active=False,
        )
        second = SubAccount.objects.create(
            payment_provider_account=parent,
            name="Second Sub-account",
            reference="BLANK-EXTERNAL-002",
            external_sub_account_id="",
            is_active=False,
        )

        assert first.pk != second.pk


@pytest.mark.django_db
class TestPaymentProviderSubAccountStringRepresentation:
    def test_string_representation_includes_name_and_parent_account_name(self):
        parent = PaymentProviderAccountFactory.create(
            account_name="Acme Provider Integration",
        )
        sub_account = PaymentProviderSubAccountFactory.create(
            payment_provider_account=parent,
            name="Acme Settlements",
        )

        assert str(sub_account) == (
            "Acme Settlements - Acme Provider Integration"
        )

    def test_string_representation_uses_current_parent_account_name(self):
        parent = PaymentProviderAccountFactory.create(
            account_name="Original Provider Account",
        )
        sub_account = PaymentProviderSubAccountFactory.create(
            payment_provider_account=parent,
            name="Acme Settlements",
        )

        parent.account_name = "Renamed Provider Account"
        parent.save()

        sub_account.refresh_from_db()

        assert str(sub_account) == (
            "Acme Settlements - Renamed Provider Account"
        )


@pytest.mark.django_db
class TestPaymentProviderSubAccountModelValidation:
    def test_full_clean_accepts_valid_pending_sub_account(self):
        sub_account = PaymentProviderSubAccountFactory.build(
            is_active=False,
            status=SubAccount.Status.PENDING,
        )

        sub_account.full_clean()

    def test_full_clean_strips_name(self):
        sub_account = PaymentProviderSubAccountFactory.build(
            name="  Acme Sub-account  ",
            is_active=False,
        )

        sub_account.full_clean()

        assert sub_account.name == "Acme Sub-account"

    def test_full_clean_strips_reference(self):
        sub_account = PaymentProviderSubAccountFactory.build(
            reference="  ACME-SUB-002  ",
            is_active=False,
        )

        sub_account.full_clean()

        assert sub_account.reference == "ACME-SUB-002"

    def test_full_clean_strips_external_sub_account_id(self):
        sub_account = PaymentProviderSubAccountFactory.build(
            external_sub_account_id="  external-002  ",
            is_active=False,
        )

        sub_account.full_clean()

        assert sub_account.external_sub_account_id == "external-002"

    def test_full_clean_strips_connection_error(self):
        sub_account = PaymentProviderSubAccountFactory.build(
            connection_error="  Connection timeout  ",
            is_active=False,
        )

        sub_account.full_clean()

        assert sub_account.connection_error == "Connection timeout"

    def test_rejects_whitespace_only_name(self):
        sub_account = PaymentProviderSubAccountFactory.build(
            name="   ",
            is_active=False,
        )

        with pytest.raises(ValidationError) as exc_info:
            sub_account.full_clean()

        assert "name" in exc_info.value.message_dict

    def test_rejects_whitespace_only_reference(self):
        sub_account = PaymentProviderSubAccountFactory.build(
            reference="   ",
            is_active=False,
        )

        with pytest.raises(ValidationError) as exc_info:
            sub_account.full_clean()

        assert "reference" in exc_info.value.message_dict

    def test_rejects_active_status_with_inactive_flag(self):
        sub_account = PaymentProviderSubAccountFactory.build(
            status=SubAccount.Status.ACTIVE,
            is_active=False,
        )

        with pytest.raises(ValidationError) as exc_info:
            sub_account.full_clean()

        assert "is_active" in exc_info.value.message_dict

    def test_rejects_rejected_status_with_active_flag(self):
        sub_account = PaymentProviderSubAccountFactory.build(
            status=SubAccount.Status.REJECTED,
            is_active=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            sub_account.full_clean()

        assert "is_active" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "metadata",
        [
            "invalid",
            [],
            123,
            True,
        ],
    )
    def test_rejects_non_object_metadata(self, metadata):
        sub_account = PaymentProviderSubAccountFactory.build(
            metadata=metadata,
            is_active=False,
        )

        with pytest.raises(ValidationError) as exc_info:
            sub_account.full_clean()

        assert "metadata" in exc_info.value.message_dict

    def test_accepts_none_metadata_at_model_clean_level(self):
        sub_account = PaymentProviderSubAccountFactory.build(
            metadata=None,
            is_active=False,
        )

        sub_account.clean()

    def test_rejects_active_sub_account_with_inactive_parent(self):
        parent = PaymentProviderAccountFactory.create(
            is_active=False,
        )
        sub_account = PaymentProviderSubAccountFactory.build(
            payment_provider_account=parent,
            status=SubAccount.Status.ACTIVE,
            is_active=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            sub_account.full_clean()

        assert "payment_provider_account" in exc_info.value.message_dict

    def test_rejects_active_sub_account_with_non_active_parent_status(self):
        parent = PaymentProviderAccountFactory.create(
            is_active=True,
            status="inactive",
        )
        sub_account = PaymentProviderSubAccountFactory.build(
            payment_provider_account=parent,
            status=SubAccount.Status.ACTIVE,
            is_active=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            sub_account.full_clean()

        assert "payment_provider_account" in exc_info.value.message_dict

    def test_accepts_active_sub_account_with_active_parent(self):
        parent = PaymentProviderAccountFactory.create(
            is_active=True,
            status="active",
        )
        sub_account = PaymentProviderSubAccountFactory.build(
            payment_provider_account=parent,
            status=SubAccount.Status.ACTIVE,
            is_active=True,
        )

        sub_account.full_clean()

    def test_rejects_invalid_status_choice(self):
        sub_account = PaymentProviderSubAccountFactory.build(
            status="unknown",
            is_active=False,
        )

        with pytest.raises(ValidationError):
            sub_account.full_clean()


@pytest.mark.django_db
class TestPaymentProviderSubAccountSave:
    def test_save_strips_name(self):
        sub_account = PaymentProviderSubAccountFactory.build(
            name="  Acme Sub-account  ",
            is_active=False,
        )

        sub_account.save()

        assert sub_account.name == "Acme Sub-account"

    def test_save_strips_reference(self):
        sub_account = PaymentProviderSubAccountFactory.build(
            reference="  ACME-SUB-003  ",
            is_active=False,
        )

        sub_account.save()

        assert sub_account.reference == "ACME-SUB-003"

    def test_save_strips_external_sub_account_id(self):
        sub_account = PaymentProviderSubAccountFactory.build(
            external_sub_account_id="  external-003  ",
            is_active=False,
        )

        sub_account.save()

        assert sub_account.external_sub_account_id == "external-003"

    def test_save_strips_connection_error(self):
        sub_account = PaymentProviderSubAccountFactory.build(
            connection_error="  Provider timeout  ",
            is_active=False,
        )

        sub_account.save()

        assert sub_account.connection_error == "Provider timeout"

    @pytest.mark.parametrize(
        "status",
        [
            SubAccount.Status.ACTIVE,
            SubAccount.Status.SUSPENDED,
            SubAccount.Status.INACTIVE,
            SubAccount.Status.REJECTED,
            SubAccount.Status.DISCONNECTED,
        ],
    )
    def test_save_sets_status_change_timestamp_for_lifecycle_states(
        self,
        status,
    ):
        sub_account = PaymentProviderSubAccountFactory.build(
            status=status,
            is_active=status != SubAccount.Status.REJECTED,
        )

        sub_account.save()

        assert sub_account.last_status_changed_at is not None

    def test_save_does_not_set_status_timestamp_for_pending_state(self):
        sub_account = PaymentProviderSubAccountFactory.build(
            status=SubAccount.Status.PENDING,
            is_active=False,
            last_status_changed_at=None,
        )

        sub_account.save()

        assert sub_account.last_status_changed_at is None

    def test_save_preserves_existing_status_timestamp(self):
        timestamp = timezone.now()
        sub_account = PaymentProviderSubAccountFactory.build(
            status=SubAccount.Status.SUSPENDED,
            is_active=False,
            last_status_changed_at=timestamp,
        )

        sub_account.save()

        assert sub_account.last_status_changed_at == timestamp

    def test_save_updates_updated_at_on_subsequent_save(self):
        sub_account = PaymentProviderSubAccountFactory.create()

        previous_updated_at = sub_account.updated_at
        sub_account.name = "Updated Sub-account"
        sub_account.save()
        sub_account.refresh_from_db()

        assert sub_account.updated_at >= previous_updated_at
        assert sub_account.name == "Updated Sub-account"

    def test_save_persists_normalized_values(self):
        sub_account = PaymentProviderSubAccountFactory.build(
            name="  Normalized Name  ",
            reference="  NORMALIZED-REFERENCE  ",
            external_sub_account_id="  normalized-external-id  ",
            connection_error="  Normalized error  ",
        )

        sub_account.save()
        sub_account.refresh_from_db()

        assert sub_account.name == "Normalized Name"
        assert sub_account.reference == "NORMALIZED-REFERENCE"
        assert sub_account.external_sub_account_id == "normalized-external-id"
        assert sub_account.connection_error == "Normalized error"


@pytest.mark.django_db
class TestPaymentProviderSubAccountDatabaseConstraints:
    def test_enforces_unique_reference_per_parent_account(self):
        parent = PaymentProviderAccountFactory.create()

        PaymentProviderSubAccountFactory.create(
            payment_provider_account=parent,
            reference="UNIQUE-REFERENCE",
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderSubAccountFactory.create(
                    payment_provider_account=parent,
                    reference="UNIQUE-REFERENCE",
                )

    def test_allows_same_reference_for_different_parent_accounts(self):
        first_parent = PaymentProviderAccountFactory.create()
        second_parent = PaymentProviderAccountFactory.create()

        first = PaymentProviderSubAccountFactory.create(
            payment_provider_account=first_parent,
            reference="SHARED-REFERENCE",
        )
        second = PaymentProviderSubAccountFactory.create(
            payment_provider_account=second_parent,
            reference="SHARED-REFERENCE",
        )

        assert first.pk != second.pk

    def test_enforces_unique_non_empty_external_id_per_parent_account(self):
        parent = PaymentProviderAccountFactory.create()

        PaymentProviderSubAccountFactory.create(
            payment_provider_account=parent,
            reference="EXTERNAL-REFERENCE-001",
            external_sub_account_id="DUPLICATE-EXTERNAL-ID",
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderSubAccountFactory.create(
                    payment_provider_account=parent,
                    reference="EXTERNAL-REFERENCE-002",
                    external_sub_account_id="DUPLICATE-EXTERNAL-ID",
                )

    def test_allows_same_external_id_for_different_parent_accounts(self):
        first_parent = PaymentProviderAccountFactory.create()
        second_parent = PaymentProviderAccountFactory.create()

        first = PaymentProviderSubAccountFactory.create(
            payment_provider_account=first_parent,
            reference="EXTERNAL-SHARED-001",
            external_sub_account_id="SHARED-EXTERNAL-ID",
        )
        second = PaymentProviderSubAccountFactory.create(
            payment_provider_account=second_parent,
            reference="EXTERNAL-SHARED-002",
            external_sub_account_id="SHARED-EXTERNAL-ID",
        )

        assert first.pk != second.pk

    def test_active_status_requires_active_flag(self):
        parent = PaymentProviderAccountFactory.create()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                SubAccount.objects.create(
                    payment_provider_account=parent,
                    name="Invalid Active Sub-account",
                    reference="INVALID-ACTIVE-FLAG",
                    status=SubAccount.Status.ACTIVE,
                    is_active=False,
                )

    def test_rejected_status_requires_inactive_flag(self):
        parent = PaymentProviderAccountFactory.create()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                SubAccount.objects.create(
                    payment_provider_account=parent,
                    name="Invalid Rejected Sub-account",
                    reference="INVALID-REJECTED-FLAG",
                    status=SubAccount.Status.REJECTED,
                    is_active=True,
                )

    def test_database_allows_non_rejected_inactive_status(self):
        parent = PaymentProviderAccountFactory.create()

        sub_account = SubAccount.objects.create(
            payment_provider_account=parent,
            name="Inactive Sub-account",
            reference="VALID-INACTIVE",
            status=SubAccount.Status.INACTIVE,
            is_active=False,
        )

        assert sub_account.pk is not None

    def test_database_allows_rejected_inactive_sub_account(self):
        parent = PaymentProviderAccountFactory.create()

        sub_account = SubAccount.objects.create(
            payment_provider_account=parent,
            name="Rejected Sub-account",
            reference="VALID-REJECTED",
            status=SubAccount.Status.REJECTED,
            is_active=False,
        )

        assert sub_account.pk is not None


@pytest.mark.django_db
class TestPaymentProviderSubAccountRelationships:
    def test_sub_account_belongs_to_parent_provider_account(self):
        parent = PaymentProviderAccountFactory.create()
        sub_account = PaymentProviderSubAccountFactory.create(
            payment_provider_account=parent,
        )

        assert sub_account.payment_provider_account == parent
        assert sub_account in parent.sub_accounts.all()

    def test_parent_account_reverse_relation_uses_sub_accounts(self):
        parent = PaymentProviderAccountFactory.create()
        sub_account = PaymentProviderSubAccountFactory.create(
            payment_provider_account=parent,
        )

        assert parent.sub_accounts.get(pk=sub_account.pk) == sub_account

    def test_created_by_is_optional(self):
        sub_account = PaymentProviderSubAccountFactory.create(
            created_by=None,
        )

        assert sub_account.created_by is None

    def test_updated_by_is_optional(self):
        sub_account = PaymentProviderSubAccountFactory.create(
            updated_by=None,
        )

        assert sub_account.updated_by is None

    def test_parent_account_deletion_is_protected(self):
        parent = PaymentProviderAccountFactory.create()
        PaymentProviderSubAccountFactory.create(
            payment_provider_account=parent,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                parent.delete()


@pytest.mark.django_db
class TestPaymentProviderSubAccountOrderingAndMetadata:
    def test_default_ordering_uses_parent_account_name_then_name(self):
        first_parent = PaymentProviderAccountFactory.create(
            account_name="Alpha Provider",
        )
        second_parent = PaymentProviderAccountFactory.create(
            account_name="Beta Provider",
        )

        beta = PaymentProviderSubAccountFactory.create(
            payment_provider_account=second_parent,
            name="A Sub-account",
        )
        alpha_z = PaymentProviderSubAccountFactory.create(
            payment_provider_account=first_parent,
            name="Z Sub-account",
        )
        alpha_a = PaymentProviderSubAccountFactory.create(
            payment_provider_account=first_parent,
            name="A Sub-account",
        )

        results = list(SubAccount.objects.all())

        assert results.index(alpha_a) < results.index(alpha_z)
        assert results.index(alpha_z) < results.index(beta)

    def test_metadata_accepts_nested_json_values(self):
        metadata = {
            "settings": {
                "settlement": {
                    "currency": "NGN",
                    "enabled": True,
                }
            },
            "regions": ["NG", "GH"],
            "priority": 3,
        }
        sub_account = PaymentProviderSubAccountFactory.create(
            metadata=metadata,
        )

        sub_account.refresh_from_db()

        assert sub_account.metadata == metadata

    def test_metadata_is_independent_between_factory_instances(self):
        first = PaymentProviderSubAccountFactory.create()
        second = PaymentProviderSubAccountFactory.create()

        first.metadata["custom"] = True
        first.save()

        second.refresh_from_db()

        assert second.metadata == {}