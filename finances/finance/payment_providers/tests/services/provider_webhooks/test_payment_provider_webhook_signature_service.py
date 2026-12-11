from datetime import timedelta

import pytest
from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.utils import timezone

from core.finance.payment_providers.models.provider_webhooks.payment_provider_webhook_signature import (
    PaymentProviderWebhookSignature,
)
from core.finance.payment_providers.services.provider_webhooks.payment_provider_webhook_signature_service import (
    create_signature,
    deactivate_signature,
    delete_signature,
    get_signature,
    list_signatures,
    mark_signature_failed,
    mark_signature_skipped,
    mark_signature_verified,
    reactivate_signature,
    reset_signature_verification,
    update_signature,
)
from core.finance.payment_providers.tests.factories.payment_provider_webhook_endpoint_factory import (
    PaymentProviderWebhookEndpointFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_webhook_event_factory import (
    PaymentProviderWebhookEventFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_webhook_signature_factory import (
    PaymentProviderWebhookSignatureFactory,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def endpoint():
    return PaymentProviderWebhookEndpointFactory()


@pytest.fixture
def signature(endpoint):
    return PaymentProviderWebhookSignatureFactory(endpoint=endpoint)


class TestCreateSignature:
    def test_creates_signature_with_default_values(self, endpoint):
        signature = create_signature(endpoint=endpoint)

        assert signature.pk is not None
        assert signature.endpoint == endpoint
        assert signature.event is None
        assert signature.algorithm == PaymentProviderWebhookSignature.Algorithm.HMAC_SHA256
        assert signature.verification_status == PaymentProviderWebhookSignature.VerificationStatus.PENDING
        assert signature.is_active is True
        assert signature.metadata == {}
        assert signature.verified_at is None
        assert signature.verification_error_code == ""
        assert signature.verification_error_message == ""

    def test_persists_signature(self, endpoint):
        signature = create_signature(
            endpoint=endpoint,
            payload_hash="payload-fingerprint-001",
            signature_value_hash="signature-fingerprint-001",
        )

        assert PaymentProviderWebhookSignature.objects.filter(
            pk=signature.pk,
        ).exists()

    def test_creates_signature_with_all_supported_fields(self, endpoint):
        signed_at = timezone.now() - timedelta(minutes=2)
        metadata = {
            "request_id": "request-001",
            "verification_source": "webhook",
        }

        signature = create_signature(
            endpoint=endpoint,
            algorithm=PaymentProviderWebhookSignature.Algorithm.HMAC_SHA512,
            signature_header="X-Provider-Signature",
            signature_value_hash="signature-hash-001",
            payload_hash="payload-hash-001",
            signed_at=signed_at,
            key_identifier="key-version-2",
            verification_duration_ms=42,
            metadata=metadata,
        )

        assert signature.algorithm == PaymentProviderWebhookSignature.Algorithm.HMAC_SHA512
        assert signature.signature_header == "X-Provider-Signature"
        assert signature.signature_value_hash == "signature-hash-001"
        assert signature.payload_hash == "payload-hash-001"
        assert signature.signed_at == signed_at
        assert signature.key_identifier == "key-version-2"
        assert signature.verification_duration_ms == 42
        assert signature.metadata == metadata

    def test_creates_signature_associated_with_event(self, endpoint):
        event = PaymentProviderWebhookEventFactory(
            provider=endpoint.provider,
        )

        signature = create_signature(
            endpoint=endpoint,
            event=event,
        )

        assert signature.event == event
        assert signature.endpoint == endpoint

    def test_rejects_non_dictionary_metadata(self, endpoint):
        with pytest.raises(ValidationError) as exc_info:
            create_signature(
                endpoint=endpoint,
                metadata=["invalid", "metadata"],
            )

        assert "metadata" in exc_info.value.message_dict

    def test_rejects_event_from_another_provider(self, endpoint):
        event = PaymentProviderWebhookEventFactory()

        with pytest.raises(ValidationError):
            create_signature(
                endpoint=endpoint,
                event=event,
            )

    def test_rejects_invalid_algorithm(self, endpoint):
        with pytest.raises(ValidationError):
            create_signature(
                endpoint=endpoint,
                algorithm="INVALID_ALGORITHM",
            )

    def test_rejects_whitespace_only_signature_header(self, endpoint):
        with pytest.raises(ValidationError):
            create_signature(
                endpoint=endpoint,
                signature_header="   ",
            )

    def test_rejects_negative_verification_duration(self, endpoint):
        with pytest.raises(ValidationError):
            create_signature(
                endpoint=endpoint,
                verification_duration_ms=-1,
            )

    def test_does_not_accept_or_persist_raw_signature_value(self, endpoint):
        signature = create_signature(
            endpoint=endpoint,
            signature_value_hash="sha256-fingerprint",
        )

        assert signature.signature_value_hash == "sha256-fingerprint"
        assert not hasattr(signature, "signature_value")


class TestGetSignature:
    def test_returns_signature_by_uuid(self, signature):
        result = get_signature(signature.pk)

        assert result.pk == signature.pk

    def test_returns_signature_by_string_uuid(self, signature):
        result = get_signature(str(signature.pk))

        assert result.pk == signature.pk

    def test_raises_for_unknown_signature(self):
        with pytest.raises(PaymentProviderWebhookSignature.DoesNotExist):
            get_signature("00000000-0000-0000-0000-000000000001")

    def test_does_not_return_inactive_signature_by_default(self):
        signature = PaymentProviderWebhookSignatureFactory(inactive=True)

        with pytest.raises(PaymentProviderWebhookSignature.DoesNotExist):
            get_signature(signature.pk)

    def test_returns_inactive_signature_when_requested(self):
        signature = PaymentProviderWebhookSignatureFactory(inactive=True)

        result = get_signature(
            signature.pk,
            include_inactive=True,
        )

        assert result.pk == signature.pk
        assert result.is_active is False


class TestListSignatures:
    def test_returns_active_signatures_by_default(self, endpoint):
        active = PaymentProviderWebhookSignatureFactory(endpoint=endpoint)
        inactive = PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            inactive=True,
        )

        results = list(list_signatures(endpoint_id=endpoint.pk))

        assert active in results
        assert inactive not in results

    def test_can_include_inactive_signatures(self, endpoint):
        active = PaymentProviderWebhookSignatureFactory(endpoint=endpoint)
        inactive = PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            inactive=True,
        )

        results = list(
            list_signatures(
                endpoint_id=endpoint.pk,
                include_inactive=True,
            )
        )

        assert active in results
        assert inactive in results

    def test_filters_by_endpoint(self, endpoint):
        matching = PaymentProviderWebhookSignatureFactory(endpoint=endpoint)
        other = PaymentProviderWebhookSignatureFactory()

        results = list(list_signatures(endpoint_id=endpoint.pk))

        assert matching in results
        assert other not in results

    def test_filters_by_event(self, endpoint):
        event = PaymentProviderWebhookEventFactory(
            provider=endpoint.provider,
        )
        matching = PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            event=event,
        )
        other = PaymentProviderWebhookSignatureFactory(endpoint=endpoint)

        results = list(list_signatures(event_id=event.pk))

        assert matching in results
        assert other not in results

    def test_filters_by_provider(self, endpoint):
        matching = PaymentProviderWebhookSignatureFactory(endpoint=endpoint)
        other = PaymentProviderWebhookSignatureFactory()

        results = list(
            list_signatures(provider_id=endpoint.provider_id),
        )

        assert matching in results
        assert other not in results

    def test_filters_by_algorithm(self, endpoint):
        matching = PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            algorithm=PaymentProviderWebhookSignature.Algorithm.HMAC_SHA384,
        )
        PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            algorithm=PaymentProviderWebhookSignature.Algorithm.RSA_SHA256,
        )

        results = list(
            list_signatures(
                algorithm=PaymentProviderWebhookSignature.Algorithm.HMAC_SHA384,
            )
        )

        assert results == [matching]

    def test_filters_by_verification_status(self, endpoint):
        matching = PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            verified=True,
        )
        PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            failed=True,
        )

        results = list(
            list_signatures(
                endpoint_id=endpoint.pk,
                verification_status=PaymentProviderWebhookSignature.VerificationStatus.VERIFIED,
            )
        )

        assert results == [matching]

    def test_filters_by_active_status_when_inactive_records_are_included(
        self,
        endpoint,
    ):
        active = PaymentProviderWebhookSignatureFactory(endpoint=endpoint)
        inactive = PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            inactive=True,
        )

        active_results = list(
            list_signatures(
                endpoint_id=endpoint.pk,
                is_active=True,
                include_inactive=True,
            )
        )
        inactive_results = list(
            list_signatures(
                endpoint_id=endpoint.pk,
                is_active=False,
                include_inactive=True,
            )
        )

        assert active_results == [active]
        assert inactive_results == [inactive]

    def test_filters_by_key_identifier(self, endpoint):
        matching = PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            key_identifier="key-version-a",
        )
        PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            key_identifier="key-version-b",
        )

        results = list(
            list_signatures(key_identifier="key-version-a"),
        )

        assert results == [matching]

    def test_filters_by_payload_hash(self, endpoint):
        matching = PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            payload_hash="payload-hash-a",
        )
        PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            payload_hash="payload-hash-b",
        )

        results = list(
            list_signatures(payload_hash="payload-hash-a"),
        )

        assert results == [matching]

    def test_filters_by_signature_value_hash(self, endpoint):
        matching = PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            signature_value_hash="signature-hash-a",
        )
        PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            signature_value_hash="signature-hash-b",
        )

        results = list(
            list_signatures(signature_value_hash="signature-hash-a"),
        )

        assert results == [matching]

    def test_filters_by_signed_date_range(self, endpoint):
        start = timezone.now()
        matching = PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            signed_at=start,
        )
        PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            signed_at=start - timedelta(days=1),
        )
        PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            signed_at=start + timedelta(days=1),
        )

        results = list(
            list_signatures(
                endpoint_id=endpoint.pk,
                signed_after=start,
                signed_before=start,
            )
        )

        assert results == [matching]

    def test_filters_by_verified_date_range(self, endpoint):
        verified_at = timezone.now()
        matching = PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            verified=True,
        )
        PaymentProviderWebhookSignature.objects.filter(
            pk=matching.pk,
        ).update(verified_at=verified_at)

        before = PaymentProviderWebhookSignatureFactory(verified=True)
        PaymentProviderWebhookSignature.objects.filter(
            pk=before.pk,
        ).update(verified_at=verified_at - timedelta(days=1))

        after = PaymentProviderWebhookSignatureFactory(verified=True)
        PaymentProviderWebhookSignature.objects.filter(
            pk=after.pk,
        ).update(verified_at=verified_at + timedelta(days=1))

        results = list(
            list_signatures(
                endpoint_id=endpoint.pk,
                verified_after=verified_at,
                verified_before=verified_at,
            )
        )

        assert results == [matching]

    def test_filters_by_created_date_range(self, endpoint):
        created_at = timezone.now()
        matching = PaymentProviderWebhookSignatureFactory(endpoint=endpoint)
        PaymentProviderWebhookSignature.objects.filter(
            pk=matching.pk,
        ).update(created_at=created_at)

        earlier = PaymentProviderWebhookSignatureFactory(endpoint=endpoint)
        PaymentProviderWebhookSignature.objects.filter(
            pk=earlier.pk,
        ).update(created_at=created_at - timedelta(days=1))

        later = PaymentProviderWebhookSignatureFactory(endpoint=endpoint)
        PaymentProviderWebhookSignature.objects.filter(
            pk=later.pk,
        ).update(created_at=created_at + timedelta(days=1))

        results = list(
            list_signatures(
                endpoint_id=endpoint.pk,
                created_after=created_at,
                created_before=created_at,
            )
        )

        assert results == [matching]

    def test_returns_queryset(self, endpoint):
        from django.db.models import QuerySet

        result = list_signatures(endpoint_id=endpoint.pk)

        assert isinstance(result, QuerySet)


class TestUpdateSignature:
    def test_updates_signature_metadata(self, signature):
        updated = update_signature(
            signature.pk,
            data={
                "signature_header": "X-New-Signature",
                "signature_value_hash": "new-signature-hash",
                "payload_hash": "new-payload-hash",
                "key_identifier": "key-version-3",
            },
        )

        assert updated.signature_header == "X-New-Signature"
        assert updated.signature_value_hash == "new-signature-hash"
        assert updated.payload_hash == "new-payload-hash"
        assert updated.key_identifier == "key-version-3"

    def test_updates_algorithm(self, signature):
        updated = update_signature(
            signature.pk,
            data={
                "algorithm": PaymentProviderWebhookSignature.Algorithm.RSA_SHA256,
            },
        )

        assert updated.algorithm == PaymentProviderWebhookSignature.Algorithm.RSA_SHA256

    def test_updates_metadata(self, signature):
        metadata = {
            "source": "provider-webhook",
            "attempt": 2,
        }

        updated = update_signature(
            signature.pk,
            data={"metadata": metadata},
        )

        assert updated.metadata == metadata

    def test_updates_signed_at(self, signature):
        signed_at = timezone.now() - timedelta(minutes=5)

        updated = update_signature(
            signature.pk,
            data={"signed_at": signed_at},
        )

        assert updated.signed_at == signed_at

    def test_updates_verification_duration(self, signature):
        updated = update_signature(
            signature.pk,
            data={"verification_duration_ms": 125},
        )

        assert updated.verification_duration_ms == 125

    def test_persists_changes_to_database(self, signature):
        update_signature(
            signature.pk,
            data={"key_identifier": "persisted-key"},
        )

        signature.refresh_from_db()

        assert signature.key_identifier == "persisted-key"

    def test_accepts_empty_update_dictionary(self, signature):
        updated = update_signature(
            signature.pk,
            data={},
        )

        assert updated.pk == signature.pk

    @pytest.mark.parametrize(
        "data",
        [
            None,
            [],
            (),
            "invalid",
            123,
        ],
    )
    def test_rejects_non_dictionary_data(self, signature, data):
        with pytest.raises(ValidationError):
            update_signature(
                signature.pk,
                data=data,
            )

    @pytest.mark.parametrize(
        "field",
        [
            "id",
            "verification_status",
            "verified_at",
            "verification_error_code",
            "verification_error_message",
            "is_active",
            "created_at",
            "updated_at",
        ],
    )
    def test_rejects_unsupported_fields(self, signature, field):
        with pytest.raises(ValidationError) as exc_info:
            update_signature(
                signature.pk,
                data={field: "unsupported"},
            )

        assert field in exc_info.value.message_dict

    def test_rejects_non_dictionary_metadata(self, signature):
        with pytest.raises(ValidationError) as exc_info:
            update_signature(
                signature.pk,
                data={"metadata": ["invalid"]},
            )

        assert "metadata" in exc_info.value.message_dict

    def test_rejects_invalid_algorithm(self, signature):
        with pytest.raises(ValidationError):
            update_signature(
                signature.pk,
                data={"algorithm": "INVALID"},
            )

    def test_rejects_whitespace_only_header(self, signature):
        with pytest.raises(ValidationError):
            update_signature(
                signature.pk,
                data={"signature_header": "   "},
            )

    def test_rejects_update_of_inactive_signature(self):
        signature = PaymentProviderWebhookSignatureFactory(inactive=True)

        with pytest.raises(PaymentProviderWebhookSignature.DoesNotExist):
            update_signature(
                signature.pk,
                data={"key_identifier": "new-key"},
            )

    def test_rejects_event_from_another_provider(self, signature):
        event = PaymentProviderWebhookEventFactory()

        with pytest.raises(ValidationError):
            update_signature(
                signature.pk,
                data={"event": event},
            )


class TestMarkSignatureVerified:
    def test_marks_pending_signature_verified(self, signature):
        verified_at = timezone.now()

        updated = mark_signature_verified(
            signature.pk,
            verified_at=verified_at,
        )

        assert updated.verification_status == PaymentProviderWebhookSignature.VerificationStatus.VERIFIED
        assert updated.verified_at == verified_at
        assert updated.verification_error_code == ""
        assert updated.verification_error_message == ""

    def test_uses_current_time_when_timestamp_is_omitted(self, signature):
        before = timezone.now()

        updated = mark_signature_verified(signature.pk)

        after = timezone.now()

        assert updated.verified_at is not None
        assert before <= updated.verified_at <= after

    def test_clears_previous_failure_details(self):
        signature = PaymentProviderWebhookSignatureFactory(failed=True)

        updated = mark_signature_verified(signature.pk)

        assert updated.verification_status == PaymentProviderWebhookSignature.VerificationStatus.VERIFIED
        assert updated.verification_error_code == ""
        assert updated.verification_error_message == ""
        assert updated.verified_at is not None

    def test_persists_verified_state(self, signature):
        mark_signature_verified(signature.pk)

        signature.refresh_from_db()

        assert signature.verification_status == PaymentProviderWebhookSignature.VerificationStatus.VERIFIED
        assert signature.verified_at is not None

    def test_is_idempotent_for_already_verified_signature(self):
        signature = PaymentProviderWebhookSignatureFactory(verified=True)
        original_verified_at = signature.verified_at

        updated = mark_signature_verified(
            signature.pk,
            verified_at=timezone.now() + timedelta(hours=1),
        )

        assert updated.verification_status == PaymentProviderWebhookSignature.VerificationStatus.VERIFIED
        assert updated.verified_at == original_verified_at

    def test_rejects_inactive_signature(self):
        signature = PaymentProviderWebhookSignatureFactory(inactive=True)

        with pytest.raises(PaymentProviderWebhookSignature.DoesNotExist):
            mark_signature_verified(signature.pk)


class TestMarkSignatureFailed:
    def test_marks_signature_failed_with_error_code(self, signature):
        updated = mark_signature_failed(
            signature.pk,
            error_code="INVALID_SIGNATURE",
        )

        assert updated.verification_status == PaymentProviderWebhookSignature.VerificationStatus.FAILED
        assert updated.verification_error_code == "INVALID_SIGNATURE"
        assert updated.verification_error_message == ""
        assert updated.verified_at is None

    def test_marks_signature_failed_with_error_message(self, signature):
        updated = mark_signature_failed(
            signature.pk,
            error_message="The signature did not match.",
        )

        assert updated.verification_status == PaymentProviderWebhookSignature.VerificationStatus.FAILED
        assert updated.verification_error_code == ""
        assert updated.verification_error_message == "The signature did not match."

    def test_marks_signature_failed_with_both_error_details(self, signature):
        updated = mark_signature_failed(
            signature.pk,
            error_code="SIGNATURE_MISMATCH",
            error_message="The supplied signature is invalid.",
        )

        assert updated.verification_error_code == "SIGNATURE_MISMATCH"
        assert updated.verification_error_message == "The supplied signature is invalid."

    def test_clears_previous_verified_timestamp(self):
        signature = PaymentProviderWebhookSignatureFactory(verified=True)

        updated = mark_signature_failed(
            signature.pk,
            error_code="KEY_REVOKED",
        )

        assert updated.verification_status == PaymentProviderWebhookSignature.VerificationStatus.FAILED
        assert updated.verified_at is None

    def test_persists_failed_state(self, signature):
        mark_signature_failed(
            signature.pk,
            error_code="INVALID_SIGNATURE",
        )

        signature.refresh_from_db()

        assert signature.verification_status == PaymentProviderWebhookSignature.VerificationStatus.FAILED
        assert signature.verification_error_code == "INVALID_SIGNATURE"

    def test_rejects_missing_error_details(self, signature):
        with pytest.raises(ValidationError):
            mark_signature_failed(signature.pk)

    def test_rejects_empty_error_details(self, signature):
        with pytest.raises(ValidationError):
            mark_signature_failed(
                signature.pk,
                error_code="",
                error_message="",
            )

    def test_rejects_inactive_signature(self):
        signature = PaymentProviderWebhookSignatureFactory(inactive=True)

        with pytest.raises(PaymentProviderWebhookSignature.DoesNotExist):
            mark_signature_failed(
                signature.pk,
                error_code="INVALID_SIGNATURE",
            )


class TestMarkSignatureSkipped:
    def test_marks_signature_skipped(self, signature):
        updated = mark_signature_skipped(signature.pk)

        assert updated.verification_status == PaymentProviderWebhookSignature.VerificationStatus.SKIPPED
        assert updated.verified_at is None
        assert updated.verification_error_code == ""
        assert updated.verification_error_message == ""

    def test_clears_previous_failure_details(self):
        signature = PaymentProviderWebhookSignatureFactory(failed=True)

        updated = mark_signature_skipped(signature.pk)

        assert updated.verification_status == PaymentProviderWebhookSignature.VerificationStatus.SKIPPED
        assert updated.verification_error_code == ""
        assert updated.verification_error_message == ""

    def test_persists_skipped_state(self, signature):
        mark_signature_skipped(signature.pk)

        signature.refresh_from_db()

        assert signature.verification_status == PaymentProviderWebhookSignature.VerificationStatus.SKIPPED

    def test_rejects_inactive_signature(self):
        signature = PaymentProviderWebhookSignatureFactory(inactive=True)

        with pytest.raises(PaymentProviderWebhookSignature.DoesNotExist):
            mark_signature_skipped(signature.pk)


class TestResetSignatureVerification:
    @pytest.mark.parametrize(
        "trait",
        ["verified", "failed", "skipped"],
    )
    def test_resets_terminal_status_to_pending(self, trait):
        signature = PaymentProviderWebhookSignatureFactory(**{trait: True})

        updated = reset_signature_verification(signature.pk)

        assert updated.verification_status == PaymentProviderWebhookSignature.VerificationStatus.PENDING
        assert updated.verified_at is None
        assert updated.verification_error_code == ""
        assert updated.verification_error_message == ""

    def test_persists_pending_state(self):
        signature = PaymentProviderWebhookSignatureFactory(failed=True)

        reset_signature_verification(signature.pk)

        signature.refresh_from_db()

        assert signature.verification_status == PaymentProviderWebhookSignature.VerificationStatus.PENDING
        assert signature.verified_at is None

    def test_rejects_inactive_signature(self):
        signature = PaymentProviderWebhookSignatureFactory(inactive=True)

        with pytest.raises(PaymentProviderWebhookSignature.DoesNotExist):
            reset_signature_verification(signature.pk)


class TestDeactivateSignature:
    def test_deactivates_active_signature(self, signature):
        updated = deactivate_signature(signature.pk)

        assert updated.is_active is False

    def test_persists_deactivation(self, signature):
        deactivate_signature(signature.pk)

        signature.refresh_from_db()

        assert signature.is_active is False

    def test_rejects_already_inactive_signature(self):
        signature = PaymentProviderWebhookSignatureFactory(inactive=True)

        with pytest.raises(PaymentProviderWebhookSignature.DoesNotExist):
            deactivate_signature(signature.pk)


class TestReactivateSignature:
    def test_reactivates_inactive_signature(self):
        signature = PaymentProviderWebhookSignatureFactory(inactive=True)

        updated = reactivate_signature(signature.pk)

        assert updated.is_active is True

    def test_persists_reactivation(self):
        signature = PaymentProviderWebhookSignatureFactory(inactive=True)

        reactivate_signature(signature.pk)

        signature.refresh_from_db()

        assert signature.is_active is True

    def test_can_reactivate_active_signature(self, signature):
        updated = reactivate_signature(signature.pk)

        assert updated.is_active is True

    def test_preserves_verification_status_when_reactivating(self):
        signature = PaymentProviderWebhookSignatureFactory(
            inactive=True,
            failed=True,
        )

        updated = reactivate_signature(signature.pk)

        assert updated.is_active is True
        assert updated.verification_status == PaymentProviderWebhookSignature.VerificationStatus.FAILED
        assert updated.verification_error_code

    def test_raises_for_unknown_signature(self):
        with pytest.raises(PaymentProviderWebhookSignature.DoesNotExist):
            reactivate_signature("00000000-0000-0000-0000-000000000001")


class TestDeleteSignature:
    def test_deletes_signature(self, signature):
        signature_id = signature.pk

        result = delete_signature(signature_id)

        assert result is None
        assert not PaymentProviderWebhookSignature.objects.filter(
            pk=signature_id,
        ).exists()

    def test_deletes_inactive_signature(self):
        signature = PaymentProviderWebhookSignatureFactory(inactive=True)
        signature_id = signature.pk

        delete_signature(signature_id)

        assert not PaymentProviderWebhookSignature.objects.filter(
            pk=signature_id,
        ).exists()

    def test_raises_for_unknown_signature(self):
        with pytest.raises(PaymentProviderWebhookSignature.DoesNotExist):
            delete_signature("00000000-0000-0000-0000-000000000001")


class TestServiceTransactionBehavior:
    def test_failed_update_does_not_persist_partial_changes(self, signature):
        original_header = signature.signature_header

        with pytest.raises(ValidationError):
            update_signature(
                signature.pk,
                data={
                    "signature_header": "X-Changed-Signature",
                    "metadata": ["invalid"],
                },
            )

        signature.refresh_from_db()

        assert signature.signature_header == original_header
        assert signature.metadata == {}

    def test_failed_state_transition_does_not_change_record(self, signature):
        original_status = signature.verification_status

        with pytest.raises(ValidationError):
            mark_signature_failed(signature.pk)

        signature.refresh_from_db()

        assert signature.verification_status == original_status
        assert signature.verified_at is None
        assert signature.verification_error_code == ""
        assert signature.verification_error_message == ""

    def test_state_transition_does_not_change_signature_fingerprints(
        self,
        signature,
    ):
        original_signature_hash = signature.signature_value_hash
        original_payload_hash = signature.payload_hash

        mark_signature_verified(signature.pk)

        signature.refresh_from_db()

        assert signature.signature_value_hash == original_signature_hash
        assert signature.payload_hash == original_payload_hash