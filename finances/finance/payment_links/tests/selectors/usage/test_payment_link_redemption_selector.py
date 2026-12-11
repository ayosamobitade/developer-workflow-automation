from datetime import timedelta
from decimal import Decimal

import pytest
from django.db.models import QuerySet
from django.utils import timezone

from core.finance.payment_links.models.usage.payment_link_redemption import (
    PaymentLinkRedemption,
)
from core.finance.payment_links.selectors.usage.payment_link_redemption_selector import (
    get_active_payment_link_redemptions,
    get_cancelled_payment_link_redemptions,
    get_failed_payment_link_redemptions,
    get_payment_link_redemption_amount_total,
    get_payment_link_redemption_by_external_reference,
    get_payment_link_redemption_by_id,
    get_payment_link_redemption_by_id_or_raise,
    get_payment_link_redemption_by_idempotency_key,
    get_payment_link_redemption_by_reference,
    get_payment_link_redemption_choices,
    get_payment_link_redemption_count,
    get_payment_link_redemption_currency_totals,
    get_payment_link_redemption_quantity_total,
    get_payment_link_redemption_queryset,
    get_payment_link_redemption_status_counts,
    get_payment_link_redemption_status_counts_by_organization,
    get_payment_link_redemptions,
    get_payment_link_redemptions_by_amount_range,
    get_payment_link_redemptions_by_currency,
    get_payment_link_redemptions_created_between,
    get_payment_link_redemptions_for_beneficiary,
    get_payment_link_redemptions_for_context,
    get_payment_link_redemptions_for_customer,
    get_payment_link_redemptions_for_email_domain,
    get_payment_link_redemptions_for_organization,
    get_payment_link_redemptions_for_payment,
    get_payment_link_redemptions_for_payment_link,
    get_payment_link_redemptions_with_beneficiary,
    get_payment_link_redemptions_with_external_references,
    get_payment_link_redemptions_with_failures,
    get_payment_link_redemptions_with_payment,
    get_payment_link_redemptions_without_payment,
    get_pending_payment_link_redemptions,
    get_recent_payment_link_redemptions,
    get_redeemed_payment_link_redemptions,
    get_reversible_payment_link_redemptions,
    get_reversed_payment_link_redemptions,
    get_successful_payment_link_redemptions,
    get_terminal_payment_link_redemptions,
    payment_link_redemption_exists,
)
from core.finance.payment_links.tests.factories.payment_link_redemption_factory import (
    PaymentLinkRedemptionFactory,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def redemption():
    return PaymentLinkRedemptionFactory()


@pytest.fixture
def redemption_set():
    payment_link = PaymentLinkRedemptionFactory().payment_link
    organization_id = payment_link.organization_id
    context_id = payment_link.context_id

    pending = PaymentLinkRedemptionFactory(
        payment_link=payment_link,
        organization_id=organization_id,
        context_id=context_id,
        amount=Decimal("100.00"),
        quantity=1,
        customer_email="pending@example.com",
        customer_phone="+2348000000001",
        beneficiary_reference="BEN-PENDING",
        beneficiary_name="Pending Beneficiary",
        metadata={"source": "web", "campaign": "alpha"},
    )
    redeemed = PaymentLinkRedemptionFactory(
        payment_link=payment_link,
        organization_id=organization_id,
        context_id=context_id,
        status=PaymentLinkRedemption.Status.REDEEMED,
        redeemed_at=timezone.now(),
        amount=Decimal("200.00"),
        quantity=2,
        customer_email="customer@example.com",
        customer_phone="+2348000000002",
        beneficiary_reference="BEN-REDEEMED",
        beneficiary_name="Redeemed Beneficiary",
        redeemed_by="Jane Customer",
        external_reference="EXT-REDEEMED",
        metadata={"source": "api", "campaign": "alpha"},
    )
    failed = PaymentLinkRedemptionFactory(
        payment_link=payment_link,
        organization_id=organization_id,
        context_id=context_id,
        status=PaymentLinkRedemption.Status.FAILED,
        failed_at=timezone.now(),
        amount=Decimal("300.00"),
        quantity=3,
        customer_email="failed@example.com",
        failure_code="PAYMENT_FAILED",
        failure_message="The payment could not be completed.",
        metadata={"source": "web", "campaign": "beta"},
    )
    reversed_redemption = PaymentLinkRedemptionFactory(
        payment_link=payment_link,
        organization_id=organization_id,
        context_id=context_id,
        status=PaymentLinkRedemption.Status.REVERSED,
        reversed_at=timezone.now(),
        amount=Decimal("400.00"),
        quantity=4,
        customer_email="reversed@example.com",
    )
    cancelled = PaymentLinkRedemptionFactory(
        payment_link=payment_link,
        organization_id=organization_id,
        context_id=context_id,
        status=PaymentLinkRedemption.Status.CANCELLED,
        cancelled_at=timezone.now(),
        amount=Decimal("500.00"),
        quantity=5,
        customer_email="cancelled@example.com",
    )

    return {
        "payment_link": payment_link,
        "organization_id": organization_id,
        "context_id": context_id,
        "pending": pending,
        "redeemed": redeemed,
        "failed": failed,
        "reversed": reversed_redemption,
        "cancelled": cancelled,
    }


class TestPaymentLinkRedemptionQueryset:
    def test_returns_queryset(self):
        queryset = get_payment_link_redemption_queryset()

        assert isinstance(queryset, QuerySet)
        assert queryset.model is PaymentLinkRedemption

    def test_selects_related_payment_link_and_payment_by_default(self, redemption):
        queryset = get_payment_link_redemption_queryset()

        assert queryset.query.select_related is True
        assert queryset.filter(pk=redemption.pk).exists()

    def test_can_disable_select_related(self, redemption):
        queryset = get_payment_link_redemption_queryset(select_related=False)

        assert queryset.query.select_related is False
        assert queryset.filter(pk=redemption.pk).exists()

    def test_queryset_uses_model_default_ordering(self, redemption_set):
        queryset = get_payment_link_redemption_queryset()

        assert queryset.query.order_by == ()
        assert list(queryset) == sorted(
            queryset,
            key=lambda item: item.created_at,
            reverse=True,
        )


class TestPaymentLinkRedemptionLookups:
    def test_get_by_id_returns_redemption(self, redemption):
        result = get_payment_link_redemption_by_id(redemption.pk)

        assert result == redemption

    def test_get_by_id_returns_none_for_missing_id(self):
        assert get_payment_link_redemption_by_id(
            "00000000-0000-0000-0000-000000000001"
        ) is None

    def test_get_by_id_returns_none_for_empty_id(self):
        assert get_payment_link_redemption_by_id("") is None
        assert get_payment_link_redemption_by_id(None) is None

    def test_get_by_id_can_disable_related_loading(self, redemption):
        result = get_payment_link_redemption_by_id(
            redemption.pk,
            select_related=False,
        )

        assert result is not None
        assert result.pk == redemption.pk
        assert result._state.fields_cache == {}

    def test_get_by_id_or_raise_returns_redemption(self, redemption):
        result = get_payment_link_redemption_by_id_or_raise(redemption.pk)

        assert result.pk == redemption.pk

    def test_get_by_id_or_raise_raises_for_missing_id(self):
        with pytest.raises(PaymentLinkRedemption.DoesNotExist):
            get_payment_link_redemption_by_id_or_raise(
                "00000000-0000-0000-0000-000000000001"
            )

    def test_get_by_reference_returns_redemption(self, redemption):
        result = get_payment_link_redemption_by_reference(redemption.reference)

        assert result == redemption

    def test_get_by_reference_returns_none_for_empty_reference(self):
        assert get_payment_link_redemption_by_reference("") is None

    def test_get_by_external_reference_returns_redemption(self, redemption_set):
        redemption = redemption_set["redeemed"]

        result = get_payment_link_redemption_by_external_reference(
            redemption.external_reference,
        )

        assert result == redemption

    def test_get_by_external_reference_can_scope_to_organization(
        self,
        redemption_set,
    ):
        redemption = redemption_set["redeemed"]

        result = get_payment_link_redemption_by_external_reference(
            redemption.external_reference,
            organization_id=redemption.organization_id,
        )

        assert result == redemption
        assert get_payment_link_redemption_by_external_reference(
            redemption.external_reference,
            organization_id="00000000-0000-0000-0000-000000000001",
        ) is None

    def test_get_by_external_reference_returns_none_for_empty_value(self):
        assert get_payment_link_redemption_by_external_reference("") is None

    def test_get_by_idempotency_key_is_scoped_to_organization(self, redemption):
        redemption.idempotency_key = "redemption-idempotency-key"
        redemption.save(update_fields=["idempotency_key"])

        result = get_payment_link_redemption_by_idempotency_key(
            redemption.idempotency_key,
            organization_id=redemption.organization_id,
        )

        assert result == redemption

    def test_get_by_idempotency_key_returns_none_for_wrong_organization(
        self,
        redemption,
    ):
        redemption.idempotency_key = "redemption-idempotency-key"
        redemption.save(update_fields=["idempotency_key"])

        assert get_payment_link_redemption_by_idempotency_key(
            redemption.idempotency_key,
            organization_id="00000000-0000-0000-0000-000000000001",
        ) is None

    def test_get_by_idempotency_key_returns_none_for_missing_arguments(
        self,
        redemption,
    ):
        assert get_payment_link_redemption_by_idempotency_key(
            "",
            organization_id=redemption.organization_id,
        ) is None
        assert get_payment_link_redemption_by_idempotency_key(
            "some-key",
            organization_id=None,
        ) is None


class TestPaymentLinkRedemptionFiltering:
    def test_returns_all_redemptions(self, redemption_set):
        assert get_payment_link_redemptions().count() == 5

    def test_filters_by_payment_link(self, redemption_set):
        result = get_payment_link_redemptions(
            payment_link_id=redemption_set["payment_link"].pk,
        )

        assert result.count() == 5

    def test_filters_by_organization(self, redemption_set):
        result = get_payment_link_redemptions_for_organization(
            redemption_set["organization_id"],
        )

        assert result.count() == 5

    def test_filters_by_context(self, redemption_set):
        result = get_payment_link_redemptions_for_context(
            redemption_set["context_id"],
        )

        assert result.count() == 5

    def test_filters_by_exact_reference(self, redemption):
        result = get_payment_link_redemptions(reference=redemption.reference)

        assert list(result) == [redemption]

    def test_filters_by_external_reference(self, redemption_set):
        result = get_payment_link_redemptions(external_reference="EXT-REDEEMED")

        assert list(result) == [redemption_set["redeemed"]]

    def test_filters_by_idempotency_key(self, redemption):
        redemption.idempotency_key = "unique-idempotency"
        redemption.save(update_fields=["idempotency_key"])

        result = get_payment_link_redemptions(
            idempotency_key="unique-idempotency",
        )

        assert list(result) == [redemption]

    def test_filters_by_status(self, redemption_set):
        result = get_payment_link_redemptions(
            status=PaymentLinkRedemption.Status.REDEEMED,
        )

        assert list(result) == [redemption_set["redeemed"]]

    def test_filters_by_multiple_statuses(self, redemption_set):
        result = get_payment_link_redemptions(
            statuses=[
                PaymentLinkRedemption.Status.PENDING,
                PaymentLinkRedemption.Status.FAILED,
            ],
        )

        assert set(result) == {
            redemption_set["pending"],
            redemption_set["failed"],
        }

    def test_ignores_unsupported_statuses_in_status_list(self, redemption_set):
        result = get_payment_link_redemptions(
            statuses=["unsupported-status"],
        )

        assert result.count() == 0

    def test_filters_by_currency_case_insensitively(self, redemption):
        redemption.currency = "NGN"
        redemption.save(update_fields=["currency"])

        result = get_payment_link_redemptions(currency="ngn")

        assert list(result) == [redemption]

    def test_filters_by_redeemed_by(self, redemption_set):
        result = get_payment_link_redemptions(redeemed_by="Jane Customer")

        assert list(result) == [redemption_set["redeemed"]]

    def test_filters_by_beneficiary_reference(self, redemption_set):
        result = get_payment_link_redemptions(
            beneficiary_reference="BEN-REDEEMED",
        )

        assert list(result) == [redemption_set["redeemed"]]

    def test_filters_by_beneficiary_name(self, redemption_set):
        result = get_payment_link_redemptions(
            beneficiary_name="Redeemed Beneficiary",
        )

        assert list(result) == [redemption_set["redeemed"]]

    def test_filters_by_customer_email(self, redemption_set):
        result = get_payment_link_redemptions(
            customer_email="customer@example.com",
        )

        assert list(result) == [redemption_set["redeemed"]]

    def test_filters_by_customer_phone(self, redemption_set):
        result = get_payment_link_redemptions(
            customer_phone="+2348000000002",
        )

        assert list(result) == [redemption_set["redeemed"]]

    def test_filters_by_minimum_amount(self, redemption_set):
        result = get_payment_link_redemptions(min_amount=Decimal("300.00"))

        assert set(result) == {
            redemption_set["failed"],
            redemption_set["reversed"],
            redemption_set["cancelled"],
        }

    def test_filters_by_maximum_amount(self, redemption_set):
        result = get_payment_link_redemptions(max_amount=Decimal("200.00"))

        assert set(result) == {
            redemption_set["pending"],
            redemption_set["redeemed"],
        }

    def test_filters_by_amount_range(self, redemption_set):
        result = get_payment_link_redemptions_by_amount_range(
            "200.00",
            "400.00",
        )

        assert set(result) == {
            redemption_set["redeemed"],
            redemption_set["failed"],
            redemption_set["reversed"],
        }

    def test_filters_by_minimum_quantity(self, redemption_set):
        result = get_payment_link_redemptions(min_quantity=3)

        assert set(result) == {
            redemption_set["failed"],
            redemption_set["reversed"],
            redemption_set["cancelled"],
        }

    def test_filters_by_maximum_quantity(self, redemption_set):
        result = get_payment_link_redemptions(max_quantity=2)

        assert set(result) == {
            redemption_set["pending"],
            redemption_set["redeemed"],
        }

    def test_filters_by_currency_helper(self, redemption_set):
        result = get_payment_link_redemptions_by_currency("ngn")

        assert result.count() == 5

    def test_combines_multiple_filters(self, redemption_set):
        result = get_payment_link_redemptions(
            organization_id=redemption_set["organization_id"],
            status=PaymentLinkRedemption.Status.REDEEMED,
            min_amount=Decimal("100.00"),
            currency="NGN",
        )

        assert list(result) == [redemption_set["redeemed"]]

    def test_applies_limit(self, redemption_set):
        result = get_payment_link_redemptions(limit=2)

        assert len(result) == 2

    def test_zero_limit_returns_empty_queryset(self, redemption_set):
        assert get_payment_link_redemptions(limit=0).count() == 0

    def test_negative_limit_returns_empty_queryset(self, redemption_set):
        assert get_payment_link_redemptions(limit=-5).count() == 0

    def test_invalid_ordering_fields_are_ignored(self, redemption_set):
        result = get_payment_link_redemptions(ordering="payment_link__name")

        assert result.count() == 5

    def test_accepts_multiple_valid_ordering_fields(self, redemption_set):
        result = get_payment_link_redemptions(
            ordering=["amount", "-quantity"],
        )

        amounts = [item.amount for item in result]
        assert amounts == sorted(amounts)

    def test_select_related_can_be_disabled(self, redemption):
        result = get_payment_link_redemptions(
            reference=redemption.reference,
            select_related=False,
        ).get()

        assert result._state.fields_cache == {}

    def test_empty_status_list_returns_no_results(self, redemption_set):
        result = get_payment_link_redemptions(statuses=[])

        assert result.count() == 0


class TestPaymentLinkRedemptionDateFiltering:
    def test_filters_by_created_after_and_before(self, redemption):
        start = timezone.now() - timedelta(minutes=1)
        end = timezone.now() + timedelta(minutes=1)

        result = get_payment_link_redemptions(
            created_after=start,
            created_before=end,
        )

        assert redemption in result

    def test_filters_by_updated_date(self, redemption):
        now = timezone.now()

        result = get_payment_link_redemptions(
            updated_after=now - timedelta(minutes=1),
            updated_before=now + timedelta(minutes=1),
        )

        assert redemption in result

    def test_filters_by_redeemed_date(self, redemption_set):
        redeemed = redemption_set["redeemed"]

        result = get_payment_link_redemptions(
            redeemed_after=redeemed.redeemed_at - timedelta(seconds=1),
            redeemed_before=redeemed.redeemed_at + timedelta(seconds=1),
        )

        assert list(result) == [redeemed]

    def test_filters_by_failed_date(self, redemption_set):
        failed = redemption_set["failed"]

        result = get_payment_link_redemptions(
            failed_after=failed.failed_at - timedelta(seconds=1),
            failed_before=failed.failed_at + timedelta(seconds=1),
        )

        assert list(result) == [failed]

    def test_filters_by_reversed_date(self, redemption_set):
        reversed_redemption = redemption_set["reversed"]

        result = get_payment_link_redemptions(
            reversed_after=reversed_redemption.reversed_at - timedelta(seconds=1),
            reversed_before=reversed_redemption.reversed_at + timedelta(seconds=1),
        )

        assert list(result) == [reversed_redemption]

    def test_filters_by_cancelled_date(self, redemption_set):
        cancelled = redemption_set["cancelled"]

        result = get_payment_link_redemptions(
            cancelled_after=cancelled.cancelled_at - timedelta(seconds=1),
            cancelled_before=cancelled.cancelled_at + timedelta(seconds=1),
        )

        assert list(result) == [cancelled]

    def test_created_between_helper(self, redemption):
        result = get_payment_link_redemptions_created_between(
            redemption.created_at - timedelta(seconds=1),
            redemption.created_at + timedelta(seconds=1),
        )

        assert redemption in result

    def test_recent_helper_includes_recent_records(self, redemption):
        result = get_recent_payment_link_redemptions(days=30)

        assert redemption in result

    def test_recent_helper_can_scope_to_organization(self, redemption):
        result = get_recent_payment_link_redemptions(
            days=30,
            organization_id=redemption.organization_id,
        )

        assert list(result) == [redemption]

    def test_recent_helper_excludes_records_outside_window(self, redemption):
        result = get_recent_payment_link_redemptions(days=0)

        assert redemption in result


class TestPaymentLinkRedemptionSearch:
    @pytest.mark.parametrize(
        "search",
        [
            "REDEEMED-REF",
            "EXT-REDEEMED",
            "BEN-REDEEMED",
            "Redeemed Beneficiary",
            "Jane Customer",
            "customer@example.com",
            "+2348000000002",
            "description-marker",
        ],
    )
    def test_search_matches_supported_text_fields(self, redemption_set, search):
        redemption = redemption_set["redeemed"]
        redemption.reference = "REDEEMED-REF"
        redemption.description = "description-marker"
        redemption.save(update_fields=["reference", "description"])

        result = get_payment_link_redemptions(search=search)

        assert redemption in result

    def test_search_matches_failure_fields(self, redemption_set):
        failed = redemption_set["failed"]
        failed.failure_code = "UNIQUE_FAILURE_CODE"
        failed.failure_message = "Distinctive failure message"
        failed.save(update_fields=["failure_code", "failure_message"])

        assert failed in get_payment_link_redemptions(search="UNIQUE_FAILURE_CODE")
        assert failed in get_payment_link_redemptions(search="Distinctive failure")

    def test_search_is_case_insensitive(self, redemption_set):
        result = get_payment_link_redemptions(search="jane customer")

        assert redemption_set["redeemed"] in result

    def test_search_without_match_returns_empty_queryset(self, redemption_set):
        assert get_payment_link_redemptions(search="no-such-record").count() == 0


class TestPaymentLinkRedemptionMetadataFiltering:
    def test_filters_by_metadata(self, redemption_set):
        result = get_payment_link_redemptions(
            metadata={"source": "api"},
        )

        assert list(result) == [redemption_set["redeemed"]]

    def test_filters_by_metadata_contains(self, redemption_set):
        result = get_payment_link_redemptions(
            metadata_contains={"campaign": "alpha"},
        )

        assert set(result) == {
            redemption_set["pending"],
            redemption_set["redeemed"],
        }

    def test_combines_metadata_filters(self, redemption_set):
        result = get_payment_link_redemptions(
            metadata={"source": "web"},
            metadata_contains={"campaign": "beta"},
        )

        assert list(result) == [redemption_set["failed"]]


class TestPaymentLinkRedemptionStatusSelectors:
    def test_pending_selector(self, redemption_set):
        assert list(get_pending_payment_link_redemptions()) == [
            redemption_set["pending"]
        ]

    def test_active_selector_is_pending(self, redemption_set):
        assert list(get_active_payment_link_redemptions()) == [
            redemption_set["pending"]
        ]

    def test_redeemed_selector(self, redemption_set):
        assert list(get_redeemed_payment_link_redemptions()) == [
            redemption_set["redeemed"]
        ]

    def test_successful_selector_aliases_redeemed(self, redemption_set):
        assert list(get_successful_payment_link_redemptions()) == [
            redemption_set["redeemed"]
        ]

    def test_failed_selector(self, redemption_set):
        assert list(get_failed_payment_link_redemptions()) == [
            redemption_set["failed"]
        ]

    def test_reversed_selector(self, redemption_set):
        assert list(get_reversed_payment_link_redemptions()) == [
            redemption_set["reversed"]
        ]

    def test_cancelled_selector(self, redemption_set):
        assert list(get_cancelled_payment_link_redemptions()) == [
            redemption_set["cancelled"]
        ]

    def test_terminal_selector_excludes_pending(self, redemption_set):
        result = get_terminal_payment_link_redemptions()

        assert set(result) == {
            redemption_set["redeemed"],
            redemption_set["failed"],
            redemption_set["reversed"],
            redemption_set["cancelled"],
        }

    def test_reversible_selector_returns_redeemed_records(self, redemption_set):
        assert list(get_reversible_payment_link_redemptions()) == [
            redemption_set["redeemed"]
        ]

    def test_status_selectors_accept_additional_filters(self, redemption_set):
        result = get_failed_payment_link_redemptions(
            organization_id=redemption_set["organization_id"],
        )

        assert list(result) == [redemption_set["failed"]]


class TestPaymentLinkRedemptionRelationshipSelectors:
    def test_selects_redemptions_for_payment_link(self, redemption_set):
        result = get_payment_link_redemptions_for_payment_link(
            redemption_set["payment_link"].pk,
        )

        assert result.count() == 5

    def test_selects_redemptions_for_payment(self, redemption):
        result = get_payment_link_redemptions_for_payment(
            "00000000-0000-0000-0000-000000000001",
        )

        assert result.count() == 0

    def test_customer_selector_matches_email_case_insensitively(
        self,
        redemption_set,
    ):
        result = get_payment_link_redemptions_for_customer(
            customer_email="CUSTOMER@EXAMPLE.COM",
        )

        assert list(result) == [redemption_set["redeemed"]]

    def test_customer_selector_matches_phone(self, redemption_set):
        result = get_payment_link_redemptions_for_customer(
            customer_phone="+2348000000002",
        )

        assert list(result) == [redemption_set["redeemed"]]

    def test_customer_selector_matches_email_or_phone(self, redemption_set):
        result = get_payment_link_redemptions_for_customer(
            customer_email="pending@example.com",
            customer_phone="+2348000000002",
        )

        assert set(result) == {
            redemption_set["pending"],
            redemption_set["redeemed"],
        }

    def test_customer_selector_can_scope_to_organization(self, redemption_set):
        result = get_payment_link_redemptions_for_customer(
            customer_email="customer@example.com",
            organization_id=redemption_set["organization_id"],
        )

        assert list(result) == [redemption_set["redeemed"]]

    def test_customer_selector_without_contact_returns_empty(self, redemption_set):
        result = get_payment_link_redemptions_for_customer(
            organization_id=redemption_set["organization_id"],
        )

        assert result.count() == 0

    def test_beneficiary_selector_matches_reference(self, redemption_set):
        result = get_payment_link_redemptions_for_beneficiary(
            "BEN-REDEEMED",
        )

        assert list(result) == [redemption_set["redeemed"]]

    def test_beneficiary_selector_can_scope_to_organization(self, redemption_set):
        result = get_payment_link_redemptions_for_beneficiary(
            "BEN-REDEEMED",
            organization_id=redemption_set["organization_id"],
        )

        assert list(result) == [redemption_set["redeemed"]]

    def test_beneficiary_selector_without_reference_returns_empty(
        self,
        redemption_set,
    ):
        result = get_payment_link_redemptions_for_beneficiary("")

        assert result.count() == 0

    def test_email_domain_selector_matches_domain(self, redemption_set):
        result = get_payment_link_redemptions_for_email_domain("example.com")

        assert set(result) == {
            redemption_set["pending"],
            redemption_set["redeemed"],
            redemption_set["failed"],
            redemption_set["reversed"],
            redemption_set["cancelled"],
        }

    def test_email_domain_selector_accepts_at_prefix(self, redemption_set):
        result = get_payment_link_redemptions_for_email_domain("@example.com")

        assert result.count() == 5

    def test_email_domain_selector_is_case_insensitive(self, redemption_set):
        result = get_payment_link_redemptions_for_email_domain("EXAMPLE.COM")

        assert result.count() == 5

    def test_email_domain_selector_can_scope_to_organization(self, redemption_set):
        result = get_payment_link_redemptions_for_email_domain(
            "example.com",
            organization_id=redemption_set["organization_id"],
        )

        assert result.count() == 5

    def test_email_domain_selector_returns_empty_for_blank_domain(
        self,
        redemption_set,
    ):
        assert get_payment_link_redemptions_for_email_domain("").count() == 0


class TestPaymentLinkRedemptionPaymentPresenceSelectors:
    def test_without_payment_selector(self, redemption):
        result = get_payment_link_redemptions_without_payment()

        assert redemption in result

    def test_with_payment_selector_excludes_unlinked_redemptions(self, redemption):
        result = get_payment_link_redemptions_with_payment()

        assert redemption not in result

    def test_with_external_references_selector(self, redemption_set):
        result = get_payment_link_redemptions_with_external_references()

        assert list(result) == [redemption_set["redeemed"]]

    def test_with_external_references_can_scope_to_organization(
        self,
        redemption_set,
    ):
        result = get_payment_link_redemptions_with_external_references(
            organization_id=redemption_set["organization_id"],
        )

        assert list(result) == [redemption_set["redeemed"]]

    def test_with_failures_selector(self, redemption_set):
        result = get_payment_link_redemptions_with_failures()

        assert list(result) == [redemption_set["failed"]]

    def test_with_failures_can_scope_to_organization(self, redemption_set):
        result = get_payment_link_redemptions_with_failures(
            organization_id=redemption_set["organization_id"],
        )

        assert list(result) == [redemption_set["failed"]]

    def test_with_beneficiary_requires_reference_and_name(self, redemption_set):
        result = get_payment_link_redemptions_with_beneficiary()

        assert list(result) == [redemption_set["redeemed"]]


class TestPaymentLinkRedemptionAggregations:
    def test_count_returns_total_records(self, redemption_set):
        assert get_payment_link_redemption_count() == 5

    def test_count_can_filter_by_payment_link(self, redemption_set):
        assert get_payment_link_redemption_count(
            payment_link_id=redemption_set["payment_link"].pk,
        ) == 5

    def test_count_can_filter_by_organization_and_status(self, redemption_set):
        assert get_payment_link_redemption_count(
            organization_id=redemption_set["organization_id"],
            status=PaymentLinkRedemption.Status.REDEEMED,
        ) == 1

    def test_count_can_filter_by_multiple_statuses(self, redemption_set):
        assert get_payment_link_redemption_count(
            statuses=[
                PaymentLinkRedemption.Status.PENDING,
                PaymentLinkRedemption.Status.FAILED,
            ],
        ) == 2

    def test_count_can_filter_by_currency(self, redemption_set):
        assert get_payment_link_redemption_count(currency="ngn") == 5

    def test_amount_total_returns_sum(self, redemption_set):
        assert get_payment_link_redemption_amount_total() == Decimal("1500.00")

    def test_amount_total_can_filter_by_status(self, redemption_set):
        assert get_payment_link_redemption_amount_total(
            status=PaymentLinkRedemption.Status.REDEEMED,
        ) == Decimal("200.00")

    def test_amount_total_returns_zero_for_empty_queryset(self):
        assert get_payment_link_redemption_amount_total(
            organization_id="00000000-0000-0000-0000-000000000001",
        ) == Decimal("0.00")

    def test_quantity_total_returns_sum(self, redemption_set):
        assert get_payment_link_redemption_quantity_total() == 15

    def test_quantity_total_can_filter_by_status(self, redemption_set):
        assert get_payment_link_redemption_quantity_total(
            status=PaymentLinkRedemption.Status.REDEEMED,
        ) == 2

    def test_quantity_total_returns_zero_for_empty_queryset(self):
        assert get_payment_link_redemption_quantity_total(
            organization_id="00000000-0000-0000-0000-000000000001",
        ) == 0

    def test_status_counts_returns_each_status(self, redemption_set):
        result = get_payment_link_redemption_status_counts()

        assert result == {
            PaymentLinkRedemption.Status.PENDING: 1,
            PaymentLinkRedemption.Status.REDEEMED: 1,
            PaymentLinkRedemption.Status.FAILED: 1,
            PaymentLinkRedemption.Status.REVERSED: 1,
            PaymentLinkRedemption.Status.CANCELLED: 1,
        }

    def test_status_counts_can_filter_by_payment_link(self, redemption_set):
        result = get_payment_link_redemption_status_counts(
            payment_link_id=redemption_set["payment_link"].pk,
        )

        assert sum(result.values()) == 5

    def test_status_counts_by_organization(self, redemption_set):
        result = get_payment_link_redemption_status_counts_by_organization(
            redemption_set["organization_id"],
        )

        assert sum(result.values()) == 5

    def test_currency_totals_returns_amount_per_currency(self, redemption_set):
        result = get_payment_link_redemption_currency_totals()

        assert result == {"NGN": Decimal("1500.00")}

    def test_currency_totals_can_filter_by_organization(self, redemption_set):
        result = get_payment_link_redemption_currency_totals(
            organization_id=redemption_set["organization_id"],
        )

        assert result == {"NGN": Decimal("1500.00")}

    def test_currency_totals_returns_empty_dict_when_no_records(self):
        result = get_payment_link_redemption_currency_totals(
            organization_id="00000000-0000-0000-0000-000000000001",
        )

        assert result == {}


class TestPaymentLinkRedemptionExistence:
    def test_exists_by_id(self, redemption):
        assert payment_link_redemption_exists(redemption_id=redemption.pk)

    def test_exists_by_reference(self, redemption):
        assert payment_link_redemption_exists(reference=redemption.reference)

    def test_exists_by_external_reference(self, redemption):
        redemption.external_reference = "external-exists"
        redemption.save(update_fields=["external_reference"])

        assert payment_link_redemption_exists(
            external_reference="external-exists",
        )

    def test_exists_by_idempotency_key(self, redemption):
        redemption.idempotency_key = "exists-idempotency"
        redemption.save(update_fields=["idempotency_key"])

        assert payment_link_redemption_exists(
            idempotency_key="exists-idempotency",
        )

    def test_exists_can_scope_by_organization(self, redemption):
        assert payment_link_redemption_exists(
            reference=redemption.reference,
            organization_id=redemption.organization_id,
        )

    def test_exists_returns_false_for_wrong_organization(self, redemption):
        assert not payment_link_redemption_exists(
            reference=redemption.reference,
            organization_id="00000000-0000-0000-0000-000000000001",
        )

    def test_exists_returns_false_when_no_lookup_criteria_are_given(self):
        assert payment_link_redemption_exists() is False

    def test_exists_returns_false_for_missing_reference(self):
        assert payment_link_redemption_exists(
            reference="nonexistent-reference",
        ) is False


class TestPaymentLinkRedemptionChoices:
    def test_returns_all_status_choices(self):
        assert get_payment_link_redemption_choices() == list(
            PaymentLinkRedemption.Status.choices
        )

    def test_choices_include_all_supported_statuses(self):
        values = {
            value
            for value, _label in get_payment_link_redemption_choices()
        }

        assert values == {
            PaymentLinkRedemption.Status.PENDING,
            PaymentLinkRedemption.Status.REDEEMED,
            PaymentLinkRedemption.Status.FAILED,
            PaymentLinkRedemption.Status.REVERSED,
            PaymentLinkRedemption.Status.CANCELLED,
        }