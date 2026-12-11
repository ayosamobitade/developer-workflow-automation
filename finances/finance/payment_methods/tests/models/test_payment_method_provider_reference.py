from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_methods.models.audit_and_synchronization.payment_method_provider_reference import (
    PaymentMethodProviderReference,
)
from core.finance.payment_methods.models.core_payment_method.payment_method_provider import (
    PaymentMethodProvider,
)
from core.finance.payment_methods.tests.factories.alternative_payment_method_details_factory import (
    PaymentMethodFactory,
)
from core.finance.payment_methods.tests.factories.payment_method_provider_reference_factory import (
    PaymentMethodProviderFactory,
    PaymentMethodProviderReferenceFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentMethodProviderReferenceCreation:
    def test_factory_creates_valid_reference(self):
        reference = PaymentMethodProviderReferenceFactory()

        assert reference.pk is not None
        assert reference.payment_method_id is not None
        assert reference.provider_id is not None
        assert reference.reference
        assert reference.reference_type == (
            PaymentMethodProviderReference.ReferenceType.PAYMENT_METHOD
        )
        assert reference.environment == (
            PaymentMethodProviderReference.Environment.PRODUCTION
        )
        assert reference.status == PaymentMethodProviderReference.Status.ACTIVE
        assert reference.is_active is True

    def test_factory_creates_related_provider(self):
        reference = PaymentMethodProviderReferenceFactory()

        assert isinstance(reference.provider, PaymentMethodProvider)
        assert reference.provider.name
        assert reference.provider.code

    def test_factory_creates_related_payment_method(self):
        reference = PaymentMethodProviderReferenceFactory()

        assert reference.payment_method is not None

    def test_uuid_primary_key_is_generated(self):
        reference = PaymentMethodProviderReferenceFactory()

        assert reference.id is not None
        assert reference.pk == reference.id

    def test_timestamps_are_populated(self):
        reference = PaymentMethodProviderReferenceFactory()

        assert reference.created_at is not None
        assert reference.updated_at is not None

    def test_default_values_are_applied(self):
        payment_method = PaymentMethodFactory()
        provider = PaymentMethodProviderFactory()

        reference = PaymentMethodProviderReference.objects.create(
            payment_method=payment_method,
            provider=provider,
            reference="provider-reference-defaults",
        )

        assert reference.reference_type == (
            PaymentMethodProviderReference.ReferenceType.PAYMENT_METHOD
        )
        assert reference.environment == (
            PaymentMethodProviderReference.Environment.PRODUCTION
        )
        assert reference.status == PaymentMethodProviderReference.Status.ACTIVE
        assert reference.is_primary is False
        assert reference.is_active is True
        assert reference.provider_metadata == {}
        assert reference.provider_name == ""
        assert reference.provider_customer_reference == ""
        assert reference.provider_account_reference == ""
        assert reference.last_synchronized_at is None
        assert reference.expires_at is None

    def test_optional_fields_can_be_blank_or_null(self):
        reference = PaymentMethodProviderReferenceFactory(
            provider_name="",
            provider_customer_reference="",
            provider_account_reference="",
            provider_metadata={},
            last_synchronized_at=None,
            expires_at=None,
        )

        assert reference.provider_name == ""
        assert reference.provider_customer_reference == ""
        assert reference.provider_account_reference == ""
        assert reference.provider_metadata == {}
        assert reference.last_synchronized_at is None
        assert reference.expires_at is None

    def test_provider_metadata_is_persisted(self):
        metadata = {
            "integration": "gateway_x",
            "external_status": "linked",
            "features": ["recurring", "refunds"],
        }

        reference = PaymentMethodProviderReferenceFactory(
            provider_metadata=metadata,
        )
        reference.refresh_from_db()

        assert reference.provider_metadata == metadata

    def test_provider_name_snapshot_is_independent_of_provider_name(self):
        reference = PaymentMethodProviderReferenceFactory(
            provider_name="Historical Provider Name",
        )

        reference.provider.name = "Renamed Provider"
        reference.provider.save()

        reference.refresh_from_db()

        assert reference.provider.name == "Renamed Provider"
        assert reference.provider_name == "Historical Provider Name"


class TestPaymentMethodProviderReferenceChoices:
    @pytest.mark.parametrize(
        "reference_type",
        PaymentMethodProviderReference.ReferenceType.values,
    )
    def test_all_reference_types_are_valid(self, reference_type):
        reference = PaymentMethodProviderReferenceFactory.build(
            reference_type=reference_type,
        )

        reference.full_clean()

        assert reference.reference_type == reference_type

    @pytest.mark.parametrize(
        "environment",
        PaymentMethodProviderReference.Environment.values,
    )
    def test_all_environments_are_valid(self, environment):
        reference = PaymentMethodProviderReferenceFactory.build(
            environment=environment,
        )

        reference.full_clean()

        assert reference.environment == environment

    @pytest.mark.parametrize(
        "status,is_active",
        [
            (PaymentMethodProviderReference.Status.ACTIVE, True),
            (PaymentMethodProviderReference.Status.PENDING, True),
            (PaymentMethodProviderReference.Status.INACTIVE, False),
            (PaymentMethodProviderReference.Status.EXPIRED, False),
            (PaymentMethodProviderReference.Status.REVOKED, False),
            (PaymentMethodProviderReference.Status.FAILED, False),
        ],
    )
    def test_valid_status_and_active_combinations(self, status, is_active):
        reference = PaymentMethodProviderReferenceFactory.build(
            status=status,
            is_active=is_active,
            is_primary=False,
        )

        reference.full_clean()

        assert reference.status == status
        assert reference.is_active is is_active

    @pytest.mark.parametrize(
        "reference_type",
        ["INVALID", "payment_method", "", "UNKNOWN"],
    )
    def test_invalid_reference_type_is_rejected(self, reference_type):
        reference = PaymentMethodProviderReferenceFactory.build(
            reference_type=reference_type,
        )

        with pytest.raises(ValidationError) as exc_info:
            reference.full_clean()

        assert "reference_type" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "environment",
        ["INVALID", "production", "", "LOCAL"],
    )
    def test_invalid_environment_is_rejected(self, environment):
        reference = PaymentMethodProviderReferenceFactory.build(
            environment=environment,
        )

        with pytest.raises(ValidationError) as exc_info:
            reference.full_clean()

        assert "environment" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "status",
        ["INVALID", "active", "", "UNKNOWN"],
    )
    def test_invalid_status_is_rejected(self, status):
        reference = PaymentMethodProviderReferenceFactory.build(
            status=status,
        )

        with pytest.raises(ValidationError) as exc_info:
            reference.full_clean()

        assert "status" in exc_info.value.message_dict

    def test_choice_values_are_normalized_to_uppercase(self):
        reference = PaymentMethodProviderReferenceFactory.build(
            reference_type="payment_method",
            environment="sandbox",
            status="active",
        )

        reference.full_clean()

        assert reference.reference_type == "PAYMENT_METHOD"
        assert reference.environment == "SANDBOX"
        assert reference.status == "ACTIVE"


class TestPaymentMethodProviderReferenceValidation:
    def test_reference_is_required(self):
        reference = PaymentMethodProviderReferenceFactory.build(
            reference="",
        )

        with pytest.raises(ValidationError) as exc_info:
            reference.full_clean()

        assert "reference" in exc_info.value.message_dict

    def test_whitespace_only_reference_is_rejected(self):
        reference = PaymentMethodProviderReferenceFactory.build(
            reference="   ",
        )

        with pytest.raises(ValidationError) as exc_info:
            reference.full_clean()

        assert "reference" in exc_info.value.message_dict

    def test_reference_and_snapshot_fields_are_trimmed_on_save(self):
        reference = PaymentMethodProviderReferenceFactory.build(
            reference="  external-reference-123  ",
            provider_name="  Example Provider  ",
            provider_customer_reference="  customer-123  ",
            provider_account_reference="  account-123  ",
        )

        reference.save()

        assert reference.reference == "external-reference-123"
        assert reference.provider_name == "Example Provider"
        assert reference.provider_customer_reference == "customer-123"
        assert reference.provider_account_reference == "account-123"

    def test_primary_reference_must_be_active(self):
        reference = PaymentMethodProviderReferenceFactory.build(
            is_primary=True,
            is_active=False,
            status=PaymentMethodProviderReference.Status.INACTIVE,
        )

        with pytest.raises(ValidationError) as exc_info:
            reference.full_clean()

        assert "is_primary" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "status",
        [
            PaymentMethodProviderReference.Status.INACTIVE,
            PaymentMethodProviderReference.Status.EXPIRED,
            PaymentMethodProviderReference.Status.REVOKED,
            PaymentMethodProviderReference.Status.FAILED,
        ],
    )
    def test_inactive_status_cannot_be_marked_active(self, status):
        reference = PaymentMethodProviderReferenceFactory.build(
            status=status,
            is_active=True,
            is_primary=False,
        )

        with pytest.raises(ValidationError) as exc_info:
            reference.full_clean()

        assert "is_active" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "status",
        [
            PaymentMethodProviderReference.Status.ACTIVE,
            PaymentMethodProviderReference.Status.PENDING,
        ],
    )
    def test_active_or_pending_status_cannot_be_marked_inactive(self, status):
        reference = PaymentMethodProviderReferenceFactory.build(
            status=status,
            is_active=False,
            is_primary=False,
        )

        with pytest.raises(ValidationError) as exc_info:
            reference.full_clean()

        assert "is_active" in exc_info.value.message_dict

    def test_provider_metadata_must_be_a_dictionary(self):
        reference = PaymentMethodProviderReferenceFactory.build(
            provider_metadata=["invalid", "metadata"],
        )

        with pytest.raises(ValidationError) as exc_info:
            reference.full_clean()

        assert "provider_metadata" in exc_info.value.message_dict

    def test_provider_metadata_rejects_string(self):
        reference = PaymentMethodProviderReferenceFactory.build(
            provider_metadata="invalid",
        )

        with pytest.raises(ValidationError) as exc_info:
            reference.full_clean()

        assert "provider_metadata" in exc_info.value.message_dict

    def test_synchronization_cannot_occur_after_expiration(self):
        now = timezone.now()
        reference = PaymentMethodProviderReferenceFactory.build(
            last_synchronized_at=now,
            expires_at=now - timedelta(seconds=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            reference.full_clean()

        assert "last_synchronized_at" in exc_info.value.message_dict

    def test_synchronization_before_expiration_is_valid(self):
        now = timezone.now()
        reference = PaymentMethodProviderReferenceFactory.build(
            last_synchronized_at=now,
            expires_at=now + timedelta(days=1),
        )

        reference.full_clean()

        assert reference.last_synchronized_at < reference.expires_at

    def test_synchronization_equal_to_expiration_is_valid(self):
        now = timezone.now()
        reference = PaymentMethodProviderReferenceFactory.build(
            last_synchronized_at=now,
            expires_at=now,
        )

        reference.full_clean()

        assert reference.last_synchronized_at == reference.expires_at

    def test_expiration_without_synchronization_is_valid(self):
        reference = PaymentMethodProviderReferenceFactory.build(
            last_synchronized_at=None,
            expires_at=timezone.now() - timedelta(days=1),
        )

        reference.full_clean()

        assert reference.last_synchronized_at is None

    def test_synchronization_without_expiration_is_valid(self):
        reference = PaymentMethodProviderReferenceFactory.build(
            last_synchronized_at=timezone.now(),
            expires_at=None,
        )

        reference.full_clean()

        assert reference.expires_at is None

    def test_save_runs_model_validation(self):
        reference = PaymentMethodProviderReferenceFactory.build(
            reference="",
        )

        with pytest.raises(ValidationError):
            reference.save()

        assert reference.pk is not None
        assert not PaymentMethodProviderReference.objects.filter(
            pk=reference.pk,
        ).exists()


class TestPaymentMethodProviderReferenceConstraints:
    def test_provider_reference_must_be_unique_per_provider_and_environment(
        self,
    ):
        reference = PaymentMethodProviderReferenceFactory()

        duplicate = PaymentMethodProviderReferenceFactory.build(
            payment_method=PaymentMethodFactory(),
            provider=reference.provider,
            environment=reference.environment,
            reference=reference.reference,
        )

        with pytest.raises(ValidationError):
            duplicate.full_clean()

    def test_same_reference_can_exist_for_different_providers(self):
        first = PaymentMethodProviderReferenceFactory()

        second = PaymentMethodProviderReferenceFactory(
            payment_method=first.payment_method,
            provider=PaymentMethodProviderFactory(),
            environment=first.environment,
            reference=first.reference,
        )

        assert first.reference == second.reference
        assert first.provider_id != second.provider_id

    def test_same_reference_can_exist_in_different_environments(self):
        first = PaymentMethodProviderReferenceFactory()

        second = PaymentMethodProviderReferenceFactory(
            payment_method=first.payment_method,
            provider=first.provider,
            environment=PaymentMethodProviderReference.Environment.SANDBOX,
            reference=first.reference,
        )

        assert first.reference == second.reference
        assert first.environment != second.environment

    def test_only_one_active_primary_reference_per_method_provider_environment(
        self,
    ):
        first = PaymentMethodProviderReferenceFactory(primary=True)

        duplicate_primary = PaymentMethodProviderReferenceFactory.build(
            payment_method=first.payment_method,
            provider=first.provider,
            environment=first.environment,
            reference="another-primary-reference",
            primary=True,
        )

        with pytest.raises(ValidationError):
            duplicate_primary.full_clean()

    def test_primary_references_can_exist_for_different_providers(self):
        first = PaymentMethodProviderReferenceFactory(primary=True)

        second = PaymentMethodProviderReferenceFactory(
            payment_method=first.payment_method,
            provider=PaymentMethodProviderFactory(),
            environment=first.environment,
            primary=True,
        )

        assert first.is_primary is True
        assert second.is_primary is True
        assert first.provider_id != second.provider_id

    def test_primary_references_can_exist_in_different_environments(self):
        first = PaymentMethodProviderReferenceFactory(primary=True)

        second = PaymentMethodProviderReferenceFactory(
            payment_method=first.payment_method,
            provider=first.provider,
            environment=PaymentMethodProviderReference.Environment.SANDBOX,
            primary=True,
        )

        assert first.is_primary is True
        assert second.is_primary is True
        assert first.environment != second.environment

    def test_inactive_reference_does_not_conflict_with_active_primary(self):
        first = PaymentMethodProviderReferenceFactory(primary=True)

        inactive = PaymentMethodProviderReferenceFactory(
            payment_method=first.payment_method,
            provider=first.provider,
            environment=first.environment,
            status=PaymentMethodProviderReference.Status.INACTIVE,
            is_active=False,
            is_primary=False,
        )

        assert first.is_primary is True
        assert inactive.is_primary is False

    def test_database_rejects_duplicate_provider_reference(self):
        reference = PaymentMethodProviderReferenceFactory()

        duplicate = PaymentMethodProviderReference(
            payment_method=PaymentMethodFactory(),
            provider=reference.provider,
            reference=reference.reference,
            environment=reference.environment,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentMethodProviderReference.objects.bulk_create([duplicate])

    def test_database_rejects_inactive_primary_reference(self):
        reference = PaymentMethodProviderReferenceFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentMethodProviderReference.objects.filter(
                    pk=reference.pk,
                ).update(
                    is_primary=True,
                    is_active=False,
                )

    def test_database_rejects_duplicate_active_primary_reference(self):
        first = PaymentMethodProviderReferenceFactory(primary=True)

        duplicate = PaymentMethodProviderReference(
            payment_method=first.payment_method,
            provider=first.provider,
            reference="duplicate-primary-reference",
            environment=first.environment,
            status=PaymentMethodProviderReference.Status.ACTIVE,
            is_active=True,
            is_primary=True,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentMethodProviderReference.objects.bulk_create([duplicate])


class TestPaymentMethodProviderReferenceProperties:
    def test_is_expired_is_false_without_expiration(self):
        reference = PaymentMethodProviderReferenceFactory(
            expires_at=None,
        )

        assert reference.is_expired is False

    def test_is_expired_is_false_for_future_expiration(self):
        reference = PaymentMethodProviderReferenceFactory(
            expires_at=timezone.now() + timedelta(days=1),
        )

        assert reference.is_expired is False

    def test_is_expired_is_true_for_past_expiration(self):
        reference = PaymentMethodProviderReferenceFactory(
            expired_by_date=True,
        )

        assert reference.is_expired is True

    def test_is_expired_is_true_at_or_before_current_time(self):
        reference = PaymentMethodProviderReferenceFactory(
            last_synchronized_at=None,
            expires_at=timezone.now(),
        )

        assert reference.is_expired is True

    def test_is_usable_for_active_unexpired_reference(self):
        reference = PaymentMethodProviderReferenceFactory(
            status=PaymentMethodProviderReference.Status.ACTIVE,
            is_active=True,
            expires_at=timezone.now() + timedelta(days=1),
        )

        assert reference.is_usable is True

    def test_is_usable_is_false_for_inactive_reference(self):
        reference = PaymentMethodProviderReferenceFactory(
            inactive=True,
        )

        assert reference.is_usable is False

    def test_is_usable_is_false_for_pending_reference(self):
        reference = PaymentMethodProviderReferenceFactory(
            pending=True,
        )

        assert reference.is_usable is False

    def test_is_usable_is_false_for_expired_status(self):
        reference = PaymentMethodProviderReferenceFactory(
            expired=True,
        )

        assert reference.is_usable is False

    def test_is_usable_is_false_for_expired_timestamp(self):
        reference = PaymentMethodProviderReferenceFactory(
            expired_by_date=True,
        )

        assert reference.is_usable is False

    def test_has_provider_metadata_is_true_when_metadata_exists(self):
        reference = PaymentMethodProviderReferenceFactory(
            provider_metadata={"external_id": "ext-123"},
        )

        assert reference.has_provider_metadata is True

    def test_has_provider_metadata_is_false_for_empty_metadata(self):
        reference = PaymentMethodProviderReferenceFactory(
            without_metadata=True,
        )

        assert reference.has_provider_metadata is False


class TestPaymentMethodProviderReferenceStringRepresentation:
    def test_string_representation_uses_provider_name_snapshot(self):
        reference = PaymentMethodProviderReferenceFactory(
            provider_name="Example Gateway",
            reference="external-123",
            reference_type=(
                PaymentMethodProviderReference.ReferenceType.PAYMENT_METHOD
            ),
        )

        assert str(reference) == (
            "Example Gateway PAYMENT_METHOD reference external-123"
        )

    def test_string_representation_falls_back_to_provider_id(self):
        reference = PaymentMethodProviderReferenceFactory(
            provider_name="",
            reference="external-456",
        )

        assert str(reference) == (
            f"{reference.provider_id} PAYMENT_METHOD reference external-456"
        )

    def test_string_representation_uses_primary_key_when_reference_is_empty(
        self,
    ):
        reference = PaymentMethodProviderReferenceFactory.build(
            reference="",
        )

        assert str(reference) == (
            f"{reference.provider.name} PAYMENT_METHOD reference {reference.pk}"
        )

    def test_string_representation_uses_unknown_when_provider_id_is_missing(
        self,
    ):
        reference = PaymentMethodProviderReferenceFactory.build(
            provider=None,
            provider_name="",
            reference="external-789",
        )

        assert str(reference) == (
            "unknown PAYMENT_METHOD reference external-789"
        )


class TestPaymentMethodProviderReferenceRelationships:
    def test_payment_method_related_name_returns_references(self):
        payment_method = PaymentMethodFactory()

        first = PaymentMethodProviderReferenceFactory(
            payment_method=payment_method,
        )
        second = PaymentMethodProviderReferenceFactory(
            payment_method=payment_method,
            provider=PaymentMethodProviderFactory(),
        )

        references = payment_method.provider_references.all()

        assert first in references
        assert second in references
        assert references.count() == 2

    def test_provider_related_name_returns_references(self):
        provider = PaymentMethodProviderFactory()

        first = PaymentMethodProviderReferenceFactory(provider=provider)
        second = PaymentMethodProviderReferenceFactory(
            provider=provider,
            payment_method=PaymentMethodFactory(),
            environment=PaymentMethodProviderReference.Environment.SANDBOX,
        )

        references = provider.payment_method_references.all()

        assert first in references
        assert second in references
        assert references.count() == 2

    def test_deleting_payment_method_cascades_to_references(self):
        reference = PaymentMethodProviderReferenceFactory()
        reference_id = reference.pk
        payment_method = reference.payment_method

        payment_method.delete()

        assert not PaymentMethodProviderReference.objects.filter(
            pk=reference_id,
        ).exists()

    def test_provider_deletion_is_protected(self):
        reference = PaymentMethodProviderReferenceFactory()
        provider_id = reference.provider_id

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                reference.provider.delete()

        assert PaymentMethodProvider.objects.filter(
            pk=provider_id,
        ).exists()


class TestPaymentMethodProviderReferenceModelMetadata:
    def test_model_uses_expected_database_table(self):
        assert (
            PaymentMethodProviderReference._meta.db_table
            == "finance_payment_method_provider_references"
        )

    def test_model_uses_expected_verbose_names(self):
        assert (
            PaymentMethodProviderReference._meta.verbose_name
            == "Payment Method Provider Reference"
        )
        assert (
            PaymentMethodProviderReference._meta.verbose_name_plural
            == "Payment Method Provider References"
        )

    def test_model_default_ordering_is_newest_first(self):
        assert PaymentMethodProviderReference._meta.ordering == (
            "-created_at",
            "-id",
        )

    def test_model_has_expected_indexes(self):
        index_names = {
            index.name
            for index in PaymentMethodProviderReference._meta.indexes
        }

        assert index_names == {
            "fpmpr_method_provider_idx",
            "fpmpr_provider_ref_idx",
            "fpmpr_provider_env_status_idx",
            "fpmpr_method_primary_idx",
            "fpmpr_status_expiry_idx",
        }

    def test_model_has_expected_constraints(self):
        constraint_names = {
            constraint.name
            for constraint in PaymentMethodProviderReference._meta.constraints
        }

        assert constraint_names == {
            "fpmpr_unique_provider_reference",
            "fpmpr_unique_active_primary",
            "fpmpr_valid_reference_type",
            "fpmpr_valid_environment",
            "fpmpr_valid_status",
            "fpmpr_primary_must_be_active",
        }

    def test_queryset_orders_newest_first(self):
        older = PaymentMethodProviderReferenceFactory()
        newer = PaymentMethodProviderReferenceFactory()

        ordered = list(PaymentMethodProviderReference.objects.all())

        assert ordered.index(newer) < ordered.index(older)


class TestPaymentMethodProviderReferenceFactoryTraits:
    def test_factory_traits_create_expected_statuses(self):
        inactive = PaymentMethodProviderReferenceFactory(inactive=True)
        expired = PaymentMethodProviderReferenceFactory(expired=True)
        revoked = PaymentMethodProviderReferenceFactory(revoked=True)
        failed = PaymentMethodProviderReferenceFactory(failed=True)
        pending = PaymentMethodProviderReferenceFactory(pending=True)

        assert inactive.status == PaymentMethodProviderReference.Status.INACTIVE
        assert inactive.is_active is False
        assert expired.status == PaymentMethodProviderReference.Status.EXPIRED
        assert expired.is_active is False
        assert revoked.status == PaymentMethodProviderReference.Status.REVOKED
        assert revoked.is_active is False
        assert failed.status == PaymentMethodProviderReference.Status.FAILED
        assert failed.is_active is False
        assert pending.status == PaymentMethodProviderReference.Status.PENDING
        assert pending.is_active is True

    def test_factory_traits_create_expected_reference_types(self):
        customer = PaymentMethodProviderReferenceFactory(
            customer_reference=True,
        )
        account = PaymentMethodProviderReferenceFactory(
            account_reference=True,
        )
        token = PaymentMethodProviderReferenceFactory(
            token_reference=True,
        )
        instrument = PaymentMethodProviderReferenceFactory(
            instrument_reference=True,
        )
        subscription = PaymentMethodProviderReferenceFactory(
            subscription_reference=True,
        )
        mandate = PaymentMethodProviderReferenceFactory(
            mandate_reference=True,
        )
        other = PaymentMethodProviderReferenceFactory(
            other_reference=True,
        )

        assert customer.reference_type == (
            PaymentMethodProviderReference.ReferenceType.CUSTOMER
        )
        assert account.reference_type == (
            PaymentMethodProviderReference.ReferenceType.ACCOUNT
        )
        assert token.reference_type == (
            PaymentMethodProviderReference.ReferenceType.TOKEN
        )
        assert instrument.reference_type == (
            PaymentMethodProviderReference.ReferenceType.INSTRUMENT
        )
        assert subscription.reference_type == (
            PaymentMethodProviderReference.ReferenceType.SUBSCRIPTION
        )
        assert mandate.reference_type == (
            PaymentMethodProviderReference.ReferenceType.MANDATE
        )
        assert other.reference_type == (
            PaymentMethodProviderReference.ReferenceType.OTHER
        )

    def test_factory_environment_traits(self):
        sandbox = PaymentMethodProviderReferenceFactory(sandbox=True)
        test = PaymentMethodProviderReferenceFactory(test_environment=True)
        development = PaymentMethodProviderReferenceFactory(
            development=True,
        )
        other = PaymentMethodProviderReferenceFactory(
            other_environment=True,
        )

        assert sandbox.environment == (
            PaymentMethodProviderReference.Environment.SANDBOX
        )
        assert test.environment == (
            PaymentMethodProviderReference.Environment.TEST
        )
        assert development.environment == (
            PaymentMethodProviderReference.Environment.DEVELOPMENT
        )
        assert other.environment == (
            PaymentMethodProviderReference.Environment.OTHER
        )

    def test_factory_expiration_traits(self):
        with_expiration = PaymentMethodProviderReferenceFactory(
            with_expiration=True,
        )
        expired_by_date = PaymentMethodProviderReferenceFactory(
            expired_by_date=True,
        )

        assert with_expiration.expires_at > timezone.now()
        assert expired_by_date.expires_at < timezone.now()
        assert expired_by_date.last_synchronized_at is None

    def test_factory_without_synchronization_trait(self):
        reference = PaymentMethodProviderReferenceFactory(
            without_synchronization=True,
        )

        assert reference.last_synchronized_at is None

    def test_factory_with_synchronization_trait(self):
        reference = PaymentMethodProviderReferenceFactory(
            with_synchronization=True,
        )

        assert reference.last_synchronized_at is not None