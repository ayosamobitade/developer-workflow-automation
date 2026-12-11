import uuid
from datetime import timedelta
from unittest.mock import patch

import pytest
from django.apps import apps
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_methods.models.audit_and_synchronization.payment_method_provider_reference import (
    PaymentMethodProviderReference,
)
from core.finance.payment_methods.services.audit_and_synchronization.payment_method_provider_reference_service import (
    PaymentMethodProviderReferenceService,
)
from core.finance.payment_methods.tests.factories.alternative_payment_method_details_factory import (
    PaymentMethodFactory,
)


pytestmark = pytest.mark.django_db


Reference = PaymentMethodProviderReference
Service = PaymentMethodProviderReferenceService
Environment = Reference.Environment
ReferenceType = Reference.ReferenceType
Status = Reference.Status


def create_provider():
    """
    Create a valid PaymentMethodProvider without depending on a provider
    factory that is not available in the project.
    """
    provider_model = apps.get_model(
        "core_payment_method",
        "PaymentMethodProvider",
    )

    values = {}

    for field in provider_model._meta.concrete_fields:
        if field.primary_key or field.auto_created:
            continue

        if field.has_default() or field.null or field.blank:
            continue

        if field.is_relation:
            related_model = field.remote_field.model
            if related_model == provider_model:
                continue
            raise AssertionError(
                "PaymentMethodProvider has a required relation that must "
                "be supplied by its project factory."
            )

        internal_type = field.get_internal_type()

        if field.choices:
            values[field.name] = field.choices[0][0]
        elif internal_type in {"CharField", "TextField", "SlugField"}:
            value = f"test-{field.name}-{uuid.uuid4().hex}"
            if getattr(field, "max_length", None):
                value = value[: field.max_length]
            values[field.name] = value
        elif internal_type in {
            "IntegerField",
            "PositiveIntegerField",
            "PositiveSmallIntegerField",
            "SmallIntegerField",
            "BigIntegerField",
            "PositiveBigIntegerField",
        }:
            values[field.name] = 1
        elif internal_type in {"FloatField", "DecimalField"}:
            values[field.name] = 1
        elif internal_type == "BooleanField":
            values[field.name] = False
        elif internal_type == "JSONField":
            values[field.name] = {}
        else:
            raise AssertionError(
                f"Unsupported required provider field: {field.name} "
                f"({internal_type})."
            )

    return provider_model.objects.create(**values)


def create_reference(**overrides):
    payment_method = overrides.pop("payment_method", None)
    provider = overrides.pop("provider", None)

    if payment_method is None:
        payment_method = PaymentMethodFactory()

    if provider is None:
        provider = create_provider()

    defaults = {
        "payment_method": payment_method,
        "provider": provider,
        "provider_name": "Test Provider",
        "reference_type": ReferenceType.PAYMENT_METHOD,
        "reference": f"provider-ref-{uuid.uuid4().hex}",
        "environment": Environment.PRODUCTION,
        "status": Status.ACTIVE,
        "is_primary": False,
        "is_active": True,
        "provider_metadata": {},
    }
    defaults.update(overrides)

    return Service.create(**defaults)


class TestPaymentMethodProviderReferenceServiceCreate:
    def test_create_with_model_instances(self):
        payment_method = PaymentMethodFactory()
        provider = create_provider()

        reference = Service.create(
            payment_method=payment_method,
            provider=provider,
            provider_name="Example Provider",
            reference_type=ReferenceType.CUSTOMER,
            reference="customer-123",
            environment=Environment.SANDBOX,
            provider_customer_reference="customer-456",
            provider_account_reference="account-789",
        )

        assert reference.pk is not None
        assert reference.payment_method == payment_method
        assert reference.provider == provider
        assert reference.provider_name == "Example Provider"
        assert reference.reference_type == ReferenceType.CUSTOMER
        assert reference.reference == "customer-123"
        assert reference.environment == Environment.SANDBOX
        assert reference.provider_customer_reference == "customer-456"
        assert reference.provider_account_reference == "account-789"
        assert Reference.objects.filter(pk=reference.pk).exists()

    def test_create_with_foreign_key_ids(self):
        payment_method = PaymentMethodFactory()
        provider = create_provider()

        reference = Service.create(
            payment_method_id=payment_method.pk,
            provider_id=provider.pk,
            reference="provider-ref-by-id",
        )

        assert reference.payment_method_id == payment_method.pk
        assert reference.provider_id == provider.pk

    def test_create_uses_model_defaults(self):
        reference = create_reference()

        assert reference.reference_type == ReferenceType.PAYMENT_METHOD
        assert reference.environment == Environment.PRODUCTION
        assert reference.status == Status.ACTIVE
        assert reference.is_primary is False
        assert reference.is_active is True
        assert reference.provider_metadata == {}
        assert reference.last_synchronized_at is None
        assert reference.expires_at is None

    def test_create_accepts_non_sensitive_metadata(self):
        metadata = {
            "region": "NG",
            "supports_recurring": True,
            "features": ["refunds", "subscriptions"],
            "configuration": {
                "version": 2,
                "enabled": True,
            },
        }

        reference = create_reference(provider_metadata=metadata)

        assert reference.provider_metadata == metadata

    def test_create_primary_reference(self):
        reference = create_reference(is_primary=True)

        assert reference.is_primary is True
        assert reference.is_active is True

    def test_create_primary_clears_existing_primary_in_same_scope(self):
        payment_method = PaymentMethodFactory()
        provider = create_provider()

        existing = create_reference(
            payment_method=payment_method,
            provider=provider,
            reference="existing-primary",
            is_primary=True,
        )

        replacement = create_reference(
            payment_method=payment_method,
            provider=provider,
            reference="replacement-primary",
            is_primary=True,
        )

        existing.refresh_from_db()

        assert existing.is_primary is False
        assert replacement.is_primary is True

    def test_create_primary_does_not_clear_another_environment(self):
        payment_method = PaymentMethodFactory()
        provider = create_provider()

        production = create_reference(
            payment_method=payment_method,
            provider=provider,
            reference="production-primary",
            environment=Environment.PRODUCTION,
            is_primary=True,
        )
        sandbox = create_reference(
            payment_method=payment_method,
            provider=provider,
            reference="sandbox-primary",
            environment=Environment.SANDBOX,
            is_primary=True,
        )

        production.refresh_from_db()

        assert production.is_primary is True
        assert sandbox.is_primary is True

    def test_create_primary_does_not_clear_another_provider(self):
        payment_method = PaymentMethodFactory()
        first_provider = create_provider()
        second_provider = create_provider()

        first = create_reference(
            payment_method=payment_method,
            provider=first_provider,
            reference="first-provider-primary",
            is_primary=True,
        )
        second = create_reference(
            payment_method=payment_method,
            provider=second_provider,
            reference="second-provider-primary",
            is_primary=True,
        )

        first.refresh_from_db()

        assert first.is_primary is True
        assert second.is_primary is True

    def test_create_requires_payment_method(self):
        provider = create_provider()

        with pytest.raises(ValidationError) as exc_info:
            Service.create(
                provider=provider,
                reference="missing-payment-method",
            )

        assert "payment_method" in exc_info.value.message_dict
        assert Reference.objects.count() == 0

    def test_create_requires_provider(self):
        payment_method = PaymentMethodFactory()

        with pytest.raises(ValidationError) as exc_info:
            Service.create(
                payment_method=payment_method,
                reference="missing-provider",
            )

        assert "provider" in exc_info.value.message_dict
        assert Reference.objects.count() == 0

    @pytest.mark.parametrize(
        "field",
        ["id", "pk", "created_at", "updated_at"],
    )
    def test_create_rejects_protected_fields(self, field):
        with pytest.raises(ValidationError) as exc_info:
            create_reference(**{field: uuid.uuid4()})

        assert "protected_fields" in exc_info.value.message_dict
        assert Reference.objects.count() == 0

    @pytest.mark.parametrize(
        "field",
        [
            "unknown_field",
            "owner",
            "credentials",
            "access_token",
            "password",
            "provider_secret",
        ],
    )
    def test_create_rejects_unsupported_fields(self, field):
        with pytest.raises(ValidationError) as exc_info:
            create_reference(**{field: "unsupported"})

        assert "unsupported_fields" in exc_info.value.message_dict
        assert Reference.objects.count() == 0

    def test_create_rejects_invalid_reference_type(self):
        with pytest.raises(ValidationError):
            create_reference(reference_type="INVALID_TYPE")

        assert Reference.objects.count() == 0

    def test_create_rejects_invalid_environment(self):
        with pytest.raises(ValidationError):
            create_reference(environment="INVALID_ENVIRONMENT")

        assert Reference.objects.count() == 0

    def test_create_rejects_invalid_status(self):
        with pytest.raises(ValidationError):
            create_reference(status="INVALID_STATUS")

        assert Reference.objects.count() == 0

    def test_create_rejects_empty_reference(self):
        with pytest.raises(ValidationError) as exc_info:
            create_reference(reference="")

        assert "reference" in exc_info.value.message_dict
        assert Reference.objects.count() == 0

    def test_create_normalizes_string_fields(self):
        reference = create_reference(
            provider_name="  Provider Name  ",
            reference="  external-reference  ",
            provider_customer_reference="  customer-123  ",
            provider_account_reference="  account-456  ",
            reference_type="customer",
            environment="sandbox",
            status="active",
        )

        assert reference.provider_name == "Provider Name"
        assert reference.reference == "external-reference"
        assert reference.provider_customer_reference == "customer-123"
        assert reference.provider_account_reference == "account-456"
        assert reference.reference_type == ReferenceType.CUSTOMER
        assert reference.environment == Environment.SANDBOX
        assert reference.status == Status.ACTIVE

    def test_create_rejects_non_dictionary_metadata(self):
        with pytest.raises(ValidationError) as exc_info:
            create_reference(provider_metadata=["invalid"])

        assert "provider_metadata" in exc_info.value.message_dict
        assert Reference.objects.count() == 0

    def test_create_rejects_duplicate_provider_reference(self):
        payment_method = PaymentMethodFactory()
        provider = create_provider()

        create_reference(
            payment_method=payment_method,
            provider=provider,
            reference="duplicate-reference",
            environment=Environment.PRODUCTION,
        )

        with pytest.raises(ValidationError):
            create_reference(
                payment_method=PaymentMethodFactory(),
                provider=provider,
                reference="duplicate-reference",
                environment=Environment.PRODUCTION,
            )

        assert Reference.objects.count() == 1

    def test_same_reference_is_allowed_in_another_environment(self):
        payment_method = PaymentMethodFactory()
        provider = create_provider()

        production = create_reference(
            payment_method=payment_method,
            provider=provider,
            reference="shared-reference",
            environment=Environment.PRODUCTION,
        )
        sandbox = create_reference(
            payment_method=payment_method,
            provider=provider,
            reference="shared-reference",
            environment=Environment.SANDBOX,
        )

        assert production.pk != sandbox.pk
        assert Reference.objects.count() == 2

    def test_create_rejects_inactive_primary_reference(self):
        with pytest.raises(ValidationError):
            create_reference(
                is_primary=True,
                is_active=False,
                status=Status.INACTIVE,
            )

        assert Reference.objects.count() == 0

    def test_create_rejects_inconsistent_status_and_active_flag(self):
        with pytest.raises(ValidationError):
            create_reference(
                status=Status.REVOKED,
                is_active=True,
            )

        assert Reference.objects.count() == 0

    def test_create_rejects_sync_timestamp_after_expiration(self):
        now = timezone.now()

        with pytest.raises(ValidationError):
            create_reference(
                last_synchronized_at=now,
                expires_at=now - timedelta(minutes=1),
            )

        assert Reference.objects.count() == 0

    def test_create_runs_model_validation(self):
        with patch.object(
            Reference,
            "full_clean",
            autospec=True,
            wraps=Reference.full_clean,
        ) as full_clean:
            reference = create_reference()

        assert reference.pk is not None
        assert full_clean.call_count >= 1


class TestPaymentMethodProviderReferenceServiceUpdate:
    def test_update_reference_fields(self):
        reference = create_reference()

        updated = Service.update(
            reference.pk,
            provider_name="Updated Provider",
            reference_type=ReferenceType.CUSTOMER,
            reference="updated-reference",
            provider_customer_reference="customer-updated",
            provider_account_reference="account-updated",
        )

        reference.refresh_from_db()

        assert updated.pk == reference.pk
        assert reference.provider_name == "Updated Provider"
        assert reference.reference_type == ReferenceType.CUSTOMER
        assert reference.reference == "updated-reference"
        assert reference.provider_customer_reference == "customer-updated"
        assert reference.provider_account_reference == "account-updated"

    def test_update_multiple_fields(self):
        reference = create_reference()

        updated = Service.update(
            reference.pk,
            provider_name="New Provider Name",
            reference_type=ReferenceType.SUBSCRIPTION,
            environment=Environment.TEST,
            provider_metadata={"region": "US"},
        )

        assert updated.provider_name == "New Provider Name"
        assert updated.reference_type == ReferenceType.SUBSCRIPTION
        assert updated.environment == Environment.TEST
        assert updated.provider_metadata == {"region": "US"}

    def test_update_rejects_empty_update(self):
        reference = create_reference()

        with pytest.raises(ValidationError):
            Service.update(reference.pk)

        reference.refresh_from_db()
        assert reference.reference_type == ReferenceType.PAYMENT_METHOD

    def test_update_rejects_protected_fields(self):
        reference = create_reference()

        with pytest.raises(ValidationError) as exc_info:
            Service.update(reference.pk, updated_at=timezone.now())

        assert "protected_fields" in exc_info.value.message_dict

    def test_update_rejects_unsupported_fields(self):
        reference = create_reference()

        with pytest.raises(ValidationError) as exc_info:
            Service.update(reference.pk, credentials="not-allowed")

        assert "unsupported_fields" in exc_info.value.message_dict

    def test_update_rejects_invalid_reference_type(self):
        reference = create_reference()

        with pytest.raises(ValidationError):
            Service.update(reference.pk, reference_type="INVALID")

        reference.refresh_from_db()
        assert reference.reference_type == ReferenceType.PAYMENT_METHOD

    def test_update_rejects_invalid_environment(self):
        reference = create_reference()

        with pytest.raises(ValidationError):
            Service.update(reference.pk, environment="INVALID")

        reference.refresh_from_db()
        assert reference.environment == Environment.PRODUCTION

    def test_update_rejects_invalid_status(self):
        reference = create_reference()

        with pytest.raises(ValidationError):
            Service.update(reference.pk, status="INVALID")

        reference.refresh_from_db()
        assert reference.status == Status.ACTIVE

    def test_update_rejects_invalid_metadata(self):
        reference = create_reference()
        original_metadata = reference.provider_metadata.copy()

        with pytest.raises(ValidationError):
            Service.update(reference.pk, provider_metadata=["invalid"])

        reference.refresh_from_db()
        assert reference.provider_metadata == original_metadata

    def test_update_rejects_missing_reference_id(self):
        with pytest.raises(ValidationError):
            Service.update(None, reference="updated-reference")

    def test_update_rejects_unknown_reference_id(self):
        with pytest.raises(ValidationError):
            Service.update(uuid.uuid4(), reference="updated-reference")

    def test_update_can_reassign_payment_method(self):
        reference = create_reference()
        new_payment_method = PaymentMethodFactory()

        updated = Service.update(
            reference.pk,
            payment_method=new_payment_method,
        )

        assert updated.payment_method_id == new_payment_method.pk

    def test_update_can_reassign_provider(self):
        reference = create_reference()
        new_provider = create_provider()

        updated = Service.update(
            reference.pk,
            provider=new_provider,
        )

        assert updated.provider_id == new_provider.pk

    def test_update_does_not_change_relations_by_default(self):
        reference = create_reference()
        original_payment_method_id = reference.payment_method_id
        original_provider_id = reference.provider_id

        updated = Service.update(
            reference.pk,
            provider_name="Updated Name",
        )

        assert updated.payment_method_id == original_payment_method_id
        assert updated.provider_id == original_provider_id

    def test_update_replaces_existing_primary_in_target_scope(self):
        payment_method = PaymentMethodFactory()
        provider = create_provider()

        existing_primary = create_reference(
            payment_method=payment_method,
            provider=provider,
            reference="existing-primary",
            is_primary=True,
        )
        candidate = create_reference(
            payment_method=payment_method,
            provider=provider,
            reference="candidate-primary",
        )

        updated = Service.update(candidate.pk, is_primary=True)
        existing_primary.refresh_from_db()

        assert updated.is_primary is True
        assert existing_primary.is_primary is False

    def test_update_primary_scope_uses_target_environment(self):
        payment_method = PaymentMethodFactory()
        provider = create_provider()

        production_primary = create_reference(
            payment_method=payment_method,
            provider=provider,
            reference="production-primary",
            environment=Environment.PRODUCTION,
            is_primary=True,
        )
        sandbox_reference = create_reference(
            payment_method=payment_method,
            provider=provider,
            reference="sandbox-reference",
            environment=Environment.SANDBOX,
        )

        Service.update(sandbox_reference.pk, is_primary=True)
        production_primary.refresh_from_db()

        assert production_primary.is_primary is True

    def test_update_rolls_back_primary_replacement_on_validation_error(self):
        payment_method = PaymentMethodFactory()
        provider = create_provider()

        existing_primary = create_reference(
            payment_method=payment_method,
            provider=provider,
            reference="existing-primary",
            is_primary=True,
        )
        candidate = create_reference(
            payment_method=payment_method,
            provider=provider,
            reference="candidate",
        )

        with pytest.raises(ValidationError):
            Service.update(
                candidate.pk,
                is_primary=True,
                reference="",
            )

        existing_primary.refresh_from_db()
        candidate.refresh_from_db()

        assert existing_primary.is_primary is True
        assert candidate.is_primary is False

    def test_update_strips_model_normalized_fields(self):
        reference = create_reference()

        updated = Service.update(
            reference.pk,
            provider_name="  Updated Provider  ",
            reference="  updated-reference  ",
        )

        assert updated.provider_name == "Updated Provider"
        assert updated.reference == "updated-reference"

    def test_update_returns_persisted_model_instance(self):
        reference = create_reference()

        updated = Service.update(
            reference.pk,
            provider_name="Persisted Provider",
        )

        assert isinstance(updated, Reference)
        assert Reference.objects.filter(
            pk=updated.pk,
            provider_name="Persisted Provider",
        ).exists()

    def test_update_is_atomic(self):
        assert hasattr(Service.update, "atomic")


class TestPaymentMethodProviderReferenceServiceDelete:
    def test_delete_removes_reference(self):
        reference = create_reference()
        reference_id = reference.pk

        result = Service.delete(reference_id)

        assert result is True
        assert not Reference.objects.filter(pk=reference_id).exists()

    def test_delete_preserves_payment_method(self):
        reference = create_reference()
        payment_method = reference.payment_method
        payment_method_id = payment_method.pk

        Service.delete(reference.pk)

        assert payment_method.__class__.objects.filter(
            pk=payment_method_id
        ).exists()

    def test_delete_preserves_provider(self):
        reference = create_reference()
        provider = reference.provider
        provider_id = provider.pk

        Service.delete(reference.pk)

        assert provider.__class__.objects.filter(pk=provider_id).exists()

    def test_delete_does_not_delete_other_references(self):
        first = create_reference()
        second = create_reference()

        Service.delete(first.pk)

        assert Reference.objects.filter(pk=second.pk).exists()
        assert Reference.objects.count() == 1

    def test_delete_rejects_missing_id(self):
        with pytest.raises(ValidationError) as exc_info:
            Service.delete(None)

        assert "reference_id" in exc_info.value.message_dict

    def test_delete_rejects_unknown_id(self):
        with pytest.raises(ValidationError):
            Service.delete(uuid.uuid4())

    def test_delete_is_atomic(self):
        assert hasattr(Service.delete, "atomic")


class TestPaymentMethodProviderReferenceServicePrimary:
    def test_set_primary(self):
        reference = create_reference()

        updated = Service.set_primary(reference.pk)

        assert updated.is_primary is True
        assert updated.is_active is True

    def test_set_primary_replaces_existing_primary(self):
        payment_method = PaymentMethodFactory()
        provider = create_provider()

        existing = create_reference(
            payment_method=payment_method,
            provider=provider,
            reference="existing",
            is_primary=True,
        )
        replacement = create_reference(
            payment_method=payment_method,
            provider=provider,
            reference="replacement",
        )

        Service.set_primary(replacement.pk)
        existing.refresh_from_db()

        assert existing.is_primary is False
        assert replacement.is_primary is True

    def test_set_primary_does_not_clear_other_environment(self):
        payment_method = PaymentMethodFactory()
        provider = create_provider()

        production = create_reference(
            payment_method=payment_method,
            provider=provider,
            reference="production",
            environment=Environment.PRODUCTION,
            is_primary=True,
        )
        sandbox = create_reference(
            payment_method=payment_method,
            provider=provider,
            reference="sandbox",
            environment=Environment.SANDBOX,
        )

        Service.set_primary(sandbox.pk)
        production.refresh_from_db()

        assert production.is_primary is True
        assert sandbox.is_primary is True

    def test_set_primary_rejects_inactive_reference(self):
        reference = create_reference(
            status=Status.INACTIVE,
            is_active=False,
        )

        with pytest.raises(ValidationError) as exc_info:
            Service.set_primary(reference.pk)

        assert "is_primary" in exc_info.value.message_dict

    def test_set_primary_rejects_inactive_status(self):
        reference = create_reference(
            status=Status.FAILED,
            is_active=False,
        )

        with pytest.raises(ValidationError) as exc_info:
            Service.set_primary(reference.pk)

        assert "status" in exc_info.value.message_dict

    def test_set_primary_rejects_expired_reference(self):
        reference = create_reference(
            expires_at=timezone.now() - timedelta(minutes=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            Service.set_primary(reference.pk)

        assert "expires_at" in exc_info.value.message_dict

    def test_set_primary_accepts_pending_reference(self):
        reference = create_reference(status=Status.PENDING)

        updated = Service.set_primary(reference.pk)

        assert updated.is_primary is True
        assert updated.status == Status.PENDING

    def test_clear_primary(self):
        reference = create_reference(is_primary=True)

        updated = Service.clear_primary(reference.pk)

        assert updated.is_primary is False
        assert updated.is_active is True

    def test_clear_primary_preserves_other_fields(self):
        reference = create_reference(
            is_primary=True,
            provider_name="Original Provider",
            provider_metadata={"region": "NG"},
        )

        updated = Service.clear_primary(reference.pk)

        assert updated.provider_name == "Original Provider"
        assert updated.provider_metadata == {"region": "NG"}
        assert updated.status == Status.ACTIVE

    def test_primary_methods_reject_unknown_reference(self):
        unknown_id = uuid.uuid4()

        with pytest.raises(ValidationError):
            Service.set_primary(unknown_id)

        with pytest.raises(ValidationError):
            Service.clear_primary(unknown_id)


class TestPaymentMethodProviderReferenceServiceLifecycle:
    @pytest.mark.parametrize(
        ("status", "expected_active", "expected_primary"),
        [
            (Status.ACTIVE, True, True),
            (Status.PENDING, True, True),
            (Status.INACTIVE, False, False),
            (Status.EXPIRED, False, False),
            (Status.REVOKED, False, False),
            (Status.FAILED, False, False),
        ],
    )
    def test_set_status_updates_lifecycle(
        self,
        status,
        expected_active,
        expected_primary,
    ):
        reference = create_reference(is_primary=True)

        updated = Service.set_status(reference.pk, status)

        assert updated.status == status
        assert updated.is_active is expected_active
        assert updated.is_primary is expected_primary

    def test_set_status_normalizes_case_and_whitespace(self):
        reference = create_reference()

        updated = Service.set_status(reference.pk, " pending ")

        assert updated.status == Status.PENDING
        assert updated.is_active is True

    @pytest.mark.parametrize(
        "invalid_status",
        [None, 1, True, [], {}, "UNKNOWN"],
    )
    def test_set_status_rejects_invalid_values(self, invalid_status):
        reference = create_reference()

        with pytest.raises(ValidationError):
            Service.set_status(reference.pk, invalid_status)

        reference.refresh_from_db()
        assert reference.status == Status.ACTIVE

    def test_activate(self):
        reference = create_reference(
            status=Status.INACTIVE,
            is_active=False,
        )

        updated = Service.activate(reference.pk)

        assert updated.status == Status.ACTIVE
        assert updated.is_active is True
        assert updated.is_primary is False

    def test_activate_preserves_other_fields(self):
        reference = create_reference(
            status=Status.REVOKED,
            is_active=False,
            provider_name="Provider",
            provider_metadata={"region": "NG"},
        )

        updated = Service.activate(reference.pk)

        assert updated.provider_name == "Provider"
        assert updated.provider_metadata == {"region": "NG"}

    def test_deactivate(self):
        reference = create_reference(is_primary=True)

        updated = Service.deactivate(reference.pk)

        assert updated.status == Status.INACTIVE
        assert updated.is_active is False
        assert updated.is_primary is False

    def test_deactivate_preserves_reference_identifier(self):
        reference = create_reference(reference="preserved-identifier")

        updated = Service.deactivate(reference.pk)

        assert updated.reference == "preserved-identifier"

    def test_revoke(self):
        reference = create_reference(is_primary=True)

        updated = Service.revoke(reference.pk)

        assert updated.status == Status.REVOKED
        assert updated.is_active is False
        assert updated.is_primary is False

    def test_expire_with_explicit_timestamp(self):
        reference = create_reference(is_primary=True)
        expired_at = timezone.now() - timedelta(days=1)

        updated = Service.expire(reference.pk, expired_at=expired_at)

        assert updated.status == Status.EXPIRED
        assert updated.is_active is False
        assert updated.is_primary is False
        assert updated.expires_at == expired_at

    def test_expire_defaults_to_current_time(self):
        reference = create_reference()

        before = timezone.now()
        updated = Service.expire(reference.pk)
        after = timezone.now()

        assert before <= updated.expires_at <= after
        assert updated.status == Status.EXPIRED
        assert updated.is_active is False

    def test_expire_rejects_timestamp_before_last_sync(self):
        synchronized_at = timezone.now()
        reference = create_reference(
            last_synchronized_at=synchronized_at,
        )

        with pytest.raises(ValidationError):
            Service.expire(
                reference.pk,
                expired_at=synchronized_at - timedelta(minutes=1),
            )

        reference.refresh_from_db()
        assert reference.status == Status.ACTIVE
        assert reference.is_active is True

    def test_lifecycle_methods_reject_unknown_reference(self):
        unknown_id = uuid.uuid4()

        for operation in (
            Service.activate,
            Service.deactivate,
            Service.revoke,
            Service.expire,
        ):
            with pytest.raises(ValidationError):
                operation(unknown_id)


class TestPaymentMethodProviderReferenceServiceSynchronization:
    def test_mark_synchronized_with_explicit_timestamp(self):
        reference = create_reference()
        synchronized_at = timezone.now() - timedelta(minutes=5)

        updated = Service.mark_synchronized(
            reference.pk,
            synchronized_at=synchronized_at,
        )

        assert updated.last_synchronized_at == synchronized_at

    def test_mark_synchronized_defaults_to_current_time(self):
        reference = create_reference()

        before = timezone.now()
        updated = Service.mark_synchronized(reference.pk)
        after = timezone.now()

        assert before <= updated.last_synchronized_at <= after

    def test_mark_synchronized_rejects_timestamp_after_expiration(self):
        expires_at = timezone.now()
        reference = create_reference(
            expires_at=expires_at,
        )

        with pytest.raises(ValidationError) as exc_info:
            Service.mark_synchronized(
                reference.pk,
                synchronized_at=expires_at + timedelta(seconds=1),
            )

        assert "last_synchronized_at" in exc_info.value.message_dict

        reference.refresh_from_db()
        assert reference.last_synchronized_at is None

    def test_mark_synchronized_rejects_unknown_reference(self):
        with pytest.raises(ValidationError):
            Service.mark_synchronized(uuid.uuid4())


class TestPaymentMethodProviderReferenceServiceMetadata:
    def test_update_metadata_merges_by_default(self):
        reference = create_reference(
            provider_metadata={
                "region": "NG",
                "supports_refunds": False,
                "existing": "preserved",
            },
        )

        updated = Service.update_metadata(
            reference.pk,
            {
                "supports_refunds": True,
                "new_key": "new-value",
            },
        )

        assert updated.provider_metadata == {
            "region": "NG",
            "supports_refunds": True,
            "existing": "preserved",
            "new_key": "new-value",
        }

    def test_update_metadata_replaces_when_merge_is_false(self):
        reference = create_reference(
            provider_metadata={
                "region": "NG",
                "existing": "value",
            },
        )

        updated = Service.update_metadata(
            reference.pk,
            {"region": "US"},
            merge=False,
        )

        assert updated.provider_metadata == {"region": "US"}

    def test_update_metadata_merges_empty_dictionary(self):
        original = {"region": "NG", "enabled": True}
        reference = create_reference(provider_metadata=original)

        updated = Service.update_metadata(reference.pk, {})

        assert updated.provider_metadata == original

    def test_update_metadata_replaces_with_empty_dictionary(self):
        reference = create_reference(
            provider_metadata={"region": "NG"},
        )

        updated = Service.update_metadata(
            reference.pk,
            {},
            merge=False,
        )

        assert updated.provider_metadata == {}

    @pytest.mark.parametrize(
        "invalid_metadata",
        [None, [], (), "metadata", 123],
    )
    def test_update_metadata_rejects_non_dictionary(self, invalid_metadata):
        reference = create_reference()

        with pytest.raises(ValidationError) as exc_info:
            Service.update_metadata(reference.pk, invalid_metadata)

        assert "provider_metadata" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "invalid_merge",
        [None, 0, 1, "true", "false", [], {}],
    )
    def test_update_metadata_rejects_non_boolean_merge(self, invalid_merge):
        reference = create_reference()

        with pytest.raises(ValidationError) as exc_info:
            Service.update_metadata(
                reference.pk,
                {"key": "value"},
                merge=invalid_merge,
            )

        assert "merge" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "sensitive_key",
        [
            "access_token",
            "account_number",
            "api_key",
            "authorization",
            "bank_account_number",
            "card_number",
            "client_secret",
            "credentials",
            "cvv",
            "iban",
            "otp",
            "password",
            "pin",
            "private_key",
            "refresh_token",
            "routing_number",
            "secret",
            "token",
        ],
    )
    def test_update_metadata_rejects_sensitive_keys(self, sensitive_key):
        reference = create_reference()

        with pytest.raises(ValidationError) as exc_info:
            Service.update_metadata(
                reference.pk,
                {sensitive_key: "sensitive-value"},
            )

        assert "provider_metadata" in exc_info.value.message_dict
        reference.refresh_from_db()
        assert reference.provider_metadata == {}

    @pytest.mark.parametrize(
        "sensitive_key",
        [
            "provider_access_token",
            "merchant_secret",
            "user_password",
            "customer_pin",
            "verification_otp",
        ],
    )
    def test_update_metadata_rejects_sensitive_key_suffixes(
        self,
        sensitive_key,
    ):
        reference = create_reference()

        with pytest.raises(ValidationError):
            Service.update_metadata(
                reference.pk,
                {sensitive_key: "sensitive-value"},
            )

        reference.refresh_from_db()
        assert reference.provider_metadata == {}

    def test_update_metadata_checks_nested_dictionaries(self):
        reference = create_reference()

        with pytest.raises(ValidationError):
            Service.update_metadata(
                reference.pk,
                {
                    "configuration": {
                        "credentials": {
                            "api_key": "secret-value",
                        }
                    }
                },
            )

        reference.refresh_from_db()
        assert reference.provider_metadata == {}

    def test_update_metadata_checks_dictionaries_inside_lists(self):
        reference = create_reference()

        with pytest.raises(ValidationError):
            Service.update_metadata(
                reference.pk,
                {
                    "events": [
                        {"event": "created"},
                        {"access_token": "secret-value"},
                    ]
                },
            )

        reference.refresh_from_db()
        assert reference.provider_metadata == {}

    def test_update_metadata_normalizes_sensitive_key_format(self):
        reference = create_reference()

        with pytest.raises(ValidationError):
            Service.update_metadata(
                reference.pk,
                {"  API-KEY  ": "secret-value"},
            )

        reference.refresh_from_db()
        assert reference.provider_metadata == {}

    def test_update_metadata_does_not_mutate_input(self):
        reference = create_reference()
        supplied_metadata = {
            "nested": {
                "items": ["one", "two"],
            },
        }
        original = {
            "nested": {
                "items": ["one", "two"],
            },
        }

        Service.update_metadata(reference.pk, supplied_metadata)

        assert supplied_metadata == original

    def test_update_metadata_does_not_share_nested_mutable_objects(self):
        reference = create_reference()
        supplied_metadata = {
            "nested": {
                "items": ["one"],
            },
        }

        updated = Service.update_metadata(
            reference.pk,
            supplied_metadata,
        )
        supplied_metadata["nested"]["items"].append("two")

        assert updated.provider_metadata["nested"]["items"] == ["one"]

    def test_clear_metadata(self):
        reference = create_reference(
            provider_metadata={
                "region": "NG",
                "enabled": True,
            },
        )

        updated = Service.clear_metadata(reference.pk)

        reference.refresh_from_db()

        assert updated.provider_metadata == {}
        assert reference.provider_metadata == {}

    def test_clear_metadata_preserves_other_fields(self):
        reference = create_reference(
            provider_name="Provider Name",
            reference="preserved-reference",
            provider_metadata={"region": "NG"},
        )

        updated = Service.clear_metadata(reference.pk)

        assert updated.provider_name == "Provider Name"
        assert updated.reference == "preserved-reference"
        assert updated.status == Status.ACTIVE

    def test_metadata_operations_reject_unknown_reference(self):
        unknown_id = uuid.uuid4()

        with pytest.raises(ValidationError):
            Service.update_metadata(unknown_id, {"region": "NG"})

        with pytest.raises(ValidationError):
            Service.clear_metadata(unknown_id)


class TestPaymentMethodProviderReferenceServiceExpiration:
    def test_set_expiration(self):
        reference = create_reference()
        expires_at = timezone.now() + timedelta(days=30)

        updated = Service.set_expiration(reference.pk, expires_at)

        assert updated.expires_at == expires_at

    def test_set_expiration_can_clear_timestamp(self):
        reference = create_reference(
            expires_at=timezone.now() + timedelta(days=30),
        )

        updated = Service.set_expiration(reference.pk, None)

        assert updated.expires_at is None

    def test_set_expiration_rejects_before_last_synchronization(self):
        synchronized_at = timezone.now()
        reference = create_reference(
            last_synchronized_at=synchronized_at,
        )

        with pytest.raises(ValidationError):
            Service.set_expiration(
                reference.pk,
                synchronized_at - timedelta(seconds=1),
            )

        reference.refresh_from_db()
        assert reference.expires_at is None

    def test_set_expiration_accepts_timestamp_equal_to_last_sync(self):
        synchronized_at = timezone.now()
        reference = create_reference(
            last_synchronized_at=synchronized_at,
        )

        updated = Service.set_expiration(
            reference.pk,
            synchronized_at,
        )

        assert updated.expires_at == synchronized_at

    def test_set_expiration_rejects_unknown_reference(self):
        with pytest.raises(ValidationError):
            Service.set_expiration(
                uuid.uuid4(),
                timezone.now(),
            )


class TestPaymentMethodProviderReferenceServiceQueries:
    def test_get_by_id_returns_reference(self):
        reference = create_reference()

        result = Service.get_by_id(reference.pk)

        assert result.pk == reference.pk

    def test_get_by_id_returns_none_for_unknown_id(self):
        assert Service.get_by_id(uuid.uuid4()) is None

    def test_get_for_payment_method(self):
        payment_method = PaymentMethodFactory()
        first = create_reference(
            payment_method=payment_method,
        )
        second = create_reference(
            payment_method=payment_method,
        )
        create_reference()

        results = Service.get_for_payment_method(payment_method)

        assert {item.pk for item in results} == {first.pk, second.pk}

    def test_get_for_provider(self):
        provider = create_provider()
        first = create_reference(provider=provider)
        second = create_reference(provider=provider)
        create_reference()

        results = Service.get_for_provider(provider)

        assert {item.pk for item in results} == {first.pk, second.pk}

    def test_get_by_provider_reference(self):
        provider = create_provider()
        reference = create_reference(
            provider=provider,
            reference="lookup-reference",
            environment=Environment.SANDBOX,
        )

        result = Service.get_by_provider_reference(
            provider,
            "lookup-reference",
            environment=Environment.SANDBOX,
        )

        assert result.pk == reference.pk

    def test_get_by_provider_reference_without_environment(self):
        provider = create_provider()
        reference = create_reference(
            provider=provider,
            reference="lookup-default-environment",
        )

        result = Service.get_by_provider_reference(
            provider,
            "lookup-default-environment",
        )

        assert result.pk == reference.pk

    def test_get_primary_for_payment_method(self):
        payment_method = PaymentMethodFactory()
        provider = create_provider()
        primary = create_reference(
            payment_method=payment_method,
            provider=provider,
            is_primary=True,
        )
        create_reference(payment_method=payment_method, provider=provider)

        results = Service.get_primary_for_payment_method(
            payment_method,
            provider=provider,
        )

        assert primary.pk in {item.pk for item in results}

    def test_get_usable_returns_active_unexpired_references(self):
        usable = create_reference()
        create_reference(
            status=Status.PENDING,
        )
        create_reference(
            status=Status.INACTIVE,
            is_active=False,
        )
        create_reference(
            expires_at=timezone.now() - timedelta(minutes=1),
        )

        results = Service.get_usable()

        assert usable.pk in {item.pk for item in results}

    def test_get_expired_returns_expired_references(self):
        expired = create_reference(
            expires_at=timezone.now() - timedelta(days=1),
        )
        create_reference(
            expires_at=timezone.now() + timedelta(days=1),
        )

        results = Service.get_expired()

        assert expired.pk in {item.pk for item in results}

    def test_search_finds_reference(self):
        reference = create_reference(
            provider_name="Searchable Provider",
            reference="searchable-external-id",
        )

        results = Service.search("searchable-external-id")

        assert reference.pk in {item.pk for item in results}

    def test_get_by_provider_reference_respects_environment(self):
        payment_method = PaymentMethodFactory()
        provider = create_provider()

        production = create_reference(
            payment_method=payment_method,
            provider=provider,
            reference="same-external-id-production",
            environment=Environment.PRODUCTION,
        )
        sandbox = create_reference(
            payment_method=payment_method,
            provider=provider,
            reference="same-external-id-sandbox",
            environment=Environment.SANDBOX,
        )

        production_result = Service.get_by_provider_reference(
            provider,
            production.reference,
            environment=Environment.PRODUCTION,
        )
        sandbox_result = Service.get_by_provider_reference(
            provider,
            sandbox.reference,
            environment=Environment.SANDBOX,
        )

        assert production_result.pk == production.pk
        assert sandbox_result.pk == sandbox.pk


class TestPaymentMethodProviderReferenceServiceFieldValidation:
    def test_validate_fields_accepts_all_writable_fields(self):
        payment_method = PaymentMethodFactory()
        provider = create_provider()

        values = {
            "payment_method": payment_method,
            "payment_method_id": payment_method.pk,
            "provider": provider,
            "provider_id": provider.pk,
            "provider_name": "Provider",
            "reference_type": ReferenceType.PAYMENT_METHOD,
            "reference": "provider-reference",
            "environment": Environment.PRODUCTION,
            "status": Status.ACTIVE,
            "is_primary": False,
            "is_active": True,
            "provider_customer_reference": "customer-reference",
            "provider_account_reference": "account-reference",
            "provider_metadata": {"region": "NG"},
            "last_synchronized_at": None,
            "expires_at": None,
        }

        Service._validate_fields(values)

    def test_validate_fields_accepts_empty_dictionary(self):
        Service._validate_fields({})

    @pytest.mark.parametrize(
        "protected_field",
        ["id", "pk", "created_at", "updated_at"],
    )
    def test_validate_fields_rejects_protected_fields(self, protected_field):
        with pytest.raises(ValidationError) as exc_info:
            Service._validate_fields(
                {protected_field: uuid.uuid4()}
            )

        assert "protected_fields" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "unsupported_field",
        [
            "owner",
            "credentials",
            "access_token",
            "password",
            "provider_secret",
            "unknown_field",
        ],
    )
    def test_validate_fields_rejects_unsupported_fields(
        self,
        unsupported_field,
    ):
        with pytest.raises(ValidationError) as exc_info:
            Service._validate_fields(
                {unsupported_field: "not-supported"}
            )

        assert "unsupported_fields" in exc_info.value.message_dict

    def test_validate_fields_reports_protected_and_unsupported_fields(self):
        with pytest.raises(ValidationError) as exc_info:
            Service._validate_fields(
                {
                    "created_at": timezone.now(),
                    "unknown_field": "value",
                }
            )

        assert "protected_fields" in exc_info.value.message_dict
        assert "unsupported_fields" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "invalid_values",
        [None, [], (), "values", 123],
    )
    def test_validate_fields_rejects_non_dictionary(self, invalid_values):
        with pytest.raises(ValidationError):
            Service._validate_fields(invalid_values)

    def test_validate_fields_rejects_non_dictionary_metadata(self):
        with pytest.raises(ValidationError) as exc_info:
            Service._validate_fields(
                {"provider_metadata": ["invalid"]}
            )

        assert "provider_metadata" in exc_info.value.message_dict

    def test_validate_fields_rejects_sensitive_metadata(self):
        with pytest.raises(ValidationError) as exc_info:
            Service._validate_fields(
                {
                    "provider_metadata": {
                        "nested": {
                            "api_key": "secret",
                        }
                    }
                }
            )

        assert "provider_metadata" in exc_info.value.message_dict


class TestPaymentMethodProviderReferenceServiceTransactions:
    def test_create_is_atomic(self):
        assert hasattr(Service.create, "atomic")

    def test_update_is_atomic(self):
        assert hasattr(Service.update, "atomic")

    def test_delete_is_atomic(self):
        assert hasattr(Service.delete, "atomic")

    def test_set_primary_is_atomic(self):
        assert hasattr(Service.set_primary, "atomic")

    def test_set_status_is_atomic(self):
        assert hasattr(Service.set_status, "atomic")

    def test_update_metadata_is_atomic(self):
        assert hasattr(Service.update_metadata, "atomic")

    def test_failed_update_does_not_persist_partial_changes(self):
        reference = create_reference(
            provider_name="Original Provider",
            reference="original-reference",
        )

        with pytest.raises(ValidationError):
            Service.update(
                reference.pk,
                provider_name="Changed Provider",
                reference="",
            )

        reference.refresh_from_db()

        assert reference.provider_name == "Original Provider"
        assert reference.reference == "original-reference"

    def test_failed_metadata_update_does_not_persist_partial_changes(self):
        reference = create_reference(
            provider_metadata={"original": "value"},
        )

        with pytest.raises(ValidationError):
            Service.update_metadata(
                reference.pk,
                {"nested": {"password": "secret"}},
            )

        reference.refresh_from_db()
        assert reference.provider_metadata == {"original": "value"}

    def test_failed_primary_update_rolls_back_existing_primary(self):
        payment_method = PaymentMethodFactory()
        provider = create_provider()

        primary = create_reference(
            payment_method=payment_method,
            provider=provider,
            reference="current-primary",
            is_primary=True,
        )
        candidate = create_reference(
            payment_method=payment_method,
            provider=provider,
            reference="candidate",
        )

        with pytest.raises(ValidationError):
            Service.update(
                candidate.pk,
                is_primary=True,
                status=Status.INACTIVE,
            )

        primary.refresh_from_db()
        candidate.refresh_from_db()

        assert primary.is_primary is True
        assert candidate.is_primary is False


class TestPaymentMethodProviderReferenceServiceLocking:
    def test_locked_lookup_uses_selector_queryset(self):
        reference = create_reference()

        with patch.object(
            Service.selector,
            "get_queryset",
            wraps=Service.selector.get_queryset,
        ) as selector_queryset:
            result = Service._get_locked_reference(reference.pk)

        assert result.pk == reference.pk
        selector_queryset.assert_called_once()

    def test_locked_lookup_rejects_none_id(self):
        with pytest.raises(ValidationError) as exc_info:
            Service._get_locked_reference(None)

        assert "reference_id" in exc_info.value.message_dict

    def test_locked_lookup_rejects_unknown_id(self):
        with pytest.raises(ValidationError) as exc_info:
            Service._get_locked_reference(uuid.uuid4())

        assert "reference_id" in exc_info.value.message_dict


class TestPaymentMethodProviderReferenceServiceIntegration:
    def test_create_update_and_delete(self):
        payment_method = PaymentMethodFactory()
        provider = create_provider()

        reference = Service.create(
            payment_method=payment_method,
            provider=provider,
            reference="integration-reference",
        )

        updated = Service.update(
            reference.pk,
            provider_name="Integration Provider",
            provider_metadata={"region": "NG"},
        )

        assert updated.provider_name == "Integration Provider"
        assert updated.provider_metadata == {"region": "NG"}

        reference_id = updated.pk
        assert Service.delete(reference_id) is True
        assert not Reference.objects.filter(pk=reference_id).exists()

    def test_create_update_and_clear_metadata(self):
        reference = create_reference(
            provider_metadata={"region": "NG"},
        )

        updated = Service.update_metadata(
            reference.pk,
            {"supports_refunds": True},
        )

        assert updated.provider_metadata == {
            "region": "NG",
            "supports_refunds": True,
        }

        cleared = Service.clear_metadata(reference.pk)

        assert cleared.provider_metadata == {}

    def test_primary_selection_and_lifecycle(self):
        payment_method = PaymentMethodFactory()
        provider = create_provider()

        first = create_reference(
            payment_method=payment_method,
            provider=provider,
            reference="integration-first",
            is_primary=True,
        )
        second = create_reference(
            payment_method=payment_method,
            provider=provider,
            reference="integration-second",
        )

        Service.set_primary(second.pk)
        first.refresh_from_db()

        assert first.is_primary is False
        assert second.is_primary is True

        revoked = Service.revoke(second.pk)

        assert revoked.is_primary is False
        assert revoked.is_active is False
        assert revoked.status == Status.REVOKED

    def test_service_does_not_delete_central_payment_method(self):
        reference = create_reference()
        payment_method = reference.payment_method
        payment_method_id = payment_method.pk

        Service.delete(reference.pk)

        assert payment_method.__class__.objects.filter(
            pk=payment_method_id
        ).exists()

    def test_service_does_not_store_provider_credentials(self):
        reference = create_reference()

        sensitive_fields = [
            "access_token",
            "refresh_token",
            "provider_secret",
            "password",
            "pin",
            "raw_account_number",
            "card_number",
        ]

        for field in sensitive_fields:
            with pytest.raises(ValidationError):
                Service.update(
                    reference.pk,
                    **{field: "sensitive-value"},
                )

        reference.refresh_from_db()

        assert reference.provider_metadata == {}
        assert not hasattr(reference, "access_token")
        assert not hasattr(reference, "provider_secret")


class TestPaymentMethodProviderReferenceServiceModelCompatibility:
    def test_service_model_matches_provider_reference_model(self):
        assert Service.model is Reference

    def test_service_selector_matches_provider_reference_selector(self):
        from core.finance.payment_methods.selectors.audit_and_synchronization.payment_method_provider_reference_selector import (
            PaymentMethodProviderReferenceSelector,
        )

        assert Service.selector is PaymentMethodProviderReferenceSelector

    def test_service_writable_fields_match_concrete_model_fields(self):
        model_field_names = {
            field.name
            for field in Reference._meta.get_fields()
            if getattr(field, "concrete", False)
        }

        assert Service.WRITABLE_FIELDS <= model_field_names

    def test_service_protected_fields_are_not_writable(self):
        assert not (
            Service.WRITABLE_FIELDS & Service.PROTECTED_FIELDS
        )

    def test_model_expiration_and_usability_properties(self):
        usable = create_reference()
        expired = create_reference(
            expires_at=timezone.now() - timedelta(minutes=1),
        )
        inactive = create_reference(
            status=Status.INACTIVE,
            is_active=False,
        )

        assert usable.is_usable is True
        assert usable.is_expired is False
        assert expired.is_expired is True
        assert expired.is_usable is False
        assert inactive.is_usable is False

    def test_model_metadata_property(self):
        with_metadata = create_reference(
            provider_metadata={"region": "NG"},
        )
        without_metadata = create_reference()

        assert with_metadata.has_provider_metadata is True
        assert without_metadata.has_provider_metadata is False

    def test_model_string_representation(self):
        reference = create_reference(
            provider_name="Example Provider",
            reference_type=ReferenceType.CUSTOMER,
            reference="customer-123",
        )

        assert str(reference) == (
            "Example Provider CUSTOMER reference customer-123"
        )