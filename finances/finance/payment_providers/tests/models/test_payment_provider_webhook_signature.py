import uuid
from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_webhooks.payment_provider_webhook_signature import (
    PaymentProviderWebhookSignature,
)
from core.finance.payment_providers.tests.factories.payment_provider_webhook_signature_factory import (
    PaymentProviderWebhookSignatureFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentProviderWebhookSignatureCreation:
    def test_factory_creates_signature_with_default_values(self):
        signature = PaymentProviderWebhookSignatureFactory()

        assert isinstance(signature, PaymentProviderWebhookSignature)
        assert isinstance(signature.id, uuid.UUID)
        assert signature.endpoint_id is not None
        assert signature.event is None
        assert (
            signature.algorithm
            == PaymentProviderWebhookSignature.Algorithm.HMAC_SHA256
        )
        assert (
            signature.verification_status
            == PaymentProviderWebhookSignature.VerificationStatus.PENDING
        )
        assert signature.is_active is True
        assert signature.verified_at is None
        assert signature.verification_error_code == ""
        assert signature.verification_error_message == ""
        assert isinstance(signature.metadata, dict)

    def test_factory_creates_verified_signature(self):
        signature = PaymentProviderWebhookSignatureFactory(verified=True)

        assert signature.is_verified
        assert signature.verified_at is not None
        assert signature.verification_error_code == ""
        assert signature.verification_error_message == ""

    def test_factory_creates_failed_signature(self):
        signature = PaymentProviderWebhookSignatureFactory(failed=True)

        assert signature.is_failed
        assert signature.verified_at is None
        assert signature.verification_error_code == "INVALID_SIGNATURE"
        assert signature.verification_error_message

    def test_factory_creates_skipped_signature(self):
        signature = PaymentProviderWebhookSignatureFactory(skipped=True)

        assert signature.is_skipped
        assert signature.verified_at is None

    def test_factory_creates_inactive_signature(self):
        signature = PaymentProviderWebhookSignatureFactory(inactive=True)

        assert signature.is_active is False

    def test_factory_supports_all_algorithm_choices(self):
        for algorithm, _label in PaymentProviderWebhookSignature.Algorithm.choices:
            signature = PaymentProviderWebhookSignatureFactory(
                algorithm=algorithm,
            )

            assert signature.algorithm == algorithm

    def test_factory_supports_custom_metadata(self):
        metadata = {
            "source": "provider",
            "attempt": 2,
            "verification": {"strict": True},
        }

        signature = PaymentProviderWebhookSignatureFactory(
            metadata=metadata,
        )

        assert signature.metadata == metadata

    def test_signature_is_persisted(self):
        signature = PaymentProviderWebhookSignatureFactory()

        assert PaymentProviderWebhookSignature.objects.filter(
            pk=signature.pk
        ).exists()

    def test_string_representation_contains_endpoint_and_status(self):
        signature = PaymentProviderWebhookSignatureFactory()

        result = str(signature)

        assert signature.endpoint.name in result
        assert signature.algorithm in result
        assert signature.verification_status in result

    def test_model_uses_expected_database_table(self):
        assert (
            PaymentProviderWebhookSignature._meta.db_table
            == "payment_provider_webhook_signatures"
        )

    def test_model_uses_expected_ordering(self):
        assert PaymentProviderWebhookSignature._meta.ordering == (
            "-created_at",
        )


class TestPaymentProviderWebhookSignatureRelationships:
    def test_signature_belongs_to_endpoint(self):
        signature = PaymentProviderWebhookSignatureFactory()

        assert signature.endpoint.signatures.filter(
            pk=signature.pk
        ).exists()

    def test_event_is_optional(self):
        signature = PaymentProviderWebhookSignatureFactory()

        assert signature.event is None

    def test_event_reverse_relationship_is_available_when_event_is_set(self):
        signature = PaymentProviderWebhookSignatureFactory()

        assert signature.event_id is None
        assert signature._meta.get_field("event").remote_field.related_name == (
            "signatures"
        )

    def test_endpoint_relationship_uses_protect_on_delete(self):
        field = PaymentProviderWebhookSignature._meta.get_field("endpoint")

        assert field.remote_field.on_delete.__name__ == "PROTECT"

    def test_event_relationship_uses_set_null_on_delete(self):
        field = PaymentProviderWebhookSignature._meta.get_field("event")

        assert field.remote_field.on_delete.__name__ == "SET_NULL"
        assert field.null is True
        assert field.blank is True


class TestPaymentProviderWebhookSignatureValidation:
    def test_pending_signature_is_valid_without_verification_timestamp(self):
        signature = PaymentProviderWebhookSignatureFactory()

        signature.full_clean()

        assert signature.verified_at is None

    def test_verified_signature_requires_verified_timestamp(self):
        signature = PaymentProviderWebhookSignatureFactory.build(
            verification_status=(
                PaymentProviderWebhookSignature.VerificationStatus.VERIFIED
            ),
            verified_at=None,
        )

        with pytest.raises(ValidationError) as exc_info:
            signature.full_clean()

        assert "verified_at" in exc_info.value.message_dict

    def test_verified_signature_cannot_have_verification_errors(self):
        signature = PaymentProviderWebhookSignatureFactory.build(
            verification_status=(
                PaymentProviderWebhookSignature.VerificationStatus.VERIFIED
            ),
            verified_at=timezone.now(),
            verification_error_code="INVALID_SIGNATURE",
        )

        with pytest.raises(ValidationError) as exc_info:
            signature.full_clean()

        assert "verification_error_message" in exc_info.value.message_dict

    def test_failed_signature_requires_error_details(self):
        signature = PaymentProviderWebhookSignatureFactory.build(
            verification_status=(
                PaymentProviderWebhookSignature.VerificationStatus.FAILED
            ),
            verified_at=None,
            verification_error_code="",
            verification_error_message="",
        )

        with pytest.raises(ValidationError) as exc_info:
            signature.full_clean()

        assert "verification_error_message" in exc_info.value.message_dict

    def test_failed_signature_cannot_have_verified_timestamp(self):
        signature = PaymentProviderWebhookSignatureFactory.build(
            verification_status=(
                PaymentProviderWebhookSignature.VerificationStatus.FAILED
            ),
            verified_at=timezone.now(),
            verification_error_code="INVALID_SIGNATURE",
        )

        with pytest.raises(ValidationError) as exc_info:
            signature.full_clean()

        assert "verified_at" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "status",
        [
            PaymentProviderWebhookSignature.VerificationStatus.PENDING,
            PaymentProviderWebhookSignature.VerificationStatus.SKIPPED,
        ],
    )
    def test_pending_or_skipped_signature_cannot_have_verified_timestamp(
        self,
        status,
    ):
        signature = PaymentProviderWebhookSignatureFactory.build(
            verification_status=status,
            verified_at=timezone.now(),
        )

        with pytest.raises(ValidationError) as exc_info:
            signature.full_clean()

        assert "verified_at" in exc_info.value.message_dict

    def test_pending_signature_cannot_have_verification_errors(self):
        signature = PaymentProviderWebhookSignatureFactory.build(
            verification_status=(
                PaymentProviderWebhookSignature.VerificationStatus.PENDING
            ),
            verification_error_code="INVALID_SIGNATURE",
        )

        with pytest.raises(ValidationError) as exc_info:
            signature.full_clean()

        assert "verification_error_message" in exc_info.value.message_dict

    def test_metadata_must_be_a_dictionary(self):
        signature = PaymentProviderWebhookSignatureFactory.build(
            metadata=["not", "an", "object"],
        )

        with pytest.raises(ValidationError) as exc_info:
            signature.full_clean()

        assert "metadata" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "field_name",
        [
            "signature_header",
            "signature_value_hash",
            "payload_hash",
            "key_identifier",
        ],
    )
    def test_optional_text_fields_cannot_contain_only_whitespace(
        self,
        field_name,
    ):
        signature = PaymentProviderWebhookSignatureFactory.build(
            **{field_name: "   "}
        )

        with pytest.raises(ValidationError) as exc_info:
            signature.full_clean()

        assert field_name in exc_info.value.message_dict

    def test_failed_signature_can_have_error_code_without_message(self):
        signature = PaymentProviderWebhookSignatureFactory.build(
            verification_status=(
                PaymentProviderWebhookSignature.VerificationStatus.FAILED
            ),
            verification_error_code="INVALID_SIGNATURE",
            verification_error_message="",
            verified_at=None,
        )

        signature.full_clean()

    def test_failed_signature_can_have_error_message_without_code(self):
        signature = PaymentProviderWebhookSignatureFactory.build(
            verification_status=(
                PaymentProviderWebhookSignature.VerificationStatus.FAILED
            ),
            verification_error_code="",
            verification_error_message="Signature mismatch.",
            verified_at=None,
        )

        signature.full_clean()


class TestPaymentProviderWebhookSignatureProperties:
    @pytest.mark.parametrize(
        ("trait", "property_name", "expected"),
        [
            ("verified", "is_verified", True),
            ("verified", "is_failed", False),
            ("verified", "is_pending", False),
            ("verified", "is_skipped", False),
            ("verified", "is_terminal", True),
            ("failed", "is_verified", False),
            ("failed", "is_failed", True),
            ("failed", "is_pending", False),
            ("failed", "is_skipped", False),
            ("failed", "is_terminal", True),
            ("skipped", "is_verified", False),
            ("skipped", "is_failed", False),
            ("skipped", "is_pending", False),
            ("skipped", "is_skipped", True),
            ("skipped", "is_terminal", True),
        ],
    )
    def test_status_properties_for_terminal_states(
        self,
        trait,
        property_name,
        expected,
    ):
        signature = PaymentProviderWebhookSignatureFactory(**{trait: True})

        assert getattr(signature, property_name) is expected

    def test_pending_status_properties(self):
        signature = PaymentProviderWebhookSignatureFactory()

        assert signature.is_pending is True
        assert signature.is_verified is False
        assert signature.is_failed is False
        assert signature.is_skipped is False
        assert signature.is_terminal is False


class TestPaymentProviderWebhookSignatureVerificationMethods:
    def test_mark_verified_updates_status_and_timestamp(self):
        signature = PaymentProviderWebhookSignatureFactory(
            failed=True,
        )
        verified_at = timezone.now() - timedelta(minutes=1)

        signature.mark_verified(verified_at=verified_at)

        signature.refresh_from_db()

        assert signature.verification_status == (
            PaymentProviderWebhookSignature.VerificationStatus.VERIFIED
        )
        assert signature.verified_at == verified_at
        assert signature.verification_error_code == ""
        assert signature.verification_error_message == ""
        assert signature.is_verified is True

    def test_mark_verified_uses_current_time_by_default(self):
        signature = PaymentProviderWebhookSignatureFactory()
        before = timezone.now()

        signature.mark_verified()

        after = timezone.now()
        signature.refresh_from_db()

        assert before <= signature.verified_at <= after

    def test_mark_verified_can_skip_saving(self):
        signature = PaymentProviderWebhookSignatureFactory()
        original_updated_at = signature.updated_at

        signature.mark_verified(save=False)

        assert signature.is_verified is True
        assert signature.verified_at is not None
        signature.refresh_from_db()
        assert signature.is_pending is True
        assert signature.updated_at == original_updated_at

    def test_mark_failed_updates_status_and_error_details(self):
        signature = PaymentProviderWebhookSignatureFactory(verified=True)

        signature.mark_failed(
            error_code="SIGNATURE_MISMATCH",
            error_message="The signature did not match.",
        )

        signature.refresh_from_db()

        assert signature.verification_status == (
            PaymentProviderWebhookSignature.VerificationStatus.FAILED
        )
        assert signature.verified_at is None
        assert signature.verification_error_code == "SIGNATURE_MISMATCH"
        assert (
            signature.verification_error_message
            == "The signature did not match."
        )

    def test_mark_failed_accepts_error_code_without_message(self):
        signature = PaymentProviderWebhookSignatureFactory()

        signature.mark_failed(error_code="INVALID_SIGNATURE")

        signature.refresh_from_db()

        assert signature.is_failed is True
        assert signature.verification_error_code == "INVALID_SIGNATURE"
        assert signature.verification_error_message == ""

    def test_mark_failed_accepts_message_without_error_code(self):
        signature = PaymentProviderWebhookSignatureFactory()

        signature.mark_failed(error_message="Signature mismatch.")

        signature.refresh_from_db()

        assert signature.is_failed is True
        assert signature.verification_error_code == ""
        assert signature.verification_error_message == "Signature mismatch."

    def test_mark_failed_requires_at_least_one_error_detail(self):
        signature = PaymentProviderWebhookSignatureFactory()

        with pytest.raises(ValidationError):
            signature.mark_failed()

    def test_mark_failed_can_skip_saving(self):
        signature = PaymentProviderWebhookSignatureFactory()

        signature.mark_failed(
            error_code="INVALID_SIGNATURE",
            save=False,
        )

        assert signature.is_failed is True
        signature.refresh_from_db()
        assert signature.is_pending is True

    def test_mark_skipped_updates_status(self):
        signature = PaymentProviderWebhookSignatureFactory(failed=True)

        signature.mark_skipped()

        signature.refresh_from_db()

        assert signature.is_skipped is True
        assert signature.verified_at is None
        assert signature.verification_error_code == ""
        assert signature.verification_error_message == ""

    def test_mark_skipped_can_skip_saving(self):
        signature = PaymentProviderWebhookSignatureFactory()

        signature.mark_skipped(save=False)

        assert signature.is_skipped is True
        signature.refresh_from_db()
        assert signature.is_pending is True

    def test_reset_verification_returns_signature_to_pending(self):
        signature = PaymentProviderWebhookSignatureFactory(verified=True)

        signature.reset_verification()

        signature.refresh_from_db()

        assert signature.is_pending is True
        assert signature.verified_at is None
        assert signature.verification_error_code == ""
        assert signature.verification_error_message == ""

    def test_reset_verification_can_skip_saving(self):
        signature = PaymentProviderWebhookSignatureFactory(verified=True)

        signature.reset_verification(save=False)

        assert signature.is_pending is True
        signature.refresh_from_db()
        assert signature.is_verified is True

    def test_deactivate_updates_active_flag(self):
        signature = PaymentProviderWebhookSignatureFactory()

        signature.deactivate()

        signature.refresh_from_db()

        assert signature.is_active is False

    def test_deactivate_can_skip_saving(self):
        signature = PaymentProviderWebhookSignatureFactory()

        signature.deactivate(save=False)

        assert signature.is_active is False
        signature.refresh_from_db()
        assert signature.is_active is True

    def test_reactivate_updates_active_flag(self):
        signature = PaymentProviderWebhookSignatureFactory(inactive=True)

        signature.reactivate()

        signature.refresh_from_db()

        assert signature.is_active is True

    def test_reactivate_can_skip_saving(self):
        signature = PaymentProviderWebhookSignatureFactory(inactive=True)

        signature.reactivate(save=False)

        assert signature.is_active is True
        signature.refresh_from_db()
        assert signature.is_active is False


class TestPaymentProviderWebhookSignatureDatabase:
    def test_uuid_primary_key_is_generated(self):
        signature = PaymentProviderWebhookSignatureFactory()

        assert isinstance(signature.pk, uuid.UUID)

    def test_created_and_updated_timestamps_are_populated(self):
        signature = PaymentProviderWebhookSignatureFactory()

        assert signature.created_at is not None
        assert signature.updated_at is not None

    def test_updated_at_changes_after_save(self):
        signature = PaymentProviderWebhookSignatureFactory()
        original_updated_at = signature.updated_at

        signature.metadata = {"updated": True}
        signature.save()
        signature.refresh_from_db()

        assert signature.updated_at >= original_updated_at

    def test_database_rejects_verified_status_without_timestamp(self):
        signature = PaymentProviderWebhookSignatureFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderWebhookSignature.objects.filter(
                    pk=signature.pk
                ).update(
                    verification_status=(
                        PaymentProviderWebhookSignature.VerificationStatus.VERIFIED
                    ),
                    verified_at=None,
                )

    def test_database_rejects_pending_status_with_timestamp(self):
        signature = PaymentProviderWebhookSignatureFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderWebhookSignature.objects.filter(
                    pk=signature.pk
                ).update(
                    verification_status=(
                        PaymentProviderWebhookSignature.VerificationStatus.PENDING
                    ),
                    verified_at=timezone.now(),
                )

    def test_model_indexes_are_declared(self):
        index_names = {
            index.name
            for index in PaymentProviderWebhookSignature._meta.indexes
        }

        assert "ppwh_sig_ep_status_idx" in index_names
        assert "ppwh_sig_event_status_idx" in index_names
        assert "ppwh_sig_algorithm_idx" in index_names
        assert "ppwh_sig_active_status_idx" in index_names

    def test_model_constraints_are_declared(self):
        constraint_names = {
            constraint.name
            for constraint in PaymentProviderWebhookSignature._meta.constraints
        }

        assert "ppwh_sig_verified_timestamp" in constraint_names
        assert "ppwh_sig_pending_no_timestamp" in constraint_names

    def test_signature_hash_fields_do_not_store_raw_signature_values(self):
        signature = PaymentProviderWebhookSignatureFactory()

        assert not hasattr(signature, "signature_value")
        assert signature.signature_value_hash