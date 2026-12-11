from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_methods.models.card_payment_methods.card_verification import (
    CardVerification,
)
from core.finance.payment_methods.models.security_and_compliance.payment_method_verification import (
    PaymentMethodVerification,
)
from core.finance.payment_methods.tests.factories.card_payment_method_factory import (
    CardNetworkFactory,
)
from core.finance.payment_methods.tests.factories.card_verification_factory import (
    CardPaymentMethodForVerificationFactory,
    CardVerificationFactory,
    PaymentMethodVerificationForCardFactory,
)


pytestmark = pytest.mark.django_db


class TestCardVerificationCreation:
    def test_factory_creates_valid_card_verification(self):
        verification = CardVerificationFactory()

        assert verification.pk is not None
        assert verification.card_payment_method_id is not None
        assert verification.payment_method_verification_id is not None
        assert verification.payment_method_verification.verification_type == (
            PaymentMethodVerification.VerificationType.CARD
        )
        assert (
            verification.payment_method_verification.payment_method_id
            == verification.card_payment_method.payment_method_id
        )

    def test_factory_uses_model_defaults(self):
        verification = CardVerificationFactory()

        assert verification.verification_method == (
            CardVerification.VerificationMethod.OTHER
        )
        assert verification.cardholder_name_match == (
            CardVerification.MatchResult.NOT_CHECKED
        )
        assert verification.card_number_match == (
            CardVerification.MatchResult.NOT_CHECKED
        )
        assert verification.expiry_match == (
            CardVerification.MatchResult.NOT_CHECKED
        )
        assert verification.billing_address_match == (
            CardVerification.MatchResult.NOT_CHECKED
        )
        assert verification.cvv_check_result == (
            CardVerification.MatchResult.NOT_CHECKED
        )
        assert verification.authentication_result == (
            CardVerification.AuthenticationResult.NOT_CHECKED
        )
        assert verification.cardholder_match_score is None
        assert verification.verified_at is None

    def test_primary_key_is_uuid(self):
        verification = CardVerificationFactory()

        assert verification.pk.version == 4

    def test_related_name_on_card_payment_method(self):
        verification = CardVerificationFactory()

        assert verification in (
            verification.card_payment_method.card_verifications.all()
        )

    def test_related_name_on_shared_verification(self):
        verification = CardVerificationFactory()

        assert (
            verification.payment_method_verification.card_verification
            == verification
        )

    def test_related_name_on_verified_card_network(self):
        network = CardNetworkFactory()
        verification = CardVerificationFactory(
            verified_card_network=network
        )

        assert verification in network.card_verifications.all()

    def test_default_evidence_metadata_is_independent(self):
        first = CardVerificationFactory()
        second = CardVerificationFactory()

        first.evidence_metadata["changed"] = True

        assert "changed" not in second.evidence_metadata


class TestCardVerificationFields:
    @pytest.mark.parametrize(
        "field,value",
        [
            (
                "verification_method",
                CardVerification.VerificationMethod.THREE_D_SECURE,
            ),
            (
                "cardholder_name_match",
                CardVerification.MatchResult.MATCH,
            ),
            (
                "card_number_match",
                CardVerification.MatchResult.PARTIAL_MATCH,
            ),
            (
                "expiry_match",
                CardVerification.MatchResult.NO_MATCH,
            ),
            (
                "billing_address_match",
                CardVerification.MatchResult.INCONCLUSIVE,
            ),
            (
                "cvv_check_result",
                CardVerification.MatchResult.NOT_CHECKED,
            ),
            (
                "authentication_result",
                CardVerification.AuthenticationResult.AUTHENTICATED,
            ),
        ],
    )
    def test_choice_fields_accept_valid_values(self, field, value):
        verification = CardVerificationFactory.build(**{field: value})

        verification.full_clean()

        assert getattr(verification, field) == value

    @pytest.mark.parametrize("score", [0, 1, 50, 99, 100])
    def test_cardholder_match_score_accepts_valid_boundaries(self, score):
        verification = CardVerificationFactory(
            cardholder_match_score=score
        )

        assert verification.cardholder_match_score == score

    def test_cardholder_match_score_can_be_null(self):
        verification = CardVerificationFactory(
            cardholder_match_score=None
        )

        assert verification.cardholder_match_score is None

    def test_optional_verified_card_network_can_be_null(self):
        verification = CardVerificationFactory(
            verified_card_network=None
        )

        assert verification.verified_card_network is None

    def test_verified_card_network_can_be_set(self):
        network = CardNetworkFactory()
        verification = CardVerificationFactory(
            verified_card_network=network
        )

        assert verification.verified_card_network == network

    def test_verified_last_four_accepts_four_digits(self):
        verification = CardVerificationFactory(
            verified_last_four="4821"
        )

        assert verification.verified_last_four == "4821"

    def test_blank_optional_fields_are_supported(self):
        verification = CardVerificationFactory(
            provider_response_code="",
            provider_response_message="",
            authentication_reference="",
            evidence_reference="",
            verified_cardholder_name="",
            verified_last_four="",
        )

        assert verification.provider_response_code == ""
        assert verification.provider_response_message == ""
        assert verification.authentication_reference == ""
        assert verification.evidence_reference == ""
        assert verification.verified_cardholder_name == ""
        assert verification.verified_last_four == ""


class TestCardVerificationValidation:
    def test_rejects_invalid_verified_last_four_length(self):
        verification = CardVerificationFactory.build(
            verified_last_four="123"
        )

        with pytest.raises(ValidationError) as exc_info:
            verification.full_clean()

        assert "verified_last_four" in exc_info.value.message_dict

    def test_rejects_non_numeric_verified_last_four(self):
        verification = CardVerificationFactory.build(
            verified_last_four="12A4"
        )

        with pytest.raises(ValidationError) as exc_info:
            verification.full_clean()

        assert "verified_last_four" in exc_info.value.message_dict

    def test_rejects_non_dictionary_evidence_metadata(self):
        verification = CardVerificationFactory.build(
            evidence_metadata=["not", "a", "dictionary"]
        )

        with pytest.raises(ValidationError) as exc_info:
            verification.full_clean()

        assert "evidence_metadata" in exc_info.value.message_dict

    def test_rejects_cardholder_score_above_100(self):
        verification = CardVerificationFactory.build(
            cardholder_match_score=101
        )

        with pytest.raises(ValidationError) as exc_info:
            verification.full_clean()

        assert "cardholder_match_score" in exc_info.value.message_dict

    def test_rejects_cardholder_score_below_zero(self):
        verification = CardVerificationFactory.build(
            cardholder_match_score=-1
        )

        with pytest.raises(ValidationError) as exc_info:
            verification.full_clean()

        assert "cardholder_match_score" in exc_info.value.message_dict

    def test_rejects_verified_timestamp_without_name_match(self):
        verification = CardVerificationFactory.build(
            cardholder_name_match=CardVerification.MatchResult.NO_MATCH,
            card_number_match=CardVerification.MatchResult.MATCH,
            verified_at=timezone.now(),
        )

        with pytest.raises(ValidationError) as exc_info:
            verification.full_clean()

        assert "cardholder_name_match" in exc_info.value.message_dict

    def test_rejects_verified_timestamp_without_number_match(self):
        verification = CardVerificationFactory.build(
            cardholder_name_match=CardVerification.MatchResult.MATCH,
            card_number_match=CardVerification.MatchResult.NO_MATCH,
            verified_at=timezone.now(),
        )

        with pytest.raises(ValidationError) as exc_info:
            verification.full_clean()

        assert "card_number_match" in exc_info.value.message_dict

    def test_rejects_non_card_shared_verification_type(self):
        card_payment_method = CardPaymentMethodForVerificationFactory()
        shared_verification = PaymentMethodVerificationForCardFactory(
            payment_method=card_payment_method.payment_method,
            verification_type=(
                PaymentMethodVerification.VerificationType.BANK_ACCOUNT
            ),
        )
        verification = CardVerificationFactory.build(
            card_payment_method=card_payment_method,
            payment_method_verification=shared_verification,
        )

        with pytest.raises(ValidationError) as exc_info:
            verification.full_clean()

        assert (
            "payment_method_verification"
            in exc_info.value.message_dict
        )

    def test_rejects_shared_verification_for_different_payment_method(self):
        card_payment_method = CardPaymentMethodForVerificationFactory()
        shared_verification = PaymentMethodVerificationForCardFactory()

        verification = CardVerificationFactory.build(
            card_payment_method=card_payment_method,
            payment_method_verification=shared_verification,
        )

        with pytest.raises(ValidationError) as exc_info:
            verification.full_clean()

        assert (
            "payment_method_verification"
            in exc_info.value.message_dict
        )

    def test_rejects_verified_timestamp_when_shared_verification_is_pending(
        self,
    ):
        verification = CardVerificationFactory.build(
            cardholder_name_match=CardVerification.MatchResult.MATCH,
            card_number_match=CardVerification.MatchResult.MATCH,
            verified_at=timezone.now(),
        )

        with pytest.raises(ValidationError) as exc_info:
            verification.full_clean()

        assert "verified_at" in exc_info.value.message_dict

    def test_rejects_verified_timestamp_after_shared_completion(self):
        completed_at = timezone.now()
        shared_verification = PaymentMethodVerificationForCardFactory(
            status=PaymentMethodVerification.Status.VERIFIED,
            completed_at=completed_at,
        )
        card_payment_method = CardPaymentMethodForVerificationFactory(
            payment_method=shared_verification.payment_method
        )
        verification = CardVerificationFactory.build(
            card_payment_method=card_payment_method,
            payment_method_verification=shared_verification,
            cardholder_name_match=CardVerification.MatchResult.MATCH,
            card_number_match=CardVerification.MatchResult.MATCH,
            verified_at=completed_at + timedelta(seconds=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            verification.full_clean()

        assert "verified_at" in exc_info.value.message_dict

    def test_rejects_successful_shared_verification_without_verified_at(self):
        shared_verification = PaymentMethodVerificationForCardFactory(
            status=PaymentMethodVerification.Status.VERIFIED,
            completed_at=timezone.now(),
        )
        card_payment_method = CardPaymentMethodForVerificationFactory(
            payment_method=shared_verification.payment_method
        )

        verification = CardVerificationFactory.build(
            card_payment_method=card_payment_method,
            payment_method_verification=shared_verification,
            verified_at=None,
        )

        with pytest.raises(ValidationError) as exc_info:
            verification.full_clean()

        assert "verified_at" in exc_info.value.message_dict

    def test_clean_strips_text_fields(self):
        verification = CardVerificationFactory.build(
            provider_response_code="  APPROVED  ",
            provider_response_message="  Verification passed.  ",
            authentication_reference="  auth-123  ",
            evidence_reference="  evidence-123  ",
            verified_cardholder_name="  Ada Lovelace  ",
            verified_last_four=" 4821 ",
        )

        verification.clean()

        assert verification.provider_response_code == "APPROVED"
        assert verification.provider_response_message == (
            "Verification passed."
        )
        assert verification.authentication_reference == "auth-123"
        assert verification.evidence_reference == "evidence-123"
        assert verification.verified_cardholder_name == "Ada Lovelace"
        assert verification.verified_last_four == "4821"


class TestCardVerificationSave:
    def test_save_persists_valid_record(self):
        verification = CardVerificationFactory()

        stored = CardVerification.objects.get(pk=verification.pk)

        assert stored.card_payment_method_id == (
            verification.card_payment_method_id
        )
        assert stored.payment_method_verification_id == (
            verification.payment_method_verification_id
        )

    def test_save_strips_text_fields(self):
        verification = CardVerificationFactory.build(
            provider_response_code="  APPROVED  ",
            provider_response_message="  Approved response.  ",
            authentication_reference="  auth-ref  ",
            evidence_reference="  evidence-ref  ",
            verified_cardholder_name="  Ada Lovelace  ",
            verified_last_four=" 4821 ",
        )

        verification.save()

        verification.refresh_from_db()

        assert verification.provider_response_code == "APPROVED"
        assert verification.provider_response_message == (
            "Approved response."
        )
        assert verification.authentication_reference == "auth-ref"
        assert verification.evidence_reference == "evidence-ref"
        assert verification.verified_cardholder_name == "Ada Lovelace"
        assert verification.verified_last_four == "4821"

    def test_save_updates_updated_at(self):
        verification = CardVerificationFactory()
        original_updated_at = verification.updated_at

        verification.provider_response_message = "Updated response."
        verification.save()

        verification.refresh_from_db()

        assert verification.updated_at >= original_updated_at

    def test_save_rejects_invalid_last_four(self):
        verification = CardVerificationFactory.build(
            verified_last_four="123"
        )

        with pytest.raises(ValidationError):
            verification.save()

    def test_save_rejects_invalid_metadata(self):
        verification = CardVerificationFactory.build(
            evidence_metadata="invalid"
        )

        with pytest.raises(ValidationError):
            verification.save()


class TestCardVerificationDatabaseConstraints:
    def test_database_rejects_verified_timestamp_without_both_matches(self):
        verification = CardVerificationFactory()
        verification.verified_at = timezone.now()
        verification.cardholder_name_match = (
            CardVerification.MatchResult.MATCH
        )
        verification.card_number_match = (
            CardVerification.MatchResult.NO_MATCH
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                models_save = CardVerification.save
                models_save(verification)

    def test_database_rejects_score_above_100(self):
        verification = CardVerificationFactory()
        verification.cardholder_match_score = 101

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                verification.save_base(raw=True)

    def test_database_rejects_invalid_verified_last_four(self):
        verification = CardVerificationFactory()
        verification.verified_last_four = "12A4"

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                verification.save_base(raw=True)


class TestCardVerificationProperties:
    def test_payment_method_returns_canonical_payment_method(self):
        verification = CardVerificationFactory()

        assert verification.payment_method == (
            verification.card_payment_method.payment_method
        )

    def test_shared_verification_returns_lifecycle_record(self):
        verification = CardVerificationFactory()

        assert verification.shared_verification == (
            verification.payment_method_verification
        )

    def test_is_name_match_is_true_for_match(self):
        verification = CardVerificationFactory(
            cardholder_name_match=CardVerification.MatchResult.MATCH
        )

        assert verification.is_name_match is True

    def test_is_name_match_is_false_for_non_match(self):
        verification = CardVerificationFactory(
            cardholder_name_match=CardVerification.MatchResult.PARTIAL_MATCH
        )

        assert verification.is_name_match is False

    def test_is_card_number_match_is_true_for_match(self):
        verification = CardVerificationFactory(
            card_number_match=CardVerification.MatchResult.MATCH
        )

        assert verification.is_card_number_match is True

    def test_is_card_number_match_is_false_for_non_match(self):
        verification = CardVerificationFactory(
            card_number_match=CardVerification.MatchResult.NO_MATCH
        )

        assert verification.is_card_number_match is False

    def test_has_complete_match_requires_both_matches(self):
        verification = CardVerificationFactory(
            cardholder_name_match=CardVerification.MatchResult.MATCH,
            card_number_match=CardVerification.MatchResult.MATCH,
        )

        assert verification.has_complete_match is True

    def test_has_complete_match_is_false_when_name_does_not_match(self):
        verification = CardVerificationFactory(
            cardholder_name_match=CardVerification.MatchResult.PARTIAL_MATCH,
            card_number_match=CardVerification.MatchResult.MATCH,
        )

        assert verification.has_complete_match is False

    def test_has_complete_match_is_false_when_number_does_not_match(self):
        verification = CardVerificationFactory(
            cardholder_name_match=CardVerification.MatchResult.MATCH,
            card_number_match=CardVerification.MatchResult.NO_MATCH,
        )

        assert verification.has_complete_match is False

    def test_is_authenticated_is_true_for_authenticated_result(self):
        verification = CardVerificationFactory(
            authentication_result=(
                CardVerification.AuthenticationResult.AUTHENTICATED
            )
        )

        assert verification.is_authenticated is True

    def test_is_authenticated_is_false_for_attempted_result(self):
        verification = CardVerificationFactory(
            authentication_result=(
                CardVerification.AuthenticationResult.ATTEMPTED
            )
        )

        assert verification.is_authenticated is False

    def test_is_verified_requires_successful_shared_verification(self):
        completed_at = timezone.now()
        shared_verification = PaymentMethodVerificationForCardFactory(
            status=PaymentMethodVerification.Status.VERIFIED,
            completed_at=completed_at,
        )
        card_payment_method = CardPaymentMethodForVerificationFactory(
            payment_method=shared_verification.payment_method
        )
        verification = CardVerificationFactory(
            card_payment_method=card_payment_method,
            payment_method_verification=shared_verification,
            cardholder_name_match=CardVerification.MatchResult.MATCH,
            card_number_match=CardVerification.MatchResult.MATCH,
            verified_at=completed_at,
        )

        assert verification.is_verified is True

    def test_is_verified_is_false_when_shared_verification_is_pending(self):
        verification = CardVerificationFactory(
            cardholder_name_match=CardVerification.MatchResult.MATCH,
            card_number_match=CardVerification.MatchResult.MATCH,
        )

        assert verification.is_verified is False

    def test_is_verified_is_false_without_complete_match(self):
        verification = CardVerificationFactory(
            cardholder_name_match=CardVerification.MatchResult.MATCH,
            card_number_match=CardVerification.MatchResult.NO_MATCH,
        )

        assert verification.is_verified is False


class TestCardVerificationStringRepresentation:
    def test_string_representation_includes_primary_key_and_card_id(self):
        verification = CardVerificationFactory()

        assert str(verification) == (
            f"Card verification {verification.pk} for payment method "
            f"{verification.card_payment_method_id}"
        )


class TestCardVerificationModelMetadata:
    def test_database_table_name(self):
        assert CardVerification._meta.db_table == (
            "finance_card_verifications"
        )

    def test_model_ordering(self):
        assert CardVerification._meta.ordering == ("-created_at",)

    def test_verbose_names(self):
        assert CardVerification._meta.verbose_name == "Card Verification"
        assert CardVerification._meta.verbose_name_plural == (
            "Card Verifications"
        )

    def test_expected_indexes_are_present(self):
        index_names = {
            index.name for index in CardVerification._meta.indexes
        }

        assert index_names == {
            "cv_card_method_type_idx",
            "cv_card_match_results_idx",
            "cv_auth_verified_at_idx",
            "cv_verified_at_idx",
        }

    def test_expected_constraints_are_present(self):
        constraint_names = {
            constraint.name
            for constraint in CardVerification._meta.constraints
        }

        assert constraint_names == {
            "cv_verified_card_matches",
            "cv_match_score_max_100",
            "cv_verified_last_four_format",
        }