from datetime import timedelta
from uuid import uuid4

import pytest
from django.db.models import QuerySet
from django.utils import timezone

from core.finance.payment_providers.models.provider_webhooks.payment_provider_webhook_signature import (
    PaymentProviderWebhookSignature,
)
from core.finance.payment_providers.selectors.provider_webhooks.payment_provider_webhook_signature_selector import (
    count_signatures,
    get_failed_signatures,
    get_latest_failed_signature_for_endpoint,
    get_latest_signature_for_endpoint,
    get_latest_verified_signature_for_endpoint,
    get_pending_signatures,
    get_signature_by_id,
    get_signature_by_id_or_raise,
    get_signature_queryset,
    get_signature_status_counts,
    get_signatures,
    get_signatures_by_key_identifier,
    get_signatures_by_payload_hash,
    get_signatures_by_signature_hash,
    get_signatures_for_endpoint,
    get_signatures_for_event,
    get_signatures_for_provider,
    get_signatures_for_provider_account,
    get_signatures_for_verification_retry,
    get_signatures_with_verification_errors,
    get_skipped_signatures,
    get_verified_signatures,
    has_failed_signature,
    has_verified_signature,
    signature_exists,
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


class TestGetSignatureQueryset:
    def test_returns_queryset(self):
        assert isinstance(get_signature_queryset(), QuerySet)

    def test_excludes_inactive_signatures_by_default(self):
        active = PaymentProviderWebhookSignatureFactory()
        inactive = PaymentProviderWebhookSignatureFactory(inactive=True)

        assert set(get_signature_queryset()) == {active}
        assert inactive not in get_signature_queryset()

    def test_includes_inactive_signatures_when_requested(self):
        active = PaymentProviderWebhookSignatureFactory()
        inactive = PaymentProviderWebhookSignatureFactory(inactive=True)

        assert set(get_signature_queryset(include_inactive=True)) == {
            active,
            inactive,
        }

    def test_selects_related_objects_by_default(self):
        signature = PaymentProviderWebhookSignatureFactory()

        result = get_signature_queryset().get(pk=signature.pk)

        assert "endpoint" in result._state.fields_cache
        assert "event" in result._state.fields_cache
        assert "provider" in result.endpoint._state.fields_cache
        assert "provider_account" in result.endpoint._state.fields_cache

    def test_can_disable_related_object_selection(self):
        queryset = get_signature_queryset(select_related=False)

        assert queryset.query.select_related is False


class TestGetSignatureById:
    def test_retrieves_signature_by_uuid(self):
        signature = PaymentProviderWebhookSignatureFactory()

        assert get_signature_by_id(signature.pk) == signature

    def test_retrieves_signature_by_string_uuid(self):
        signature = PaymentProviderWebhookSignatureFactory()

        assert get_signature_by_id(str(signature.pk)) == signature

    def test_returns_none_for_unknown_id(self):
        assert get_signature_by_id(uuid4()) is None

    def test_excludes_inactive_signature_by_default(self):
        signature = PaymentProviderWebhookSignatureFactory(inactive=True)

        assert get_signature_by_id(signature.pk) is None

    def test_can_retrieve_inactive_signature(self):
        signature = PaymentProviderWebhookSignatureFactory(inactive=True)

        assert (
            get_signature_by_id(
                signature.pk,
                include_inactive=True,
            )
            == signature
        )

    def test_raise_variant_returns_matching_signature(self):
        signature = PaymentProviderWebhookSignatureFactory()

        assert get_signature_by_id_or_raise(signature.pk) == signature

    def test_raise_variant_raises_for_unknown_id(self):
        with pytest.raises(PaymentProviderWebhookSignature.DoesNotExist):
            get_signature_by_id_or_raise(uuid4())

    def test_raise_variant_excludes_inactive_by_default(self):
        signature = PaymentProviderWebhookSignatureFactory(inactive=True)

        with pytest.raises(PaymentProviderWebhookSignature.DoesNotExist):
            get_signature_by_id_or_raise(signature.pk)

    def test_raise_variant_can_retrieve_inactive_signature(self):
        signature = PaymentProviderWebhookSignatureFactory(inactive=True)

        assert (
            get_signature_by_id_or_raise(
                signature.pk,
                include_inactive=True,
            )
            == signature
        )


class TestGetSignatures:
    def test_returns_active_signatures_by_default(self):
        active = PaymentProviderWebhookSignatureFactory()
        inactive = PaymentProviderWebhookSignatureFactory(inactive=True)

        assert set(get_signatures()) == {active}
        assert inactive not in get_signatures()

    def test_filters_by_endpoint_id(self):
        endpoint = PaymentProviderWebhookEndpointFactory()
        matching = PaymentProviderWebhookSignatureFactory(endpoint=endpoint)
        PaymentProviderWebhookSignatureFactory()

        assert list(get_signatures(endpoint_id=endpoint.pk)) == [matching]

    def test_filters_by_event_id(self):
        event = PaymentProviderWebhookEventFactory()
        endpoint = PaymentProviderWebhookEndpointFactory(
            provider=event.provider,
        )
        matching = PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            event=event,
        )
        PaymentProviderWebhookSignatureFactory()

        assert list(get_signatures(event_id=event.pk)) == [matching]

    def test_filters_by_provider_id(self):
        endpoint = PaymentProviderWebhookEndpointFactory()
        matching = PaymentProviderWebhookSignatureFactory(endpoint=endpoint)
        PaymentProviderWebhookSignatureFactory()

        assert list(
            get_signatures(provider_id=endpoint.provider_id)
        ) == [matching]

    def test_filters_by_provider_account_id(self):
        endpoint = PaymentProviderWebhookEndpointFactory()

        if endpoint.provider_account_id is None:
            pytest.skip("The endpoint factory does not create provider accounts.")

        matching = PaymentProviderWebhookSignatureFactory(endpoint=endpoint)
        PaymentProviderWebhookSignatureFactory()

        assert list(
            get_signatures(
                provider_account_id=endpoint.provider_account_id,
            )
        ) == [matching]

    def test_filters_by_algorithm(self):
        matching = PaymentProviderWebhookSignatureFactory(hmac_sha384=True)
        PaymentProviderWebhookSignatureFactory()

        assert list(
            get_signatures(
                algorithm=PaymentProviderWebhookSignature.Algorithm.HMAC_SHA384,
            )
        ) == [matching]

    def test_filters_by_verification_status(self):
        matching = PaymentProviderWebhookSignatureFactory(verified=True)
        PaymentProviderWebhookSignatureFactory()

        assert list(
            get_signatures(
                verification_status=(
                    PaymentProviderWebhookSignature.VerificationStatus.VERIFIED
                ),
            )
        ) == [matching]

    def test_filters_by_active_state(self):
        active = PaymentProviderWebhookSignatureFactory()
        inactive = PaymentProviderWebhookSignatureFactory(inactive=True)

        assert list(get_signatures(is_active=True)) == [active]
        assert list(get_signatures(is_active=False)) == [inactive]

    def test_filters_by_key_identifier(self):
        matching = PaymentProviderWebhookSignatureFactory(
            key_identifier="rotation-key-v2",
        )
        PaymentProviderWebhookSignatureFactory()

        assert list(
            get_signatures(key_identifier="rotation-key-v2")
        ) == [matching]

    def test_filters_by_payload_hash(self):
        matching = PaymentProviderWebhookSignatureFactory(
            payload_hash="payload-fingerprint-001",
        )
        PaymentProviderWebhookSignatureFactory()

        assert list(
            get_signatures(payload_hash="payload-fingerprint-001")
        ) == [matching]

    def test_filters_by_signature_value_hash(self):
        matching = PaymentProviderWebhookSignatureFactory(
            signature_value_hash="signature-fingerprint-001",
        )
        PaymentProviderWebhookSignatureFactory()

        assert list(
            get_signatures(
                signature_value_hash="signature-fingerprint-001",
            )
        ) == [matching]

    def test_filters_by_signed_after_inclusively(self):
        signed_at = timezone.now()
        matching = PaymentProviderWebhookSignatureFactory(
            signed_at=signed_at,
        )
        PaymentProviderWebhookSignatureFactory(
            signed_at=signed_at - timedelta(days=2),
        )

        assert list(
            get_signatures(signed_after=signed_at)
        ) == [matching]

    def test_filters_by_signed_before_inclusively(self):
        signed_at = timezone.now()
        matching = PaymentProviderWebhookSignatureFactory(
            signed_at=signed_at,
        )
        PaymentProviderWebhookSignatureFactory(
            signed_at=signed_at + timedelta(days=2),
        )

        assert list(
            get_signatures(signed_before=signed_at)
        ) == [matching]

    def test_signed_date_filters_exclude_null_values(self):
        unsigned = PaymentProviderWebhookSignatureFactory(signed_at=None)

        result = get_signatures(
            signed_after=timezone.now() - timedelta(days=1),
        )

        assert unsigned not in result

    def test_filters_by_verified_after_inclusively(self):
        verified_at = timezone.now()
        matching = PaymentProviderWebhookSignatureFactory(
            verified=True,
            verified_at=verified_at,
        )
        PaymentProviderWebhookSignatureFactory(
            verified=True,
            verified_at=verified_at - timedelta(days=2),
        )

        assert list(
            get_signatures(verified_after=verified_at)
        ) == [matching]

    def test_filters_by_verified_before_inclusively(self):
        verified_at = timezone.now()
        matching = PaymentProviderWebhookSignatureFactory(
            verified=True,
            verified_at=verified_at,
        )
        PaymentProviderWebhookSignatureFactory(
            verified=True,
            verified_at=verified_at + timedelta(days=2),
        )

        assert list(
            get_signatures(verified_before=verified_at)
        ) == [matching]

    def test_verified_date_filters_exclude_null_values(self):
        pending = PaymentProviderWebhookSignatureFactory()

        result = get_signatures(
            verified_after=timezone.now() - timedelta(days=1),
        )

        assert pending not in result

    def test_filters_by_created_after(self):
        created_after = timezone.now() - timedelta(minutes=1)
        signature = PaymentProviderWebhookSignatureFactory()

        assert signature in get_signatures(created_after=created_after)

    def test_filters_by_created_before(self):
        created_before = timezone.now() + timedelta(minutes=1)
        signature = PaymentProviderWebhookSignatureFactory()

        assert signature in get_signatures(created_before=created_before)

    def test_can_include_inactive_records(self):
        active = PaymentProviderWebhookSignatureFactory()
        inactive = PaymentProviderWebhookSignatureFactory(inactive=True)

        assert set(get_signatures(include_inactive=True)) == {
            active,
            inactive,
        }

    def test_combines_multiple_filters(self):
        endpoint = PaymentProviderWebhookEndpointFactory()
        matching = PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            verified=True,
            hmac_sha384=True,
            key_identifier="combined-key",
        )
        PaymentProviderWebhookSignatureFactory(endpoint=endpoint)
        PaymentProviderWebhookSignatureFactory(
            verified=True,
            hmac_sha384=True,
            key_identifier="combined-key",
        )

        result = get_signatures(
            endpoint_id=endpoint.pk,
            algorithm=PaymentProviderWebhookSignature.Algorithm.HMAC_SHA384,
            verification_status=(
                PaymentProviderWebhookSignature.VerificationStatus.VERIFIED
            ),
            key_identifier="combined-key",
        )

        assert list(result) == [matching]

    def test_uses_model_default_ordering(self):
        first = PaymentProviderWebhookSignatureFactory()
        second = PaymentProviderWebhookSignatureFactory()

        first.created_at = timezone.now() - timedelta(minutes=2)
        second.created_at = timezone.now() - timedelta(minutes=1)
        PaymentProviderWebhookSignature.objects.filter(pk=first.pk).update(
            created_at=first.created_at,
        )
        PaymentProviderWebhookSignature.objects.filter(pk=second.pk).update(
            created_at=second.created_at,
        )

        assert list(get_signatures()) == [second, first]


class TestScopedSignatureSelectors:
    def test_get_signatures_for_endpoint(self):
        endpoint = PaymentProviderWebhookEndpointFactory()
        matching = PaymentProviderWebhookSignatureFactory(endpoint=endpoint)
        PaymentProviderWebhookSignatureFactory()

        assert list(get_signatures_for_endpoint(endpoint.pk)) == [matching]

    def test_endpoint_selector_filters_by_status_and_algorithm(self):
        endpoint = PaymentProviderWebhookEndpointFactory()
        matching = PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            verified=True,
            hmac_sha512=True,
        )
        PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            hmac_sha384=True,
        )

        result = get_signatures_for_endpoint(
            endpoint.pk,
            verification_status=(
                PaymentProviderWebhookSignature.VerificationStatus.VERIFIED
            ),
            algorithm=PaymentProviderWebhookSignature.Algorithm.HMAC_SHA512,
        )

        assert list(result) == [matching]

    def test_endpoint_selector_can_include_inactive_records(self):
        endpoint = PaymentProviderWebhookEndpointFactory()
        inactive = PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            inactive=True,
        )

        assert list(
            get_signatures_for_endpoint(
                endpoint.pk,
                include_inactive=True,
            )
        ) == [inactive]

    def test_get_signatures_for_event(self):
        event = PaymentProviderWebhookEventFactory()
        endpoint = PaymentProviderWebhookEndpointFactory(
            provider=event.provider,
        )
        matching = PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            event=event,
        )
        PaymentProviderWebhookSignatureFactory(endpoint=endpoint)

        assert list(get_signatures_for_event(event.pk)) == [matching]

    def test_event_selector_filters_by_verification_status(self):
        event = PaymentProviderWebhookEventFactory()
        endpoint = PaymentProviderWebhookEndpointFactory(
            provider=event.provider,
        )
        matching = PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            event=event,
            failed=True,
        )
        PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            event=event,
        )

        assert list(
            get_signatures_for_event(
                event.pk,
                verification_status=(
                    PaymentProviderWebhookSignature.VerificationStatus.FAILED
                ),
            )
        ) == [matching]

    def test_event_selector_can_include_inactive_records(self):
        event = PaymentProviderWebhookEventFactory()
        endpoint = PaymentProviderWebhookEndpointFactory(
            provider=event.provider,
        )
        inactive = PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            event=event,
            inactive=True,
        )

        assert list(
            get_signatures_for_event(
                event.pk,
                include_inactive=True,
            )
        ) == [inactive]

    def test_get_signatures_for_provider(self):
        endpoint = PaymentProviderWebhookEndpointFactory()
        matching = PaymentProviderWebhookSignatureFactory(endpoint=endpoint)
        PaymentProviderWebhookSignatureFactory()

        assert list(
            get_signatures_for_provider(endpoint.provider_id)
        ) == [matching]

    def test_provider_selector_filters_by_status_and_algorithm(self):
        endpoint = PaymentProviderWebhookEndpointFactory()
        matching = PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            verified=True,
            rsa_sha256=True,
        )
        PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            rsa_sha384=True,
        )

        result = get_signatures_for_provider(
            endpoint.provider_id,
            verification_status=(
                PaymentProviderWebhookSignature.VerificationStatus.VERIFIED
            ),
            algorithm=PaymentProviderWebhookSignature.Algorithm.RSA_SHA256,
        )

        assert list(result) == [matching]

    def test_provider_selector_can_include_inactive_records(self):
        endpoint = PaymentProviderWebhookEndpointFactory()
        inactive = PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            inactive=True,
        )

        assert list(
            get_signatures_for_provider(
                endpoint.provider_id,
                include_inactive=True,
            )
        ) == [inactive]

    def test_get_signatures_for_provider_account(self):
        endpoint = PaymentProviderWebhookEndpointFactory()

        if endpoint.provider_account_id is None:
            pytest.skip("The endpoint factory does not create provider accounts.")

        matching = PaymentProviderWebhookSignatureFactory(endpoint=endpoint)
        PaymentProviderWebhookSignatureFactory()

        assert list(
            get_signatures_for_provider_account(endpoint.provider_account_id)
        ) == [matching]

    def test_provider_account_selector_filters_by_status(self):
        endpoint = PaymentProviderWebhookEndpointFactory()

        if endpoint.provider_account_id is None:
            pytest.skip("The endpoint factory does not create provider accounts.")

        matching = PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            verified=True,
        )
        PaymentProviderWebhookSignatureFactory(endpoint=endpoint)

        assert list(
            get_signatures_for_provider_account(
                endpoint.provider_account_id,
                verification_status=(
                    PaymentProviderWebhookSignature.VerificationStatus.VERIFIED
                ),
            )
        ) == [matching]

    def test_provider_account_selector_can_include_inactive_records(self):
        endpoint = PaymentProviderWebhookEndpointFactory()

        if endpoint.provider_account_id is None:
            pytest.skip("The endpoint factory does not create provider accounts.")

        inactive = PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            inactive=True,
        )

        assert list(
            get_signatures_for_provider_account(
                endpoint.provider_account_id,
                include_inactive=True,
            )
        ) == [inactive]


class TestStatusSpecificSelectors:
    def test_get_pending_signatures_returns_active_pending_records(self):
        endpoint = PaymentProviderWebhookEndpointFactory()
        pending = PaymentProviderWebhookSignatureFactory(endpoint=endpoint)
        PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            verified=True,
        )
        PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            inactive=True,
        )

        assert list(
            get_pending_signatures(endpoint_id=endpoint.pk)
        ) == [pending]

    def test_pending_selector_filters_by_provider(self):
        endpoint = PaymentProviderWebhookEndpointFactory()
        matching = PaymentProviderWebhookSignatureFactory(endpoint=endpoint)
        PaymentProviderWebhookSignatureFactory()

        assert list(
            get_pending_signatures(provider_id=endpoint.provider_id)
        ) == [matching]

    def test_pending_selector_respects_limit(self):
        endpoint = PaymentProviderWebhookEndpointFactory()
        signatures = [
            PaymentProviderWebhookSignatureFactory(endpoint=endpoint)
            for _ in range(3)
        ]

        result = list(
            get_pending_signatures(
                endpoint_id=endpoint.pk,
                limit=2,
            )
        )

        assert len(result) == 2
        assert set(result).issubset(set(signatures))

    def test_pending_selector_returns_all_matches_without_limit(self):
        endpoint = PaymentProviderWebhookEndpointFactory()
        signatures = [
            PaymentProviderWebhookSignatureFactory(endpoint=endpoint)
            for _ in range(3)
        ]

        assert set(
            get_pending_signatures(endpoint_id=endpoint.pk)
        ) == set(signatures)

    def test_get_verified_signatures_filters_by_endpoint_event_and_provider(self):
        event = PaymentProviderWebhookEventFactory()
        endpoint = PaymentProviderWebhookEndpointFactory(
            provider=event.provider,
        )
        matching = PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            event=event,
            verified=True,
        )
        PaymentProviderWebhookSignatureFactory(endpoint=endpoint)
        PaymentProviderWebhookSignatureFactory(verified=True)

        result = get_verified_signatures(
            endpoint_id=endpoint.pk,
            event_id=event.pk,
            provider_id=endpoint.provider_id,
        )

        assert list(result) == [matching]

    def test_verified_selector_filters_by_verified_date_range(self):
        now = timezone.now()
        matching = PaymentProviderWebhookSignatureFactory(
            verified=True,
            verified_at=now,
        )
        PaymentProviderWebhookSignatureFactory(
            verified=True,
            verified_at=now - timedelta(days=3),
        )

        result = get_verified_signatures(
            verified_after=now - timedelta(days=1),
            verified_before=now + timedelta(minutes=1),
        )

        assert list(result) == [matching]

    def test_get_failed_signatures_filters_by_endpoint_event_and_provider(self):
        event = PaymentProviderWebhookEventFactory()
        endpoint = PaymentProviderWebhookEndpointFactory(
            provider=event.provider,
        )
        matching = PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            event=event,
            failed=True,
        )
        PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            failed=True,
        )
        PaymentProviderWebhookSignatureFactory(failed=True)

        result = get_failed_signatures(
            endpoint_id=endpoint.pk,
            event_id=event.pk,
            provider_id=endpoint.provider_id,
        )

        assert list(result) == [matching]

    def test_failed_selector_filters_by_created_date_range(self):
        now = timezone.now()
        matching = PaymentProviderWebhookSignatureFactory(failed=True)
        PaymentProviderWebhookSignatureFactory(failed=True)

        result = get_failed_signatures(
            created_after=now - timedelta(minutes=1),
            created_before=now + timedelta(minutes=1),
        )

        assert matching in result

    def test_get_skipped_signatures_filters_by_endpoint_and_provider(self):
        endpoint = PaymentProviderWebhookEndpointFactory()
        matching = PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            skipped=True,
        )
        PaymentProviderWebhookSignatureFactory(endpoint=endpoint)
        PaymentProviderWebhookSignatureFactory(skipped=True)

        assert list(
            get_skipped_signatures(
                endpoint_id=endpoint.pk,
                provider_id=endpoint.provider_id,
            )
        ) == [matching]


class TestSignatureLookupSelectors:
    def test_get_signatures_by_payload_hash(self):
        matching = PaymentProviderWebhookSignatureFactory(
            payload_hash="unique-payload-hash",
        )
        PaymentProviderWebhookSignatureFactory()

        assert list(
            get_signatures_by_payload_hash("unique-payload-hash")
        ) == [matching]

    def test_payload_hash_lookup_can_be_scoped_to_endpoint(self):
        endpoint = PaymentProviderWebhookEndpointFactory()
        matching = PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            payload_hash="shared-payload-hash",
        )
        PaymentProviderWebhookSignatureFactory(
            payload_hash="shared-payload-hash",
        )

        assert list(
            get_signatures_by_payload_hash(
                "shared-payload-hash",
                endpoint_id=endpoint.pk,
            )
        ) == [matching]

    def test_payload_hash_lookup_can_include_inactive_records(self):
        signature = PaymentProviderWebhookSignatureFactory(
            inactive=True,
            payload_hash="inactive-payload-hash",
        )

        assert list(
            get_signatures_by_payload_hash(
                "inactive-payload-hash",
                include_inactive=True,
            )
        ) == [signature]

    def test_get_signatures_by_signature_hash(self):
        matching = PaymentProviderWebhookSignatureFactory(
            signature_value_hash="unique-signature-hash",
        )
        PaymentProviderWebhookSignatureFactory()

        assert list(
            get_signatures_by_signature_hash("unique-signature-hash")
        ) == [matching]

    def test_signature_hash_lookup_can_be_scoped_to_endpoint(self):
        endpoint = PaymentProviderWebhookEndpointFactory()
        matching = PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            signature_value_hash="shared-signature-hash",
        )
        PaymentProviderWebhookSignatureFactory(
            signature_value_hash="shared-signature-hash",
        )

        assert list(
            get_signatures_by_signature_hash(
                "shared-signature-hash",
                endpoint_id=endpoint.pk,
            )
        ) == [matching]

    def test_signature_hash_lookup_can_include_inactive_records(self):
        signature = PaymentProviderWebhookSignatureFactory(
            inactive=True,
            signature_value_hash="inactive-signature-hash",
        )

        assert list(
            get_signatures_by_signature_hash(
                "inactive-signature-hash",
                include_inactive=True,
            )
        ) == [signature]

    def test_get_signatures_by_key_identifier(self):
        matching = PaymentProviderWebhookSignatureFactory(
            key_identifier="signing-key-2026",
        )
        PaymentProviderWebhookSignatureFactory()

        assert list(
            get_signatures_by_key_identifier("signing-key-2026")
        ) == [matching]

    def test_key_identifier_lookup_can_be_scoped_to_endpoint(self):
        endpoint = PaymentProviderWebhookEndpointFactory()
        matching = PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            key_identifier="shared-key",
        )
        PaymentProviderWebhookSignatureFactory(
            key_identifier="shared-key",
        )

        assert list(
            get_signatures_by_key_identifier(
                "shared-key",
                endpoint_id=endpoint.pk,
            )
        ) == [matching]

    def test_key_identifier_lookup_can_include_inactive_records(self):
        signature = PaymentProviderWebhookSignatureFactory(
            inactive=True,
            key_identifier="inactive-key",
        )

        assert list(
            get_signatures_by_key_identifier(
                "inactive-key",
                include_inactive=True,
            )
        ) == [signature]


class TestLatestSignatureSelectors:
    def test_get_latest_signature_for_endpoint(self):
        endpoint = PaymentProviderWebhookEndpointFactory()
        older = PaymentProviderWebhookSignatureFactory(endpoint=endpoint)
        newer = PaymentProviderWebhookSignatureFactory(endpoint=endpoint)

        older_created_at = timezone.now() - timedelta(minutes=2)
        newer_created_at = timezone.now() - timedelta(minutes=1)

        PaymentProviderWebhookSignature.objects.filter(pk=older.pk).update(
            created_at=older_created_at,
        )
        PaymentProviderWebhookSignature.objects.filter(pk=newer.pk).update(
            created_at=newer_created_at,
        )

        assert get_latest_signature_for_endpoint(endpoint.pk) == newer

    def test_latest_signature_excludes_inactive_by_default(self):
        endpoint = PaymentProviderWebhookEndpointFactory()
        active = PaymentProviderWebhookSignatureFactory(endpoint=endpoint)
        PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            inactive=True,
        )

        assert get_latest_signature_for_endpoint(endpoint.pk) == active

    def test_latest_signature_can_include_inactive_records(self):
        endpoint = PaymentProviderWebhookEndpointFactory()
        PaymentProviderWebhookSignatureFactory(endpoint=endpoint)
        inactive = PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            inactive=True,
        )

        assert (
            get_latest_signature_for_endpoint(
                endpoint.pk,
                include_inactive=True,
            )
            == inactive
        )

    def test_latest_signature_returns_none_when_no_records_exist(self):
        endpoint = PaymentProviderWebhookEndpointFactory()

        assert get_latest_signature_for_endpoint(endpoint.pk) is None

    def test_get_latest_verified_signature_for_endpoint(self):
        endpoint = PaymentProviderWebhookEndpointFactory()
        older = PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            verified=True,
        )
        newer = PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            verified=True,
        )
        PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            failed=True,
        )

        older_verified_at = timezone.now() - timedelta(minutes=2)
        newer_verified_at = timezone.now() - timedelta(minutes=1)

        PaymentProviderWebhookSignature.objects.filter(pk=older.pk).update(
            verified_at=older_verified_at,
        )
        PaymentProviderWebhookSignature.objects.filter(pk=newer.pk).update(
            verified_at=newer_verified_at,
        )

        assert get_latest_verified_signature_for_endpoint(endpoint.pk) == newer

    def test_latest_verified_signature_returns_none_when_absent(self):
        endpoint = PaymentProviderWebhookEndpointFactory()

        assert get_latest_verified_signature_for_endpoint(endpoint.pk) is None

    def test_latest_verified_signature_excludes_inactive_records(self):
        endpoint = PaymentProviderWebhookEndpointFactory()
        PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            verified=True,
            inactive=True,
        )

        assert get_latest_verified_signature_for_endpoint(endpoint.pk) is None

    def test_get_latest_failed_signature_for_endpoint(self):
        endpoint = PaymentProviderWebhookEndpointFactory()
        older = PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            failed=True,
        )
        newer = PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            failed=True,
        )

        older_created_at = timezone.now() - timedelta(minutes=2)
        newer_created_at = timezone.now() - timedelta(minutes=1)

        PaymentProviderWebhookSignature.objects.filter(pk=older.pk).update(
            created_at=older_created_at,
        )
        PaymentProviderWebhookSignature.objects.filter(pk=newer.pk).update(
            created_at=newer_created_at,
        )

        assert get_latest_failed_signature_for_endpoint(endpoint.pk) == newer

    def test_latest_failed_signature_returns_none_when_absent(self):
        endpoint = PaymentProviderWebhookEndpointFactory()

        assert get_latest_failed_signature_for_endpoint(endpoint.pk) is None


class TestVerificationErrorSelectors:
    def test_returns_failed_signatures_with_error_details(self):
        endpoint = PaymentProviderWebhookEndpointFactory()
        with_code = PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            failed=True,
            verification_error_code="INVALID_SIGNATURE",
            verification_error_message="Signature mismatch.",
        )
        with_message = PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            failed=True,
            verification_error_code="",
            verification_error_message="Malformed signature.",
        )
        without_errors = PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            failed=True,
        )
        PaymentProviderWebhookSignature.objects.filter(
            pk=without_errors.pk,
        ).update(
            verification_error_code="",
            verification_error_message="",
        )
        PaymentProviderWebhookSignatureFactory(endpoint=endpoint)

        result = get_signatures_with_verification_errors(
            endpoint_id=endpoint.pk,
        )

        assert set(result) == {with_code, with_message}

    def test_error_selector_can_filter_by_provider(self):
        endpoint = PaymentProviderWebhookEndpointFactory()
        matching = PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            failed=True,
        )
        PaymentProviderWebhookSignatureFactory(failed=True)

        assert list(
            get_signatures_with_verification_errors(
                provider_id=endpoint.provider_id,
            )
        ) == [matching]


class TestVerificationRetrySelector:
    def test_returns_active_failed_signatures_in_creation_order(self):
        endpoint = PaymentProviderWebhookEndpointFactory()
        first = PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            failed=True,
        )
        second = PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            failed=True,
        )
        PaymentProviderWebhookSignatureFactory(endpoint=endpoint)
        PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            failed=True,
            inactive=True,
        )

        first_created_at = timezone.now() - timedelta(minutes=2)
        second_created_at = timezone.now() - timedelta(minutes=1)

        PaymentProviderWebhookSignature.objects.filter(pk=first.pk).update(
            created_at=first_created_at,
        )
        PaymentProviderWebhookSignature.objects.filter(pk=second.pk).update(
            created_at=second_created_at,
        )

        result = list(
            get_signatures_for_verification_retry(endpoint_id=endpoint.pk)
        )

        assert result == [first, second]

    def test_retry_selector_can_filter_by_provider(self):
        endpoint = PaymentProviderWebhookEndpointFactory()
        matching = PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            failed=True,
        )
        PaymentProviderWebhookSignatureFactory(failed=True)

        assert list(
            get_signatures_for_verification_retry(
                provider_id=endpoint.provider_id,
            )
        ) == [matching]

    def test_retry_selector_respects_limit(self):
        endpoint = PaymentProviderWebhookEndpointFactory()
        signatures = [
            PaymentProviderWebhookSignatureFactory(
                endpoint=endpoint,
                failed=True,
            )
            for _ in range(3)
        ]

        result = list(
            get_signatures_for_verification_retry(
                endpoint_id=endpoint.pk,
                limit=2,
            )
        )

        assert len(result) == 2
        assert set(result).issubset(set(signatures))

    def test_retry_selector_returns_all_matches_without_limit(self):
        endpoint = PaymentProviderWebhookEndpointFactory()
        signatures = [
            PaymentProviderWebhookSignatureFactory(
                endpoint=endpoint,
                failed=True,
            )
            for _ in range(3)
        ]

        assert set(
            get_signatures_for_verification_retry(endpoint_id=endpoint.pk)
        ) == set(signatures)


class TestSignatureCountsAndExistence:
    def test_count_signatures_counts_matching_records(self):
        endpoint = PaymentProviderWebhookEndpointFactory()
        PaymentProviderWebhookSignatureFactory(endpoint=endpoint)
        PaymentProviderWebhookSignatureFactory(endpoint=endpoint)
        PaymentProviderWebhookSignatureFactory()

        assert count_signatures(endpoint_id=endpoint.pk) == 2

    def test_count_signatures_supports_multiple_filters(self):
        endpoint = PaymentProviderWebhookEndpointFactory()
        PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            verified=True,
            hmac_sha384=True,
        )
        PaymentProviderWebhookSignatureFactory(endpoint=endpoint)
        PaymentProviderWebhookSignatureFactory(
            verified=True,
            hmac_sha384=True,
        )

        assert count_signatures(
            endpoint_id=endpoint.pk,
            provider_id=endpoint.provider_id,
            algorithm=PaymentProviderWebhookSignature.Algorithm.HMAC_SHA384,
            verification_status=(
                PaymentProviderWebhookSignature.VerificationStatus.VERIFIED
            ),
            is_active=True,
        ) == 1

    def test_count_signatures_excludes_inactive_by_default(self):
        endpoint = PaymentProviderWebhookEndpointFactory()
        PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            inactive=True,
        )

        assert count_signatures(endpoint_id=endpoint.pk) == 0

    def test_count_signatures_filters_by_event(self):
        event = PaymentProviderWebhookEventFactory()
        endpoint = PaymentProviderWebhookEndpointFactory(
            provider=event.provider,
        )
        PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            event=event,
        )
        PaymentProviderWebhookSignatureFactory(endpoint=endpoint)

        assert count_signatures(event_id=event.pk) == 1

    def test_count_signatures_filters_by_provider_account(self):
        endpoint = PaymentProviderWebhookEndpointFactory()

        if endpoint.provider_account_id is None:
            pytest.skip("The endpoint factory does not create provider accounts.")

        PaymentProviderWebhookSignatureFactory(endpoint=endpoint)
        PaymentProviderWebhookSignatureFactory()

        assert count_signatures(
            provider_account_id=endpoint.provider_account_id,
        ) == 1

    def test_count_signatures_filters_by_created_date_range(self):
        now = timezone.now()
        signature = PaymentProviderWebhookSignatureFactory()

        assert count_signatures(
            created_after=now - timedelta(minutes=1),
            created_before=now + timedelta(minutes=1),
        ) == 1
        assert signature is not None

    def test_signature_exists_returns_true_for_matching_payload(self):
        endpoint = PaymentProviderWebhookEndpointFactory()
        PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            payload_hash="existing-payload",
        )

        assert signature_exists(
            endpoint_id=endpoint.pk,
            payload_hash="existing-payload",
        )

    def test_signature_exists_returns_false_for_missing_payload(self):
        endpoint = PaymentProviderWebhookEndpointFactory()

        assert not signature_exists(
            endpoint_id=endpoint.pk,
            payload_hash="missing-payload",
        )

    def test_signature_exists_excludes_inactive_by_default(self):
        endpoint = PaymentProviderWebhookEndpointFactory()
        PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            payload_hash="inactive-payload",
            inactive=True,
        )

        assert not signature_exists(
            endpoint_id=endpoint.pk,
            payload_hash="inactive-payload",
        )

    def test_signature_exists_can_include_inactive_records(self):
        endpoint = PaymentProviderWebhookEndpointFactory()
        PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            payload_hash="inactive-payload",
            inactive=True,
        )

        assert signature_exists(
            endpoint_id=endpoint.pk,
            payload_hash="inactive-payload",
            include_inactive=True,
        )

    def test_has_verified_signature_returns_true(self):
        endpoint = PaymentProviderWebhookEndpointFactory()
        PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            verified=True,
        )

        assert has_verified_signature(endpoint_id=endpoint.pk)

    def test_has_verified_signature_can_filter_by_payload_hash(self):
        endpoint = PaymentProviderWebhookEndpointFactory()
        PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            verified=True,
            payload_hash="verified-payload",
        )
        PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            verified=True,
            payload_hash="another-payload",
        )

        assert has_verified_signature(
            endpoint_id=endpoint.pk,
            payload_hash="verified-payload",
        )
        assert not has_verified_signature(
            endpoint_id=endpoint.pk,
            payload_hash="missing-payload",
        )

    def test_has_verified_signature_excludes_inactive_records(self):
        endpoint = PaymentProviderWebhookEndpointFactory()
        PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            verified=True,
            inactive=True,
        )

        assert not has_verified_signature(endpoint_id=endpoint.pk)

    def test_has_failed_signature_returns_true(self):
        endpoint = PaymentProviderWebhookEndpointFactory()
        PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            failed=True,
        )

        assert has_failed_signature(endpoint_id=endpoint.pk)

    def test_has_failed_signature_can_filter_by_payload_hash(self):
        endpoint = PaymentProviderWebhookEndpointFactory()
        PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            failed=True,
            payload_hash="failed-payload",
        )
        PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            failed=True,
            payload_hash="another-payload",
        )

        assert has_failed_signature(
            endpoint_id=endpoint.pk,
            payload_hash="failed-payload",
        )
        assert not has_failed_signature(
            endpoint_id=endpoint.pk,
            payload_hash="missing-payload",
        )

    def test_has_failed_signature_excludes_inactive_records(self):
        endpoint = PaymentProviderWebhookEndpointFactory()
        PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            failed=True,
            inactive=True,
        )

        assert not has_failed_signature(endpoint_id=endpoint.pk)


class TestSignatureStatusCounts:
    def test_returns_all_statuses_with_zero_counts_when_empty(self):
        result = get_signature_status_counts()

        assert result == {
            status: 0
            for status, _label in PaymentProviderWebhookSignature.VerificationStatus.choices
        }

    def test_counts_each_active_status_for_endpoint(self):
        endpoint = PaymentProviderWebhookEndpointFactory()
        PaymentProviderWebhookSignatureFactory(endpoint=endpoint)
        PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            verified=True,
        )
        PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            failed=True,
        )
        PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            skipped=True,
        )
        PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            inactive=True,
        )

        result = get_signature_status_counts(endpoint_id=endpoint.pk)

        assert result == {
            PaymentProviderWebhookSignature.VerificationStatus.PENDING: 1,
            PaymentProviderWebhookSignature.VerificationStatus.VERIFIED: 1,
            PaymentProviderWebhookSignature.VerificationStatus.FAILED: 1,
            PaymentProviderWebhookSignature.VerificationStatus.SKIPPED: 1,
        }

    def test_includes_inactive_records_when_requested(self):
        endpoint = PaymentProviderWebhookEndpointFactory()
        PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            inactive=True,
        )

        result = get_signature_status_counts(
            endpoint_id=endpoint.pk,
            include_inactive=True,
        )

        assert (
            result[PaymentProviderWebhookSignature.VerificationStatus.PENDING]
            == 1
        )

    def test_filters_counts_by_provider(self):
        endpoint = PaymentProviderWebhookEndpointFactory()
        PaymentProviderWebhookSignatureFactory(endpoint=endpoint)
        PaymentProviderWebhookSignatureFactory(
            endpoint=endpoint,
            verified=True,
        )
        PaymentProviderWebhookSignatureFactory()

        result = get_signature_status_counts(
            provider_id=endpoint.provider_id,
        )

        assert result[
            PaymentProviderWebhookSignature.VerificationStatus.PENDING
        ] == 1
        assert result[
            PaymentProviderWebhookSignature.VerificationStatus.VERIFIED
        ] == 1

    def test_filters_counts_by_endpoint_and_provider_together(self):
        endpoint = PaymentProviderWebhookEndpointFactory()
        other_endpoint = PaymentProviderWebhookEndpointFactory()

        PaymentProviderWebhookSignatureFactory(endpoint=endpoint)
        PaymentProviderWebhookSignatureFactory(
            endpoint=other_endpoint,
            failed=True,
        )

        result = get_signature_status_counts(
            endpoint_id=endpoint.pk,
            provider_id=endpoint.provider_id,
        )

        assert result[
            PaymentProviderWebhookSignature.VerificationStatus.PENDING
        ] == 1
        assert result[
            PaymentProviderWebhookSignature.VerificationStatus.FAILED
        ] == 0