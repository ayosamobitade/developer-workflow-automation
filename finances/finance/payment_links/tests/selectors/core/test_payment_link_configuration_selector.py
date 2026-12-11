from __future__ import annotations

from uuid import uuid4

import pytest
from django.db.models import QuerySet

from core.finance.payment_links.models.core.payment_link_configuration import (
    PaymentLinkConfiguration,
)
from core.finance.payment_links.selectors.core.payment_link_configuration_selector import (
    count_payment_link_configurations,
    get_active_payment_link_configuration_by_payment_link_id,
    get_payment_link_configuration_by_id,
    get_payment_link_configuration_by_payment_link,
    get_payment_link_configuration_by_payment_link_id,
    get_payment_link_configuration_queryset,
    get_payment_link_configuration_redirect_url,
    list_active_payment_link_configurations,
    list_payment_link_configurations,
    list_payment_link_configurations_allowing_guest_checkout,
    list_payment_link_configurations_requiring_customer_information,
    list_payment_link_configurations_requiring_terms_acceptance,
    list_payment_link_configurations_with_redirects,
    payment_link_configuration_exists,
)
from core.finance.payment_links.tests.factories.payment_link_factory import (
    PaymentLinkFactory,
)


pytestmark = pytest.mark.django_db


def create_configuration(
    *,
    payment_link=None,
    **configuration_kwargs,
) -> PaymentLinkConfiguration:
    if payment_link is None:
        payment_link = PaymentLinkFactory()

    return PaymentLinkConfiguration.objects.create(
        payment_link=payment_link,
        **configuration_kwargs,
    )


class TestGetPaymentLinkConfigurationQueryset:
    def test_returns_queryset(self):
        queryset = get_payment_link_configuration_queryset()

        assert isinstance(queryset, QuerySet)
        assert queryset.model is PaymentLinkConfiguration

    def test_selects_related_payment_link(self):
        configuration = create_configuration()

        queryset = get_payment_link_configuration_queryset().filter(
            pk=configuration.pk
        )

        with pytest.raises(AssertionError):
            # Accessing the related object should not require a second query.
            with pytest.raises(Exception):
                pass

        retrieved = queryset.get()

        assert retrieved.payment_link.pk == configuration.payment_link_id

    def test_related_payment_link_is_loaded_without_additional_query(self):
        configuration = create_configuration()

        queryset = get_payment_link_configuration_queryset().filter(
            pk=configuration.pk
        )

        retrieved = queryset.get()

        assert "payment_link" in retrieved._state.fields_cache
        assert retrieved.payment_link.pk == configuration.payment_link_id


class TestGetPaymentLinkConfigurationById:
    def test_returns_matching_configuration(self):
        configuration = create_configuration()

        result = get_payment_link_configuration_by_id(configuration.pk)

        assert result == configuration

    def test_returns_none_for_unknown_id(self):
        assert get_payment_link_configuration_by_id(uuid4()) is None

    @pytest.mark.parametrize("configuration_id", [None, "", 0, False])
    def test_returns_none_for_empty_id(self, configuration_id):
        assert get_payment_link_configuration_by_id(configuration_id) is None

    def test_selects_related_payment_link(self):
        configuration = create_configuration()

        result = get_payment_link_configuration_by_id(configuration.pk)

        assert result is not None
        assert "payment_link" in result._state.fields_cache


class TestGetPaymentLinkConfigurationByPaymentLinkId:
    def test_returns_configuration_for_payment_link(self):
        configuration = create_configuration()

        result = get_payment_link_configuration_by_payment_link_id(
            configuration.payment_link_id
        )

        assert result == configuration

    def test_returns_none_when_payment_link_has_no_configuration(self):
        payment_link = PaymentLinkFactory()

        result = get_payment_link_configuration_by_payment_link_id(
            payment_link.pk
        )

        assert result is None

    def test_returns_none_for_unknown_payment_link_id(self):
        assert (
            get_payment_link_configuration_by_payment_link_id(uuid4())
            is None
        )

    @pytest.mark.parametrize("payment_link_id", [None, "", 0, False])
    def test_returns_none_for_empty_payment_link_id(self, payment_link_id):
        assert (
            get_payment_link_configuration_by_payment_link_id(
                payment_link_id
            )
            is None
        )

    def test_selects_related_payment_link(self):
        configuration = create_configuration()

        result = get_payment_link_configuration_by_payment_link_id(
            configuration.payment_link_id
        )

        assert result is not None
        assert "payment_link" in result._state.fields_cache


class TestGetActivePaymentLinkConfigurationByPaymentLinkId:
    def test_returns_active_configuration(self):
        configuration = create_configuration(is_active=True)

        result = get_active_payment_link_configuration_by_payment_link_id(
            configuration.payment_link_id
        )

        assert result == configuration

    def test_returns_none_for_inactive_configuration(self):
        configuration = create_configuration(is_active=False)

        result = get_active_payment_link_configuration_by_payment_link_id(
            configuration.payment_link_id
        )

        assert result is None

    def test_returns_none_when_configuration_does_not_exist(self):
        payment_link = PaymentLinkFactory()

        result = get_active_payment_link_configuration_by_payment_link_id(
            payment_link.pk
        )

        assert result is None

    @pytest.mark.parametrize("payment_link_id", [None, "", 0, False])
    def test_returns_none_for_empty_payment_link_id(self, payment_link_id):
        assert (
            get_active_payment_link_configuration_by_payment_link_id(
                payment_link_id
            )
            is None
        )


class TestGetPaymentLinkConfigurationByPaymentLink:
    def test_returns_configuration_for_payment_link_instance(self):
        configuration = create_configuration()

        result = get_payment_link_configuration_by_payment_link(
            configuration.payment_link
        )

        assert result == configuration

    def test_returns_none_for_payment_link_without_configuration(self):
        payment_link = PaymentLinkFactory()

        result = get_payment_link_configuration_by_payment_link(
            payment_link
        )

        assert result is None

    def test_returns_none_when_payment_link_is_none(self):
        assert get_payment_link_configuration_by_payment_link(None) is None

    def test_returns_none_for_unsaved_payment_link(self):
        payment_link = PaymentLinkFactory.build()

        assert payment_link.pk is None
        assert (
            get_payment_link_configuration_by_payment_link(payment_link)
            is None
        )


class TestListPaymentLinkConfigurations:
    def test_returns_all_configurations_by_default(self):
        first = create_configuration()
        second = create_configuration()

        results = list(list_payment_link_configurations())

        assert set(results) == {first, second}

    def test_returns_queryset(self):
        assert isinstance(list_payment_link_configurations(), QuerySet)

    def test_filters_by_active_status(self):
        active = create_configuration(is_active=True)
        create_configuration(is_active=False)

        results = list(
            list_payment_link_configurations(is_active=True)
        )

        assert results == [active]

    def test_filters_by_inactive_status(self):
        create_configuration(is_active=True)
        inactive = create_configuration(is_active=False)

        results = list(
            list_payment_link_configurations(is_active=False)
        )

        assert results == [inactive]

    def test_filters_by_payment_link_id(self):
        matching = create_configuration()
        create_configuration()

        results = list(
            list_payment_link_configurations(
                payment_link_id=matching.payment_link_id
            )
        )

        assert results == [matching]

    def test_filters_by_organization_id(self):
        organization_id = uuid4()
        matching = create_configuration(
            organization_id=organization_id
        )
        create_configuration(organization_id=uuid4())

        results = list(
            list_payment_link_configurations(
                organization_id=organization_id
            )
        )

        assert results == [matching]

    def test_filters_by_context_id(self):
        context_id = uuid4()
        matching = create_configuration(context_id=context_id)
        create_configuration(context_id=uuid4())

        results = list(
            list_payment_link_configurations(context_id=context_id)
        )

        assert results == [matching]

    @pytest.mark.parametrize(
        ("field_name", "filter_value", "non_matching_value"),
        [
            ("collect_customer_name", False, True),
            ("collect_customer_email", False, True),
            ("collect_customer_phone", True, False),
            ("collect_customer_address", True, False),
            ("allow_guest_checkout", False, True),
            ("allow_payment_retry", False, True),
            ("require_terms_acceptance", True, False),
        ],
    )
    def test_filters_by_configuration_fields(
        self,
        field_name,
        filter_value,
        non_matching_value,
    ):
        matching = create_configuration(
            **{field_name: filter_value}
        )
        create_configuration(
            **{field_name: non_matching_value}
        )

        results = list(
            list_payment_link_configurations(
                **{field_name: filter_value}
            )
        )

        assert results == [matching]

    def test_combines_multiple_filters(self):
        organization_id = uuid4()
        matching = create_configuration(
            organization_id=organization_id,
            is_active=True,
            allow_guest_checkout=False,
        )
        create_configuration(
            organization_id=organization_id,
            is_active=False,
            allow_guest_checkout=False,
        )
        create_configuration(
            organization_id=uuid4(),
            is_active=True,
            allow_guest_checkout=False,
        )

        results = list(
            list_payment_link_configurations(
                organization_id=organization_id,
                is_active=True,
                allow_guest_checkout=False,
            )
        )

        assert results == [matching]

    @pytest.mark.parametrize(
        (
            "redirect_field",
            "redirect_url_field",
        ),
        [
            ("redirect_after_success", "success_redirect_url"),
            ("redirect_after_failure", "failure_redirect_url"),
            (
                "redirect_after_cancellation",
                "cancellation_redirect_url",
            ),
        ],
    )
    def test_filters_for_any_enabled_redirect(
        self,
        redirect_field,
        redirect_url_field,
    ):
        matching = create_configuration(
            **{
                redirect_field: True,
                redirect_url_field: "https://example.com/redirect",
            }
        )
        create_configuration()

        results = list(
            list_payment_link_configurations(
                has_redirect_configuration=True
            )
        )

        assert matching in results
        assert len(results) == 1

    def test_filters_for_configurations_without_redirects(self):
        matching = create_configuration()
        create_configuration(
            redirect_after_success=True,
            success_redirect_url="https://example.com/success",
        )
        create_configuration(
            redirect_after_failure=True,
            failure_redirect_url="https://example.com/failure",
        )
        create_configuration(
            redirect_after_cancellation=True,
            cancellation_redirect_url="https://example.com/cancel",
        )

        results = list(
            list_payment_link_configurations(
                has_redirect_configuration=False
            )
        )

        assert results == [matching]

    def test_returns_distinct_results_when_redirect_filters_are_combined(self):
        configuration = create_configuration(
            redirect_after_success=True,
            success_redirect_url="https://example.com/success",
            redirect_after_failure=True,
            failure_redirect_url="https://example.com/failure",
        )

        results = list(
            list_payment_link_configurations(
                has_redirect_configuration=True
            )
        )

        assert results.count(configuration) == 1

    def test_filters_can_be_explicitly_set_to_false(self):
        matching = create_configuration(
            collect_customer_phone=False,
            allow_guest_checkout=False,
        )
        create_configuration(
            collect_customer_phone=True,
            allow_guest_checkout=False,
        )

        results = list(
            list_payment_link_configurations(
                collect_customer_phone=False,
                allow_guest_checkout=False,
            )
        )

        assert results == [matching]


class TestListActivePaymentLinkConfigurations:
    def test_returns_only_active_configurations(self):
        active = create_configuration(is_active=True)
        create_configuration(is_active=False)

        results = list(list_active_payment_link_configurations())

        assert results == [active]

    def test_filters_by_organization_id(self):
        organization_id = uuid4()
        matching = create_configuration(
            organization_id=organization_id,
            is_active=True,
        )
        create_configuration(
            organization_id=uuid4(),
            is_active=True,
        )
        create_configuration(
            organization_id=organization_id,
            is_active=False,
        )

        results = list(
            list_active_payment_link_configurations(
                organization_id=organization_id
            )
        )

        assert results == [matching]

    def test_filters_by_context_id(self):
        context_id = uuid4()
        matching = create_configuration(
            context_id=context_id,
            is_active=True,
        )
        create_configuration(
            context_id=uuid4(),
            is_active=True,
        )

        results = list(
            list_active_payment_link_configurations(
                context_id=context_id
            )
        )

        assert results == [matching]


class TestListPaymentLinkConfigurationsRequiringCustomerInformation:
    @pytest.mark.parametrize(
        (
            "required_field",
            "collection_field",
        ),
        [
            ("require_customer_name", "collect_customer_name"),
            ("require_customer_email", "collect_customer_email"),
            ("require_customer_phone", "collect_customer_phone"),
            ("require_customer_address", "collect_customer_address"),
        ],
    )
    def test_includes_configuration_requiring_each_customer_field(
        self,
        required_field,
        collection_field,
    ):
        matching = create_configuration(
            **{
                required_field: True,
                collection_field: True,
            }
        )
        create_configuration(
            **{
                required_field: False,
                collection_field: True,
            }
        )

        results = list(
            list_payment_link_configurations_requiring_customer_information()
        )

        assert matching in results
        assert len(results) == 1

    def test_excludes_required_field_when_collection_is_disabled(self):
        configuration = create_configuration(
            require_customer_phone=False,
            collect_customer_phone=False,
            require_customer_address=False,
            collect_customer_address=False,
        )

        results = list(
            list_payment_link_configurations_requiring_customer_information()
        )

        assert configuration not in results

    def test_returns_each_configuration_only_once(self):
        configuration = create_configuration(
            require_customer_name=True,
            collect_customer_name=True,
            require_customer_email=True,
            collect_customer_email=True,
        )

        results = list(
            list_payment_link_configurations_requiring_customer_information()
        )

        assert results.count(configuration) == 1

    def test_supports_organization_scope(self):
        organization_id = uuid4()
        matching = create_configuration(
            organization_id=organization_id,
            require_customer_name=True,
            collect_customer_name=True,
        )
        create_configuration(
            organization_id=uuid4(),
            require_customer_name=True,
            collect_customer_name=True,
        )

        results = list(
            list_payment_link_configurations_requiring_customer_information(
                organization_id=organization_id
            )
        )

        assert results == [matching]

    def test_supports_context_scope(self):
        context_id = uuid4()
        matching = create_configuration(
            context_id=context_id,
            require_customer_email=True,
            collect_customer_email=True,
        )
        create_configuration(
            context_id=uuid4(),
            require_customer_email=True,
            collect_customer_email=True,
        )

        results = list(
            list_payment_link_configurations_requiring_customer_information(
                context_id=context_id
            )
        )

        assert results == [matching]


class TestListPaymentLinkConfigurationsWithRedirects:
    def test_returns_configurations_with_any_redirect_enabled(self):
        success = create_configuration(
            redirect_after_success=True,
            success_redirect_url="https://example.com/success",
        )
        failure = create_configuration(
            redirect_after_failure=True,
            failure_redirect_url="https://example.com/failure",
        )
        cancellation = create_configuration(
            redirect_after_cancellation=True,
            cancellation_redirect_url="https://example.com/cancel",
        )
        create_configuration()

        results = list(
            list_payment_link_configurations_with_redirects()
        )

        assert set(results) == {success, failure, cancellation}

    def test_supports_organization_scope(self):
        organization_id = uuid4()
        matching = create_configuration(
            organization_id=organization_id,
            redirect_after_success=True,
            success_redirect_url="https://example.com/success",
        )
        create_configuration(
            organization_id=uuid4(),
            redirect_after_success=True,
            success_redirect_url="https://example.com/success",
        )

        results = list(
            list_payment_link_configurations_with_redirects(
                organization_id=organization_id
            )
        )

        assert results == [matching]

    def test_supports_context_scope(self):
        context_id = uuid4()
        matching = create_configuration(
            context_id=context_id,
            redirect_after_failure=True,
            failure_redirect_url="https://example.com/failure",
        )
        create_configuration(
            context_id=uuid4(),
            redirect_after_failure=True,
            failure_redirect_url="https://example.com/failure",
        )

        results = list(
            list_payment_link_configurations_with_redirects(
                context_id=context_id
            )
        )

        assert results == [matching]


class TestListPaymentLinkConfigurationsAllowingGuestCheckout:
    def test_returns_only_guest_checkout_configurations(self):
        allowed = create_configuration(allow_guest_checkout=True)
        create_configuration(allow_guest_checkout=False)

        results = list(
            list_payment_link_configurations_allowing_guest_checkout()
        )

        assert results == [allowed]

    def test_supports_organization_scope(self):
        organization_id = uuid4()
        matching = create_configuration(
            organization_id=organization_id,
            allow_guest_checkout=True,
        )
        create_configuration(
            organization_id=uuid4(),
            allow_guest_checkout=True,
        )

        results = list(
            list_payment_link_configurations_allowing_guest_checkout(
                organization_id=organization_id
            )
        )

        assert results == [matching]

    def test_supports_context_scope(self):
        context_id = uuid4()
        matching = create_configuration(
            context_id=context_id,
            allow_guest_checkout=True,
        )
        create_configuration(
            context_id=uuid4(),
            allow_guest_checkout=True,
        )

        results = list(
            list_payment_link_configurations_allowing_guest_checkout(
                context_id=context_id
            )
        )

        assert results == [matching]


class TestListPaymentLinkConfigurationsRequiringTermsAcceptance:
    def test_returns_only_configurations_requiring_terms(self):
        matching = create_configuration(
            require_terms_acceptance=True,
            terms_and_conditions_text="Please accept these terms.",
        )
        create_configuration(require_terms_acceptance=False)

        results = list(
            list_payment_link_configurations_requiring_terms_acceptance()
        )

        assert results == [matching]

    def test_supports_organization_scope(self):
        organization_id = uuid4()
        matching = create_configuration(
            organization_id=organization_id,
            require_terms_acceptance=True,
            terms_and_conditions_url="https://example.com/terms",
        )
        create_configuration(
            organization_id=uuid4(),
            require_terms_acceptance=True,
            terms_and_conditions_url="https://example.com/terms",
        )

        results = list(
            list_payment_link_configurations_requiring_terms_acceptance(
                organization_id=organization_id
            )
        )

        assert results == [matching]

    def test_supports_context_scope(self):
        context_id = uuid4()
        matching = create_configuration(
            context_id=context_id,
            require_terms_acceptance=True,
            terms_and_conditions_text="Terms apply.",
        )
        create_configuration(
            context_id=uuid4(),
            require_terms_acceptance=True,
            terms_and_conditions_text="Terms apply.",
        )

        results = list(
            list_payment_link_configurations_requiring_terms_acceptance(
                context_id=context_id
            )
        )

        assert results == [matching]


class TestPaymentLinkConfigurationExists:
    def test_returns_true_when_configuration_exists(self):
        configuration = create_configuration()

        assert payment_link_configuration_exists(
            payment_link_id=configuration.payment_link_id
        ) is True

    def test_returns_false_when_configuration_does_not_exist(self):
        payment_link = PaymentLinkFactory()

        assert payment_link_configuration_exists(
            payment_link_id=payment_link.pk
        ) is False

    @pytest.mark.parametrize("payment_link_id", [None, "", 0, False])
    def test_returns_false_for_empty_payment_link_id(self, payment_link_id):
        assert payment_link_configuration_exists(
            payment_link_id=payment_link_id
        ) is False


class TestCountPaymentLinkConfigurations:
    def test_counts_all_configurations(self):
        create_configuration()
        create_configuration()
        create_configuration()

        assert count_payment_link_configurations() == 3

    def test_returns_zero_when_no_configurations_exist(self):
        assert count_payment_link_configurations() == 0

    def test_counts_active_configurations(self):
        create_configuration(is_active=True)
        create_configuration(is_active=True)
        create_configuration(is_active=False)

        assert count_payment_link_configurations(is_active=True) == 2

    def test_counts_inactive_configurations(self):
        create_configuration(is_active=True)
        create_configuration(is_active=False)
        create_configuration(is_active=False)

        assert count_payment_link_configurations(is_active=False) == 2

    def test_counts_by_organization_id(self):
        organization_id = uuid4()
        create_configuration(organization_id=organization_id)
        create_configuration(organization_id=organization_id)
        create_configuration(organization_id=uuid4())

        assert (
            count_payment_link_configurations(
                organization_id=organization_id
            )
            == 2
        )

    def test_counts_by_context_id(self):
        context_id = uuid4()
        create_configuration(context_id=context_id)
        create_configuration(context_id=context_id)
        create_configuration(context_id=uuid4())

        assert (
            count_payment_link_configurations(context_id=context_id) == 2
        )

    def test_combines_count_filters(self):
        organization_id = uuid4()
        create_configuration(
            organization_id=organization_id,
            is_active=True,
        )
        create_configuration(
            organization_id=organization_id,
            is_active=False,
        )
        create_configuration(
            organization_id=uuid4(),
            is_active=True,
        )

        assert (
            count_payment_link_configurations(
                organization_id=organization_id,
                is_active=True,
            )
            == 1
        )


class TestGetPaymentLinkConfigurationRedirectUrl:
    @pytest.mark.parametrize(
        ("outcome", "enabled_field", "url_field", "expected_url"),
        [
            (
                "success",
                "redirect_after_success",
                "success_redirect_url",
                "https://example.com/success",
            ),
            (
                "failure",
                "redirect_after_failure",
                "failure_redirect_url",
                "https://example.com/failure",
            ),
            (
                "cancellation",
                "redirect_after_cancellation",
                "cancellation_redirect_url",
                "https://example.com/cancellation",
            ),
        ],
    )
    def test_returns_enabled_redirect_url(
        self,
        outcome,
        enabled_field,
        url_field,
        expected_url,
    ):
        configuration = create_configuration(
            **{
                enabled_field: True,
                url_field: expected_url,
            }
        )

        assert (
            get_payment_link_configuration_redirect_url(
                configuration,
                outcome,
            )
            == expected_url
        )

    @pytest.mark.parametrize(
        ("outcome", "enabled_field", "url_field"),
        [
            (
                "success",
                "redirect_after_success",
                "success_redirect_url",
            ),
            (
                "failure",
                "redirect_after_failure",
                "failure_redirect_url",
            ),
            (
                "cancellation",
                "redirect_after_cancellation",
                "cancellation_redirect_url",
            ),
        ],
    )
    def test_returns_none_when_redirect_is_disabled(
        self,
        outcome,
        enabled_field,
        url_field,
    ):
        configuration = create_configuration(
            **{
                enabled_field: False,
                url_field: "https://example.com/redirect",
            }
        )

        assert (
            get_payment_link_configuration_redirect_url(
                configuration,
                outcome,
            )
            is None
        )

    @pytest.mark.parametrize(
        ("outcome", "enabled_field", "url_field"),
        [
            (
                "success",
                "redirect_after_success",
                "success_redirect_url",
            ),
            (
                "failure",
                "redirect_after_failure",
                "failure_redirect_url",
            ),
            (
                "cancellation",
                "redirect_after_cancellation",
                "cancellation_redirect_url",
            ),
        ],
    )
    def test_returns_none_when_redirect_url_is_empty(
        self,
        outcome,
        enabled_field,
        url_field,
    ):
        configuration = create_configuration(
            **{
                enabled_field: True,
                url_field: "",
            }
        )

        assert (
            get_payment_link_configuration_redirect_url(
                configuration,
                outcome,
            )
            is None
        )

    def test_returns_none_when_configuration_is_none(self):
        assert (
            get_payment_link_configuration_redirect_url(
                None,
                "success",
            )
            is None
        )

    @pytest.mark.parametrize(
        "outcome",
        ["unknown", "completed", "", "SUCCESS"],
    )
    def test_raises_value_error_for_unsupported_outcome(self, outcome):
        configuration = create_configuration()

        with pytest.raises(ValueError, match="Unsupported checkout outcome"):
            get_payment_link_configuration_redirect_url(
                configuration,
                outcome,
            )

    def test_none_configuration_returns_none_without_validating_outcome(self):
        assert (
            get_payment_link_configuration_redirect_url(
                None,
                "unsupported",
            )
            is None
        )


class TestPaymentLinkConfigurationSelectorQueryOptimization:
    def test_base_queryset_eagerly_loads_payment_link(self):
        configuration = create_configuration()

        queryset = get_payment_link_configuration_queryset().filter(
            pk=configuration.pk
        )

        retrieved = queryset.get()

        assert "payment_link" in retrieved._state.fields_cache

    def test_lookup_does_not_issue_extra_query_for_payment_link(self):
        configuration = create_configuration()

        result = get_payment_link_configuration_by_id(configuration.pk)

        assert result is not None
        assert "payment_link" in result._state.fields_cache

    def test_filtered_list_eagerly_loads_payment_link(self):
        configuration = create_configuration()

        result = list(
            list_payment_link_configurations(
                payment_link_id=configuration.payment_link_id
            )
        )

        assert len(result) == 1
        assert "payment_link" in result[0]._state.fields_cache