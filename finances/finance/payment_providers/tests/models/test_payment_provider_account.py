import uuid
from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_accounts.payment_provider_account import (
    PaymentProviderAccount,
)
from tests.factories.payment_provider_account_factory import (
    PaymentProviderAccountFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentProviderAccountFactory:
    def test_factory_creates_valid_account(self):
        account = PaymentProviderAccountFactory()

        assert isinstance(account, PaymentProviderAccount)
        assert account.pk is not None
        assert account.account_name
        assert account.account_reference
        assert account.organization_id is not None
        assert account.payment_provider_id is not None
        assert account.status == PaymentProviderAccount.Status.PENDING
        assert account.environment == PaymentProviderAccount.Environment.TEST
        assert account.is_active is True
        assert account.is_default is False
        assert account.metadata == {}

    def test_factory_generates_unique_account_references(self):
        first = PaymentProviderAccountFactory()
        second = PaymentProviderAccountFactory(
            organization=first.organization,
            payment_provider=first.payment_provider,
        )

        assert first.account_reference != second.account_reference

    def test_factory_traits_create_expected_lifecycle_states(self):
        cases = (
            ("under_review", PaymentProviderAccount.Status.UNDER_REVIEW),
            ("verified", PaymentProviderAccount.Status.VERIFIED),
            ("active", PaymentProviderAccount.Status.ACTIVE),
            ("suspended", PaymentProviderAccount.Status.SUSPENDED),
            ("inactive", PaymentProviderAccount.Status.INACTIVE),
            ("rejected", PaymentProviderAccount.Status.REJECTED),
            ("disconnected", PaymentProviderAccount.Status.DISCONNECTED),
        )

        for trait, expected_status in cases:
            account = PaymentProviderAccountFactory(**{trait: True})
            assert account.status == expected_status

    def test_default_trait_creates_active_default_account(self):
        account = PaymentProviderAccountFactory(default=True)

        assert account.status == PaymentProviderAccount.Status.ACTIVE
        assert account.is_active is True
        assert account.is_default is True

    def test_live_trait_uses_live_environment(self):
        account = PaymentProviderAccountFactory(live=True)

        assert account.environment == PaymentProviderAccount.Environment.LIVE

    def test_factory_supports_a_custom_organization_and_provider(self):
        account = PaymentProviderAccountFactory()

        another = PaymentProviderAccountFactory(
            organization=account.organization,
            payment_provider=account.payment_provider,
        )

        assert another.organization == account.organization
        assert another.payment_provider == account.payment_provider


class TestPaymentProviderAccountIdentity:
    def test_primary_key_is_a_uuid(self):
        account = PaymentProviderAccountFactory()

        assert isinstance(account.pk, uuid.UUID)

    def test_string_representation_includes_account_provider_and_organization(
        self,
    ):
        account = PaymentProviderAccountFactory()

        representation = str(account)

        assert account.account_name in representation
        assert account.payment_provider.name in representation
        assert account.organization.name in representation

    def test_model_uses_expected_database_table(self):
        assert PaymentProviderAccount._meta.db_table == "payment_provider_accounts"

    def test_model_has_expected_verbose_names(self):
        assert PaymentProviderAccount._meta.verbose_name == "Payment Provider Account"
        assert (
            PaymentProviderAccount._meta.verbose_name_plural
            == "Payment Provider Accounts"
        )

    def test_model_default_ordering_is_configured(self):
        assert PaymentProviderAccount._meta.ordering == [
            "organization__name",
            "payment_provider__name",
            "account_name",
        ]


class TestPaymentProviderAccountDefaults:
    def test_default_field_values(self):
        account = PaymentProviderAccountFactory()

        assert account.status == PaymentProviderAccount.Status.PENDING
        assert account.environment == PaymentProviderAccount.Environment.TEST
        assert account.is_active is True
        assert account.is_default is False
        assert account.external_account_id
        assert account.connection_error == ""
        assert account.verified_at is None
        assert account.last_status_changed_at is None
        assert account.last_connected_at is None
        assert account.last_successful_transaction_at is None
        assert account.created_by is None
        assert account.updated_by is None
        assert account.metadata == {}

    def test_created_and_updated_timestamps_are_populated(self):
        account = PaymentProviderAccountFactory()

        assert account.created_at is not None
        assert account.updated_at is not None
        assert account.created_at <= timezone.now()
        assert account.updated_at <= timezone.now()

    def test_metadata_is_independent_between_instances(self):
        first = PaymentProviderAccountFactory()
        second = PaymentProviderAccountFactory()

        first.metadata["region"] = "ng"

        assert second.metadata == {}


class TestPaymentProviderAccountNormalization:
    def test_save_strips_account_name(self):
        account = PaymentProviderAccountFactory(account_name="  Main Account  ")

        assert account.account_name == "Main Account"

    def test_save_strips_account_reference(self):
        account = PaymentProviderAccountFactory(
            account_reference="  merchant-reference  "
        )

        assert account.account_reference == "merchant-reference"

    def test_save_strips_external_account_id(self):
        account = PaymentProviderAccountFactory(
            external_account_id="  external-123  "
        )

        assert account.external_account_id == "external-123"

    def test_save_strips_connection_error(self):
        account = PaymentProviderAccountFactory(
            connection_error="  Connection timeout  "
        )

        assert account.connection_error == "Connection timeout"

    def test_save_preserves_empty_optional_text_fields(self):
        account = PaymentProviderAccountFactory(
            external_account_id="",
            connection_error="",
        )

        assert account.external_account_id == ""
        assert account.connection_error == ""


class TestPaymentProviderAccountLifecycle:
    def test_verified_status_sets_verified_timestamp_on_save(self):
        account = PaymentProviderAccountFactory(
            status=PaymentProviderAccount.Status.VERIFIED,
            verified_at=None,
        )

        assert account.verified_at is not None
        assert account.verified_at <= timezone.now()

    def test_non_verified_status_clears_verified_timestamp_on_save(self):
        account = PaymentProviderAccountFactory(
            status=PaymentProviderAccount.Status.PENDING,
        )
        account.verified_at = timezone.now() - timedelta(days=1)
        account.save()

        assert account.verified_at is None

    @pytest.mark.parametrize(
        "status",
        [
            PaymentProviderAccount.Status.ACTIVE,
            PaymentProviderAccount.Status.SUSPENDED,
            PaymentProviderAccount.Status.INACTIVE,
            PaymentProviderAccount.Status.REJECTED,
            PaymentProviderAccount.Status.DISCONNECTED,
        ],
    )
    def test_terminal_operational_status_sets_last_status_changed_at(
        self,
        status,
    ):
        account = PaymentProviderAccountFactory(
            status=status,
            is_active=status == PaymentProviderAccount.Status.ACTIVE,
            is_default=False,
            last_status_changed_at=None,
        )

        assert account.last_status_changed_at is not None

    def test_existing_status_changed_timestamp_is_preserved(self):
        timestamp = timezone.now() - timedelta(days=3)

        account = PaymentProviderAccountFactory(
            status=PaymentProviderAccount.Status.ACTIVE,
            last_status_changed_at=timestamp,
        )

        assert account.last_status_changed_at == timestamp

    def test_non_active_status_clears_default_flag_on_save(self):
        account = PaymentProviderAccountFactory(
            status=PaymentProviderAccount.Status.PENDING,
            is_default=False,
        )

        account.status = PaymentProviderAccount.Status.SUSPENDED
        account.is_active = False
        account.is_default = True
        account.save()

        assert account.is_default is False

    def test_verified_timestamp_is_cleared_when_status_changes(self):
        account = PaymentProviderAccountFactory(verified=True)

        account.status = PaymentProviderAccount.Status.ACTIVE
        account.save()

        assert account.verified_at is None

    def test_status_change_timestamp_is_not_overwritten(self):
        account = PaymentProviderAccountFactory(
            status=PaymentProviderAccount.Status.ACTIVE,
        )
        original = account.last_status_changed_at

        account.connection_error = "Temporary provider issue"
        account.save()

        assert account.last_status_changed_at == original


class TestPaymentProviderAccountValidation:
    def test_clean_rejects_whitespace_only_account_name(self):
        account = PaymentProviderAccountFactory.build(account_name="   ")

        with pytest.raises(ValidationError) as exc_info:
            account.clean()

        assert "account_name" in exc_info.value.message_dict

    def test_clean_rejects_whitespace_only_account_reference(self):
        account = PaymentProviderAccountFactory.build(
            account_reference="   "
        )

        with pytest.raises(ValidationError) as exc_info:
            account.clean()

        assert "account_reference" in exc_info.value.message_dict

    def test_clean_rejects_inactive_default_account(self):
        account = PaymentProviderAccountFactory.build(
            status=PaymentProviderAccount.Status.ACTIVE,
            is_active=False,
            is_default=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            account.clean()

        assert "is_default" in exc_info.value.message_dict
        assert "is_active" in exc_info.value.message_dict

    def test_clean_rejects_default_account_without_active_status(self):
        account = PaymentProviderAccountFactory.build(
            status=PaymentProviderAccount.Status.PENDING,
            is_active=True,
            is_default=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            account.clean()

        assert "status" in exc_info.value.message_dict

    def test_clean_rejects_verified_account_without_timestamp(self):
        account = PaymentProviderAccountFactory.build(
            status=PaymentProviderAccount.Status.VERIFIED,
            verified_at=None,
        )

        with pytest.raises(ValidationError) as exc_info:
            account.clean()

        assert "verified_at" in exc_info.value.message_dict

    def test_clean_rejects_rejected_account_that_is_active(self):
        account = PaymentProviderAccountFactory.build(
            status=PaymentProviderAccount.Status.REJECTED,
            is_active=True,
            is_default=False,
        )

        with pytest.raises(ValidationError) as exc_info:
            account.clean()

        assert "is_active" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "status",
        [
            PaymentProviderAccount.Status.SUSPENDED,
            PaymentProviderAccount.Status.INACTIVE,
            PaymentProviderAccount.Status.REJECTED,
            PaymentProviderAccount.Status.DISCONNECTED,
        ],
    )
    def test_clean_rejects_default_account_in_disallowed_status(self, status):
        account = PaymentProviderAccountFactory.build(
            status=status,
            is_active=False,
            is_default=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            account.clean()

        assert "is_default" in exc_info.value.message_dict

    def test_clean_rejects_non_dictionary_metadata(self):
        account = PaymentProviderAccountFactory.build(metadata=["invalid"])

        with pytest.raises(ValidationError) as exc_info:
            account.clean()

        assert "metadata" in exc_info.value.message_dict

    def test_clean_accepts_valid_metadata(self):
        account = PaymentProviderAccountFactory.build(
            metadata={"region": "ng", "merchant_code": "merchant-01"}
        )

        account.clean()

    def test_clean_rejects_inactive_payment_provider(self):
        account = PaymentProviderAccountFactory()
        account.payment_provider.is_active = False
        account.payment_provider.save()

        with pytest.raises(ValidationError) as exc_info:
            account.clean()

        assert "payment_provider" in exc_info.value.message_dict

    def test_clean_rejects_active_account_when_provider_is_disabled(self):
        account = PaymentProviderAccountFactory(
            status=PaymentProviderAccount.Status.PENDING,
        )
        account.payment_provider.is_enabled = False
        account.payment_provider.save()
        account.status = PaymentProviderAccount.Status.ACTIVE

        with pytest.raises(ValidationError) as exc_info:
            account.clean()

        assert "payment_provider" in exc_info.value.message_dict

    def test_clean_rejects_unsupported_test_environment(self):
        account = PaymentProviderAccountFactory()
        account.payment_provider.is_test_mode_supported = False
        account.payment_provider.save()

        with pytest.raises(ValidationError) as exc_info:
            account.clean()

        assert "environment" in exc_info.value.message_dict

    def test_clean_rejects_unsupported_live_environment(self):
        account = PaymentProviderAccountFactory(live=True)
        account.payment_provider.is_live_mode_supported = False
        account.payment_provider.save()

        with pytest.raises(ValidationError) as exc_info:
            account.clean()

        assert "environment" in exc_info.value.message_dict

    def test_clean_rejects_inactive_organization(self):
        account = PaymentProviderAccountFactory()
        account.organization.status = "inactive"
        account.organization.save()

        with pytest.raises(ValidationError) as exc_info:
            account.clean()

        assert "organization" in exc_info.value.message_dict

    def test_clean_rejects_rejected_organization(self):
        account = PaymentProviderAccountFactory()
        account.organization.is_rejected = True
        account.organization.save()

        with pytest.raises(ValidationError) as exc_info:
            account.clean()

        assert "organization" in exc_info.value.message_dict


class TestPaymentProviderAccountDatabaseConstraints:
    def test_account_reference_is_unique_per_organization_and_provider(self):
        account = PaymentProviderAccountFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderAccountFactory(
                    organization=account.organization,
                    payment_provider=account.payment_provider,
                    account_reference=account.account_reference,
                )

    def test_same_reference_is_allowed_for_different_organizations(self):
        first = PaymentProviderAccountFactory()
        second = PaymentProviderAccountFactory(
            payment_provider=first.payment_provider,
            account_reference=first.account_reference,
        )

        assert first.organization_id != second.organization_id

    def test_same_reference_is_allowed_for_different_providers(self):
        first = PaymentProviderAccountFactory()
        second = PaymentProviderAccountFactory(
            organization=first.organization,
            account_reference=first.account_reference,
        )

        assert first.payment_provider_id != second.payment_provider_id

    def test_only_one_default_account_per_organization_provider_environment(
        self,
    ):
        account = PaymentProviderAccountFactory(default=True)

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderAccountFactory(
                    organization=account.organization,
                    payment_provider=account.payment_provider,
                    environment=account.environment,
                    status=PaymentProviderAccount.Status.ACTIVE,
                    is_active=True,
                    is_default=True,
                )

    def test_default_accounts_can_exist_in_different_environments(self):
        account = PaymentProviderAccountFactory(default=True)

        another = PaymentProviderAccountFactory(
            organization=account.organization,
            payment_provider=account.payment_provider,
            environment=PaymentProviderAccount.Environment.LIVE,
            status=PaymentProviderAccount.Status.ACTIVE,
            is_active=True,
            is_default=True,
        )

        assert account.environment != another.environment

    def test_active_status_requires_active_flag_at_database_level(self):
        account = PaymentProviderAccountFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderAccount.objects.create(
                    account_name="Invalid Active Account",
                    account_reference=f"invalid-{uuid.uuid4().hex}",
                    organization=account.organization,
                    payment_provider=account.payment_provider,
                    status=PaymentProviderAccount.Status.ACTIVE,
                    environment=PaymentProviderAccount.Environment.TEST,
                    is_active=False,
                )


class TestPaymentProviderAccountRelationships:
    def test_organization_relationship(self):
        account = PaymentProviderAccountFactory()

        assert account.organization.payment_provider_accounts.filter(
            pk=account.pk
        ).exists()

    def test_payment_provider_relationship(self):
        account = PaymentProviderAccountFactory()

        assert account.payment_provider.provider_accounts.filter(
            pk=account.pk
        ).exists()

    def test_created_by_relationship(self):
        account = PaymentProviderAccountFactory(with_creator=True)

        assert account.created_by is not None
        assert account in account.created_by.created_payment_provider_accounts.all()

    def test_updated_by_relationship(self):
        account = PaymentProviderAccountFactory(with_updater=True)

        assert account.updated_by is not None
        assert account in account.updated_by.updated_payment_provider_accounts.all()

    def test_deleting_creator_sets_created_by_to_null(self):
        account = PaymentProviderAccountFactory(with_creator=True)
        creator = account.created_by

        creator.delete()
        account.refresh_from_db()

        assert account.created_by is None

    def test_deleting_updater_sets_updated_by_to_null(self):
        account = PaymentProviderAccountFactory(with_updater=True)
        updater = account.updated_by

        updater.delete()
        account.refresh_from_db()

        assert account.updated_by is None


class TestPaymentProviderAccountPersistence:
    def test_save_persists_field_updates(self):
        account = PaymentProviderAccountFactory()

        account.account_name = "Updated Merchant Account"
        account.external_account_id = "provider-account-456"
        account.metadata = {"region": "ng"}
        account.save()
        account.refresh_from_db()

        assert account.account_name == "Updated Merchant Account"
        assert account.external_account_id == "provider-account-456"
        assert account.metadata == {"region": "ng"}

    def test_save_updates_updated_at(self):
        account = PaymentProviderAccountFactory()
        previous_updated_at = account.updated_at

        account.account_name = "Updated Account Name"
        account.save()

        assert account.updated_at >= previous_updated_at

    def test_refresh_from_db_restores_persisted_values(self):
        account = PaymentProviderAccountFactory()
        original_name = account.account_name

        account.account_name = "Unsaved Name"
        account.refresh_from_db()

        assert account.account_name == original_name

    def test_queryset_update_does_not_run_model_save_logic(self):
        account = PaymentProviderAccountFactory()
        account.verified_at = timezone.now() - timedelta(days=1)
        account.save()

        PaymentProviderAccount.objects.filter(pk=account.pk).update(
            status=PaymentProviderAccount.Status.ACTIVE
        )

        account.refresh_from_db()

        assert account.status == PaymentProviderAccount.Status.ACTIVE
        assert account.verified_at is not None