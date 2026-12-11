from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from core.finance.payment_providers.models.provider_pricing.payment_provider_commission import (
    PaymentProviderCommission,
)
from core.finance.payment_providers.selectors.provider_pricing.payment_provider_commission_selector import (
    filter_payment_provider_commissions,
    get_active_payment_provider_commissions,
    get_combined_payment_provider_commissions,
    get_current_payment_provider_commissions,
    get_expired_payment_provider_commissions,
    get_fixed_payment_provider_commissions,
    get_inactive_payment_provider_commissions,
    get_payment_provider_commission_by_code,
    get_payment_provider_commission_by_id,
    get_payment_provider_commission_calculation_statistics,
    get_payment_provider_commission_choices,
    get_payment_provider_commission_codes,
    get_payment_provider_commission_count,
    get_payment_provider_commission_currency_statistics,
    get_payment_provider_commission_direction_statistics,
    get_payment_provider_commission_ids,
    get_payment_provider_commission_names,
    get_payment_provider_commission_or_none,
    get_payment_provider_commission_queryset,
    get_payment_provider_commission_statistics,
    get_payment_provider_commission_type_statistics,
    get_payment_provider_commissions,
    get_payment_provider_commissions_by_application_type,
    get_payment_provider_commissions_by_codes,
    get_payment_provider_commissions_by_country,
    get_payment_provider_commissions_by_currency,
    get_payment_provider_commissions_by_direction,
    get_payment_provider_commissions_by_fixed_amount_range,
    get_payment_provider_commissions_by_identifiers,
    get_payment_provider_commissions_by_names,
    get_payment_provider_commissions_by_payment_method,
    get_payment_provider_commissions_by_percentage_range,
    get_payment_provider_commissions_by_transaction_amount,
    get_payment_provider_commissions_by_type,
    get_payment_provider_commissions_by_provider,
    get_payment_provider_commissions_created_in_period,
    get_payment_provider_commissions_effective_at,
    get_payment_provider_commissions_for_application,
    get_payment_provider_commissions_for_export,
    get_payment_provider_commissions_for_management,
    get_payment_provider_commissions_modified_since,
    get_payment_provider_commissions_with_metadata,
    get_payment_provider_commissions_without_metadata,
    get_percentage_payment_provider_commissions,
    get_payment_provider_commissions_by_calculation_type,
    get_payment_provider_commissions_scheduled,
    get_payment_provider_commissions_by_transaction_amount,
    get_scheduled_payment_provider_commissions,
    get_payment_provider_commissions_effective_at,
    get_payment_provider_commissions_with_metadata,
    get_payment_provider_commissions_without_metadata,
    get_payment_provider_commissions_by_fixed_amount_range,
    get_payment_provider_commissions_by_percentage_range,
    get_payment_provider_commissions_by_identifiers,
    get_payment_provider_commissions_by_codes,
    get_payment_provider_commissions_by_names,
    get_payment_provider_commissions_for_application,
    get_payment_provider_commissions_for_management,
    get_payment_provider_commissions_for_export,
    search_payment_provider_commissions,
    payment_provider_commission_exists_by_code,
    payment_provider_commission_exists_by_id,
    payment_provider_commission_exists_by_identifier,
    payment_provider_commission_exists_by_name,
)
from core.finance.payment_providers.tests.factories.payment_provider_commission_factory import (
    PaymentProviderCommissionFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)


pytestmark = pytest.mark.django_db


def create_commission(**kwargs):
    return PaymentProviderCommissionFactory.create(**kwargs)


def create_percentage_commission(**kwargs):
    defaults = {
        "calculation_type": PaymentProviderCommission.CalculationType.PERCENTAGE,
        "fixed_amount": Decimal("0"),
        "percentage": Decimal("2.500000"),
        "currency": "",
    }
    defaults.update(kwargs)
    return create_commission(**defaults)


def create_combined_commission(**kwargs):
    defaults = {
        "calculation_type": (
            PaymentProviderCommission.CalculationType.FIXED_AND_PERCENTAGE
        ),
        "fixed_amount": Decimal("50.0000"),
        "percentage": Decimal("1.500000"),
        "currency": "NGN",
    }
    defaults.update(kwargs)
    return create_commission(**defaults)


class TestPaymentProviderCommissionQueryset:
    def test_returns_all_commissions(self):
        commissions = [create_commission() for _ in range(3)]

        queryset = get_payment_provider_commission_queryset()

        assert queryset.count() == len(commissions)
        assert set(queryset) == set(commissions)

    def test_selects_related_provider_by_default(self):
        commission = create_commission()

        queryset = get_payment_provider_commission_queryset()

        with pytest.raises(AssertionError):
            with pytest.assert_num_queries(0):
                list(queryset.filter(pk=commission.pk))

        with pytest.assert_num_queries(0):
            list(queryset.filter(pk=commission.pk).values_list("provider_id", flat=True))

    def test_can_disable_optimization(self):
        queryset = get_payment_provider_commission_queryset(optimize=False)

        assert queryset.query.select_related is False

    def test_preserves_model_ordering(self):
        provider = PaymentProviderFactory.create()
        first = create_commission(provider=provider, name="Alpha")
        second = create_commission(provider=provider, name="Zulu")

        results = list(
            get_payment_provider_commissions(provider_id=provider.pk)
        )

        assert results.index(first) < results.index(second)


class TestPaymentProviderCommissionLookups:
    def test_get_by_id_returns_matching_commission(self):
        commission = create_commission()

        assert get_payment_provider_commission_by_id(commission.pk) == commission

    @pytest.mark.parametrize("invalid_id", [None, "", "not-a-uuid", object()])
    def test_get_by_id_returns_none_for_invalid_identifier(self, invalid_id):
        assert get_payment_provider_commission_by_id(invalid_id) is None

    def test_get_by_code_is_scoped_to_provider(self):
        provider = PaymentProviderFactory.create()
        other_provider = PaymentProviderFactory.create()
        commission = create_commission(provider=provider, code="transfer-fee")
        create_commission(provider=other_provider, code="transfer-fee")

        assert (
            get_payment_provider_commission_by_code(
                provider.pk,
                " TRANSFER-FEE ",
            )
            == commission
        )

    def test_get_by_code_returns_none_for_invalid_arguments(self):
        commission = create_commission()

        assert get_payment_provider_commission_by_code(
            commission.provider_id,
            None,
        ) is None
        assert get_payment_provider_commission_by_code(
            commission.provider_id,
            " ",
        ) is None
        assert get_payment_provider_commission_by_code(
            None,
            commission.code,
        ) is None

    def test_get_or_none_supports_primary_key_lookup(self):
        commission = create_commission()

        assert get_payment_provider_commission_or_none(commission.pk) == commission
        assert (
            get_payment_provider_commission_or_none(
                commission.pk,
                lookup_field="pk",
            )
            == commission
        )

    def test_get_or_none_supports_provider_scoped_code_lookup(self):
        commission = create_commission()

        assert (
            get_payment_provider_commission_or_none(
                commission.code,
                lookup_field="code",
                provider_id=commission.provider_id,
            )
            == commission
        )

    def test_get_or_none_rejects_unsupported_lookup_field(self):
        commission = create_commission()

        assert (
            get_payment_provider_commission_or_none(
                commission.code,
                lookup_field="name",
                provider_id=commission.provider_id,
            )
            is None
        )


class TestPaymentProviderCommissionBasicFilters:
    def test_get_commissions_applies_all_supplied_filters(self):
        provider = PaymentProviderFactory.create()
        matching = create_commission(
            provider=provider,
            commission_type=PaymentProviderCommission.CommissionType.REFERRAL,
            direction=PaymentProviderCommission.Direction.CHARGED,
            calculation_type=PaymentProviderCommission.CalculationType.FIXED,
            application_type=PaymentProviderCommission.ApplicationType.DOMESTIC,
            currency="NGN",
            country_code="NG",
            payment_method_code="card",
            is_active=True,
        )
        create_commission(provider=provider)
        create_commission(
            provider=provider,
            commission_type=PaymentProviderCommission.CommissionType.REFERRAL,
            direction=PaymentProviderCommission.Direction.CHARGED,
            calculation_type=PaymentProviderCommission.CalculationType.FIXED,
            application_type=PaymentProviderCommission.ApplicationType.DOMESTIC,
            currency="USD",
            country_code="NG",
            payment_method_code="card",
            is_active=True,
        )

        results = get_payment_provider_commissions(
            provider_id=provider.pk,
            commission_type=PaymentProviderCommission.CommissionType.REFERRAL,
            direction=PaymentProviderCommission.Direction.CHARGED,
            calculation_type=PaymentProviderCommission.CalculationType.FIXED,
            application_type=PaymentProviderCommission.ApplicationType.DOMESTIC,
            currency=" ngn ",
            country_code=" ng ",
            payment_method_code=" CARD ",
            is_active=True,
        )

        assert list(results) == [matching]

    def test_invalid_choice_returns_empty_queryset(self):
        create_commission()

        assert not get_payment_provider_commissions(
            commission_type="INVALID"
        ).exists()
        assert not get_payment_provider_commissions(
            direction="INVALID"
        ).exists()
        assert not get_payment_provider_commissions(
            calculation_type="INVALID"
        ).exists()
        assert not get_payment_provider_commissions(
            application_type="INVALID"
        ).exists()

    @pytest.mark.parametrize(
        "field,value",
        [
            ("currency", ""),
            ("country_code", " "),
            ("payment_method_code", ""),
        ],
    )
    def test_blank_exact_match_filters_return_empty_queryset(self, field, value):
        create_commission()

        assert not get_payment_provider_commissions(
            **{field: value}
        ).exists()

    def test_active_and_inactive_shortcuts(self):
        provider = PaymentProviderFactory.create()
        active = create_commission(provider=provider, is_active=True)
        inactive = create_commission(provider=provider, is_active=False)

        assert list(
            get_active_payment_provider_commissions(provider_id=provider.pk)
        ) == [active]
        assert list(
            get_inactive_payment_provider_commissions(provider_id=provider.pk)
        ) == [inactive]

    def test_filter_by_provider(self):
        provider = PaymentProviderFactory.create()
        commission = create_commission(provider=provider)
        create_commission()

        assert list(
            get_payment_provider_commissions_by_provider(provider.pk)
        ) == [commission]
        assert not get_payment_provider_commissions_by_provider(None).exists()

    def test_filter_by_commission_type(self):
        referral = create_commission(
            commission_type=PaymentProviderCommission.CommissionType.REFERRAL
        )
        create_commission(
            commission_type=PaymentProviderCommission.CommissionType.TRANSACTION
        )

        assert list(
            get_payment_provider_commissions_by_type(
                PaymentProviderCommission.CommissionType.REFERRAL
            )
        ) == [referral]
        assert not get_payment_provider_commissions_by_type("INVALID").exists()

    def test_filter_by_direction(self):
        charged = create_commission(
            direction=PaymentProviderCommission.Direction.CHARGED
        )
        create_commission(direction=PaymentProviderCommission.Direction.EARNED)

        assert list(
            get_payment_provider_commissions_by_direction(
                PaymentProviderCommission.Direction.CHARGED
            )
        ) == [charged]
        assert not get_payment_provider_commissions_by_direction("INVALID").exists()

    def test_filter_by_calculation_type(self):
        percentage = create_percentage_commission()
        create_commission()

        assert list(
            get_payment_provider_commissions_by_calculation_type(
                PaymentProviderCommission.CalculationType.PERCENTAGE
            )
        ) == [percentage]
        assert not get_payment_provider_commissions_by_calculation_type(
            "INVALID"
        ).exists()

    def test_filter_by_application_type(self):
        domestic = create_commission(
            application_type=PaymentProviderCommission.ApplicationType.DOMESTIC
        )
        create_commission(
            application_type=PaymentProviderCommission.ApplicationType.INTERNATIONAL
        )

        assert list(
            get_payment_provider_commissions_by_application_type(
                PaymentProviderCommission.ApplicationType.DOMESTIC
            )
        ) == [domestic]
        assert not get_payment_provider_commissions_by_application_type(
            "INVALID"
        ).exists()

    def test_fixed_percentage_and_combined_shortcuts(self):
        fixed = create_commission()
        percentage = create_percentage_commission()
        combined = create_combined_commission()

        assert list(get_fixed_payment_provider_commissions()) == [fixed]
        assert list(get_percentage_payment_provider_commissions()) == [percentage]
        assert list(get_combined_payment_provider_commissions()) == [combined]

    def test_filter_by_currency_country_and_payment_method(self):
        commission = create_commission(
            currency="NGN",
            country_code="NG",
            payment_method_code="card",
        )
        create_commission(currency="USD", country_code="US")

        assert list(get_payment_provider_commissions_by_currency(" ngn ")) == [
            commission
        ]
        assert list(get_payment_provider_commissions_by_country(" ng ")) == [
            commission
        ]
        assert list(
            get_payment_provider_commissions_by_payment_method(" CARD ")
        ) == [commission]

        assert not get_payment_provider_commissions_by_currency(None).exists()
        assert not get_payment_provider_commissions_by_country("").exists()
        assert not get_payment_provider_commissions_by_payment_method(" ").exists()


class TestPaymentProviderCommissionEffectiveDates:
    def test_effective_at_includes_unbounded_and_in_range_commissions(self):
        timestamp = timezone.now()
        unbounded = create_commission(
            effective_from=None,
            effective_until=None,
        )
        starts_before = create_commission(
            effective_from=timestamp - timedelta(days=1),
            effective_until=timestamp + timedelta(days=1),
        )
        create_commission(
            effective_from=timestamp + timedelta(days=1),
            effective_until=None,
        )
        create_commission(
            effective_from=None,
            effective_until=timestamp - timedelta(seconds=1),
        )

        results = get_payment_provider_commissions_effective_at(timestamp)

        assert set(results) == {unbounded, starts_before}

    def test_effective_at_respects_provider_and_active_filters(self):
        provider = PaymentProviderFactory.create()
        active = create_commission(provider=provider, is_active=True)
        create_commission(provider=provider, is_active=False)
        create_commission(is_active=True)

        assert list(
            get_payment_provider_commissions_effective_at(
                provider_id=provider.pk,
                is_active=True,
            )
        ) == [active]

    def test_current_commissions_use_active_effective_records(self):
        current = create_commission(
            is_active=True,
            effective_from=timezone.now() - timedelta(hours=1),
            effective_until=timezone.now() + timedelta(hours=1),
        )
        create_commission(is_active=False)

        assert list(get_current_payment_provider_commissions()) == [current]

    def test_scheduled_commissions_are_active_and_start_in_future(self):
        timestamp = timezone.now()
        scheduled = create_commission(
            is_active=True,
            effective_from=timestamp + timedelta(days=1),
        )
        create_commission(
            is_active=True,
            effective_from=timestamp - timedelta(days=1),
        )
        create_commission(
            is_active=False,
            effective_from=timestamp + timedelta(days=1),
        )

        assert list(
            get_scheduled_payment_provider_commissions(timestamp=timestamp)
        ) == [scheduled]

    def test_expired_commissions_have_past_effective_end(self):
        timestamp = timezone.now()
        expired = create_commission(
            effective_until=timestamp - timedelta(seconds=1)
        )
        create_commission(
            effective_until=timestamp + timedelta(days=1)
        )
        create_commission(effective_until=None)

        assert list(
            get_expired_payment_provider_commissions(timestamp=timestamp)
        ) == [expired]


class TestPaymentProviderCommissionMetadata:
    def test_metadata_filters(self):
        populated = create_commission(metadata={"source": "contract"})
        empty = create_commission(metadata={})

        assert list(get_payment_provider_commissions_with_metadata()) == [
            populated
        ]
        assert list(get_payment_provider_commissions_without_metadata()) == [
            empty
        ]

    def test_metadata_filters_support_provider_and_active_state(self):
        provider = PaymentProviderFactory.create()
        matching = create_commission(
            provider=provider,
            metadata={"source": "contract"},
            is_active=True,
        )
        create_commission(
            provider=provider,
            metadata={},
            is_active=True,
        )
        create_commission(
            metadata={"source": "contract"},
            is_active=False,
        )

        assert list(
            get_payment_provider_commissions_with_metadata(
                provider_id=provider.pk,
                is_active=True,
            )
        ) == [matching]


class TestPaymentProviderCommissionSearchAndFilter:
    def test_search_matches_commission_fields(self):
        provider = PaymentProviderFactory.create()
        commission = create_commission(
            provider=provider,
            name="International Card Fee",
            description="Cross-border card processing",
            payment_method_code="international-card",
            country_code="GB",
            currency="GBP",
        )

        assert list(search_payment_provider_commissions("International")) == [
            commission
        ]
        assert list(search_payment_provider_commissions("cross-border")) == [
            commission
        ]
        assert list(search_payment_provider_commissions("international-card")) == [
            commission
        ]
        assert list(search_payment_provider_commissions("GBP")) == [commission]

    @pytest.mark.parametrize("term", [None, "", "   ", 123])
    def test_search_rejects_empty_or_invalid_terms(self, term):
        create_commission()

        assert not search_payment_provider_commissions(term).exists()

    def test_search_applies_additional_filters(self):
        matching = create_commission(
            name="Card processing fee",
            commission_type=PaymentProviderCommission.CommissionType.PROCESSING,
            is_active=True,
        )
        create_commission(
            name="Card referral fee",
            commission_type=PaymentProviderCommission.CommissionType.REFERRAL,
            is_active=True,
        )

        assert list(
            search_payment_provider_commissions(
                "Card",
                commission_type=PaymentProviderCommission.CommissionType.PROCESSING,
                is_active=True,
            )
        ) == [matching]

    def test_filter_supports_exact_and_partial_text_criteria(self):
        matching = create_commission(
            name="Domestic card processing",
            code="domestic-card",
            currency="NGN",
            country_code="NG",
            payment_method_code="card",
        )
        create_commission(name="International transfer")

        assert list(
            filter_payment_provider_commissions(
                name="card",
                code="DOMESTIC-CARD",
                currency="ngn",
                country_code="ng",
                payment_method_code="CARD",
            )
        ) == [matching]

    def test_filter_supports_numeric_ranges(self):
        low = create_commission(
            fixed_amount=Decimal("100.0000"),
            percentage=Decimal("0"),
            minimum_commission=Decimal("10.0000"),
            maximum_commission=Decimal("50.0000"),
            minimum_transaction_amount=Decimal("1000.0000"),
            maximum_transaction_amount=Decimal("5000.0000"),
        )
        create_commission(
            fixed_amount=Decimal("500.0000"),
            percentage=Decimal("0"),
        )

        assert list(
            filter_payment_provider_commissions(
                fixed_amount_min=Decimal("100"),
                fixed_amount_max=Decimal("200"),
                minimum_commission_min=Decimal("10"),
                maximum_commission_max=Decimal("50"),
                transaction_amount_min=Decimal("1000"),
                transaction_amount_max=Decimal("5000"),
            )
        ) == [low]

    def test_filter_rejects_invalid_choice_and_blank_exact_values(self):
        create_commission()

        assert not filter_payment_provider_commissions(
            commission_type="INVALID"
        ).exists()
        assert not filter_payment_provider_commissions(code=" ").exists()
        assert not filter_payment_provider_commissions(name=" ").exists()
        assert not filter_payment_provider_commissions(currency="").exists()

    @pytest.mark.parametrize(
        "kwargs",
        [
            {"fixed_amount_min": Decimal("-1")},
            {"fixed_amount_max": Decimal("-1")},
            {"percentage_min": Decimal("-1")},
            {"percentage_max": Decimal("101")},
            {
                "fixed_amount_min": Decimal("200"),
                "fixed_amount_max": Decimal("100"),
            },
            {
                "percentage_min": Decimal("5"),
                "percentage_max": Decimal("2"),
            },
            {
                "created_after": timezone.now(),
                "created_before": timezone.now() - timedelta(days=1),
            },
        ],
    )
    def test_filter_rejects_invalid_ranges(self, kwargs):
        create_commission()

        assert not filter_payment_provider_commissions(**kwargs).exists()

    def test_filter_supports_created_updated_and_effective_date_ranges(self):
        commission = create_commission(
            effective_from=timezone.now() - timedelta(days=2),
            effective_until=timezone.now() + timedelta(days=2),
        )
        now = timezone.now()

        results = filter_payment_provider_commissions(
            created_after=now - timedelta(days=1),
            created_before=now + timedelta(days=1),
            updated_after=now - timedelta(days=1),
            updated_before=now + timedelta(days=1),
            effective_from_after=now - timedelta(days=3),
            effective_from_before=now,
            effective_until_after=now,
            effective_until_before=now + timedelta(days=3),
        )

        assert list(results) == [commission]


class TestPaymentProviderCommissionDateAndAmountQueries:
    def test_created_in_period_uses_inclusive_bounds(self):
        commission = create_commission()
        start = commission.created_at - timedelta(seconds=1)
        end = commission.created_at + timedelta(seconds=1)

        assert list(
            get_payment_provider_commissions_created_in_period(start, end)
        ) == [commission]

    def test_created_in_period_rejects_invalid_bounds(self):
        create_commission()

        assert not get_payment_provider_commissions_created_in_period(
            None,
            timezone.now(),
        ).exists()
        assert not get_payment_provider_commissions_created_in_period(
            timezone.now(),
            timezone.now() - timedelta(days=1),
        ).exists()

    def test_modified_since_filters_by_timestamp(self):
        commission = create_commission()

        assert list(
            get_payment_provider_commissions_modified_since(
                commission.updated_at - timedelta(seconds=1)
            )
        ) == [commission]
        assert not get_payment_provider_commissions_modified_since(
            commission.updated_at + timedelta(days=1)
        ).exists()

    def test_fixed_amount_range_is_inclusive(self):
        matching = create_commission(fixed_amount=Decimal("100"))
        create_commission(fixed_amount=Decimal("300"))

        assert list(
            get_payment_provider_commissions_by_fixed_amount_range(
                Decimal("100"),
                Decimal("100"),
            )
        ) == [matching]

    def test_fixed_amount_range_rejects_invalid_bounds(self):
        create_commission()

        assert not get_payment_provider_commissions_by_fixed_amount_range(
            Decimal("-1"),
            None,
        ).exists()
        assert not get_payment_provider_commissions_by_fixed_amount_range(
            Decimal("200"),
            Decimal("100"),
        ).exists()

    def test_percentage_range_is_inclusive(self):
        matching = create_percentage_commission(
            percentage=Decimal("2.500000")
        )
        create_percentage_commission(percentage=Decimal("5.000000"))

        assert list(
            get_payment_provider_commissions_by_percentage_range(
                Decimal("2.5"),
                Decimal("2.5"),
            )
        ) == [matching]

    def test_percentage_range_rejects_invalid_bounds(self):
        create_percentage_commission()

        assert not get_payment_provider_commissions_by_percentage_range(
            Decimal("-1"),
            None,
        ).exists()
        assert not get_payment_provider_commissions_by_percentage_range(
            None,
            Decimal("101"),
        ).exists()

    def test_transaction_amount_matches_unbounded_and_in_range_records(self):
        unbounded = create_commission(
            minimum_transaction_amount=None,
            maximum_transaction_amount=None,
        )
        bounded = create_commission(
            minimum_transaction_amount=Decimal("100"),
            maximum_transaction_amount=Decimal("1000"),
        )
        create_commission(
            minimum_transaction_amount=Decimal("1001"),
            maximum_transaction_amount=Decimal("2000"),
        )

        results = get_payment_provider_commissions_by_transaction_amount(
            Decimal("500")
        )

        assert set(results) == {unbounded, bounded}

    def test_transaction_amount_rejects_invalid_amount(self):
        create_commission()

        assert not get_payment_provider_commissions_by_transaction_amount(
            None
        ).exists()
        assert not get_payment_provider_commissions_by_transaction_amount(
            Decimal("-1")
        ).exists()


class TestPaymentProviderCommissionValuesAndAggregates:
    def test_choices_codes_names_and_ids(self):
        provider = PaymentProviderFactory.create()
        active = create_commission(
            provider=provider,
            name="Active fee",
            code="active-fee",
            is_active=True,
        )
        create_commission(
            provider=provider,
            name="Inactive fee",
            code="inactive-fee",
            is_active=False,
        )

        assert get_payment_provider_commission_choices(
            provider_id=provider.pk
        ) == [(active.pk, "Active fee")]
        assert get_payment_provider_commission_codes(
            provider_id=provider.pk
        ) == ["active-fee"]
        assert get_payment_provider_commission_names(
            provider_id=provider.pk
        ) == ["Active fee"]
        assert get_payment_provider_commission_ids(
            provider_id=provider.pk
        ) == [active.pk]
        assert get_payment_provider_commission_ids(
            commission_type="INVALID"
        ) == []

    def test_count_applies_filters(self):
        provider = PaymentProviderFactory.create()
        create_commission(provider=provider, is_active=True)
        create_commission(provider=provider, is_active=True)
        create_commission(provider=provider, is_active=False)
        create_commission(is_active=True)

        assert get_payment_provider_commission_count(
            provider_id=provider.pk,
            is_active=True,
        ) == 2
        assert get_payment_provider_commission_count(
            provider_id=provider.pk
        ) == 3

    def test_statistics_exclude_inactive_by_default(self):
        provider = PaymentProviderFactory.create()
        create_commission(
            provider=provider,
            commission_type=PaymentProviderCommission.CommissionType.TRANSACTION,
            direction=PaymentProviderCommission.Direction.EARNED,
        )
        create_percentage_commission(
            provider=provider,
            commission_type=PaymentProviderCommission.CommissionType.REFERRAL,
            direction=PaymentProviderCommission.Direction.CHARGED,
        )
        create_commission(provider=provider, is_active=False)

        statistics = get_payment_provider_commission_statistics(
            provider_id=provider.pk
        )

        assert statistics["total"] == 2
        assert statistics["active"] == 2
        assert statistics["inactive"] == 0
        assert statistics["transaction"] == 1
        assert statistics["referral"] == 1
        assert statistics["earned"] == 1
        assert statistics["charged"] == 1
        assert statistics["fixed"] == 1
        assert statistics["percentage"] == 1

    def test_statistics_can_include_inactive_records(self):
        provider = PaymentProviderFactory.create()
        create_commission(provider=provider, is_active=True)
        create_commission(provider=provider, is_active=False)

        statistics = get_payment_provider_commission_statistics(
            provider_id=provider.pk,
            include_inactive=True,
        )

        assert statistics["total"] == 2
        assert statistics["active"] == 1
        assert statistics["inactive"] == 1

    def test_grouped_statistics_return_expected_counts(self):
        provider = PaymentProviderFactory.create()
        create_commission(
            provider=provider,
            commission_type=PaymentProviderCommission.CommissionType.TRANSACTION,
            direction=PaymentProviderCommission.Direction.EARNED,
        )
        create_commission(
            provider=provider,
            commission_type=PaymentProviderCommission.CommissionType.TRANSACTION,
            direction=PaymentProviderCommission.Direction.CHARGED,
        )
        create_percentage_commission(
            provider=provider,
            commission_type=PaymentProviderCommission.CommissionType.REFERRAL,
            direction=PaymentProviderCommission.Direction.EARNED,
        )

        type_counts = {
            row["commission_type"]: row["commission_count"]
            for row in get_payment_provider_commission_type_statistics(
                provider_id=provider.pk
            )
        }
        direction_counts = {
            row["direction"]: row["commission_count"]
            for row in get_payment_provider_commission_direction_statistics(
                provider_id=provider.pk
            )
        }
        calculation_counts = {
            row["calculation_type"]: row["commission_count"]
            for row in get_payment_provider_commission_calculation_statistics(
                provider_id=provider.pk
            )
        }

        assert type_counts[
            PaymentProviderCommission.CommissionType.TRANSACTION
        ] == 2
        assert type_counts[
            PaymentProviderCommission.CommissionType.REFERRAL
        ] == 1
        assert direction_counts[
            PaymentProviderCommission.Direction.EARNED
        ] == 2
        assert direction_counts[
            PaymentProviderCommission.Direction.CHARGED
        ] == 1
        assert calculation_counts[
            PaymentProviderCommission.CalculationType.FIXED
        ] == 2
        assert calculation_counts[
            PaymentProviderCommission.CalculationType.PERCENTAGE
        ] == 1

    def test_currency_statistics_exclude_blank_currency(self):
        provider = PaymentProviderFactory.create()
        create_commission(provider=provider, currency="NGN")
        create_commission(provider=provider, currency="NGN")
        create_percentage_commission(provider=provider, currency="")

        statistics = list(
            get_payment_provider_commission_currency_statistics(
                provider_id=provider.pk
            )
        )

        assert statistics == [
            {"currency": "NGN", "commission_count": 2}
        ]


class TestPaymentProviderCommissionExistence:
    def test_exists_by_id(self):
        commission = create_commission()

        assert payment_provider_commission_exists_by_id(commission.pk) is True
        assert payment_provider_commission_exists_by_id(None) is False
        assert payment_provider_commission_exists_by_id("invalid") is False

    def test_exists_by_code_is_provider_scoped(self):
        commission = create_commission()

        assert payment_provider_commission_exists_by_code(
            commission.provider_id,
            commission.code.upper(),
        )
        assert not payment_provider_commission_exists_by_code(
            None,
            commission.code,
        )
        assert not payment_provider_commission_exists_by_code(
            commission.provider_id,
            " ",
        )

    def test_exists_by_name_is_provider_scoped(self):
        commission = create_commission(name="Transaction fee")

        assert payment_provider_commission_exists_by_name(
            commission.provider_id,
            "TRANSACTION FEE",
        )
        assert not payment_provider_commission_exists_by_name(
            commission.provider_id,
            "",
        )

    def test_exists_by_identifier_accepts_either_identifier(self):
        commission = create_commission()

        assert payment_provider_commission_exists_by_identifier(
            commission_id=commission.pk
        )
        assert payment_provider_commission_exists_by_identifier(
            provider_id=commission.provider_id,
            code=commission.code,
        )
        assert payment_provider_commission_exists_by_identifier(
            commission_id=commission.pk,
            provider_id=commission.provider_id,
            code="not-the-code",
        )
        assert not payment_provider_commission_exists_by_identifier()


class TestPaymentProviderCommissionCollections:
    def test_get_by_identifiers(self):
        first = create_commission()
        second = create_commission()
        create_commission()

        results = get_payment_provider_commissions_by_identifiers(
            [first.pk, second.pk]
        )

        assert set(results) == {first, second}

    def test_get_by_identifiers_rejects_invalid_collections(self):
        create_commission()

        assert not get_payment_provider_commissions_by_identifiers(
            "not-a-list"
        ).exists()
        assert not get_payment_provider_commissions_by_identifiers([]).exists()
        assert not get_payment_provider_commissions_by_identifiers(
            None
        ).exists()

    def test_get_by_codes_requires_provider_and_matches_case_insensitively(self):
        provider = PaymentProviderFactory.create()
        first = create_commission(provider=provider, code="first-fee")
        second = create_commission(provider=provider, code="second-fee")
        create_commission(code="first-fee")

        results = get_payment_provider_commissions_by_codes(
            {"FIRST-FEE", "second-fee"},
            provider_id=provider.pk,
        )

        assert set(results) == {first, second}
        assert not get_payment_provider_commissions_by_codes(
            ["first-fee"],
            provider_id=None,
        ).exists()

    def test_get_by_names_matches_case_insensitively(self):
        first = create_commission(name="Transaction Fee")
        second = create_commission(name="Settlement Fee")
        create_commission(name="Other Fee")

        results = get_payment_provider_commissions_by_names(
            ["TRANSACTION FEE", "settlement fee"]
        )

        assert set(results) == {first, second}

    def test_collection_queries_can_exclude_inactive_records(self):
        provider = PaymentProviderFactory.create()
        active = create_commission(
            provider=provider,
            code="active-fee",
            name="Active fee",
            is_active=True,
        )
        create_commission(
            provider=provider,
            code="inactive-fee",
            name="Inactive fee",
            is_active=False,
        )

        assert list(
            get_payment_provider_commissions_by_codes(
                ["active-fee", "inactive-fee"],
                provider_id=provider.pk,
                include_inactive=False,
            )
        ) == [active]
        assert list(
            get_payment_provider_commissions_by_names(
                ["Active fee", "Inactive fee"],
                provider_id=provider.pk,
                include_inactive=False,
            )
        ) == [active]


class TestPaymentProviderCommissionApplicationQueries:
    def test_application_query_matches_general_and_specific_commissions(self):
        provider = PaymentProviderFactory.create()
        general = create_commission(
            provider=provider,
            currency="NGN",
            application_type=PaymentProviderCommission.ApplicationType.ALL,
        )
        domestic = create_commission(
            provider=provider,
            currency="NGN",
            application_type=PaymentProviderCommission.ApplicationType.DOMESTIC,
            country_code="NG",
            payment_method_code="card",
        )
        create_commission(
            provider=provider,
            currency="USD",
        )

        results = get_payment_provider_commissions_for_application(
            provider_id=provider.pk,
            transaction_amount=Decimal("500"),
            currency="NGN",
            country_code="NG",
            payment_method_code="card",
            application_type=PaymentProviderCommission.ApplicationType.DOMESTIC,
        )

        assert set(results) == {general, domestic}

    def test_application_query_supports_percentage_commissions_without_currency(self):
        provider = PaymentProviderFactory.create()
        percentage = create_percentage_commission(
            provider=provider,
            currency="",
        )
        create_commission(provider=provider, currency="NGN")

        results = get_payment_provider_commissions_for_application(
            provider_id=provider.pk,
            transaction_amount=Decimal("500"),
            currency="NGN",
        )

        assert list(results) == [percentage]

    def test_application_query_respects_transaction_bounds(self):
        provider = PaymentProviderFactory.create()
        matching = create_commission(
            provider=provider,
            currency="NGN",
            minimum_transaction_amount=Decimal("100"),
            maximum_transaction_amount=Decimal("1000"),
        )
        create_commission(
            provider=provider,
            currency="NGN",
            minimum_transaction_amount=Decimal("1001"),
            maximum_transaction_amount=Decimal("2000"),
        )

        results = get_payment_provider_commissions_for_application(
            provider_id=provider.pk,
            transaction_amount=Decimal("500"),
            currency="NGN",
        )

        assert list(results) == [matching]

    def test_application_query_respects_country_and_payment_method_restrictions(self):
        provider = PaymentProviderFactory.create()
        matching = create_commission(
            provider=provider,
            currency="NGN",
            country_code="NG",
            payment_method_code="card",
        )
        create_commission(
            provider=provider,
            currency="NGN",
            country_code="US",
            payment_method_code="card",
        )
        create_commission(
            provider=provider,
            currency="NGN",
            country_code="NG",
            payment_method_code="bank-transfer",
        )

        results = get_payment_provider_commissions_for_application(
            provider_id=provider.pk,
            transaction_amount=Decimal("500"),
            currency="NGN",
            country_code="NG",
            payment_method_code="card",
        )

        assert list(results) == [matching]

    @pytest.mark.parametrize(
        "kwargs",
        [
            {
                "provider_id": None,
                "transaction_amount": Decimal("100"),
                "currency": "NGN",
            },
            {
                "provider_id": "provider",
                "transaction_amount": None,
                "currency": "NGN",
            },
            {
                "provider_id": "provider",
                "transaction_amount": Decimal("-1"),
                "currency": "NGN",
            },
            {
                "provider_id": "provider",
                "transaction_amount": Decimal("100"),
                "currency": "",
            },
            {
                "provider_id": "provider",
                "transaction_amount": Decimal("100"),
                "currency": "NGN",
                "application_type": "INVALID",
            },
            {
                "provider_id": "provider",
                "transaction_amount": Decimal("100"),
                "currency": "NGN",
                "direction": "INVALID",
            },
        ],
    )
    def test_application_query_rejects_invalid_arguments(self, kwargs):
        create_commission()

        assert not get_payment_provider_commissions_for_application(
            **kwargs
        ).exists()


class TestPaymentProviderCommissionManagementAndExport:
    def test_management_includes_inactive_by_default(self):
        provider = PaymentProviderFactory.create()
        active = create_commission(provider=provider, is_active=True)
        inactive = create_commission(provider=provider, is_active=False)

        results = get_payment_provider_commissions_for_management(
            provider_id=provider.pk
        )

        assert set(results) == {active, inactive}

    def test_management_can_exclude_inactive(self):
        active = create_commission(is_active=True)
        create_commission(is_active=False)

        assert list(
            get_payment_provider_commissions_for_management(
                include_inactive=False
            )
        ) == [active]

    def test_export_excludes_inactive_by_default(self):
        provider = PaymentProviderFactory.create()
        active = create_commission(provider=provider, is_active=True)
        create_commission(provider=provider, is_active=False)

        assert list(
            get_payment_provider_commissions_for_export(
                provider_id=provider.pk
            )
        ) == [active]

    def test_export_can_include_inactive(self):
        active = create_commission(is_active=True)
        inactive = create_commission(is_active=False)

        assert set(
            get_payment_provider_commissions_for_export(
                include_inactive=True
            )
        ) == {active, inactive}