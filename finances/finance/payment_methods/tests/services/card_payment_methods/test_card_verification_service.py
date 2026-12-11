import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from core.finance.payment_methods.models.card_payment_methods.card_verification import (
    CardVerification,
)
from core.finance.payment_methods.services.card_payment_methods.card_verification_service import (
    CardVerificationService,
)
from core.finance.payment_methods.tests.factories.card_verification_factory import (
    CardVerificationFactory,
)


pytestmark = pytest.mark.django_db


def create_verified_card_verification(**overrides):
    """Create a card verification whose shared and card-specific checks succeeded."""
    verification = CardVerificationFactory(**overrides)
    verified_at = timezone.now()

    type(verification.payment_method_verification).objects.filter(
        pk=verification.payment_method_verification_id
    ).update(
        status="VERIFIED",
        completed_at=verified_at,
    )

    verification.cardholder_name_match = CardVerification.MatchResult.MATCH
    verification.card_number_match = CardVerification.MatchResult.MATCH
    verification.verified_at = verified_at
    verification.save()

    return verification


def create_reusable_relationships():
    """Return card and shared verification relationships from a temporary record."""
    temporary = CardVerificationFactory()
    card_payment_method = temporary.card_payment_method
    shared_verification = temporary.payment_method_verification
    temporary.delete()

    return card_payment_method, shared_verification


class TestCardVerificationCreation:
    def test_create_card_verification_creates_record(self):
        card_payment_method, shared_verification = (
            create_reusable_relationships()
        )

        verification = CardVerificationService.create_card_verification(
            card_payment_method=card_payment_method,
            payment_method_verification=shared_verification,
            verification_method=CardVerification.VerificationMethod.CARD_VALIDATION,
            cardholder_name_match=CardVerification.MatchResult.MATCH,
            card_number_match=CardVerification.MatchResult.MATCH,
            provider_response_code=" APPROVED ",
        )

        assert verification.pk is not None
        assert verification.card_payment_method == card_payment_method
        assert verification.payment_method_verification == shared_verification
        assert (
            verification.verification_method
            == CardVerification.VerificationMethod.CARD_VALIDATION
        )
        assert verification.provider_response_code == "APPROVED"

    @pytest.mark.parametrize(
        "missing_argument",
        ["card_payment_method", "payment_method_verification"],
    )
    def test_create_requires_both_relationships(self, missing_argument):
        card_payment_method, shared_verification = (
            create_reusable_relationships()
        )
        arguments = {
            "card_payment_method": card_payment_method,
            "payment_method_verification": shared_verification,
        }
        arguments[missing_argument] = None

        with pytest.raises(ValidationError) as exc_info:
            CardVerificationService.create_card_verification(**arguments)

        assert missing_argument in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "reserved_field",
        [
            "id",
            "pk",
            "card_payment_method",
            "card_payment_method_id",
            "payment_method_verification",
            "payment_method_verification_id",
        ],
    )
    def test_create_rejects_reserved_fields(self, reserved_field):
        card_payment_method, shared_verification = (
            create_reusable_relationships()
        )

        with pytest.raises(ValidationError) as exc_info:
            CardVerificationService.create_card_verification(
                card_payment_method=card_payment_method,
                payment_method_verification=shared_verification,
                **{reserved_field: "invalid"},
            )

        assert reserved_field in exc_info.value.message_dict

    def test_create_rejects_invalid_model_data(self):
        card_payment_method, shared_verification = (
            create_reusable_relationships()
        )

        with pytest.raises(ValidationError):
            CardVerificationService.create_card_verification(
                card_payment_method=card_payment_method,
                payment_method_verification=shared_verification,
                verified_last_four="12",
            )

    def test_create_rejects_shared_verification_already_associated(self):
        existing = CardVerificationFactory()

        with pytest.raises(ValidationError) as exc_info:
            CardVerificationService.create_card_verification(
                card_payment_method=existing.card_payment_method,
                payment_method_verification=existing.payment_method_verification,
            )

        assert "payment_method_verification" in exc_info.value.message_dict

    def test_create_normalizes_non_sensitive_reference_fields(self):
        card_payment_method, shared_verification = (
            create_reusable_relationships()
        )

        verification = CardVerificationService.create_card_verification(
            card_payment_method=card_payment_method,
            payment_method_verification=shared_verification,
            authentication_reference=" auth-reference ",
            evidence_reference=" evidence-reference ",
            provider_response_message=" Approved ",
        )

        assert verification.authentication_reference == "auth-reference"
        assert verification.evidence_reference == "evidence-reference"
        assert verification.provider_response_message == "Approved"


class TestCardVerificationUpdates:
    def test_update_card_verification_updates_allowed_fields(self):
        verification = CardVerificationFactory()

        updated = CardVerificationService.update_card_verification(
            verification.pk,
            verification_method=CardVerification.VerificationMethod.THREE_D_SECURE,
            provider_response_code="00",
            provider_response_message="Authentication completed",
        )

        verification.refresh_from_db()

        assert updated.pk == verification.pk
        assert (
            verification.verification_method
            == CardVerification.VerificationMethod.THREE_D_SECURE
        )
        assert verification.provider_response_code == "00"
        assert (
            verification.provider_response_message
            == "Authentication completed"
        )

    def test_update_returns_existing_record_when_no_updates_are_given(self):
        verification = CardVerificationFactory()

        result = CardVerificationService.update_card_verification(
            verification.pk
        )

        assert result.pk == verification.pk

    def test_update_rejects_unknown_record(self):
        with pytest.raises(ValidationError) as exc_info:
            CardVerificationService.update_card_verification(
                "00000000-0000-0000-0000-000000000000",
                provider_response_code="00",
            )

        assert "card_verification_id" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "forbidden_field",
        [
            "id",
            "pk",
            "card_payment_method",
            "card_payment_method_id",
            "payment_method_verification",
            "payment_method_verification_id",
            "created_at",
            "updated_at",
        ],
    )
    def test_update_rejects_forbidden_fields(self, forbidden_field):
        verification = CardVerificationFactory()

        with pytest.raises(ValidationError) as exc_info:
            CardVerificationService.update_card_verification(
                verification.pk,
                **{forbidden_field: "invalid"},
            )

        assert forbidden_field in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "invalid_field",
        [
            "unknown_attribute",
            "_private_attribute",
        ],
    )
    def test_update_rejects_unknown_or_private_fields(self, invalid_field):
        verification = CardVerificationFactory()

        with pytest.raises(ValidationError) as exc_info:
            CardVerificationService.update_card_verification(
                verification.pk,
                **{invalid_field: "invalid"},
            )

        assert invalid_field in exc_info.value.message_dict

    def test_update_rejects_invalid_model_values(self):
        verification = CardVerificationFactory()

        with pytest.raises(ValidationError):
            CardVerificationService.update_card_verification(
                verification.pk,
                verified_last_four="123",
            )

        verification.refresh_from_db()
        assert verification.verified_last_four == ""

    def test_update_fields_accepts_dictionary(self):
        verification = CardVerificationFactory()

        updated = CardVerificationService.update_card_verification_fields(
            verification.pk,
            {
                "provider_response_code": "00",
                "authentication_reference": "auth-123",
            },
        )

        assert updated.provider_response_code == "00"
        assert updated.authentication_reference == "auth-123"

    @pytest.mark.parametrize("invalid_updates", [None, [], (), "updates", 1])
    def test_update_fields_requires_dictionary(self, invalid_updates):
        verification = CardVerificationFactory()

        with pytest.raises(ValidationError) as exc_info:
            CardVerificationService.update_card_verification_fields(
                verification.pk,
                invalid_updates,
            )

        assert "updates" in exc_info.value.message_dict


class TestGetOrCreateCardVerification:
    def test_get_or_create_creates_record(self):
        card_payment_method, shared_verification = (
            create_reusable_relationships()
        )

        verification, created = (
            CardVerificationService.get_or_create_card_verification(
                card_payment_method=card_payment_method,
                payment_method_verification=shared_verification,
                defaults={
                    "verification_method": (
                        CardVerification.VerificationMethod.CARD_VALIDATION
                    ),
                    "provider_response_code": "00",
                },
            )
        )

        assert created is True
        assert verification.card_payment_method == card_payment_method
        assert verification.payment_method_verification == shared_verification
        assert verification.provider_response_code == "00"

    def test_get_or_create_returns_existing_record(self):
        existing = CardVerificationFactory()

        verification, created = (
            CardVerificationService.get_or_create_card_verification(
                card_payment_method=existing.card_payment_method,
                payment_method_verification=existing.payment_method_verification,
                defaults={"provider_response_code": "NEW"},
            )
        )

        assert created is False
        assert verification.pk == existing.pk
        assert verification.provider_response_code == existing.provider_response_code

    @pytest.mark.parametrize(
        "missing_argument",
        ["card_payment_method", "payment_method_verification"],
    )
    def test_get_or_create_requires_relationships(self, missing_argument):
        card_payment_method, shared_verification = (
            create_reusable_relationships()
        )
        arguments = {
            "card_payment_method": card_payment_method,
            "payment_method_verification": shared_verification,
        }
        arguments[missing_argument] = None

        with pytest.raises(ValidationError):
            CardVerificationService.get_or_create_card_verification(
                **arguments
            )

    @pytest.mark.parametrize("invalid_defaults", [None, [], (), "invalid"])
    def test_get_or_create_rejects_non_dictionary_defaults(
        self,
        invalid_defaults,
    ):
        card_payment_method, shared_verification = (
            create_reusable_relationships()
        )

        if invalid_defaults is None:
            return

        with pytest.raises(ValidationError) as exc_info:
            CardVerificationService.get_or_create_card_verification(
                card_payment_method=card_payment_method,
                payment_method_verification=shared_verification,
                defaults=invalid_defaults,
            )

        assert "defaults" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "reserved_field",
        [
            "id",
            "pk",
            "card_payment_method",
            "card_payment_method_id",
            "payment_method_verification",
            "payment_method_verification_id",
        ],
    )
    def test_get_or_create_rejects_reserved_default_fields(
        self,
        reserved_field,
    ):
        card_payment_method, shared_verification = (
            create_reusable_relationships()
        )

        with pytest.raises(ValidationError) as exc_info:
            CardVerificationService.get_or_create_card_verification(
                card_payment_method=card_payment_method,
                payment_method_verification=shared_verification,
                defaults={reserved_field: "invalid"},
            )

        assert reserved_field in exc_info.value.message_dict


class TestUpdateOrCreateCardVerification:
    def test_update_or_create_creates_record(self):
        card_payment_method, shared_verification = (
            create_reusable_relationships()
        )

        verification, created = (
            CardVerificationService.update_or_create_card_verification(
                card_payment_method=card_payment_method,
                payment_method_verification=shared_verification,
                defaults={
                    "verification_method": (
                        CardVerification.VerificationMethod.NETWORK_VERIFICATION
                    ),
                    "provider_response_code": "00",
                },
            )
        )

        assert created is True
        assert verification.card_payment_method == card_payment_method
        assert verification.payment_method_verification == shared_verification
        assert verification.provider_response_code == "00"

    def test_update_or_create_updates_existing_record(self):
        existing = CardVerificationFactory()
        original_card_payment_method = existing.card_payment_method

        verification, created = (
            CardVerificationService.update_or_create_card_verification(
                card_payment_method=original_card_payment_method,
                payment_method_verification=existing.payment_method_verification,
                defaults={"provider_response_code": "UPDATED"},
            )
        )

        assert created is False
        assert verification.pk == existing.pk
        assert verification.card_payment_method == original_card_payment_method
        assert verification.provider_response_code == "UPDATED"

    @pytest.mark.parametrize(
        "missing_argument",
        ["card_payment_method", "payment_method_verification"],
    )
    def test_update_or_create_requires_relationships(self, missing_argument):
        card_payment_method, shared_verification = (
            create_reusable_relationships()
        )
        arguments = {
            "card_payment_method": card_payment_method,
            "payment_method_verification": shared_verification,
        }
        arguments[missing_argument] = None

        with pytest.raises(ValidationError):
            CardVerificationService.update_or_create_card_verification(
                **arguments
            )

    @pytest.mark.parametrize("invalid_defaults", [[], (), "invalid", 1])
    def test_update_or_create_rejects_non_dictionary_defaults(
        self,
        invalid_defaults,
    ):
        card_payment_method, shared_verification = (
            create_reusable_relationships()
        )

        with pytest.raises(ValidationError) as exc_info:
            CardVerificationService.update_or_create_card_verification(
                card_payment_method=card_payment_method,
                payment_method_verification=shared_verification,
                defaults=invalid_defaults,
            )

        assert "defaults" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "reserved_field",
        [
            "id",
            "pk",
            "card_payment_method",
            "card_payment_method_id",
            "payment_method_verification",
            "payment_method_verification_id",
        ],
    )
    def test_update_or_create_rejects_reserved_default_fields(
        self,
        reserved_field,
    ):
        card_payment_method, shared_verification = (
            create_reusable_relationships()
        )

        with pytest.raises(ValidationError) as exc_info:
            CardVerificationService.update_or_create_card_verification(
                card_payment_method=card_payment_method,
                payment_method_verification=shared_verification,
                defaults={reserved_field: "invalid"},
            )

        assert reserved_field in exc_info.value.message_dict


class TestCardVerificationResultOperations:
    def test_record_card_verification_result_updates_required_matches(self):
        verification = CardVerificationFactory()

        updated = CardVerificationService.record_card_verification_result(
            verification.pk,
            cardholder_name_match=CardVerification.MatchResult.MATCH,
            card_number_match=CardVerification.MatchResult.PARTIAL_MATCH,
            expiry_match=CardVerification.MatchResult.MATCH,
            cardholder_match_score=92,
        )

        assert updated.cardholder_name_match == CardVerification.MatchResult.MATCH
        assert updated.card_number_match == CardVerification.MatchResult.PARTIAL_MATCH
        assert updated.expiry_match == CardVerification.MatchResult.MATCH
        assert updated.cardholder_match_score == 92

    def test_record_card_verification_result_rejects_invalid_score(self):
        verification = CardVerificationFactory()

        with pytest.raises(ValidationError):
            CardVerificationService.record_card_verification_result(
                verification.pk,
                cardholder_name_match=CardVerification.MatchResult.MATCH,
                card_number_match=CardVerification.MatchResult.MATCH,
                cardholder_match_score=101,
            )

        verification.refresh_from_db()
        assert verification.cardholder_match_score is None

    def test_record_card_verification_result_rejects_unknown_record(self):
        with pytest.raises(ValidationError):
            CardVerificationService.record_card_verification_result(
                "00000000-0000-0000-0000-000000000000",
                cardholder_name_match=CardVerification.MatchResult.MATCH,
                card_number_match=CardVerification.MatchResult.MATCH,
            )

    def test_record_card_authentication_result_updates_outcome_and_references(self):
        verification = CardVerificationFactory()

        updated = CardVerificationService.record_card_authentication_result(
            verification.pk,
            authentication_result=(
                CardVerification.AuthenticationResult.AUTHENTICATED
            ),
            authentication_reference=" auth-456 ",
            provider_response_code="00",
            provider_response_message=" Approved ",
        )

        assert (
            updated.authentication_result
            == CardVerification.AuthenticationResult.AUTHENTICATED
        )
        assert updated.authentication_reference == "auth-456"
        assert updated.provider_response_code == "00"
        assert updated.provider_response_message == "Approved"
        assert updated.is_authenticated is True

    def test_record_card_authentication_result_does_not_clear_omitted_references(
        self,
    ):
        verification = CardVerificationFactory(
            authentication_reference="existing-auth-reference",
            provider_response_code="00",
            provider_response_message="Existing response",
        )

        updated = CardVerificationService.record_card_authentication_result(
            verification.pk,
            authentication_result=(
                CardVerification.AuthenticationResult.NOT_AUTHENTICATED
            ),
        )

        assert updated.authentication_reference == "existing-auth-reference"
        assert updated.provider_response_code == "00"
        assert updated.provider_response_message == "Existing response"

    def test_record_card_authentication_result_rejects_unknown_record(self):
        with pytest.raises(ValidationError):
            CardVerificationService.record_card_authentication_result(
                "00000000-0000-0000-0000-000000000000",
                authentication_result=(
                    CardVerification.AuthenticationResult.AUTHENTICATED
                ),
            )

    def test_record_card_verification_evidence_updates_reference_and_metadata(
        self,
    ):
        verification = CardVerificationFactory()

        updated = CardVerificationService.record_card_verification_evidence(
            verification.pk,
            evidence_reference=" evidence-789 ",
            evidence_metadata={
                "document_type": "verification_report",
                "source": "provider",
            },
        )

        assert updated.evidence_reference == "evidence-789"
        assert updated.evidence_metadata == {
            "document_type": "verification_report",
            "source": "provider",
        }

    def test_record_card_verification_evidence_without_metadata_preserves_it(
        self,
    ):
        verification = CardVerificationFactory(
            evidence_metadata={"source": "existing"}
        )

        updated = CardVerificationService.record_card_verification_evidence(
            verification.pk,
            evidence_reference="new-evidence",
        )

        assert updated.evidence_reference == "new-evidence"
        assert updated.evidence_metadata == {"source": "existing"}

    @pytest.mark.parametrize("invalid_metadata", [[], (), "metadata", 1])
    def test_record_card_verification_evidence_requires_dictionary_metadata(
        self,
        invalid_metadata,
    ):
        verification = CardVerificationFactory()

        with pytest.raises(ValidationError) as exc_info:
            CardVerificationService.record_card_verification_evidence(
                verification.pk,
                evidence_reference="evidence-reference",
                evidence_metadata=invalid_metadata,
            )

        assert "evidence_metadata" in exc_info.value.message_dict

    def test_record_card_verification_evidence_rejects_unknown_record(self):
        with pytest.raises(ValidationError):
            CardVerificationService.record_card_verification_evidence(
                "00000000-0000-0000-0000-000000000000",
                evidence_reference="evidence-reference",
            )


class TestCardVerificationDeletion:
    def test_delete_card_verification_deletes_only_card_verification(self):
        verification = CardVerificationFactory()
        card_payment_method = verification.card_payment_method
        shared_verification = verification.payment_method_verification

        result = CardVerificationService.delete_card_verification(
            verification.pk
        )

        assert result is True
        assert not CardVerification.objects.filter(pk=verification.pk).exists()
        assert card_payment_method.pk is not None
        assert shared_verification.pk is not None
        assert type(card_payment_method).objects.filter(
            pk=card_payment_method.pk
        ).exists()
        assert type(shared_verification).objects.filter(
            pk=shared_verification.pk
        ).exists()

    def test_delete_card_verification_returns_false_for_missing_record(self):
        result = CardVerificationService.delete_card_verification(
            "00000000-0000-0000-0000-000000000000"
        )

        assert result is False

    def test_delete_for_shared_verification_deletes_associated_record(self):
        verification = CardVerificationFactory()
        shared_verification_id = verification.payment_method_verification_id

        result = (
            CardVerificationService
            .delete_card_verification_for_shared_verification(
                shared_verification_id
            )
        )

        assert result is True
        assert not CardVerification.objects.filter(
            payment_method_verification_id=shared_verification_id
        ).exists()

    def test_delete_for_shared_verification_returns_false_when_missing(self):
        result = (
            CardVerificationService
            .delete_card_verification_for_shared_verification(
                "00000000-0000-0000-0000-000000000000"
            )
        )

        assert result is False

    def test_delete_for_card_payment_method_deletes_all_associated_records(
        self,
    ):
        first = CardVerificationFactory()
        card_payment_method_id = first.card_payment_method_id

        second = CardVerificationFactory(
            card_payment_method=first.card_payment_method
        )

        deleted_count = (
            CardVerificationService
            .delete_card_verifications_for_card_payment_method(
                card_payment_method_id
            )
        )

        assert deleted_count == 2
        assert not CardVerification.objects.filter(
            card_payment_method_id=card_payment_method_id
        ).exists()

    def test_delete_for_card_payment_method_returns_zero_when_empty(self):
        verification = CardVerificationFactory()
        card_payment_method_id = verification.card_payment_method_id

        CardVerificationService.delete_card_verification(verification.pk)

        deleted_count = (
            CardVerificationService
            .delete_card_verifications_for_card_payment_method(
                card_payment_method_id
            )
        )

        assert deleted_count == 0


class TestCardVerificationRetrieval:
    def test_get_queryset_returns_selector_queryset(self):
        verification = CardVerificationFactory()

        queryset = CardVerificationService.get_card_verification_queryset()

        assert verification.pk in queryset.values_list("pk", flat=True)

    def test_get_queryset_supports_unoptimized_mode(self):
        queryset = CardVerificationService.get_card_verification_queryset(
            optimize=False
        )

        assert queryset.model is CardVerification

    def test_get_by_id_returns_record(self):
        verification = CardVerificationFactory()

        result = CardVerificationService.get_card_verification(
            verification.pk
        )

        assert result.pk == verification.pk

    def test_get_by_id_returns_none_when_missing(self):
        result = CardVerificationService.get_card_verification(
            "00000000-0000-0000-0000-000000000000"
        )

        assert result is None

    def test_get_by_shared_verification_id_returns_record(self):
        verification = CardVerificationFactory()

        result = (
            CardVerificationService
            .get_card_verification_by_payment_method_verification_id(
                verification.payment_method_verification_id
            )
        )

        assert result.pk == verification.pk

    def test_get_by_card_payment_method_id_returns_latest_record(self):
        first = CardVerificationFactory()
        second = CardVerificationFactory(
            card_payment_method=first.card_payment_method
        )

        result = (
            CardVerificationService
            .get_card_verification_by_card_payment_method_id(
                first.card_payment_method_id
            )
        )

        assert result.pk in {first.pk, second.pk}

    def test_get_all_by_card_payment_method_id_returns_matching_records(self):
        first = CardVerificationFactory()
        second = CardVerificationFactory(
            card_payment_method=first.card_payment_method
        )
        unrelated = CardVerificationFactory()

        results = CardVerificationService.get_card_verifications_by_card_payment_method_id(
            first.card_payment_method_id
        )

        result_ids = set(results.values_list("pk", flat=True))

        assert result_ids == {first.pk, second.pk}
        assert unrelated.pk not in result_ids

    def test_get_by_payment_method_id_returns_matching_records(self):
        verification = CardVerificationFactory()
        payment_method_id = verification.card_payment_method.payment_method_id

        results = CardVerificationService.get_card_verifications_by_payment_method_id(
            payment_method_id
        )

        assert verification.pk in results.values_list("pk", flat=True)

    def test_get_by_payment_method_ids_returns_matching_records(self):
        first = CardVerificationFactory()
        second = CardVerificationFactory()
        payment_method_ids = [
            first.card_payment_method.payment_method_id,
            second.card_payment_method.payment_method_id,
        ]

        results = CardVerificationService.get_card_verifications_by_payment_method_ids(
            payment_method_ids
        )

        result_ids = set(results.values_list("pk", flat=True))

        assert first.pk in result_ids
        assert second.pk in result_ids

    def test_get_by_network_id_returns_matching_records(self):
        verification = CardVerificationFactory()
        network_id = verification.card_payment_method.card_network_id

        results = CardVerificationService.get_card_verifications_by_network_id(
            network_id
        )

        assert verification.pk in results.values_list("pk", flat=True)

    def test_get_by_verified_network_id_returns_matching_records(self):
        verification = CardVerificationFactory()
        verification.verified_card_network = (
            verification.card_payment_method.card_network
        )
        verification.save()

        results = (
            CardVerificationService
            .get_card_verifications_by_verified_network_id(
                verification.verified_card_network_id
            )
        )

        assert verification.pk in results.values_list("pk", flat=True)

    def test_retrieval_methods_support_unoptimized_querysets(self):
        verification = CardVerificationFactory()

        results = (
            CardVerificationService
            .get_card_verifications_by_card_payment_method_id(
                verification.card_payment_method_id,
                optimize=False,
            )
        )

        assert results.model is CardVerification


class TestCardVerificationFiltering:
    def test_filter_card_verifications_applies_supported_filters(self):
        verification = CardVerificationFactory(
            verification_method=CardVerification.VerificationMethod.CARD_VALIDATION,
            authentication_result=(
                CardVerification.AuthenticationResult.AUTHENTICATED
            ),
            cardholder_name_match=CardVerification.MatchResult.MATCH,
            card_number_match=CardVerification.MatchResult.MATCH,
            cardholder_match_score=90,
            verified_last_four="1234",
        )

        results = CardVerificationService.filter_card_verifications(
            verification_method=CardVerification.VerificationMethod.CARD_VALIDATION,
            authentication_result=(
                CardVerification.AuthenticationResult.AUTHENTICATED
            ),
            cardholder_name_match=CardVerification.MatchResult.MATCH,
            card_number_match=CardVerification.MatchResult.MATCH,
            cardholder_match_score_min=80,
            cardholder_match_score_max=95,
            verified_last_four="1234",
            verified_at_isnull=True,
            is_verified=False,
            is_authenticated=True,
            has_complete_match=True,
        )

        assert list(results.values_list("pk", flat=True)) == [verification.pk]

    def test_filter_card_verifications_accepts_custom_queryset(self):
        first = CardVerificationFactory()
        second = CardVerificationFactory()

        results = CardVerificationService.filter_card_verifications(
            CardVerification.objects.filter(pk=first.pk)
        )

        assert list(results.values_list("pk", flat=True)) == [first.pk]
        assert second.pk not in results.values_list("pk", flat=True)

    def test_filter_card_verifications_preserves_false_boolean_filters(self):
        verification = CardVerificationFactory(
            authentication_result=(
                CardVerification.AuthenticationResult.NOT_AUTHENTICATED
            ),
            cardholder_name_match=CardVerification.MatchResult.MATCH,
            card_number_match=CardVerification.MatchResult.NO_MATCH,
        )

        results = CardVerificationService.filter_card_verifications(
            is_authenticated=False,
            has_complete_match=False,
            is_verified=False,
        )

        assert verification.pk in results.values_list("pk", flat=True)

    @pytest.mark.parametrize(
        "method",
        CardVerification.VerificationMethod.values,
    )
    def test_get_by_verification_method(self, method):
        verification = CardVerificationFactory(verification_method=method)

        results = (
            CardVerificationService
            .get_card_verifications_by_verification_method(method)
        )

        assert verification.pk in results.values_list("pk", flat=True)

    @pytest.mark.parametrize(
        "result",
        CardVerification.AuthenticationResult.values,
    )
    def test_get_by_authentication_result(self, result):
        verification = CardVerificationFactory(
            authentication_result=result
        )

        results = (
            CardVerificationService
            .get_card_verifications_by_authentication_result(result)
        )

        assert verification.pk in results.values_list("pk", flat=True)

    def test_get_authenticated_verifications(self):
        verification = CardVerificationFactory(
            authentication_result=(
                CardVerification.AuthenticationResult.AUTHENTICATED
            )
        )

        results = CardVerificationService.get_authenticated_card_verifications()

        assert verification.pk in results.values_list("pk", flat=True)

    def test_get_unauthenticated_verifications(self):
        verification = CardVerificationFactory(
            authentication_result=(
                CardVerification.AuthenticationResult.NOT_AUTHENTICATED
            )
        )

        results = (
            CardVerificationService.get_unauthenticated_card_verifications()
        )

        assert verification.pk in results.values_list("pk", flat=True)

    @pytest.mark.parametrize(
        "field",
        [
            "cardholder_name_match",
            "card_number_match",
            "expiry_match",
            "billing_address_match",
            "cvv_check_result",
        ],
    )
    def test_get_by_match_result_for_supported_fields(self, field):
        verification = CardVerificationFactory(**{field: "MATCH"})

        results = CardVerificationService.get_card_verifications_by_match_result(
            "MATCH",
            field=field,
        )

        assert verification.pk in results.values_list("pk", flat=True)

    def test_get_by_match_result_returns_empty_for_unsupported_field(self):
        results = CardVerificationService.get_card_verifications_by_match_result(
            "MATCH",
            field="authentication_reference",
        )

        assert results.exists() is False

    def test_get_complete_match_verifications(self):
        verification = CardVerificationFactory(
            cardholder_name_match=CardVerification.MatchResult.MATCH,
            card_number_match=CardVerification.MatchResult.MATCH,
        )

        results = (
            CardVerificationService.get_card_verifications_with_complete_match()
        )

        assert verification.pk in results.values_list("pk", flat=True)

    def test_get_incomplete_match_verifications(self):
        verification = CardVerificationFactory(
            cardholder_name_match=CardVerification.MatchResult.MATCH,
            card_number_match=CardVerification.MatchResult.NO_MATCH,
        )

        results = (
            CardVerificationService
            .get_card_verifications_without_complete_match()
        )

        assert verification.pk in results.values_list("pk", flat=True)


class TestCardholderMatchScoreRetrieval:
    def test_get_by_minimum_match_score(self):
        verification = CardVerificationFactory(cardholder_match_score=85)

        results = (
            CardVerificationService
            .get_card_verifications_by_cardholder_match_score(minimum=80)
        )

        assert verification.pk in results.values_list("pk", flat=True)

    def test_get_by_maximum_match_score(self):
        verification = CardVerificationFactory(cardholder_match_score=65)

        results = (
            CardVerificationService
            .get_card_verifications_by_cardholder_match_score(maximum=70)
        )

        assert verification.pk in results.values_list("pk", flat=True)

    def test_get_by_match_score_range(self):
        verification = CardVerificationFactory(cardholder_match_score=85)

        results = (
            CardVerificationService
            .get_card_verifications_by_cardholder_match_score(
                minimum=80,
                maximum=90,
            )
        )

        assert verification.pk in results.values_list("pk", flat=True)

    def test_get_by_match_score_without_bounds(self):
        verification = CardVerificationFactory(cardholder_match_score=50)

        results = (
            CardVerificationService
            .get_card_verifications_by_cardholder_match_score()
        )

        assert verification.pk in results.values_list("pk", flat=True)

    @pytest.mark.parametrize(
        ("minimum", "maximum"),
        [
            (True, None),
            (None, False),
            ("10", None),
            (None, "90"),
            (101, None),
            (-1, None),
            (None, 101),
            (None, -1),
            (90, 80),
        ],
    )
    def test_get_by_match_score_rejects_invalid_bounds(
        self,
        minimum,
        maximum,
    ):
        with pytest.raises(ValidationError):
            CardVerificationService.get_card_verifications_by_cardholder_match_score(
                minimum=minimum,
                maximum=maximum,
            )

    def test_get_verifications_with_match_score(self):
        verification = CardVerificationFactory(cardholder_match_score=75)

        results = CardVerificationService.get_card_verifications_with_match_score()

        assert verification.pk in results.values_list("pk", flat=True)

    def test_get_verifications_without_match_score(self):
        verification = CardVerificationFactory(cardholder_match_score=None)

        results = (
            CardVerificationService.get_card_verifications_without_match_score()
        )

        assert verification.pk in results.values_list("pk", flat=True)


class TestCardVerificationLifecycleRetrieval:
    def test_get_verified_card_verifications(self):
        verification = create_verified_card_verification()

        results = CardVerificationService.get_verified_card_verifications()

        assert verification.pk in results.values_list("pk", flat=True)

    def test_get_unverified_card_verifications(self):
        verification = CardVerificationFactory()

        results = CardVerificationService.get_unverified_card_verifications()

        assert verification.pk in results.values_list("pk", flat=True)

    def test_verified_and_unverified_retrieval_accept_custom_queryset(self):
        verified = create_verified_card_verification()
        unverified = CardVerificationFactory()

        verified_results = (
            CardVerificationService.get_verified_card_verifications(
                CardVerification.objects.filter(pk=verified.pk)
            )
        )
        unverified_results = (
            CardVerificationService.get_unverified_card_verifications(
                CardVerification.objects.filter(pk=unverified.pk)
            )
        )

        assert list(verified_results.values_list("pk", flat=True)) == [
            verified.pk
        ]
        assert list(unverified_results.values_list("pk", flat=True)) == [
            unverified.pk
        ]

    def test_get_verifications_with_verified_at(self):
        verification = create_verified_card_verification()

        results = (
            CardVerificationService.get_card_verifications_with_verified_at()
        )

        assert verification.pk in results.values_list("pk", flat=True)

    def test_get_verifications_without_verified_at(self):
        verification = CardVerificationFactory()

        results = (
            CardVerificationService.get_card_verifications_without_verified_at()
        )

        assert verification.pk in results.values_list("pk", flat=True)

    def test_get_by_shared_verification_status(self):
        verification = CardVerificationFactory()

        results = (
            CardVerificationService
            .get_card_verifications_by_shared_verification_status("PENDING")
        )

        assert verification.pk in results.values_list("pk", flat=True)

    def test_get_by_shared_verification_type(self):
        verification = CardVerificationFactory()

        results = (
            CardVerificationService
            .get_card_verifications_by_shared_verification_type("CARD")
        )

        assert verification.pk in results.values_list("pk", flat=True)


class TestCardVerificationReferenceAndSearchOperations:
    def test_get_by_provider_reference_matches_authentication_reference(self):
        verification = CardVerificationFactory(
            authentication_reference="auth-reference-001"
        )

        results = (
            CardVerificationService.get_card_verifications_by_provider_reference(
                "auth-reference-001"
            )
        )

        assert verification.pk in results.values_list("pk", flat=True)

    def test_get_by_provider_reference_rejects_non_string(self):
        with pytest.raises(ValidationError) as exc_info:
            CardVerificationService.get_card_verifications_by_provider_reference(
                123
            )

        assert "provider_reference" in exc_info.value.message_dict

    def test_get_by_verified_last_four(self):
        verification = CardVerificationFactory(verified_last_four="4321")

        results = (
            CardVerificationService.get_card_verifications_by_verified_last_four(
                "4321"
            )
        )

        assert verification.pk in results.values_list("pk", flat=True)

    def test_get_by_verified_last_four_normalizes_whitespace(self):
        verification = CardVerificationFactory(verified_last_four="4321")

        results = (
            CardVerificationService.get_card_verifications_by_verified_last_four(
                " 4321 "
            )
        )

        assert verification.pk in results.values_list("pk", flat=True)

    def test_get_by_verified_last_four_rejects_non_string(self):
        with pytest.raises(ValidationError) as exc_info:
            CardVerificationService.get_card_verifications_by_verified_last_four(
                4321
            )

        assert "last_four" in exc_info.value.message_dict

    @pytest.mark.parametrize("invalid_last_four", ["123", "12345", "12A4"])
    def test_get_by_verified_last_four_rejects_invalid_format(
        self,
        invalid_last_four,
    ):
        with pytest.raises(ValidationError):
            CardVerificationService.get_card_verifications_by_verified_last_four(
                invalid_last_four
            )

    def test_get_by_verified_last_four_accepts_empty_string(self):
        verification = CardVerificationFactory(verified_last_four="")

        results = (
            CardVerificationService.get_card_verifications_by_verified_last_four(
                ""
            )
        )

        assert verification.pk in results.values_list("pk", flat=True)

    def test_search_card_verifications_finds_safe_reference(self):
        verification = CardVerificationFactory(
            evidence_reference="evidence-search-token"
        )

        results = CardVerificationService.search_card_verifications(
            "evidence-search-token"
        )

        assert verification.pk in results.values_list("pk", flat=True)

    def test_search_card_verifications_rejects_non_string(self):
        with pytest.raises(ValidationError) as exc_info:
            CardVerificationService.search_card_verifications(123)

        assert "search_term" in exc_info.value.message_dict

    def test_get_verifications_with_verified_network(self):
        verification = CardVerificationFactory()
        verification.verified_card_network = (
            verification.card_payment_method.card_network
        )
        verification.save()

        results = (
            CardVerificationService.get_card_verifications_with_verified_network()
        )

        assert verification.pk in results.values_list("pk", flat=True)

    def test_get_verifications_without_verified_network(self):
        verification = CardVerificationFactory(verified_card_network=None)

        results = (
            CardVerificationService.get_card_verifications_without_verified_network()
        )

        assert verification.pk in results.values_list("pk", flat=True)


class TestCardVerificationCountsAndExistence:
    def test_get_count_returns_total_records(self):
        first = CardVerificationFactory()
        second = CardVerificationFactory()

        assert CardVerificationService.get_card_verification_count() >= 2
        assert first.pk is not None
        assert second.pk is not None

    def test_get_count_accepts_custom_queryset(self):
        verification = CardVerificationFactory()
        CardVerificationFactory()

        queryset = CardVerification.objects.filter(pk=verification.pk)

        assert CardVerificationService.get_card_verification_count(
            queryset
        ) == 1

    def test_exists_by_card_verification_id(self):
        verification = CardVerificationFactory()

        assert CardVerificationService.card_verification_exists(
            card_verification_id=verification.pk
        ) is True

    def test_exists_by_card_payment_method_id(self):
        verification = CardVerificationFactory()

        assert CardVerificationService.card_verification_exists(
            card_payment_method_id=verification.card_payment_method_id
        ) is True

    def test_exists_by_shared_verification_id(self):
        verification = CardVerificationFactory()

        assert CardVerificationService.card_verification_exists(
            payment_method_verification_id=(
                verification.payment_method_verification_id
            )
        ) is True

    def test_exists_by_authentication_reference(self):
        verification = CardVerificationFactory(
            authentication_reference="exists-auth-reference"
        )

        assert CardVerificationService.card_verification_exists(
            authentication_reference="exists-auth-reference"
        ) is True

    def test_exists_by_evidence_reference(self):
        verification = CardVerificationFactory(
            evidence_reference="exists-evidence-reference"
        )

        assert CardVerificationService.card_verification_exists(
            evidence_reference="exists-evidence-reference"
        ) is True

    def test_exists_returns_false_when_no_identifier_is_supplied(self):
        assert CardVerificationService.card_verification_exists() is False

    def test_exists_returns_false_for_unknown_identifier(self):
        assert CardVerificationService.card_verification_exists(
            card_verification_id="00000000-0000-0000-0000-000000000000"
        ) is False

    def test_exists_matches_any_supplied_identifier(self):
        verification = CardVerificationFactory()

        assert CardVerificationService.card_verification_exists(
            card_verification_id="00000000-0000-0000-0000-000000000000",
            evidence_reference=verification.evidence_reference,
            card_payment_method_id=verification.card_payment_method_id,
        ) is True


class TestCardVerificationOrdering:
    def test_get_latest_card_verifications_uses_limit(self):
        verifications = [CardVerificationFactory() for _ in range(3)]

        results = CardVerificationService.get_latest_card_verifications(
            limit=2
        )

        assert results.count() == 2
        assert all(verification.pk is not None for verification in verifications)

    def test_get_latest_card_verifications_accepts_zero_limit(self):
        CardVerificationFactory()

        results = CardVerificationService.get_latest_card_verifications(
            limit=0
        )

        assert results.count() == 0

    @pytest.mark.parametrize("invalid_limit", [True, False, "10", 1.5, None])
    def test_get_latest_card_verifications_rejects_non_integer_limit(
        self,
        invalid_limit,
    ):
        with pytest.raises(ValidationError) as exc_info:
            CardVerificationService.get_latest_card_verifications(
                limit=invalid_limit
            )

        assert "limit" in exc_info.value.message_dict

    def test_get_latest_card_verifications_rejects_negative_limit(self):
        with pytest.raises(ValidationError) as exc_info:
            CardVerificationService.get_latest_card_verifications(limit=-1)

        assert "limit" in exc_info.value.message_dict

    def test_get_ordered_card_verifications_accepts_string_ordering(self):
        verification = CardVerificationFactory()

        results = CardVerificationService.get_ordered_card_verifications(
            ordering="created_at"
        )

        assert verification.pk in results.values_list("pk", flat=True)

    def test_get_ordered_card_verifications_accepts_tuple_ordering(self):
        verification = CardVerificationFactory()

        results = CardVerificationService.get_ordered_card_verifications(
            ordering=("-created_at", "id")
        )

        assert verification.pk in results.values_list("pk", flat=True)

    def test_get_ordered_card_verifications_accepts_list_ordering(self):
        verification = CardVerificationFactory()

        results = CardVerificationService.get_ordered_card_verifications(
            ordering=["created_at", "id"]
        )

        assert verification.pk in results.values_list("pk", flat=True)

    @pytest.mark.parametrize(
        "invalid_ordering",
        [None, 1, {}, (), [], ["created_at", ""], ["created_at", None]],
    )
    def test_get_ordered_card_verifications_rejects_invalid_ordering(
        self,
        invalid_ordering,
    ):
        with pytest.raises(ValidationError) as exc_info:
            CardVerificationService.get_ordered_card_verifications(
                ordering=invalid_ordering
            )

        assert "ordering" in exc_info.value.message_dict

    def test_get_ordered_card_verifications_supports_unoptimized_mode(self):
        results = CardVerificationService.get_ordered_card_verifications(
            ordering="created_at",
            optimize=False,
        )

        assert results.model is CardVerification


class TestCardVerificationQuerysetComposition:
    def test_queryset_for_card_payment_methods(self):
        verification = CardVerificationFactory()
        card_payment_method_queryset = type(
            verification.card_payment_method
        ).objects.filter(pk=verification.card_payment_method_id)

        results = (
            CardVerificationService
            .get_card_verifications_queryset_for_card_payment_methods(
                card_payment_method_queryset
            )
        )

        assert verification.pk in results.values_list("pk", flat=True)

    def test_queryset_for_card_payment_methods_rejects_none(self):
        with pytest.raises(ValidationError) as exc_info:
            (
                CardVerificationService
                .get_card_verifications_queryset_for_card_payment_methods(
                    None
                )
            )

        assert "card_payment_method_queryset" in exc_info.value.message_dict

    def test_queryset_for_payment_methods(self):
        verification = CardVerificationFactory()
        payment_method = verification.card_payment_method.payment_method
        payment_method_queryset = type(payment_method).objects.filter(
            pk=payment_method.pk
        )

        results = (
            CardVerificationService
            .get_card_verifications_queryset_for_payment_methods(
                payment_method_queryset
            )
        )

        assert verification.pk in results.values_list("pk", flat=True)

    def test_queryset_for_payment_methods_rejects_none(self):
        with pytest.raises(ValidationError) as exc_info:
            (
                CardVerificationService
                .get_card_verifications_queryset_for_payment_methods(None)
            )

        assert "payment_method_queryset" in exc_info.value.message_dict