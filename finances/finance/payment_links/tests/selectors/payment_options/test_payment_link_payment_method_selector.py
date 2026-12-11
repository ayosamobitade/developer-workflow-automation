from decimal import Decimal
from uuid import uuid4

import pytest
from django.core.exceptions import ObjectDoesNotExist

from core.finance.payment_links.models.payment_options.payment_link_payment_method import (
    PaymentLinkPaymentMethod,
)
from core.finance.payment_links.models.payment_options.payment_link_provider import (
    PaymentLinkProvider,
)
from core.finance.payment_links.selectors.payment_options.payment_link_payment_method_selector import (
    get_active_payment_link_payment_methods,
    get_available_payment_link_payment_methods,
    get_default_payment_link_payment_method,
    get_featured_payment_link_payment_methods,
    get_payment_link_payment_method_by_id,
    get_payment_link_payment_method_by_id_or_raise,
    get_payment_link_payment_method_choices,
    get_payment_link_payment_method_count,
    get_payment_link_payment_method_queryset,
    get_payment_link_payment_methods,
    get_payment_link_payment_methods_by_provider,
    get_payment_link_payment_methods_requiring_customer_action,
    get_recurring_payment_link_payment_methods,
    get_refundable_payment_link_payment_methods,
    payment_link_payment_method_exists,
)
from core.finance.payment_links.tests.factories.payment_link_factory import (
    PaymentLinkFactory,
)


pytestmark = pytest.mark.django_db


def create_provider(
    *,
    code=None,
    name=None,
    status=PaymentLinkProvider.Status.ACTIVE,
    environment=PaymentLinkProvider.Environment.BOTH,
    supported_payment_methods=None,
    supported_currencies=None,
    supported_countries=None,
):
    suffix = uuid4().hex[:8]
    return PaymentLinkProvider.objects.create(
        code=code or f"provider-{suffix}",
        name=name or f"Provider {suffix}",
        display_name=f"Provider Display {suffix}",
        provider_type=PaymentLinkProvider.ProviderType.PAYMENT_GATEWAY,
        status=status,
        environment=environment,
        supported_payment_methods=(
            supported_payment_methods
            if supported_payment_methods is not None
            else ["card", "bank-transfer", "wallet"]
        ),
        supported_currencies=(
            supported_currencies
            if supported_currencies is not None
            else ["NGN", "USD"]
        ),
        supported_countries=(
            supported_countries
            if supported_countries is not None
            else ["NG", "US"]
        ),
        capabilities={},
        configuration_schema={},
        metadata={},
    )


def create_payment_method(
    *,
    payment_link=None,
    provider=None,
    method_code=None,
    name=None,
    display_name=None,
    description="",
    status=PaymentLinkPaymentMethod.Status.ACTIVE,
    environment=PaymentLinkPaymentMethod.Environment.BOTH,
    is_default=False,
    is_featured=False,
    requires_customer_action=False,
    supports_refunds=False,
    supports_recurring=False,
    minimum_amount=None,
    maximum_amount=None,
    priority=100,
):
    payment_link = payment_link or PaymentLinkFactory()
    provider = provider or create_provider()
    suffix = uuid4().hex[:8]

    return PaymentLinkPaymentMethod.objects.create(
        payment_link=payment_link,
        provider=provider,
        method_code=method_code or f"method-{suffix}",
        name=name or f"Payment Method {suffix}",
        display_name=display_name or f"Display Method {suffix}",
        description=description,
        status=status,
        environment=environment,
        is_default=is_default,
        is_featured=is_featured,
        requires_customer_action=requires_customer_action,
        supports_refunds=supports_refunds,
        supports_recurring=supports_recurring,
        minimum_amount=minimum_amount,
        maximum_amount=maximum_amount,
        priority=priority,
    )


class TestGetPaymentLinkPaymentMethodQueryset:
    def test_returns_payment_method_queryset(self):
        payment_method = create_payment_method()

        queryset = get_payment_link_payment_method_queryset()

        assert payment_method in queryset
        assert queryset.model is PaymentLinkPaymentMethod

    def test_loads_payment_link_and_provider_relations(self):
        payment_method = create_payment_method()

        queryset = get_payment_link_payment_method_queryset().filter(
            pk=payment_method.pk,
        )

        with pytest.raises(AssertionError):
            with pytest.assert_num_queries(1):
                result = queryset.get()
                assert result.payment_link_id == payment_method.payment_link_id
                assert result.provider_id == payment_method.provider_id
                assert result.payment_link is not None
                assert result.provider is not None

    def test_queryset_uses_model_default_ordering(self):
        payment_link = PaymentLinkFactory()
        provider = create_provider()

        second = create_payment_method(
            payment_link=payment_link,
            provider=provider,
            method_code="second",
            name="Second",
            priority=20,
        )
        first = create_payment_method(
            payment_link=payment_link,
            provider=provider,
            method_code="first",
            name="First",
            priority=10,
        )

        assert list(
            get_payment_link_payment_method_queryset().filter(
                payment_link=payment_link,
            )
        ) == [first, second]


class TestGetPaymentLinkPaymentMethodById:
    def test_returns_method_for_existing_uuid(self):
        payment_method = create_payment_method()

        result = get_payment_link_payment_method_by_id(payment_method.pk)

        assert result == payment_method

    def test_accepts_uuid_string(self):
        payment_method = create_payment_method()

        result = get_payment_link_payment_method_by_id(str(payment_method.pk))

        assert result == payment_method

    def test_returns_none_for_unknown_uuid(self):
        assert get_payment_link_payment_method_by_id(uuid4()) is None

    def test_returns_none_for_unknown_uuid_string(self):
        assert get_payment_link_payment_method_by_id(str(uuid4())) is None


class TestGetPaymentLinkPaymentMethodByIdOrRaise:
    def test_returns_method_for_existing_uuid(self):
        payment_method = create_payment_method()

        result = get_payment_link_payment_method_by_id_or_raise(
            payment_method.pk,
        )

        assert result == payment_method

    def test_accepts_uuid_string(self):
        payment_method = create_payment_method()

        result = get_payment_link_payment_method_by_id_or_raise(
            str(payment_method.pk),
        )

        assert result == payment_method

    def test_raises_does_not_exist_for_unknown_uuid(self):
        with pytest.raises(PaymentLinkPaymentMethod.DoesNotExist):
            get_payment_link_payment_method_by_id_or_raise(uuid4())


class TestGetPaymentLinkPaymentMethods:
    def test_returns_all_methods_when_no_filters_are_supplied(self):
        first = create_payment_method()
        second = create_payment_method()

        results = get_payment_link_payment_methods()

        assert set(results) == {first, second}

    def test_filters_by_payment_link(self):
        payment_link = PaymentLinkFactory()
        matching = create_payment_method(payment_link=payment_link)
        create_payment_method()

        results = get_payment_link_payment_methods(
            payment_link_id=payment_link.pk,
        )

        assert list(results) == [matching]

    def test_filters_by_provider(self):
        provider = create_provider()
        matching = create_payment_method(provider=provider)
        create_payment_method()

        results = get_payment_link_payment_methods(
            provider_id=provider.pk,
        )

        assert list(results) == [matching]

    def test_filters_by_organization(self):
        organization_id = uuid4()
        payment_link = PaymentLinkFactory(
            organization_id=organization_id,
        )
        matching = create_payment_method(payment_link=payment_link)
        create_payment_method()

        results = get_payment_link_payment_methods(
            organization_id=organization_id,
        )

        assert list(results) == [matching]

    def test_filters_by_context(self):
        context_id = uuid4()
        payment_link = PaymentLinkFactory(context_id=context_id)
        matching = create_payment_method(payment_link=payment_link)
        create_payment_method()

        results = get_payment_link_payment_methods(
            context_id=context_id,
        )

        assert list(results) == [matching]

    def test_filters_by_status(self):
        active = create_payment_method(
            status=PaymentLinkPaymentMethod.Status.ACTIVE,
        )
        create_payment_method(
            status=PaymentLinkPaymentMethod.Status.INACTIVE,
        )

        results = get_payment_link_payment_methods(
            status=PaymentLinkPaymentMethod.Status.ACTIVE,
        )

        assert list(results) == [active]

    def test_filters_by_environment(self):
        sandbox = create_payment_method(
            environment=PaymentLinkPaymentMethod.Environment.SANDBOX,
        )
        create_payment_method(
            environment=PaymentLinkPaymentMethod.Environment.PRODUCTION,
        )

        results = get_payment_link_payment_methods(
            environment=PaymentLinkPaymentMethod.Environment.SANDBOX,
        )

        assert list(results) == [sandbox]

    def test_filters_by_method_code(self):
        matching = create_payment_method(method_code="bank-transfer")
        create_payment_method(method_code="card")

        results = get_payment_link_payment_methods(
            method_code="bank-transfer",
        )

        assert list(results) == [matching]

    def test_filters_by_default_flag(self):
        payment_link = PaymentLinkFactory()
        provider = create_provider()
        default = create_payment_method(
            payment_link=payment_link,
            provider=provider,
            method_code="default",
            is_default=True,
        )
        create_payment_method(
            payment_link=payment_link,
            provider=provider,
            method_code="non-default",
            is_default=False,
        )

        results = get_payment_link_payment_methods(is_default=True)

        assert list(results) == [default]

    def test_filters_by_featured_flag(self):
        featured = create_payment_method(is_featured=True)
        create_payment_method(is_featured=False)

        results = get_payment_link_payment_methods(is_featured=True)

        assert list(results) == [featured]

    def test_filters_by_customer_action_requirement(self):
        requiring_action = create_payment_method(
            requires_customer_action=True,
        )
        create_payment_method(requires_customer_action=False)

        results = get_payment_link_payment_methods(
            requires_customer_action=True,
        )

        assert list(results) == [requiring_action]

    def test_filters_by_refund_support(self):
        refundable = create_payment_method(supports_refunds=True)
        create_payment_method(supports_refunds=False)

        results = get_payment_link_payment_methods(supports_refunds=True)

        assert list(results) == [refundable]

    def test_filters_by_recurring_support(self):
        recurring = create_payment_method(supports_recurring=True)
        create_payment_method(supports_recurring=False)

        results = get_payment_link_payment_methods(
            supports_recurring=True,
        )

        assert list(results) == [recurring]

    def test_minimum_amount_filter_includes_unbounded_and_eligible_methods(self):
        payment_link = PaymentLinkFactory()
        provider = create_provider()

        unbounded = create_payment_method(
            payment_link=payment_link,
            provider=provider,
            method_code="unbounded",
        )
        eligible = create_payment_method(
            payment_link=payment_link,
            provider=provider,
            method_code="eligible",
            minimum_amount=Decimal("100.0000"),
        )
        create_payment_method(
            payment_link=payment_link,
            provider=provider,
            method_code="too-high",
            minimum_amount=Decimal("600.0000"),
        )

        results = get_payment_link_payment_methods(
            payment_link_id=payment_link.pk,
            minimum_amount=Decimal("500.0000"),
        )

        assert set(results) == {unbounded, eligible}

    def test_maximum_amount_filter_includes_unbounded_and_eligible_methods(self):
        payment_link = PaymentLinkFactory()
        provider = create_provider()

        unbounded = create_payment_method(
            payment_link=payment_link,
            provider=provider,
            method_code="unbounded",
        )
        eligible = create_payment_method(
            payment_link=payment_link,
            provider=provider,
            method_code="eligible",
            maximum_amount=Decimal("600.0000"),
        )
        create_payment_method(
            payment_link=payment_link,
            provider=provider,
            method_code="too-low",
            maximum_amount=Decimal("400.0000"),
        )

        results = get_payment_link_payment_methods(
            payment_link_id=payment_link.pk,
            maximum_amount=Decimal("500.0000"),
        )

        assert set(results) == {unbounded, eligible}

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("name", "Bank Transfer"),
            ("display_name", "Pay by Bank"),
            ("description", "Direct bank payment"),
            ("method_code", "bank-transfer"),
        ],
    )
    def test_search_matches_payment_method_fields(self, field, value):
        payment_link = PaymentLinkFactory()
        provider = create_provider()
        matching = create_payment_method(
            payment_link=payment_link,
            provider=provider,
            method_code="bank-transfer",
            name="Bank Transfer",
            display_name="Pay by Bank",
            description="Direct bank payment",
        )
        create_payment_method(
            payment_link=payment_link,
            provider=provider,
            method_code="other",
            name="Other Method",
            display_name="Other",
            description="Another payment option",
        )

        results = get_payment_link_payment_methods(
            payment_link_id=payment_link.pk,
            search=value,
        )

        assert list(results) == [matching]

    def test_search_matches_provider_name(self):
        provider = create_provider(name="Acme Payments")
        matching = create_payment_method(provider=provider)
        create_payment_method()

        results = get_payment_link_payment_methods(
            search="Acme Payments",
        )

        assert list(results) == [matching]

    def test_search_matches_provider_display_name(self):
        provider = create_provider(name="Provider Internal")
        provider.display_name = "Acme Checkout"
        provider.save(update_fields=["display_name"])
        matching = create_payment_method(provider=provider)
        create_payment_method()

        results = get_payment_link_payment_methods(
            search="Acme Checkout",
        )

        assert list(results) == [matching]

    def test_search_trims_surrounding_whitespace(self):
        matching = create_payment_method(name="Bank Transfer")
        create_payment_method(name="Card Payment")

        results = get_payment_link_payment_methods(search="  Bank Transfer  ")

        assert list(results) == [matching]

    def test_blank_search_does_not_filter_results(self):
        first = create_payment_method()
        second = create_payment_method()

        results = get_payment_link_payment_methods(search="   ")

        assert set(results) == {first, second}

    def test_ignores_unsupported_ordering_fields(self):
        first = create_payment_method(name="First", priority=20)
        second = create_payment_method(name="Second", priority=10)

        results = get_payment_link_payment_methods(
            ordering=["unsupported_field"],
        )

        assert set(results) == {first, second}

    def test_uses_valid_ordering_fields(self):
        first = create_payment_method(name="First", priority=20)
        second = create_payment_method(name="Second", priority=10)

        results = get_payment_link_payment_methods(
            ordering=["-priority"],
        )

        assert list(results) == [first, second]

    def test_ignores_invalid_fields_and_applies_valid_ordering(self):
        first = create_payment_method(name="First", priority=20)
        second = create_payment_method(name="Second", priority=10)

        results = get_payment_link_payment_methods(
            ordering=["not_a_field", "priority"],
        )

        assert list(results) == [second, first]

    def test_combines_multiple_filters(self):
        payment_link = PaymentLinkFactory()
        provider = create_provider()
        matching = create_payment_method(
            payment_link=payment_link,
            provider=provider,
            method_code="bank-transfer",
            status=PaymentLinkPaymentMethod.Status.ACTIVE,
            environment=PaymentLinkPaymentMethod.Environment.BOTH,
            is_featured=True,
            supports_refunds=True,
        )
        create_payment_method(
            payment_link=payment_link,
            provider=provider,
            method_code="card",
            status=PaymentLinkPaymentMethod.Status.INACTIVE,
            environment=PaymentLinkPaymentMethod.Environment.BOTH,
            is_featured=True,
            supports_refunds=True,
        )
        create_payment_method(
            method_code="other",
            is_featured=True,
            supports_refunds=True,
        )

        results = get_payment_link_payment_methods(
            payment_link_id=payment_link.pk,
            provider_id=provider.pk,
            status=PaymentLinkPaymentMethod.Status.ACTIVE,
            environment=PaymentLinkPaymentMethod.Environment.BOTH,
            method_code="bank-transfer",
            is_featured=True,
            supports_refunds=True,
        )

        assert list(results) == [matching]


class TestGetActivePaymentLinkPaymentMethods:
    def test_returns_active_methods_with_active_providers(self):
        active = create_payment_method()
        create_payment_method(
            status=PaymentLinkPaymentMethod.Status.INACTIVE,
        )
        create_payment_method(
            status=PaymentLinkPaymentMethod.Status.MAINTENANCE,
        )
        create_payment_method(
            status=PaymentLinkPaymentMethod.Status.DEPRECATED,
        )

        inactive_provider = create_provider(
            status=PaymentLinkProvider.Status.INACTIVE,
        )
        create_payment_method(provider=inactive_provider)

        results = get_active_payment_link_payment_methods()

        assert list(results) == [active]

    def test_filters_by_payment_link(self):
        payment_link = PaymentLinkFactory()
        matching = create_payment_method(payment_link=payment_link)
        create_payment_method()

        results = get_active_payment_link_payment_methods(
            payment_link_id=payment_link.pk,
        )

        assert list(results) == [matching]

    def test_filters_by_organization(self):
        organization_id = uuid4()
        payment_link = PaymentLinkFactory(
            organization_id=organization_id,
        )
        matching = create_payment_method(payment_link=payment_link)
        create_payment_method()

        results = get_active_payment_link_payment_methods(
            organization_id=organization_id,
        )

        assert list(results) == [matching]

    def test_filters_by_context(self):
        context_id = uuid4()
        payment_link = PaymentLinkFactory(context_id=context_id)
        matching = create_payment_method(payment_link=payment_link)
        create_payment_method()

        results = get_active_payment_link_payment_methods(
            context_id=context_id,
        )

        assert list(results) == [matching]

    def test_orders_by_priority_then_name(self):
        payment_link = PaymentLinkFactory()
        provider = create_provider()

        second = create_payment_method(
            payment_link=payment_link,
            provider=provider,
            method_code="second",
            name="Second",
            priority=10,
        )
        first = create_payment_method(
            payment_link=payment_link,
            provider=provider,
            method_code="first",
            name="First",
            priority=10,
        )
        highest_priority = create_payment_method(
            payment_link=payment_link,
            provider=provider,
            method_code="highest",
            name="Highest Priority",
            priority=1,
        )

        results = get_active_payment_link_payment_methods(
            payment_link_id=payment_link.pk,
        )

        assert list(results) == [highest_priority, first, second]


class TestGetAvailablePaymentLinkPaymentMethods:
    def test_returns_active_methods_for_payment_link(self):
        payment_link = PaymentLinkFactory()
        provider = create_provider()

        active = create_payment_method(
            payment_link=payment_link,
            provider=provider,
            method_code="active",
        )
        create_payment_method(
            payment_link=payment_link,
            provider=provider,
            method_code="inactive",
            status=PaymentLinkPaymentMethod.Status.INACTIVE,
        )
        create_payment_method()

        results = get_available_payment_link_payment_methods(
            payment_link_id=payment_link.pk,
        )

        assert list(results) == [active]

    def test_filters_for_sandbox_environment(self):
        payment_link = PaymentLinkFactory()
        sandbox_provider = create_provider(
            environment=PaymentLinkProvider.Environment.SANDBOX,
        )
        production_provider = create_provider(
            environment=PaymentLinkProvider.Environment.PRODUCTION,
        )
        both_provider = create_provider(
            environment=PaymentLinkProvider.Environment.BOTH,
        )

        sandbox_method = create_payment_method(
            payment_link=payment_link,
            provider=sandbox_provider,
            method_code="sandbox",
            environment=PaymentLinkPaymentMethod.Environment.SANDBOX,
        )
        both_method = create_payment_method(
            payment_link=payment_link,
            provider=both_provider,
            method_code="both",
            environment=PaymentLinkPaymentMethod.Environment.BOTH,
        )
        create_payment_method(
            payment_link=payment_link,
            provider=production_provider,
            method_code="production",
            environment=PaymentLinkPaymentMethod.Environment.PRODUCTION,
        )

        results = get_available_payment_link_payment_methods(
            payment_link_id=payment_link.pk,
            environment=PaymentLinkPaymentMethod.Environment.SANDBOX,
        )

        assert set(results) == {sandbox_method, both_method}

    def test_filters_for_production_environment(self):
        payment_link = PaymentLinkFactory()
        sandbox_provider = create_provider(
            environment=PaymentLinkProvider.Environment.SANDBOX,
        )
        production_provider = create_provider(
            environment=PaymentLinkProvider.Environment.PRODUCTION,
        )
        both_provider = create_provider(
            environment=PaymentLinkProvider.Environment.BOTH,
        )

        production_method = create_payment_method(
            payment_link=payment_link,
            provider=production_provider,
            method_code="production",
            environment=PaymentLinkPaymentMethod.Environment.PRODUCTION,
        )
        both_method = create_payment_method(
            payment_link=payment_link,
            provider=both_provider,
            method_code="both",
            environment=PaymentLinkPaymentMethod.Environment.BOTH,
        )
        create_payment_method(
            payment_link=payment_link,
            provider=sandbox_provider,
            method_code="sandbox",
            environment=PaymentLinkPaymentMethod.Environment.SANDBOX,
        )

        results = get_available_payment_link_payment_methods(
            payment_link_id=payment_link.pk,
            environment=PaymentLinkPaymentMethod.Environment.PRODUCTION,
        )

        assert set(results) == {production_method, both_method}

    def test_filters_by_minimum_and_maximum_amount(self):
        payment_link = PaymentLinkFactory()
        provider = create_provider()

        unbounded = create_payment_method(
            payment_link=payment_link,
            provider=provider,
            method_code="unbounded",
        )
        within_range = create_payment_method(
            payment_link=payment_link,
            provider=provider,
            method_code="within-range",
            minimum_amount=Decimal("100.0000"),
            maximum_amount=Decimal("1000.0000"),
        )
        create_payment_method(
            payment_link=payment_link,
            provider=provider,
            method_code="minimum-too-high",
            minimum_amount=Decimal("600.0000"),
        )
        create_payment_method(
            payment_link=payment_link,
            provider=provider,
            method_code="maximum-too-low",
            maximum_amount=Decimal("400.0000"),
        )

        results = get_available_payment_link_payment_methods(
            payment_link_id=payment_link.pk,
            amount=Decimal("500.0000"),
        )

        assert set(results) == {unbounded, within_range}

    def test_includes_amount_at_configured_boundaries(self):
        payment_link = PaymentLinkFactory()
        provider = create_provider()
        payment_method = create_payment_method(
            payment_link=payment_link,
            provider=provider,
            minimum_amount=Decimal("100.0000"),
            maximum_amount=Decimal("500.0000"),
        )

        at_minimum = get_available_payment_link_payment_methods(
            payment_link_id=payment_link.pk,
            amount=Decimal("100.0000"),
        )
        at_maximum = get_available_payment_link_payment_methods(
            payment_link_id=payment_link.pk,
            amount=Decimal("500.0000"),
        )

        assert list(at_minimum) == [payment_method]
        assert list(at_maximum) == [payment_method]

    def test_filters_by_payment_link_currency(self):
        payment_link = PaymentLinkFactory(currency="NGN")
        matching = create_payment_method(payment_link=payment_link)
        other_link = PaymentLinkFactory(currency="USD")
        create_payment_method(payment_link=other_link)

        results = get_available_payment_link_payment_methods(
            payment_link_id=payment_link.pk,
            currency="ngn",
        )

        assert list(results) == [matching]

    def test_orders_default_then_featured_then_priority_then_name(self):
        payment_link = PaymentLinkFactory()
        provider = create_provider()

        regular = create_payment_method(
            payment_link=payment_link,
            provider=provider,
            method_code="regular",
            name="Regular",
            priority=1,
        )
        featured = create_payment_method(
            payment_link=payment_link,
            provider=provider,
            method_code="featured",
            name="Featured",
            is_featured=True,
            priority=100,
        )
        default = create_payment_method(
            payment_link=payment_link,
            provider=provider,
            method_code="default",
            name="Default",
            is_default=True,
            priority=200,
        )

        results = get_available_payment_link_payment_methods(
            payment_link_id=payment_link.pk,
        )

        assert list(results) == [default, featured, regular]

    def test_ignores_unrecognized_environment_filter(self):
        payment_link = PaymentLinkFactory()
        method = create_payment_method(payment_link=payment_link)

        results = get_available_payment_link_payment_methods(
            payment_link_id=payment_link.pk,
            environment="unsupported",
        )

        assert list(results) == [method]

    def test_returns_empty_queryset_for_unknown_payment_link(self):
        results = get_available_payment_link_payment_methods(
            payment_link_id=uuid4(),
        )

        assert list(results) == []


class TestGetDefaultPaymentLinkPaymentMethod:
    def test_returns_active_default_method(self):
        payment_link = PaymentLinkFactory()
        provider = create_provider()
        default = create_payment_method(
            payment_link=payment_link,
            provider=provider,
            method_code="default",
            is_default=True,
        )
        create_payment_method(
            payment_link=payment_link,
            provider=provider,
            method_code="regular",
        )

        result = get_default_payment_link_payment_method(payment_link.pk)

        assert result == default

    def test_returns_none_when_no_default_exists(self):
        payment_link = PaymentLinkFactory()
        create_payment_method(payment_link=payment_link)

        assert get_default_payment_link_payment_method(payment_link.pk) is None

    def test_active_only_excludes_inactive_method(self):
        payment_link = PaymentLinkFactory()
        inactive_default = create_payment_method(
            payment_link=payment_link,
            status=PaymentLinkPaymentMethod.Status.INACTIVE,
            is_default=True,
        )

        result = get_default_payment_link_payment_method(
            payment_link.pk,
            active_only=True,
        )

        assert result is None
        assert inactive_default.is_default is True

    def test_active_only_excludes_method_with_inactive_provider(self):
        payment_link = PaymentLinkFactory()
        provider = create_provider(
            status=PaymentLinkProvider.Status.INACTIVE,
        )
        create_payment_method(
            payment_link=payment_link,
            provider=provider,
            is_default=True,
        )

        result = get_default_payment_link_payment_method(
            payment_link.pk,
            active_only=True,
        )

        assert result is None

    def test_can_return_inactive_default_when_active_only_is_false(self):
        payment_link = PaymentLinkFactory()
        inactive_default = create_payment_method(
            payment_link=payment_link,
            status=PaymentLinkPaymentMethod.Status.INACTIVE,
            is_default=True,
        )

        result = get_default_payment_link_payment_method(
            payment_link.pk,
            active_only=False,
        )

        assert result == inactive_default

    def test_returns_none_for_another_payment_link(self):
        payment_link = PaymentLinkFactory()
        create_payment_method(is_default=True)

        assert get_default_payment_link_payment_method(payment_link.pk) is None


class TestGetFeaturedPaymentLinkPaymentMethods:
    def test_returns_featured_active_methods(self):
        payment_link = PaymentLinkFactory()
        provider = create_provider()
        featured = create_payment_method(
            payment_link=payment_link,
            provider=provider,
            method_code="featured",
            is_featured=True,
        )
        create_payment_method(
            payment_link=payment_link,
            provider=provider,
            method_code="regular",
            is_featured=False,
        )
        create_payment_method(
            payment_link=payment_link,
            provider=provider,
            method_code="inactive-featured",
            is_featured=True,
            status=PaymentLinkPaymentMethod.Status.INACTIVE,
        )

        results = get_featured_payment_link_payment_methods(
            payment_link_id=payment_link.pk,
        )

        assert list(results) == [featured]

    def test_active_only_excludes_inactive_provider(self):
        payment_link = PaymentLinkFactory()
        provider = create_provider(
            status=PaymentLinkProvider.Status.INACTIVE,
        )
        create_payment_method(
            payment_link=payment_link,
            provider=provider,
            is_featured=True,
        )

        results = get_featured_payment_link_payment_methods(
            payment_link_id=payment_link.pk,
        )

        assert list(results) == []

    def test_can_include_inactive_methods(self):
        payment_link = PaymentLinkFactory()
        inactive = create_payment_method(
            payment_link=payment_link,
            status=PaymentLinkPaymentMethod.Status.INACTIVE,
            is_featured=True,
        )

        results = get_featured_payment_link_payment_methods(
            payment_link_id=payment_link.pk,
            active_only=False,
        )

        assert list(results) == [inactive]

    def test_orders_by_priority_then_name(self):
        payment_link = PaymentLinkFactory()
        provider = create_provider()
        second = create_payment_method(
            payment_link=payment_link,
            provider=provider,
            method_code="second",
            name="Second",
            is_featured=True,
            priority=10,
        )
        first = create_payment_method(
            payment_link=payment_link,
            provider=provider,
            method_code="first",
            name="First",
            is_featured=True,
            priority=10,
        )

        results = get_featured_payment_link_payment_methods(
            payment_link_id=payment_link.pk,
        )

        assert list(results) == [first, second]


class TestGetPaymentLinkPaymentMethodsByProvider:
    def test_returns_methods_for_provider(self):
        provider = create_provider()
        first = create_payment_method(
            provider=provider,
            method_code="first",
            priority=10,
        )
        second = create_payment_method(
            provider=provider,
            method_code="second",
            priority=20,
        )
        create_payment_method()

        results = get_payment_link_payment_methods_by_provider(provider.pk)

        assert list(results) == [first, second]

    def test_filters_by_status(self):
        provider = create_provider()
        active = create_payment_method(
            provider=provider,
            method_code="active",
            status=PaymentLinkPaymentMethod.Status.ACTIVE,
        )
        create_payment_method(
            provider=provider,
            method_code="inactive",
            status=PaymentLinkPaymentMethod.Status.INACTIVE,
        )

        results = get_payment_link_payment_methods_by_provider(
            provider.pk,
            status=PaymentLinkPaymentMethod.Status.ACTIVE,
        )

        assert list(results) == [active]

    def test_returns_empty_queryset_for_unknown_provider(self):
        results = get_payment_link_payment_methods_by_provider(uuid4())

        assert list(results) == []


class TestGetPaymentLinkPaymentMethodsRequiringCustomerAction:
    def test_returns_methods_requiring_customer_action(self):
        payment_link = PaymentLinkFactory()
        requiring_action = create_payment_method(
            payment_link=payment_link,
            requires_customer_action=True,
        )
        create_payment_method(
            payment_link=payment_link,
            requires_customer_action=False,
        )

        results = get_payment_link_payment_methods_requiring_customer_action()

        assert list(results) == [requiring_action]

    def test_filters_by_payment_link(self):
        payment_link = PaymentLinkFactory()
        matching = create_payment_method(
            payment_link=payment_link,
            requires_customer_action=True,
        )
        create_payment_method(requires_customer_action=True)

        results = get_payment_link_payment_methods_requiring_customer_action(
            payment_link_id=payment_link.pk,
        )

        assert list(results) == [matching]

    def test_active_only_excludes_inactive_methods(self):
        payment_link = PaymentLinkFactory()
        create_payment_method(
            payment_link=payment_link,
            requires_customer_action=True,
            status=PaymentLinkPaymentMethod.Status.INACTIVE,
        )

        results = get_payment_link_payment_methods_requiring_customer_action(
            payment_link_id=payment_link.pk,
            active_only=True,
        )

        assert list(results) == []

    def test_active_only_excludes_methods_with_inactive_providers(self):
        provider = create_provider(
            status=PaymentLinkProvider.Status.INACTIVE,
        )
        create_payment_method(
            provider=provider,
            requires_customer_action=True,
        )

        results = get_payment_link_payment_methods_requiring_customer_action()

        assert list(results) == []

    def test_can_include_inactive_methods(self):
        inactive = create_payment_method(
            requires_customer_action=True,
            status=PaymentLinkPaymentMethod.Status.INACTIVE,
        )

        results = get_payment_link_payment_methods_requiring_customer_action(
            active_only=False,
        )

        assert list(results) == [inactive]

    def test_orders_by_priority_then_name(self):
        payment_link = PaymentLinkFactory()
        provider = create_provider()
        second = create_payment_method(
            payment_link=payment_link,
            provider=provider,
            method_code="second",
            name="Second",
            requires_customer_action=True,
            priority=10,
        )
        first = create_payment_method(
            payment_link=payment_link,
            provider=provider,
            method_code="first",
            name="First",
            requires_customer_action=True,
            priority=10,
        )

        results = get_payment_link_payment_methods_requiring_customer_action(
            payment_link_id=payment_link.pk,
        )

        assert list(results) == [first, second]


class TestGetRecurringPaymentLinkPaymentMethods:
    def test_returns_methods_supporting_recurring_payments(self):
        recurring = create_payment_method(supports_recurring=True)
        create_payment_method(supports_recurring=False)

        results = get_recurring_payment_link_payment_methods()

        assert list(results) == [recurring]

    def test_filters_by_payment_link(self):
        payment_link = PaymentLinkFactory()
        matching = create_payment_method(
            payment_link=payment_link,
            supports_recurring=True,
        )
        create_payment_method(supports_recurring=True)

        results = get_recurring_payment_link_payment_methods(
            payment_link_id=payment_link.pk,
        )

        assert list(results) == [matching]

    def test_active_only_excludes_inactive_methods(self):
        create_payment_method(
            supports_recurring=True,
            status=PaymentLinkPaymentMethod.Status.INACTIVE,
        )

        results = get_recurring_payment_link_payment_methods(active_only=True)

        assert list(results) == []

    def test_active_only_excludes_methods_with_inactive_providers(self):
        provider = create_provider(
            status=PaymentLinkProvider.Status.INACTIVE,
        )
        create_payment_method(
            provider=provider,
            supports_recurring=True,
        )

        results = get_recurring_payment_link_payment_methods()

        assert list(results) == []

    def test_can_include_inactive_methods(self):
        inactive = create_payment_method(
            supports_recurring=True,
            status=PaymentLinkPaymentMethod.Status.INACTIVE,
        )

        results = get_recurring_payment_link_payment_methods(
            active_only=False,
        )

        assert list(results) == [inactive]

    def test_orders_by_priority_then_name(self):
        payment_link = PaymentLinkFactory()
        provider = create_provider()
        second = create_payment_method(
            payment_link=payment_link,
            provider=provider,
            method_code="second",
            name="Second",
            supports_recurring=True,
            priority=10,
        )
        first = create_payment_method(
            payment_link=payment_link,
            provider=provider,
            method_code="first",
            name="First",
            supports_recurring=True,
            priority=10,
        )

        results = get_recurring_payment_link_payment_methods(
            payment_link_id=payment_link.pk,
        )

        assert list(results) == [first, second]


class TestGetRefundablePaymentLinkPaymentMethods:
    def test_returns_methods_supporting_refunds(self):
        refundable = create_payment_method(supports_refunds=True)
        create_payment_method(supports_refunds=False)

        results = get_refundable_payment_link_payment_methods()

        assert list(results) == [refundable]

    def test_filters_by_payment_link(self):
        payment_link = PaymentLinkFactory()
        matching = create_payment_method(
            payment_link=payment_link,
            supports_refunds=True,
        )
        create_payment_method(supports_refunds=True)

        results = get_refundable_payment_link_payment_methods(
            payment_link_id=payment_link.pk,
        )

        assert list(results) == [matching]

    def test_active_only_excludes_inactive_methods(self):
        create_payment_method(
            supports_refunds=True,
            status=PaymentLinkPaymentMethod.Status.INACTIVE,
        )

        results = get_refundable_payment_link_payment_methods(active_only=True)

        assert list(results) == []

    def test_active_only_excludes_methods_with_inactive_providers(self):
        provider = create_provider(
            status=PaymentLinkProvider.Status.INACTIVE,
        )
        create_payment_method(
            provider=provider,
            supports_refunds=True,
        )

        results = get_refundable_payment_link_payment_methods()

        assert list(results) == []

    def test_can_include_inactive_methods(self):
        inactive = create_payment_method(
            supports_refunds=True,
            status=PaymentLinkPaymentMethod.Status.INACTIVE,
        )

        results = get_refundable_payment_link_payment_methods(
            active_only=False,
        )

        assert list(results) == [inactive]

    def test_orders_by_priority_then_name(self):
        payment_link = PaymentLinkFactory()
        provider = create_provider()
        second = create_payment_method(
            payment_link=payment_link,
            provider=provider,
            method_code="second",
            name="Second",
            supports_refunds=True,
            priority=10,
        )
        first = create_payment_method(
            payment_link=payment_link,
            provider=provider,
            method_code="first",
            name="First",
            supports_refunds=True,
            priority=10,
        )

        results = get_refundable_payment_link_payment_methods(
            payment_link_id=payment_link.pk,
        )

        assert list(results) == [first, second]


class TestGetPaymentLinkPaymentMethodCount:
    def test_counts_all_payment_methods_without_filters(self):
        create_payment_method()
        create_payment_method()
        create_payment_method()

        assert get_payment_link_payment_method_count() == 3

    def test_filters_by_payment_link(self):
        payment_link = PaymentLinkFactory()
        create_payment_method(payment_link=payment_link)
        create_payment_method(payment_link=payment_link)
        create_payment_method()

        assert (
            get_payment_link_payment_method_count(
                payment_link_id=payment_link.pk,
            )
            == 2
        )

    def test_filters_by_provider(self):
        provider = create_provider()
        create_payment_method(provider=provider)
        create_payment_method(provider=provider)
        create_payment_method()

        assert (
            get_payment_link_payment_method_count(provider_id=provider.pk)
            == 2
        )

    def test_filters_by_organization(self):
        organization_id = uuid4()
        payment_link = PaymentLinkFactory(
            organization_id=organization_id,
        )
        create_payment_method(payment_link=payment_link)
        create_payment_method()

        assert (
            get_payment_link_payment_method_count(
                organization_id=organization_id,
            )
            == 1
        )

    def test_filters_by_status(self):
        create_payment_method(
            status=PaymentLinkPaymentMethod.Status.ACTIVE,
        )
        create_payment_method(
            status=PaymentLinkPaymentMethod.Status.INACTIVE,
        )

        assert (
            get_payment_link_payment_method_count(
                status=PaymentLinkPaymentMethod.Status.ACTIVE,
            )
            == 1
        )

    def test_combines_multiple_filters(self):
        payment_link = PaymentLinkFactory()
        provider = create_provider()
        create_payment_method(
            payment_link=payment_link,
            provider=provider,
            method_code="active",
            status=PaymentLinkPaymentMethod.Status.ACTIVE,
        )
        create_payment_method(
            payment_link=payment_link,
            provider=provider,
            method_code="inactive",
            status=PaymentLinkPaymentMethod.Status.INACTIVE,
        )
        create_payment_method()

        assert (
            get_payment_link_payment_method_count(
                payment_link_id=payment_link.pk,
                provider_id=provider.pk,
                status=PaymentLinkPaymentMethod.Status.ACTIVE,
            )
            == 1
        )


class TestPaymentLinkPaymentMethodExists:
    def test_returns_true_when_matching_method_exists(self):
        payment_method = create_payment_method()

        result = payment_link_payment_method_exists(
            payment_link_id=payment_method.payment_link_id,
            provider_id=payment_method.provider_id,
            method_code=payment_method.method_code,
        )

        assert result is True

    def test_returns_false_when_payment_link_does_not_match(self):
        payment_method = create_payment_method()

        result = payment_link_payment_method_exists(
            payment_link_id=uuid4(),
            provider_id=payment_method.provider_id,
            method_code=payment_method.method_code,
        )

        assert result is False

    def test_returns_false_when_provider_does_not_match(self):
        payment_method = create_payment_method()

        result = payment_link_payment_method_exists(
            payment_link_id=payment_method.payment_link_id,
            provider_id=uuid4(),
            method_code=payment_method.method_code,
        )

        assert result is False

    def test_returns_false_when_method_code_does_not_match(self):
        payment_method = create_payment_method()

        result = payment_link_payment_method_exists(
            payment_link_id=payment_method.payment_link_id,
            provider_id=payment_method.provider_id,
            method_code="different-method",
        )

        assert result is False

    def test_excludes_matching_primary_key(self):
        payment_method = create_payment_method()

        result = payment_link_payment_method_exists(
            payment_link_id=payment_method.payment_link_id,
            provider_id=payment_method.provider_id,
            method_code=payment_method.method_code,
            exclude_id=payment_method.pk,
        )

        assert result is False

    def test_exclude_id_does_not_hide_another_matching_record(self):
        payment_link = PaymentLinkFactory()
        provider = create_provider()
        first = create_payment_method(
            payment_link=payment_link,
            provider=provider,
            method_code="card",
        )
        second = create_payment_method(
            payment_link=payment_link,
            provider=provider,
            method_code="card",
        )

        result = payment_link_payment_method_exists(
            payment_link_id=payment_link.pk,
            provider_id=provider.pk,
            method_code="card",
            exclude_id=first.pk,
        )

        assert result is True
        assert second.pk != first.pk


class TestGetPaymentLinkPaymentMethodChoices:
    def test_returns_checkout_choice_data_for_active_methods(self):
        payment_link = PaymentLinkFactory()
        provider = create_provider()
        payment_method = create_payment_method(
            payment_link=payment_link,
            provider=provider,
            method_code="bank-transfer",
            name="Bank Transfer",
            display_name="Pay by Bank Transfer",
            description="Transfer funds to the displayed account.",
            is_default=True,
            is_featured=True,
            requires_customer_action=True,
            supports_refunds=True,
            supports_recurring=True,
            minimum_amount=Decimal("100.0000"),
            maximum_amount=Decimal("5000.0000"),
            priority=5,
        )

        results = get_payment_link_payment_method_choices(
            payment_link_id=payment_link.pk,
        )

        assert len(results) == 1
        choice = results[0]
        assert choice["id"] == payment_method.pk
        assert choice["method_code"] == "bank-transfer"
        assert choice["name"] == "Bank Transfer"
        assert choice["display_name"] == "Pay by Bank Transfer"
        assert choice["description"] == (
            "Transfer funds to the displayed account."
        )
        assert choice["status"] == PaymentLinkPaymentMethod.Status.ACTIVE
        assert choice["environment"] == PaymentLinkPaymentMethod.Environment.BOTH
        assert choice["is_default"] is True
        assert choice["is_featured"] is True
        assert choice["requires_customer_action"] is True
        assert choice["supports_refunds"] is True
        assert choice["supports_recurring"] is True
        assert choice["minimum_amount"] == Decimal("100.0000")
        assert choice["maximum_amount"] == Decimal("5000.0000")
        assert choice["priority"] == 5
        assert choice["provider_id"] == provider.pk
        assert choice["provider__code"] == provider.code
        assert choice["provider__name"] == provider.name
        assert choice["provider__display_name"] == provider.display_name

    def test_excludes_inactive_methods_by_default(self):
        payment_link = PaymentLinkFactory()
        active = create_payment_method(payment_link=payment_link)
        create_payment_method(
            payment_link=payment_link,
            status=PaymentLinkPaymentMethod.Status.INACTIVE,
        )

        results = get_payment_link_payment_method_choices(
            payment_link_id=payment_link.pk,
        )

        assert [choice["id"] for choice in results] == [active.pk]

    def test_excludes_methods_with_inactive_providers_by_default(self):
        payment_link = PaymentLinkFactory()
        inactive_provider = create_provider(
            status=PaymentLinkProvider.Status.INACTIVE,
        )
        create_payment_method(
            payment_link=payment_link,
            provider=inactive_provider,
        )

        results = get_payment_link_payment_method_choices(
            payment_link_id=payment_link.pk,
        )

        assert results == []

    def test_can_include_inactive_methods(self):
        payment_link = PaymentLinkFactory()
        active = create_payment_method(
            payment_link=payment_link,
            method_code="active",
        )
        inactive = create_payment_method(
            payment_link=payment_link,
            method_code="inactive",
            status=PaymentLinkPaymentMethod.Status.INACTIVE,
        )

        results = get_payment_link_payment_method_choices(
            payment_link_id=payment_link.pk,
            active_only=False,
        )

        assert {choice["id"] for choice in results} == {
            active.pk,
            inactive.pk,
        }

    def test_can_include_methods_with_inactive_providers_when_not_active_only(self):
        payment_link = PaymentLinkFactory()
        provider = create_provider(
            status=PaymentLinkProvider.Status.INACTIVE,
        )
        method = create_payment_method(
            payment_link=payment_link,
            provider=provider,
        )

        results = get_payment_link_payment_method_choices(
            payment_link_id=payment_link.pk,
            active_only=False,
        )

        assert [choice["id"] for choice in results] == [method.pk]

    def test_orders_default_featured_priority_and_name(self):
        payment_link = PaymentLinkFactory()
        provider = create_provider()
        regular = create_payment_method(
            payment_link=payment_link,
            provider=provider,
            method_code="regular",
            name="Regular",
            priority=1,
        )
        featured = create_payment_method(
            payment_link=payment_link,
            provider=provider,
            method_code="featured",
            name="Featured",
            is_featured=True,
            priority=100,
        )
        default = create_payment_method(
            payment_link=payment_link,
            provider=provider,
            method_code="default",
            name="Default",
            is_default=True,
            priority=200,
        )

        results = get_payment_link_payment_method_choices(
            payment_link_id=payment_link.pk,
        )

        assert [choice["id"] for choice in results] == [
            default.pk,
            featured.pk,
            regular.pk,
        ]

    def test_orders_equal_priority_methods_by_name(self):
        payment_link = PaymentLinkFactory()
        provider = create_provider()
        second = create_payment_method(
            payment_link=payment_link,
            provider=provider,
            method_code="second",
            name="Second",
            priority=10,
        )
        first = create_payment_method(
            payment_link=payment_link,
            provider=provider,
            method_code="first",
            name="First",
            priority=10,
        )

        results = get_payment_link_payment_method_choices(
            payment_link_id=payment_link.pk,
        )

        assert [choice["id"] for choice in results] == [
            first.pk,
            second.pk,
        ]

    def test_does_not_expose_configuration_or_metadata(self):
        payment_link = PaymentLinkFactory()
        method = create_payment_method(payment_link=payment_link)
        method.configuration = {"public_option": "enabled"}
        method.metadata = {"internal_reference": "private-value"}
        method.save(update_fields=["configuration", "metadata"])

        results = get_payment_link_payment_method_choices(
            payment_link_id=payment_link.pk,
        )

        assert len(results) == 1
        assert "configuration" not in results[0]
        assert "metadata" not in results[0]
        assert "credentials" not in results[0]
        assert "secret" not in results[0]

    def test_returns_empty_list_for_unknown_payment_link(self):
        results = get_payment_link_payment_method_choices(
            payment_link_id=uuid4(),
        )

        assert results == []

    def test_returns_only_methods_belonging_to_requested_payment_link(self):
        payment_link = PaymentLinkFactory()
        matching = create_payment_method(payment_link=payment_link)
        create_payment_method()

        results = get_payment_link_payment_method_choices(
            payment_link_id=payment_link.pk,
        )

        assert [choice["id"] for choice in results] == [matching.pk]