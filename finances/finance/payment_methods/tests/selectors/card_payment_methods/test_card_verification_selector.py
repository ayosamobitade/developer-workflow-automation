from datetime import timedelta

import pytest
from django.db.models import QuerySet
from django.utils import timezone

from core.finance.payment_methods.models.card_payment_methods.card_verification import (
    CardVerification,
)
from core.finance.payment_methods.selectors.card_payment_methods.card_verification_selector import (
    card_verification_exists,
    filter_card_verifications,
    get_authenticated_card_verifications,
    get_card_verification_by_card_payment_method_id,
    get_card_verification_by_id,
    get_card_verification_by_payment_method_verification_id,
    get_card_verification_queryset,
    get_card_verifications_by_authentication_result,
    get_card_verifications_by_card_payment_method_id,
    get_card_verifications_by_cardholder_match_score,
    get_card_verifications_by_match_result,
    get_card_verifications_by_network_id,
    get_card_verifications_by_payment_method_id,
    get_card_verifications_by_payment_method_ids,
    get_card_verifications_by_provider_reference,
    get_card_verifications_by_shared_verification_status,
    get_card_verifications_by_shared_verification_type,
    get_card_verifications_by_verification_method,
    get_card_verifications_by_verified_last_four,
    get_card_verifications_by_verified_network_id,
    get_card_verifications_queryset_for_card_payment_methods,
    get_card_verifications_queryset_for_payment_methods,
    get_card_verifications_with_complete_match,
    get_card_verifications_with_match_score,
    get_card_verifications_with_verified_at,
    get_card_verifications_with_verified_network,
    get_card_verifications_without_complete_match,
    get_card_verifications_without_match_score,
    get_card_verifications_without_verified_at,
    get_card_verifications_without_verified_network,
    get_latest_card_verifications,
    get_ordered_card_verifications,
    get_unauthenticated_card_verifications,
    get_unverified_card_verifications,
    get_verified_card_verifications,
    search_card_verifications,
)
from core.finance.payment_methods.tests.factories.card_verification_factory import (
    CardVerificationFactory,
)


pytestmark = pytest.mark.django_db


def create_verified_card_verification(**kwargs):
    """
    Create a valid card verification with a successful shared lifecycle.

    The shared record is updated directly so its lifecycle fields can be
    changed together without depending on unrelated model save behavior.
    """
    verification = CardVerificationFactory(**kwargs)
    completed_at = timezone.now()

    type(verification.payment_method_verification).objects.filter(
        pk=verification.payment_method_verification_id,
    ).update(
        status="VERIFIED",
        completed_at=completed_at,
    )

    verification.cardholder_name_match = CardVerification.MatchResult.MATCH
    verification.card_number_match = CardVerification.MatchResult.MATCH
    verification.verified_at = completed_at - timedelta(seconds=1)
    verification.save()

    return verification


class TestGetCardVerificationQueryset:
    def test_returns_queryset(self):
        queryset = get_card_verification_queryset()

        assert isinstance(queryset, QuerySet)
        assert queryset.model is CardVerification

    def test_returns_records_in_default_order(self):
        first = CardVerificationFactory()
        second = CardVerificationFactory()

        records = list(get_card_verification_queryset())

        assert records == sorted(
            records,
            key=lambda item: (item.created_at, str(item.pk)),
            reverse=True,
        )
        assert first in records
        assert second in records

    def test_uses_related_object_optimization_by_default(self):
        queryset = get_card_verification_queryset()

        assert queryset.query.select_related

    def test_can_disable_related_object_optimization(self):
        queryset = get_card_verification_queryset(optimize=False)

        assert not queryset.query.select_related

    def test_empty_database_returns_empty_queryset(self):
        assert list(get_card_verification_queryset()) == []


class TestCardVerificationLookups:
    def test_get_by_id_returns_matching_record(self):
        verification = CardVerificationFactory()

        result = get_card_verification_by_id(verification.pk)

        assert result == verification

    def test_get_by_id_returns_none_for_unknown_id(self):
        assert get_card_verification_by_id(
            "00000000-0000-0000-0000-000000000001",
        ) is None

    def test_get_by_id_returns_none_for_none(self):
        assert get_card_verification_by_id(None) is None

    def test_get_by_id_supports_disabled_optimization(self):
        verification = CardVerificationFactory()

        result = get_card_verification_by_id(
            verification.pk,
            optimize=False,
        )

        assert result == verification

    def test_get_by_shared_verification_id_returns_record(self):
        verification = CardVerificationFactory()

        result = get_card_verification_by_payment_method_verification_id(
            verification.payment_method_verification_id,
        )

        assert result == verification

    def test_get_by_shared_verification_id_returns_none_for_missing_id(self):
        assert get_card_verification_by_payment_method_verification_id(
            None,
        ) is None

    def test_get_by_card_payment_method_id_returns_record(self):
        verification = CardVerificationFactory()

        result = get_card_verification_by_card_payment_method_id(
            verification.card_payment_method_id,
        )

        assert result == verification

    def test_get_by_card_payment_method_id_returns_none_for_missing_id(self):
        assert get_card_verification_by_card_payment_method_id(None) is None

    def test_get_by_card_payment_method_id_returns_latest_record(self):
        card_payment_method = CardVerificationFactory().card_payment_method

        older = CardVerificationFactory(
            card_payment_method=card_payment_method,
        )
        newer = CardVerificationFactory(
            card_payment_method=card_payment_method,
        )

        result = get_card_verification_by_card_payment_method_id(
            card_payment_method.pk,
        )

        assert result in (older, newer)
        assert result.created_at == max(older.created_at, newer.created_at)

    def test_by_card_payment_method_id_returns_queryset(self):
        verification = CardVerificationFactory()

        result = get_card_verifications_by_card_payment_method_id(
            verification.card_payment_method_id,
        )

        assert isinstance(result, QuerySet)
        assert list(result) == [verification]

    def test_by_card_payment_method_id_returns_empty_queryset_for_none(self):
        result = get_card_verifications_by_card_payment_method_id(None)

        assert isinstance(result, QuerySet)
        assert not result.exists()


class TestRelatedPaymentMethodSelectors:
    def test_by_payment_method_id(self):
        verification = CardVerificationFactory()

        result = get_card_verifications_by_payment_method_id(
            verification.card_payment_method.payment_method_id,
        )

        assert list(result) == [verification]

    def test_by_payment_method_id_returns_empty_for_none(self):
        assert not get_card_verifications_by_payment_method_id(None).exists()

    def test_by_payment_method_ids(self):
        first = CardVerificationFactory()
        second = CardVerificationFactory()

        result = get_card_verifications_by_payment_method_ids(
            [
                first.card_payment_method.payment_method_id,
                second.card_payment_method.payment_method_id,
            ],
        )

        assert set(result) == {first, second}

    def test_by_payment_method_ids_returns_empty_for_empty_input(self):
        assert not get_card_verifications_by_payment_method_ids([]).exists()

    def test_by_payment_method_ids_returns_empty_for_none(self):
        assert not get_card_verifications_by_payment_method_ids(None).exists()


class TestNetworkSelectors:
    def test_by_card_network_id(self):
        verification = CardVerificationFactory()

        result = get_card_verifications_by_network_id(
            verification.card_payment_method.card_network_id,
        )

        assert verification in result

    def test_by_card_network_id_returns_empty_for_none(self):
        assert not get_card_verifications_by_network_id(None).exists()

    def test_by_verified_network_id(self):
        verification = CardVerificationFactory(
            verified_card_network=(
                CardVerificationFactory().card_payment_method.card_network
            ),
        )

        result = get_card_verifications_by_verified_network_id(
            verification.verified_card_network_id,
        )

        assert list(result) == [verification]

    def test_by_verified_network_id_returns_empty_for_none(self):
        assert not get_card_verifications_by_verified_network_id(None).exists()

    def test_with_verified_network(self):
        verification = CardVerificationFactory(
            verified_card_network=(
                CardVerificationFactory().card_payment_method.card_network
            ),
        )
        CardVerificationFactory(verified_card_network=None)

        result = get_card_verifications_with_verified_network()

        assert list(result) == [verification]

    def test_without_verified_network(self):
        verification = CardVerificationFactory(verified_card_network=None)
        CardVerificationFactory(
            verified_card_network=(
                CardVerificationFactory().card_payment_method.card_network
            ),
        )

        result = get_card_verifications_without_verified_network()

        assert list(result) == [verification]


class TestFilterCardVerifications:
    def test_returns_all_records_when_no_filters_are_supplied(self):
        first = CardVerificationFactory()
        second = CardVerificationFactory()

        result = filter_card_verifications()

        assert set(result) == {first, second}

    def test_accepts_a_composed_queryset(self):
        verification = CardVerificationFactory()
        CardVerificationFactory()

        queryset = CardVerification.objects.filter(
            pk=verification.pk,
        )
        result = filter_card_verifications(queryset=queryset)

        assert list(result) == [verification]

    def test_filters_by_card_payment_method_id(self):
        verification = CardVerificationFactory()
        CardVerificationFactory()

        result = filter_card_verifications(
            card_payment_method_id=verification.card_payment_method_id,
        )

        assert list(result) == [verification]

    def test_filters_by_payment_method_id(self):
        verification = CardVerificationFactory()
        CardVerificationFactory()

        result = filter_card_verifications(
            payment_method_id=(
                verification.card_payment_method.payment_method_id
            ),
        )

        assert list(result) == [verification]

    def test_filters_by_shared_verification_id(self):
        verification = CardVerificationFactory()
        CardVerificationFactory()

        result = filter_card_verifications(
            payment_method_verification_id=(
                verification.payment_method_verification_id
            ),
        )

        assert list(result) == [verification]

    def test_filters_by_card_network_id(self):
        verification = CardVerificationFactory()
        CardVerificationFactory()

        result = filter_card_verifications(
            card_network_id=verification.card_payment_method.card_network_id,
        )

        assert verification in result

    def test_filters_by_verified_network_id(self):
        network = CardVerificationFactory().card_payment_method.card_network
        verification = CardVerificationFactory(
            verified_card_network=network,
        )
        CardVerificationFactory()

        result = filter_card_verifications(
            verified_card_network_id=network.pk,
        )

        assert list(result) == [verification]

    def test_filters_by_verification_method(self):
        verification = CardVerificationFactory(
            verification_method=(
                CardVerification.VerificationMethod.THREE_D_SECURE
            ),
        )
        CardVerificationFactory()

        result = filter_card_verifications(
            verification_method=(
                CardVerification.VerificationMethod.THREE_D_SECURE
            ),
        )

        assert list(result) == [verification]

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
    def test_filters_by_match_result_fields(self, field):
        verification = CardVerificationFactory(**{
            field: CardVerification.MatchResult.MATCH,
        })
        CardVerificationFactory()

        result = filter_card_verifications(
            **{field: CardVerification.MatchResult.MATCH},
        )

        assert list(result) == [verification]

    def test_filters_by_authentication_result(self):
        verification = CardVerificationFactory(
            authentication_result=(
                CardVerification.AuthenticationResult.AUTHENTICATED
            ),
        )
        CardVerificationFactory()

        result = filter_card_verifications(
            authentication_result=(
                CardVerification.AuthenticationResult.AUTHENTICATED
            ),
        )

        assert list(result) == [verification]

    def test_filters_by_minimum_match_score(self):
        matching = CardVerificationFactory(cardholder_match_score=80)
        CardVerificationFactory(cardholder_match_score=40)
        CardVerificationFactory(cardholder_match_score=None)

        result = filter_card_verifications(cardholder_match_score_min=70)

        assert list(result) == [matching]

    def test_filters_by_maximum_match_score(self):
        matching = CardVerificationFactory(cardholder_match_score=40)
        CardVerificationFactory(cardholder_match_score=80)
        CardVerificationFactory(cardholder_match_score=None)

        result = filter_card_verifications(cardholder_match_score_max=50)

        assert list(result) == [matching]

    def test_filters_by_verified_last_four_after_stripping(self):
        verification = CardVerificationFactory(verified_last_four="1234")
        CardVerificationFactory(verified_last_four="5678")

        result = filter_card_verifications(verified_last_four=" 1234 ")

        assert list(result) == [verification]

    def test_filters_by_verified_at_nullity(self):
        without_timestamp = CardVerificationFactory()
        with_timestamp = CardVerificationFactory(
            verified_at=timezone.now(),
        )

        result = filter_card_verifications(verified_at_isnull=True)

        assert list(result) == [without_timestamp]
        assert with_timestamp not in result

    def test_filters_verified_records(self):
        verified = create_verified_card_verification()
        CardVerificationFactory()

        result = filter_card_verifications(is_verified=True)

        assert list(result) == [verified]

    def test_filters_unverified_records(self):
        unverified = CardVerificationFactory()
        create_verified_card_verification()

        result = filter_card_verifications(is_verified=False)

        assert list(result) == [unverified]

    def test_filters_authenticated_records(self):
        authenticated = CardVerificationFactory(
            authentication_result=(
                CardVerification.AuthenticationResult.AUTHENTICATED
            ),
        )
        CardVerificationFactory()

        result = filter_card_verifications(is_authenticated=True)

        assert list(result) == [authenticated]

    def test_filters_unauthenticated_records(self):
        unauthenticated = CardVerificationFactory()
        CardVerificationFactory(
            authentication_result=(
                CardVerification.AuthenticationResult.AUTHENTICATED
            ),
        )

        result = filter_card_verifications(is_authenticated=False)

        assert list(result) == [unauthenticated]

    def test_filters_records_with_complete_match(self):
        complete = CardVerificationFactory(
            cardholder_name_match=CardVerification.MatchResult.MATCH,
            card_number_match=CardVerification.MatchResult.MATCH,
        )
        CardVerificationFactory(
            cardholder_name_match=CardVerification.MatchResult.MATCH,
            card_number_match=CardVerification.MatchResult.NO_MATCH,
        )

        result = filter_card_verifications(has_complete_match=True)

        assert list(result) == [complete]

    def test_filters_records_without_complete_match(self):
        incomplete = CardVerificationFactory(
            cardholder_name_match=CardVerification.MatchResult.MATCH,
            card_number_match=CardVerification.MatchResult.NO_MATCH,
        )
        CardVerificationFactory(
            cardholder_name_match=CardVerification.MatchResult.MATCH,
            card_number_match=CardVerification.MatchResult.MATCH,
        )

        result = filter_card_verifications(has_complete_match=False)

        assert list(result) == [incomplete]


class TestVerificationMethodAndAuthenticationSelectors:
    def test_by_verification_method(self):
        verification = CardVerificationFactory(
            verification_method=(
                CardVerification.VerificationMethod.ADDRESS_VERIFICATION
            ),
        )
        CardVerificationFactory()

        result = get_card_verifications_by_verification_method(
            CardVerification.VerificationMethod.ADDRESS_VERIFICATION,
        )

        assert list(result) == [verification]

    def test_by_verification_method_returns_empty_for_blank_value(self):
        assert not get_card_verifications_by_verification_method("").exists()

    def test_by_authentication_result(self):
        verification = CardVerificationFactory(
            authentication_result=(
                CardVerification.AuthenticationResult.ATTEMPTED
            ),
        )
        CardVerificationFactory()

        result = get_card_verifications_by_authentication_result(
            CardVerification.AuthenticationResult.ATTEMPTED,
        )

        assert list(result) == [verification]

    def test_by_authentication_result_returns_empty_for_blank_value(self):
        assert not get_card_verifications_by_authentication_result(
            "",
        ).exists()

    def test_authenticated_selector(self):
        authenticated = CardVerificationFactory(
            authentication_result=(
                CardVerification.AuthenticationResult.AUTHENTICATED
            ),
        )
        CardVerificationFactory()

        assert list(get_authenticated_card_verifications()) == [authenticated]

    def test_unauthenticated_selector(self):
        unauthenticated = CardVerificationFactory()
        CardVerificationFactory(
            authentication_result=(
                CardVerification.AuthenticationResult.AUTHENTICATED
            ),
        )

        assert list(get_unauthenticated_card_verifications()) == [
            unauthenticated
        ]


class TestMatchResultSelectors:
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
    def test_by_match_result_for_supported_fields(self, field):
        verification = CardVerificationFactory(**{
            field: CardVerification.MatchResult.PARTIAL_MATCH,
        })
        CardVerificationFactory()

        result = get_card_verifications_by_match_result(
            CardVerification.MatchResult.PARTIAL_MATCH,
            field=field,
        )

        assert list(result) == [verification]

    def test_by_match_result_rejects_unsupported_field(self):
        CardVerificationFactory(
            cardholder_name_match=CardVerification.MatchResult.MATCH,
        )

        result = get_card_verifications_by_match_result(
            CardVerification.MatchResult.MATCH,
            field="unsupported_field",
        )

        assert not result.exists()

    def test_by_match_result_returns_empty_for_blank_result(self):
        CardVerificationFactory()

        result = get_card_verifications_by_match_result("")

        assert not result.exists()

    def test_with_complete_match(self):
        complete = CardVerificationFactory(
            cardholder_name_match=CardVerification.MatchResult.MATCH,
            card_number_match=CardVerification.MatchResult.MATCH,
        )
        CardVerificationFactory(
            cardholder_name_match=CardVerification.MatchResult.MATCH,
            card_number_match=CardVerification.MatchResult.NO_MATCH,
        )

        assert list(get_card_verifications_with_complete_match()) == [complete]

    def test_without_complete_match(self):
        incomplete = CardVerificationFactory(
            cardholder_name_match=CardVerification.MatchResult.MATCH,
            card_number_match=CardVerification.MatchResult.NO_MATCH,
        )
        CardVerificationFactory(
            cardholder_name_match=CardVerification.MatchResult.MATCH,
            card_number_match=CardVerification.MatchResult.MATCH,
        )

        assert list(
            get_card_verifications_without_complete_match()
        ) == [incomplete]


class TestCardholderMatchScoreSelectors:
    def test_by_score_range(self):
        matching = CardVerificationFactory(cardholder_match_score=75)
        CardVerificationFactory(cardholder_match_score=40)
        CardVerificationFactory(cardholder_match_score=None)

        result = get_card_verifications_by_cardholder_match_score(
            minimum=60,
            maximum=90,
        )

        assert list(result) == [matching]

    def test_by_minimum_score(self):
        matching = CardVerificationFactory(cardholder_match_score=75)
        CardVerificationFactory(cardholder_match_score=40)

        result = get_card_verifications_by_cardholder_match_score(
            minimum=60,
        )

        assert list(result) == [matching]

    def test_by_maximum_score(self):
        matching = CardVerificationFactory(cardholder_match_score=40)
        CardVerificationFactory(cardholder_match_score=75)

        result = get_card_verifications_by_cardholder_match_score(
            maximum=50,
        )

        assert list(result) == [matching]

    def test_with_match_score(self):
        scored = CardVerificationFactory(cardholder_match_score=65)
        CardVerificationFactory(cardholder_match_score=None)

        assert list(get_card_verifications_with_match_score()) == [scored]

    def test_without_match_score(self):
        unscored = CardVerificationFactory(cardholder_match_score=None)
        CardVerificationFactory(cardholder_match_score=65)

        assert list(get_card_verifications_without_match_score()) == [unscored]


class TestVerificationStatusSelectors:
    def test_verified_selector(self):
        verified = create_verified_card_verification()
        CardVerificationFactory()

        assert list(get_verified_card_verifications()) == [verified]

    def test_verified_selector_accepts_composed_queryset(self):
        verified = create_verified_card_verification()
        unverified = CardVerificationFactory()

        queryset = CardVerification.objects.filter(
            pk__in=[verified.pk, unverified.pk],
        )

        assert list(
            get_verified_card_verifications(queryset=queryset)
        ) == [verified]

    def test_unverified_selector(self):
        unverified = CardVerificationFactory()
        create_verified_card_verification()

        assert list(get_unverified_card_verifications()) == [unverified]

    def test_unverified_selector_accepts_composed_queryset(self):
        verified = create_verified_card_verification()
        unverified = CardVerificationFactory()

        queryset = CardVerification.objects.filter(
            pk__in=[verified.pk, unverified.pk],
        )

        assert list(
            get_unverified_card_verifications(queryset=queryset)
        ) == [unverified]

    def test_with_verified_at(self):
        timestamped = CardVerificationFactory(verified_at=timezone.now())
        CardVerificationFactory(verified_at=None)

        assert list(get_card_verifications_with_verified_at()) == [timestamped]

    def test_without_verified_at(self):
        without_timestamp = CardVerificationFactory(verified_at=None)
        CardVerificationFactory(verified_at=timezone.now())

        assert list(
            get_card_verifications_without_verified_at()
        ) == [without_timestamp]

    def test_by_shared_verification_status(self):
        verification = CardVerificationFactory()
        CardVerificationFactory()

        type(verification.payment_method_verification).objects.filter(
            pk=verification.payment_method_verification_id,
        ).update(status="IN_PROGRESS")

        result = get_card_verifications_by_shared_verification_status(
            "IN_PROGRESS",
        )

        assert list(result) == [verification]

    def test_by_shared_verification_status_returns_empty_for_blank_value(self):
        CardVerificationFactory()

        assert not get_card_verifications_by_shared_verification_status(
            "",
        ).exists()

    def test_by_shared_verification_type(self):
        verification = CardVerificationFactory()

        result = get_card_verifications_by_shared_verification_type("CARD")

        assert list(result) == [verification]

    def test_by_shared_verification_type_returns_empty_for_blank_value(self):
        CardVerificationFactory()

        assert not get_card_verifications_by_shared_verification_type(
            "",
        ).exists()


class TestReferenceSelectors:
    def test_by_shared_provider_reference(self):
        verification = CardVerificationFactory()
        type(verification.payment_method_verification).objects.filter(
            pk=verification.payment_method_verification_id,
        ).update(provider_reference="provider-ref-123")
        CardVerificationFactory()

        result = get_card_verifications_by_provider_reference(
            "provider-ref-123",
        )

        assert list(result) == [verification]

    def test_by_shared_verification_reference(self):
        verification = CardVerificationFactory()
        type(verification.payment_method_verification).objects.filter(
            pk=verification.payment_method_verification_id,
        ).update(verification_reference="verification-ref-123")

        result = get_card_verifications_by_provider_reference(
            "verification-ref-123",
        )

        assert list(result) == [verification]

    def test_by_authentication_reference(self):
        verification = CardVerificationFactory(
            authentication_reference="auth-ref-123",
        )

        result = get_card_verifications_by_provider_reference(
            "auth-ref-123",
        )

        assert list(result) == [verification]

    def test_by_evidence_reference(self):
        verification = CardVerificationFactory(
            evidence_reference="evidence-ref-123",
        )

        result = get_card_verifications_by_provider_reference(
            "evidence-ref-123",
        )

        assert list(result) == [verification]

    def test_by_provider_reference_strips_whitespace(self):
        verification = CardVerificationFactory(
            authentication_reference="auth-ref-123",
        )

        result = get_card_verifications_by_provider_reference(
            " auth-ref-123 ",
        )

        assert list(result) == [verification]

    def test_by_provider_reference_returns_empty_for_blank_value(self):
        CardVerificationFactory()

        assert not get_card_verifications_by_provider_reference(
            " ",
        ).exists()

    def test_by_verified_last_four(self):
        verification = CardVerificationFactory(verified_last_four="4321")
        CardVerificationFactory(verified_last_four="1234")

        result = get_card_verifications_by_verified_last_four("4321")

        assert list(result) == [verification]

    def test_by_verified_last_four_strips_whitespace(self):
        verification = CardVerificationFactory(verified_last_four="4321")

        result = get_card_verifications_by_verified_last_four(" 4321 ")

        assert list(result) == [verification]

    def test_by_verified_last_four_returns_empty_for_blank_value(self):
        CardVerificationFactory(verified_last_four="4321")

        assert not get_card_verifications_by_verified_last_four(" ").exists()


class TestSearchCardVerifications:
    @pytest.mark.parametrize(
        "field,value",
        [
            ("provider_response_code", "RESPONSE-42"),
            ("provider_response_message", "issuer confirmation"),
            ("authentication_reference", "AUTH-SEARCH-42"),
            ("evidence_reference", "EVIDENCE-SEARCH-42"),
            ("verified_cardholder_name", "Taylor Example"),
            ("verified_last_four", "7788"),
        ],
    )
    def test_searches_card_verification_fields(self, field, value):
        verification = CardVerificationFactory(**{field: value})
        CardVerificationFactory()

        result = search_card_verifications(value)

        assert list(result) == [verification]

    def test_searches_related_cardholder_name(self):
        verification = CardVerificationFactory(
            card_payment_method__cardholder_name="Jordan Example",
        )

        result = search_card_verifications("Jordan Example")

        assert verification in result

    def test_searches_related_card_last_four(self):
        verification = CardVerificationFactory(
            card_payment_method__last_four="2468",
        )

        result = search_card_verifications("2468")

        assert verification in result

    def test_searches_related_payment_method_display_name(self):
        verification = CardVerificationFactory(
            card_payment_method__payment_method__display_name="Corporate Card",
        )

        result = search_card_verifications("Corporate Card")

        assert verification in result

    def test_search_is_case_insensitive(self):
        verification = CardVerificationFactory(
            verified_cardholder_name="Jordan Example",
        )

        result = search_card_verifications("jordan example")

        assert list(result) == [verification]

    def test_search_returns_empty_for_blank_term(self):
        CardVerificationFactory()

        assert not search_card_verifications("").exists()
        assert not search_card_verifications("   ").exists()

    def test_search_results_are_distinct(self):
        verification = CardVerificationFactory(
            provider_response_message="match-term",
            verified_cardholder_name="match-term",
        )

        result = search_card_verifications("match-term")

        assert list(result).count(verification) == 1


class TestLatestAndOrderingSelectors:
    def test_latest_returns_most_recent_records(self):
        first = CardVerificationFactory()
        second = CardVerificationFactory()
        third = CardVerificationFactory()

        result = list(get_latest_card_verifications(limit=2))

        expected = sorted(
            [first, second, third],
            key=lambda item: (item.created_at, str(item.pk)),
            reverse=True,
        )[:2]

        assert result == expected

    def test_latest_uses_default_limit(self):
        for _ in range(12):
            CardVerificationFactory()

        assert get_latest_card_verifications().count() == 10

    @pytest.mark.parametrize("limit", [0, -1])
    def test_latest_returns_empty_for_non_positive_limit(self, limit):
        CardVerificationFactory()

        assert not get_latest_card_verifications(limit=limit).exists()

    def test_latest_supports_disabled_optimization(self):
        verification = CardVerificationFactory()

        result = get_latest_card_verifications(
            limit=1,
            optimize=False,
        )

        assert list(result) == [verification]
        assert not result.query.select_related

    def test_ordered_selector_uses_requested_ordering(self):
        older = CardVerificationFactory()
        newer = CardVerificationFactory()

        result = list(
            get_ordered_card_verifications(
                ordering=("created_at", "id"),
            ),
        )

        assert result == sorted(
            [older, newer],
            key=lambda item: (item.created_at, str(item.pk)),
        )

    def test_ordered_selector_supports_disabled_optimization(self):
        CardVerificationFactory()

        result = get_ordered_card_verifications(optimize=False)

        assert not result.query.select_related


class TestCardVerificationExists:
    def test_exists_by_primary_key(self):
        verification = CardVerificationFactory()

        assert card_verification_exists(
            card_verification_id=verification.pk,
        )

    def test_exists_by_card_payment_method_id(self):
        verification = CardVerificationFactory()

        assert card_verification_exists(
            card_payment_method_id=verification.card_payment_method_id,
        )

    def test_exists_by_shared_verification_id(self):
        verification = CardVerificationFactory()

        assert card_verification_exists(
            payment_method_verification_id=(
                verification.payment_method_verification_id
            ),
        )

    def test_exists_by_authentication_reference(self):
        verification = CardVerificationFactory(
            authentication_reference="auth-exists-123",
        )

        assert card_verification_exists(
            authentication_reference="auth-exists-123",
        )

    def test_exists_by_evidence_reference(self):
        verification = CardVerificationFactory(
            evidence_reference="evidence-exists-123",
        )

        assert card_verification_exists(
            evidence_reference="evidence-exists-123",
        )

    def test_returns_false_when_no_identifiers_are_supplied(self):
        CardVerificationFactory()

        assert card_verification_exists() is False

    def test_returns_false_for_unknown_identifier(self):
        assert card_verification_exists(
            card_verification_id="00000000-0000-0000-0000-000000000001",
        ) is False

    def test_ignores_blank_reference_values(self):
        CardVerificationFactory()

        assert card_verification_exists(
            authentication_reference=" ",
            evidence_reference="",
        ) is False

    def test_matches_any_supplied_identifier(self):
        verification = CardVerificationFactory()

        assert card_verification_exists(
            card_verification_id="00000000-0000-0000-0000-000000000001",
            card_payment_method_id=verification.card_payment_method_id,
        )


class TestComposableQuerysetSelectors:
    def test_restricts_to_card_payment_method_queryset(self):
        verification = CardVerificationFactory()
        CardVerificationFactory()

        card_queryset = type(
            verification.card_payment_method
        ).objects.filter(
            pk=verification.card_payment_method_id,
        )

        result = get_card_verifications_queryset_for_card_payment_methods(
            card_queryset,
        )

        assert list(result) == [verification]

    def test_card_payment_method_queryset_selector_accepts_empty_queryset(self):
        card_queryset = CardVerificationFactory().card_payment_method.__class__.objects.none()

        result = get_card_verifications_queryset_for_card_payment_methods(
            card_queryset,
        )

        assert not result.exists()

    def test_restricts_to_canonical_payment_method_queryset(self):
        verification = CardVerificationFactory()
        CardVerificationFactory()

        payment_method_queryset = type(
            verification.card_payment_method.payment_method
        ).objects.filter(
            pk=verification.card_payment_method.payment_method_id,
        )

        result = get_card_verifications_queryset_for_payment_methods(
            payment_method_queryset,
        )

        assert list(result) == [verification]

    def test_canonical_payment_method_queryset_selector_accepts_empty_queryset(
        self,
    ):
        payment_method = (
            CardVerificationFactory().card_payment_method.payment_method
        )
        payment_method_queryset = type(payment_method).objects.none()

        result = get_card_verifications_queryset_for_payment_methods(
            payment_method_queryset,
        )

        assert not result.exists()

    def test_composable_selectors_support_disabled_optimization(self):
        verification = CardVerificationFactory()
        card_queryset = type(
            verification.card_payment_method
        ).objects.filter(
            pk=verification.card_payment_method_id,
        )

        result = get_card_verifications_queryset_for_card_payment_methods(
            card_queryset,
            optimize=False,
        )

        assert list(result) == [verification]
        assert not result.query.select_related


class TestSelectorQueryOptimization:
    def test_optimized_queryset_loads_card_payment_method_without_extra_query(
        self,
    ):
        verification = CardVerificationFactory()

        with pytest.raises(AssertionError):
            with pytest.assert_num_queries(0):
                pass

        queryset = get_card_verification_queryset()

        with self.assert_num_queries(1):
            record = queryset.get(pk=verification.pk)
            _ = record.card_payment_method
            _ = record.card_payment_method.payment_method
            _ = record.card_payment_method.card_network
            _ = record.card_payment_method.card_issuer
            _ = record.payment_method_verification
            _ = record.verified_card_network

    def test_unoptimized_queryset_performs_related_queries(self):
        verification = CardVerificationFactory()

        with self.assert_num_queries(2):
            record = get_card_verification_queryset(
                optimize=False,
            ).get(pk=verification.pk)
            _ = record.card_payment_method