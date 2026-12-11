from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_methods.models.mandates_and_authorizations.payment_mandate_authorization import (
    PaymentMandateAuthorization,
)
from tests.factories.payment_mandate_authorization_factory import (
    PaymentMandateAuthorizationFactory,
)
from tests.factories.payment_mandate_factory import PaymentMandateFactory


pytestmark = pytest.mark.django_db


class TestPaymentMandateAuthorizationCreation:
    def test_factory_creates_pending_authorization(self):
        authorization = PaymentMandateAuthorizationFactory()

        assert authorization.pk is not None
        assert authorization.status == PaymentMandateAuthorization.Status.PENDING
        assert authorization.mandate_id is not None
        assert authorization.reference
        assert authorization.created_at is not None
        assert authorization.updated_at is not None

    def test_factory_generates_unique_references(self):
        first = PaymentMandateAuthorizationFactory()
        second = PaymentMandateAuthorizationFactory()

        assert first.reference != second.reference

    def test_factory_generates_unique_ids(self):
        first = PaymentMandateAuthorizationFactory()
        second = PaymentMandateAuthorizationFactory()

        assert first.pk != second.pk

    def test_default_values_are_applied(self):
        authorization = PaymentMandateAuthorizationFactory()

        assert (
            authorization.authorization_method
            == PaymentMandateAuthorization.AuthorizationMethod.OTP
        )
        assert (
            authorization.channel
            == PaymentMandateAuthorization.Channel.WEB
        )
        assert authorization.metadata == {}

    def test_authorization_can_be_created_without_expiry(self):
        authorization = PaymentMandateAuthorizationFactory(
            without_expiry=True
        )

        assert authorization.expires_at is None

    def test_authorization_can_store_provider_response(self):
        authorization = PaymentMandateAuthorizationFactory(
            with_provider_response=True
        )

        assert authorization.provider_response_code == "00"
        assert authorization.provider_response_message

    def test_authorization_can_store_consent_evidence(self):
        authorization = PaymentMandateAuthorizationFactory(
            with_consent_evidence=True
        )

        assert authorization.consent_reference
        assert authorization.consent_version
        assert authorization.consent_text_hash

    def test_authorization_uses_expected_database_table(self):
        assert (
            PaymentMandateAuthorization._meta.db_table
            == "finance_payment_mandate_authorizations"
        )

    def test_authorization_uses_expected_ordering(self):
        assert PaymentMandateAuthorization._meta.ordering == ("-created_at",)

    def test_authorization_string_representation(self):
        authorization = PaymentMandateAuthorizationFactory()

        assert str(authorization) == (
            f"{authorization.reference} "
            f"({authorization.get_status_display()})"
        )


class TestPaymentMandateAuthorizationRelationships:
    def test_authorization_is_related_to_mandate(self):
        authorization = PaymentMandateAuthorizationFactory()

        assert authorization.mandate is not None
        assert authorization in authorization.mandate.authorizations.all()

    def test_multiple_authorizations_can_belong_to_one_mandate(self):
        mandate = PaymentMandateFactory()

        first = PaymentMandateAuthorizationFactory(mandate=mandate)
        second = PaymentMandateAuthorizationFactory(mandate=mandate)

        assert mandate.authorizations.count() == 2
        assert first.mandate_id == second.mandate_id

    def test_mandate_deletion_is_protected(self):
        authorization = PaymentMandateAuthorizationFactory()
        mandate = authorization.mandate

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                mandate.delete()

        assert PaymentMandateAuthorization.objects.filter(
            pk=authorization.pk
        ).exists()


class TestPaymentMandateAuthorizationChoices:
    @pytest.mark.parametrize(
        "status",
        PaymentMandateAuthorization.Status.values,
    )
    def test_all_status_choices_are_supported(self, status):
        assert status in PaymentMandateAuthorization.Status.values

    @pytest.mark.parametrize(
        "method",
        PaymentMandateAuthorization.AuthorizationMethod.values,
    )
    def test_all_authorization_methods_are_supported(self, method):
        assert method in PaymentMandateAuthorization.AuthorizationMethod.values

    @pytest.mark.parametrize(
        "channel",
        PaymentMandateAuthorization.Channel.values,
    )
    def test_all_channels_are_supported(self, channel):
        assert channel in PaymentMandateAuthorization.Channel.values

    def test_default_status_is_pending(self):
        authorization = PaymentMandateAuthorizationFactory()

        assert authorization.status == PaymentMandateAuthorization.Status.PENDING

    def test_default_method_is_other_on_unspecified_model_instance(self):
        authorization = PaymentMandateAuthorization(
            mandate=PaymentMandateFactory.build(),
            reference="AUTH-UNSAVED-DEFAULT",
        )

        assert (
            authorization.authorization_method
            == PaymentMandateAuthorization.AuthorizationMethod.OTHER
        )

    def test_default_channel_is_other_on_unspecified_model_instance(self):
        authorization = PaymentMandateAuthorization(
            mandate=PaymentMandateFactory.build(),
            reference="AUTH-UNSAVED-CHANNEL",
        )

        assert authorization.channel == PaymentMandateAuthorization.Channel.OTHER


class TestPaymentMandateAuthorizationValidation:
    def test_pending_authorization_is_valid_without_outcome_timestamp(self):
        authorization = PaymentMandateAuthorizationFactory()

        authorization.full_clean()

    def test_authorized_authorization_requires_authorized_timestamp(self):
        authorization = PaymentMandateAuthorizationFactory.build(
            status=PaymentMandateAuthorization.Status.AUTHORIZED,
            consent_reference="consent-123",
            authorized_at=None,
        )
        authorization.mandate = PaymentMandateFactory()

        with pytest.raises(ValidationError) as exc_info:
            authorization.full_clean()

        assert "authorized_at" in exc_info.value.message_dict

    def test_authorized_authorization_requires_consent_reference(self):
        authorization = PaymentMandateAuthorizationFactory.build(
            status=PaymentMandateAuthorization.Status.AUTHORIZED,
            authorized_at=timezone.now(),
            consent_reference="",
        )
        authorization.mandate = PaymentMandateFactory()

        with pytest.raises(ValidationError) as exc_info:
            authorization.full_clean()

        assert "consent_reference" in exc_info.value.message_dict

    def test_declined_authorization_requires_declined_timestamp(self):
        authorization = PaymentMandateAuthorizationFactory.build(
            status=PaymentMandateAuthorization.Status.DECLINED,
            declined_at=None,
            decline_reason="Customer declined.",
        )
        authorization.mandate = PaymentMandateFactory()

        with pytest.raises(ValidationError) as exc_info:
            authorization.full_clean()

        assert "declined_at" in exc_info.value.message_dict

    def test_declined_authorization_requires_reason(self):
        authorization = PaymentMandateAuthorizationFactory.build(
            status=PaymentMandateAuthorization.Status.DECLINED,
            declined_at=timezone.now(),
            decline_reason="",
        )
        authorization.mandate = PaymentMandateFactory()

        with pytest.raises(ValidationError) as exc_info:
            authorization.full_clean()

        assert "decline_reason" in exc_info.value.message_dict

    def test_revoked_authorization_requires_revoked_timestamp(self):
        authorization = PaymentMandateAuthorizationFactory.build(
            status=PaymentMandateAuthorization.Status.REVOKED,
            revoked_at=None,
            revocation_reason="Customer revoked consent.",
        )
        authorization.mandate = PaymentMandateFactory()

        with pytest.raises(ValidationError) as exc_info:
            authorization.full_clean()

        assert "revoked_at" in exc_info.value.message_dict

    def test_revoked_authorization_requires_reason(self):
        authorization = PaymentMandateAuthorizationFactory.build(
            status=PaymentMandateAuthorization.Status.REVOKED,
            revoked_at=timezone.now(),
            revocation_reason="",
        )
        authorization.mandate = PaymentMandateFactory()

        with pytest.raises(ValidationError) as exc_info:
            authorization.full_clean()

        assert "revocation_reason" in exc_info.value.message_dict

    def test_expired_authorization_requires_expired_timestamp(self):
        authorization = PaymentMandateAuthorizationFactory.build(
            status=PaymentMandateAuthorization.Status.EXPIRED,
            expired_at=None,
        )
        authorization.mandate = PaymentMandateFactory()

        with pytest.raises(ValidationError) as exc_info:
            authorization.full_clean()

        assert "expired_at" in exc_info.value.message_dict

    def test_failed_authorization_requires_failed_timestamp(self):
        authorization = PaymentMandateAuthorizationFactory.build(
            status=PaymentMandateAuthorization.Status.FAILED,
            failed_at=None,
            failure_reason="Provider failure.",
        )
        authorization.mandate = PaymentMandateFactory()

        with pytest.raises(ValidationError) as exc_info:
            authorization.full_clean()

        assert "failed_at" in exc_info.value.message_dict

    def test_failed_authorization_requires_failure_reason(self):
        authorization = PaymentMandateAuthorizationFactory.build(
            status=PaymentMandateAuthorization.Status.FAILED,
            failed_at=timezone.now(),
            failure_reason="",
        )
        authorization.mandate = PaymentMandateFactory()

        with pytest.raises(ValidationError) as exc_info:
            authorization.full_clean()

        assert "failure_reason" in exc_info.value.message_dict

    def test_pending_authorization_rejects_outcome_timestamp(self):
        authorization = PaymentMandateAuthorizationFactory.build(
            status=PaymentMandateAuthorization.Status.PENDING,
            authorized_at=timezone.now(),
        )
        authorization.mandate = PaymentMandateFactory()

        with pytest.raises(ValidationError) as exc_info:
            authorization.full_clean()

        assert "status" in exc_info.value.message_dict

    def test_authorized_authorization_rejects_unrelated_outcome_timestamp(self):
        authorization = PaymentMandateAuthorizationFactory.build(
            status=PaymentMandateAuthorization.Status.AUTHORIZED,
            authorized_at=timezone.now(),
            declined_at=timezone.now(),
            consent_reference="consent-123",
        )
        authorization.mandate = PaymentMandateFactory()

        with pytest.raises(ValidationError) as exc_info:
            authorization.full_clean()

        assert "declined_at" in exc_info.value.message_dict

    def test_metadata_must_be_a_dictionary(self):
        authorization = PaymentMandateAuthorizationFactory.build(
            metadata=["invalid", "metadata"]
        )
        authorization.mandate = PaymentMandateFactory()

        with pytest.raises(ValidationError) as exc_info:
            authorization.full_clean()

        assert "metadata" in exc_info.value.message_dict

    def test_expiry_must_be_after_creation_when_creation_timestamp_exists(self):
        authorization = PaymentMandateAuthorizationFactory()
        authorization.expires_at = authorization.created_at - timedelta(
            seconds=1
        )

        with pytest.raises(ValidationError) as exc_info:
            authorization.full_clean()

        assert "expires_at" in exc_info.value.message_dict

    def test_authorization_cannot_be_granted_for_revoked_mandate(self):
        mandate = PaymentMandateFactory(
            status=PaymentMandateFactory._meta.model.Status.REVOKED,
            revoked_at=timezone.now(),
        )
        authorization = PaymentMandateAuthorizationFactory.build(
            mandate=mandate,
            status=PaymentMandateAuthorization.Status.AUTHORIZED,
            authorized_at=timezone.now(),
            consent_reference="consent-123",
        )

        with pytest.raises(ValidationError) as exc_info:
            authorization.full_clean()

        assert "mandate" in exc_info.value.message_dict

    def test_authorization_cannot_be_granted_for_expired_mandate(self):
        mandate = PaymentMandateFactory(
            status=PaymentMandateFactory._meta.model.Status.EXPIRED,
            expired_at=timezone.now(),
        )
        authorization = PaymentMandateAuthorizationFactory.build(
            mandate=mandate,
            status=PaymentMandateAuthorization.Status.AUTHORIZED,
            authorized_at=timezone.now(),
            consent_reference="consent-123",
        )

        with pytest.raises(ValidationError) as exc_info:
            authorization.full_clean()

        assert "mandate" in exc_info.value.message_dict

    def test_authorization_cannot_be_granted_for_failed_mandate(self):
        mandate = PaymentMandateFactory(
            status=PaymentMandateFactory._meta.model.Status.FAILED,
            failed_at=timezone.now(),
            failure_reason="Mandate setup failed.",
        )
        authorization = PaymentMandateAuthorizationFactory.build(
            mandate=mandate,
            status=PaymentMandateAuthorization.Status.AUTHORIZED,
            authorized_at=timezone.now(),
            consent_reference="consent-123",
        )

        with pytest.raises(ValidationError) as exc_info:
            authorization.full_clean()

        assert "mandate" in exc_info.value.message_dict

    def test_authorization_must_precede_mandate_end_date(self):
        mandate = PaymentMandateFactory(
            ends_at=timezone.now() - timedelta(minutes=1)
        )
        authorization = PaymentMandateAuthorizationFactory.build(
            mandate=mandate,
            status=PaymentMandateAuthorization.Status.AUTHORIZED,
            authorized_at=timezone.now(),
            consent_reference="consent-123",
        )

        with pytest.raises(ValidationError) as exc_info:
            authorization.full_clean()

        assert "authorized_at" in exc_info.value.message_dict

    def test_string_fields_are_trimmed_during_validation(self):
        authorization = PaymentMandateAuthorizationFactory.build(
            reference="  AUTH-TRIM-001  ",
            external_reference="  EXT-001  ",
            consent_reference="  CONSENT-001  ",
            consent_version="  1.0  ",
            device_reference="  DEVICE-001  ",
        )
        authorization.mandate = PaymentMandateFactory()

        authorization.full_clean()

        assert authorization.reference == "AUTH-TRIM-001"
        assert authorization.external_reference == "EXT-001"
        assert authorization.consent_reference == "CONSENT-001"
        assert authorization.consent_version == "1.0"
        assert authorization.device_reference == "DEVICE-001"


class TestPaymentMandateAuthorizationPersistence:
    def test_save_runs_model_validation(self):
        authorization = PaymentMandateAuthorizationFactory.build(
            status=PaymentMandateAuthorization.Status.AUTHORIZED,
            authorized_at=None,
            consent_reference="consent-123",
        )
        authorization.mandate = PaymentMandateFactory()

        with pytest.raises(ValidationError):
            authorization.save()

    def test_save_persists_trimmed_references(self):
        authorization = PaymentMandateAuthorizationFactory.build(
            reference="  AUTH-PERSIST-001  ",
            external_reference="  EXT-PERSIST-001  ",
        )
        authorization.mandate = PaymentMandateFactory()

        authorization.save()

        authorization.refresh_from_db()

        assert authorization.reference == "AUTH-PERSIST-001"
        assert authorization.external_reference == "EXT-PERSIST-001"

    def test_reference_must_be_unique(self):
        authorization = PaymentMandateAuthorizationFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentMandateAuthorizationFactory(
                    mandate=authorization.mandate,
                    reference=authorization.reference,
                )

    def test_updated_at_changes_when_record_is_updated(self):
        authorization = PaymentMandateAuthorizationFactory()
        original_updated_at = authorization.updated_at

        authorization.provider_response_message = "Updated response."
        authorization.save(update_fields=["provider_response_message", "updated_at"])

        authorization.refresh_from_db()

        assert authorization.updated_at >= original_updated_at
        assert authorization.provider_response_message == "Updated response."

    def test_records_are_ordered_newest_first(self):
        first = PaymentMandateAuthorizationFactory()
        second = PaymentMandateAuthorizationFactory()

        records = list(PaymentMandateAuthorization.objects.all())

        assert records.index(second) < records.index(first)


class TestPaymentMandateAuthorizationProperties:
    def test_is_authorized_returns_true_for_authorized_status(self):
        authorization = PaymentMandateAuthorizationFactory(authorized=True)

        assert authorization.is_authorized is True

    def test_is_authorized_returns_false_for_pending_status(self):
        authorization = PaymentMandateAuthorizationFactory()

        assert authorization.is_authorized is False

    def test_is_terminal_returns_false_for_pending_status(self):
        authorization = PaymentMandateAuthorizationFactory()

        assert authorization.is_terminal is False

    @pytest.mark.parametrize(
        "trait",
        ["declined", "revoked", "expired", "failed"],
    )
    def test_is_terminal_returns_true_for_terminal_statuses(self, trait):
        authorization = PaymentMandateAuthorizationFactory(**{trait: True})

        assert authorization.is_terminal is True

    def test_is_expired_returns_true_for_expired_status(self):
        authorization = PaymentMandateAuthorizationFactory(expired=True)

        assert authorization.is_expired is True

    def test_pending_authorization_is_expired_after_expiry_time(self):
        authorization = PaymentMandateAuthorizationFactory(
            expires_at=timezone.now() - timedelta(minutes=1)
        )

        assert authorization.is_expired is True

    def test_pending_authorization_is_not_expired_before_expiry_time(self):
        authorization = PaymentMandateAuthorizationFactory(
            expires_at=timezone.now() + timedelta(minutes=5)
        )

        assert authorization.is_expired is False

    def test_authorized_record_is_not_considered_expired_by_pending_expiry_logic(self):
        authorization = PaymentMandateAuthorizationFactory(
            authorized=True,
            expires_at=timezone.now() - timedelta(minutes=1),
        )

        assert authorization.is_expired is False

    def test_is_valid_for_active_mandate_and_current_authorization(self):
        authorization = PaymentMandateAuthorizationFactory(authorized=True)

        authorization.mandate.status = authorization.mandate.Status.ACTIVE
        authorization.mandate.is_active = True
        authorization.mandate.save()

        assert authorization.is_valid is True

    def test_is_not_valid_when_mandate_is_inactive(self):
        authorization = PaymentMandateAuthorizationFactory(authorized=True)

        authorization.mandate.is_active = False
        authorization.mandate.save()

        assert authorization.is_valid is False

    def test_is_not_valid_when_authorization_expires(self):
        authorization = PaymentMandateAuthorizationFactory(
            authorized=True,
            expires_at=timezone.now() - timedelta(minutes=1),
        )

        assert authorization.is_valid is False

    def test_is_not_valid_when_authorization_timestamp_is_in_future(self):
        authorization = PaymentMandateAuthorizationFactory(
            authorized=True,
            authorized_at=timezone.now() + timedelta(minutes=5),
        )

        assert authorization.is_valid is False

    def test_is_not_valid_for_pending_authorization(self):
        authorization = PaymentMandateAuthorizationFactory()

        assert authorization.is_valid is False


class TestPaymentMandateAuthorizationIndexesAndConstraints:
    def test_expected_indexes_are_defined(self):
        index_names = {
            index.name
            for index in PaymentMandateAuthorization._meta.indexes
        }

        assert {
            "pma_mandate_status_idx",
            "pma_status_created_idx",
            "pma_method_status_idx",
            "pma_channel_created_idx",
            "pma_external_ref_idx",
            "pma_expires_status_idx",
        }.issubset(index_names)

    def test_expected_database_constraints_are_defined(self):
        constraint_names = {
            constraint.name
            for constraint in PaymentMandateAuthorization._meta.constraints
        }

        assert {
            "pma_authorized_has_timestamp",
            "pma_declined_has_timestamp",
            "pma_revoked_has_timestamp",
            "pma_expired_has_timestamp",
            "pma_failed_has_timestamp",
            "pma_expiry_after_creation",
        }.issubset(constraint_names)

    def test_database_rejects_authorized_record_without_timestamp(self):
        authorization = PaymentMandateAuthorizationFactory.build(
            status=PaymentMandateAuthorization.Status.AUTHORIZED,
            authorized_at=None,
            consent_reference="consent-123",
        )
        authorization.mandate = PaymentMandateFactory()

        authorization.full_clean(exclude=["authorized_at"])

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                authorization.save_base(raw=True, force_insert=True)

    def test_database_rejects_declined_record_without_timestamp(self):
        authorization = PaymentMandateAuthorizationFactory.build(
            status=PaymentMandateAuthorization.Status.DECLINED,
            declined_at=None,
            decline_reason="Customer declined.",
        )
        authorization.mandate = PaymentMandateFactory()

        authorization.full_clean(exclude=["declined_at"])

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                authorization.save_base(raw=True, force_insert=True)

    def test_database_rejects_revoked_record_without_timestamp(self):
        authorization = PaymentMandateAuthorizationFactory.build(
            status=PaymentMandateAuthorization.Status.REVOKED,
            revoked_at=None,
            revocation_reason="Customer revoked consent.",
        )
        authorization.mandate = PaymentMandateFactory()

        authorization.full_clean(exclude=["revoked_at"])

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                authorization.save_base(raw=True, force_insert=True)

    def test_database_rejects_expired_record_without_timestamp(self):
        authorization = PaymentMandateAuthorizationFactory.build(
            status=PaymentMandateAuthorization.Status.EXPIRED,
            expired_at=None,
        )
        authorization.mandate = PaymentMandateFactory()

        authorization.full_clean(exclude=["expired_at"])

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                authorization.save_base(raw=True, force_insert=True)

    def test_database_rejects_failed_record_without_timestamp(self):
        authorization = PaymentMandateAuthorizationFactory.build(
            status=PaymentMandateAuthorization.Status.FAILED,
            failed_at=None,
            failure_reason="Provider failure.",
        )
        authorization.mandate = PaymentMandateFactory()

        authorization.full_clean(exclude=["failed_at"])

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                authorization.save_base(raw=True, force_insert=True)