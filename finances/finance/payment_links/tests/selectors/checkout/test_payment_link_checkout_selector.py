import uuid

import pytest
from django.db.models import QuerySet

from core.finance.payment_links.models.checkout.payment_link_checkout import (
    PaymentLinkCheckout,
)
from core.finance.payment_links.selectors.checkout.payment_link_checkout_selector import (
    PaymentLinkCheckoutSelector,
)
from core.finance.payment_links.tests.factories.payment_link_checkout_factory import (
    PaymentLinkCheckoutFactory,
)
from core.finance.payment_links.tests.factories.payment_link_factory import (
    PaymentLinkFactory,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def organization_id():
    return uuid.uuid4()


@pytest.fixture
def context_id():
    return uuid.uuid4()


@pytest.fixture
def payment_link():
    return PaymentLinkFactory()


@pytest.fixture
def checkout(payment_link):
    return PaymentLinkCheckoutFactory(payment_link=payment_link)


@pytest.fixture
def checkout_factory():
    return PaymentLinkCheckoutFactory


class TestPaymentLinkCheckoutSelectorBase:
    def test_get_queryset_returns_queryset(self):
        queryset = PaymentLinkCheckoutSelector.get_queryset()

        assert isinstance(queryset, QuerySet)
        assert queryset.model is PaymentLinkCheckout
        assert "payment_link" in queryset.query.select_related

    def test_get_queryset_uses_default_model_ordering(self, checkout_factory):
        checkout_factory()
        checkout_factory()

        queryset = PaymentLinkCheckoutSelector.get_queryset()

        assert queryset.ordered
        assert queryset.query.order_by == ()

    def test_get_all_returns_all_checkout_configurations(self, checkout_factory):
        first = checkout_factory()
        second = checkout_factory()

        results = PaymentLinkCheckoutSelector.get_all()

        assert results.count() == 2
        assert {item.pk for item in results} == {first.pk, second.pk}


class TestPaymentLinkCheckoutSelectorSingleObjectLookups:
    def test_get_by_id_returns_matching_checkout(self, checkout):
        result = PaymentLinkCheckoutSelector.get_by_id(checkout.pk)

        assert result == checkout

    def test_get_by_id_returns_none_for_unknown_id(self):
        assert PaymentLinkCheckoutSelector.get_by_id(uuid.uuid4()) is None

    def test_get_by_payment_link_id_returns_matching_checkout(self, checkout):
        result = PaymentLinkCheckoutSelector.get_by_payment_link_id(
            checkout.payment_link_id
        )

        assert result == checkout

    def test_get_by_payment_link_id_returns_none_for_unknown_id(self):
        assert PaymentLinkCheckoutSelector.get_by_payment_link_id(
            uuid.uuid4()
        ) is None

    def test_get_by_payment_link_returns_matching_checkout(self, checkout):
        result = PaymentLinkCheckoutSelector.get_by_payment_link(
            checkout.payment_link
        )

        assert result == checkout

    def test_single_object_lookup_selects_related_payment_link(self, checkout):
        result = PaymentLinkCheckoutSelector.get_by_id(checkout.pk)

        with pytest.raises(Exception) as exc_info:
            result.payment_link

        assert exc_info.type is not Exception or result.payment_link_id

    def test_get_by_payment_link_uses_payment_link_primary_key(self, checkout):
        result = PaymentLinkCheckoutSelector.get_by_payment_link(
            checkout.payment_link
        )

        assert result.payment_link_id == checkout.payment_link.pk


class TestPaymentLinkCheckoutSelectorTenantLookups:
    def test_get_for_organization_filters_by_organization(
        self,
        checkout_factory,
        organization_id,
    ):
        matching = checkout_factory(organization_id=organization_id)
        checkout_factory()

        results = PaymentLinkCheckoutSelector.get_for_organization(
            organization_id
        )

        assert list(results) == [matching]

    def test_get_for_context_filters_by_organization_and_context(
        self,
        checkout_factory,
        organization_id,
        context_id,
    ):
        matching = checkout_factory(
            organization_id=organization_id,
            context_id=context_id,
        )
        checkout_factory(
            organization_id=organization_id,
            context_id=uuid.uuid4(),
        )
        checkout_factory(context_id=context_id)

        results = PaymentLinkCheckoutSelector.get_for_context(
            organization_id,
            context_id,
        )

        assert list(results) == [matching]

    def test_get_platform_level_for_organization_filters_null_context(
        self,
        checkout_factory,
        organization_id,
    ):
        matching = checkout_factory(
            organization_id=organization_id,
            context_id=None,
        )
        checkout_factory(
            organization_id=organization_id,
            context_id=uuid.uuid4(),
        )
        checkout_factory()

        results = PaymentLinkCheckoutSelector.get_platform_level_for_organization(
            organization_id
        )

        assert list(results) == [matching]

    def test_get_for_organization_returns_empty_queryset_for_unknown_tenant(self):
        results = PaymentLinkCheckoutSelector.get_for_organization(
            uuid.uuid4()
        )

        assert results.exists() is False


class TestPaymentLinkCheckoutSelectorEnabledLookups:
    def test_get_enabled_returns_only_enabled(self, checkout_factory):
        enabled = checkout_factory(is_enabled=True)
        checkout_factory(is_enabled=False)

        assert list(PaymentLinkCheckoutSelector.get_enabled()) == [enabled]

    def test_get_disabled_returns_only_disabled(self, checkout_factory):
        disabled = checkout_factory(is_enabled=False)
        checkout_factory(is_enabled=True)

        assert list(PaymentLinkCheckoutSelector.get_disabled()) == [disabled]

    def test_get_enabled_for_organization(
        self,
        checkout_factory,
        organization_id,
    ):
        enabled = checkout_factory(
            organization_id=organization_id,
            is_enabled=True,
        )
        checkout_factory(
            organization_id=organization_id,
            is_enabled=False,
        )
        checkout_factory(is_enabled=True)

        results = PaymentLinkCheckoutSelector.get_enabled_for_organization(
            organization_id
        )

        assert list(results) == [enabled]

    def test_get_enabled_for_context(
        self,
        checkout_factory,
        organization_id,
        context_id,
    ):
        enabled = checkout_factory(
            organization_id=organization_id,
            context_id=context_id,
            is_enabled=True,
        )
        checkout_factory(
            organization_id=organization_id,
            context_id=context_id,
            is_enabled=False,
        )
        checkout_factory(
            organization_id=organization_id,
            context_id=uuid.uuid4(),
            is_enabled=True,
        )

        results = PaymentLinkCheckoutSelector.get_enabled_for_context(
            organization_id,
            context_id,
        )

        assert list(results) == [enabled]


class TestPaymentLinkCheckoutSelectorAvailability:
    def test_get_available_returns_enabled_links_accepting_payments(
        self,
        checkout_factory,
    ):
        available_link = PaymentLinkFactory(can_accept_payments=True)
        unavailable_link = PaymentLinkFactory(can_accept_payments=False)

        available = checkout_factory(
            payment_link=available_link,
            is_enabled=True,
        )
        checkout_factory(
            payment_link=unavailable_link,
            is_enabled=True,
        )
        checkout_factory(
            is_enabled=False,
        )

        results = PaymentLinkCheckoutSelector.get_available()

        assert list(results) == [available]

    def test_get_available_for_organization(
        self,
        checkout_factory,
        organization_id,
    ):
        available_link = PaymentLinkFactory(
            organization_id=organization_id,
            can_accept_payments=True,
        )
        matching = checkout_factory(
            payment_link=available_link,
            is_enabled=True,
        )
        other_link = PaymentLinkFactory(can_accept_payments=True)
        checkout_factory(payment_link=other_link, is_enabled=True)

        results = PaymentLinkCheckoutSelector.get_available_for_organization(
            organization_id
        )

        assert list(results) == [matching]

    def test_get_available_for_context(
        self,
        checkout_factory,
        organization_id,
        context_id,
    ):
        matching_link = PaymentLinkFactory(
            organization_id=organization_id,
            context_id=context_id,
            can_accept_payments=True,
        )
        matching = checkout_factory(
            payment_link=matching_link,
            is_enabled=True,
        )

        other_context_link = PaymentLinkFactory(
            organization_id=organization_id,
            context_id=uuid.uuid4(),
            can_accept_payments=True,
        )
        checkout_factory(
            payment_link=other_context_link,
            is_enabled=True,
        )

        results = PaymentLinkCheckoutSelector.get_available_for_context(
            organization_id,
            context_id,
        )

        assert list(results) == [matching]


class TestPaymentLinkCheckoutSelectorChoiceLookups:
    def test_get_by_layout(self, checkout_factory):
        matching = checkout_factory(
            layout=PaymentLinkCheckout.Layout.COMPACT,
        )
        checkout_factory(layout=PaymentLinkCheckout.Layout.STANDARD)

        assert list(
            PaymentLinkCheckoutSelector.get_by_layout(
                PaymentLinkCheckout.Layout.COMPACT
            )
        ) == [matching]

    def test_get_by_customer_account_mode(self, checkout_factory):
        matching = checkout_factory(
            customer_account_mode=(
                PaymentLinkCheckout.CustomerAccountMode.REQUIRED
            ),
        )
        checkout_factory(
            customer_account_mode=(
                PaymentLinkCheckout.CustomerAccountMode.GUEST_ONLY
            ),
        )

        assert list(
            PaymentLinkCheckoutSelector.get_by_customer_account_mode(
                PaymentLinkCheckout.CustomerAccountMode.REQUIRED
            )
        ) == [matching]

    def test_get_by_phone_collection_mode(self, checkout_factory):
        matching = checkout_factory(
            phone_collection_mode=(
                PaymentLinkCheckout.PhoneCollectionMode.REQUIRED
            ),
        )
        checkout_factory(
            phone_collection_mode=(
                PaymentLinkCheckout.PhoneCollectionMode.DISABLED
            ),
        )

        assert list(
            PaymentLinkCheckoutSelector.get_by_phone_collection_mode(
                PaymentLinkCheckout.PhoneCollectionMode.REQUIRED
            )
        ) == [matching]


class TestPaymentLinkCheckoutSelectorAddressLookups:
    def test_get_collecting_billing_addresses(self, checkout_factory):
        optional = checkout_factory(
            billing_address_collection=(
                PaymentLinkCheckout.AddressCollectionMode.OPTIONAL
            )
        )
        required = checkout_factory(
            billing_address_collection=(
                PaymentLinkCheckout.AddressCollectionMode.REQUIRED
            )
        )
        checkout_factory(
            billing_address_collection=(
                PaymentLinkCheckout.AddressCollectionMode.DISABLED
            )
        )

        assert set(
            PaymentLinkCheckoutSelector.get_collecting_billing_addresses()
        ) == {optional, required}

    def test_get_requiring_billing_addresses(self, checkout_factory):
        required = checkout_factory(
            billing_address_collection=(
                PaymentLinkCheckout.AddressCollectionMode.REQUIRED
            )
        )
        checkout_factory(
            billing_address_collection=(
                PaymentLinkCheckout.AddressCollectionMode.OPTIONAL
            )
        )

        assert list(
            PaymentLinkCheckoutSelector.get_requiring_billing_addresses()
        ) == [required]

    def test_get_collecting_shipping_addresses(self, checkout_factory):
        optional = checkout_factory(
            shipping_address_collection=(
                PaymentLinkCheckout.AddressCollectionMode.OPTIONAL
            )
        )
        required = checkout_factory(
            shipping_address_collection=(
                PaymentLinkCheckout.AddressCollectionMode.REQUIRED
            )
        )
        checkout_factory(
            shipping_address_collection=(
                PaymentLinkCheckout.AddressCollectionMode.DISABLED
            )
        )

        assert set(
            PaymentLinkCheckoutSelector.get_collecting_shipping_addresses()
        ) == {optional, required}

    def test_get_requiring_shipping_addresses(self, checkout_factory):
        required = checkout_factory(
            shipping_address_collection=(
                PaymentLinkCheckout.AddressCollectionMode.REQUIRED
            )
        )
        checkout_factory(
            shipping_address_collection=(
                PaymentLinkCheckout.AddressCollectionMode.OPTIONAL
            )
        )

        assert list(
            PaymentLinkCheckoutSelector.get_requiring_shipping_addresses()
        ) == [required]


class TestPaymentLinkCheckoutSelectorPhoneLookups:
    def test_get_collecting_phone_numbers(self, checkout_factory):
        optional = checkout_factory(
            phone_collection_mode=(
                PaymentLinkCheckout.PhoneCollectionMode.OPTIONAL
            )
        )
        required = checkout_factory(
            phone_collection_mode=(
                PaymentLinkCheckout.PhoneCollectionMode.REQUIRED
            )
        )
        checkout_factory(
            phone_collection_mode=(
                PaymentLinkCheckout.PhoneCollectionMode.DISABLED
            )
        )

        assert set(
            PaymentLinkCheckoutSelector.get_collecting_phone_numbers()
        ) == {optional, required}

    def test_get_requiring_phone_numbers(self, checkout_factory):
        required = checkout_factory(
            phone_collection_mode=(
                PaymentLinkCheckout.PhoneCollectionMode.REQUIRED
            )
        )
        checkout_factory(
            phone_collection_mode=(
                PaymentLinkCheckout.PhoneCollectionMode.OPTIONAL
            )
        )

        assert list(
            PaymentLinkCheckoutSelector.get_requiring_phone_numbers()
        ) == [required]


class TestPaymentLinkCheckoutSelectorCustomerAccountLookups:
    def test_get_requiring_customer_accounts(self, checkout_factory):
        required = checkout_factory(
            customer_account_mode=(
                PaymentLinkCheckout.CustomerAccountMode.REQUIRED
            )
        )
        checkout_factory(
            customer_account_mode=(
                PaymentLinkCheckout.CustomerAccountMode.OPTIONAL
            )
        )

        assert list(
            PaymentLinkCheckoutSelector.get_requiring_customer_accounts()
        ) == [required]

    def test_get_allowing_guest_checkout(self, checkout_factory):
        guest_only = checkout_factory(
            customer_account_mode=(
                PaymentLinkCheckout.CustomerAccountMode.GUEST_ONLY
            )
        )
        optional = checkout_factory(
            customer_account_mode=(
                PaymentLinkCheckout.CustomerAccountMode.OPTIONAL
            )
        )
        checkout_factory(
            customer_account_mode=(
                PaymentLinkCheckout.CustomerAccountMode.REQUIRED
            )
        )

        assert set(
            PaymentLinkCheckoutSelector.get_allowing_guest_checkout()
        ) == {guest_only, optional}


class TestPaymentLinkCheckoutSelectorOptionalFeatures:
    def test_get_allowing_customer_notes(self, checkout_factory):
        allowed = checkout_factory(allow_customer_note=True)
        checkout_factory(allow_customer_note=False)

        assert list(
            PaymentLinkCheckoutSelector.get_allowing_customer_notes()
        ) == [allowed]

    def test_get_requiring_customer_notes(self, checkout_factory):
        required = checkout_factory(
            allow_customer_note=True,
            customer_note_required=True,
        )
        checkout_factory(
            allow_customer_note=True,
            customer_note_required=False,
        )
        checkout_factory(allow_customer_note=False)

        assert list(
            PaymentLinkCheckoutSelector.get_requiring_customer_notes()
        ) == [required]

    def test_get_allowing_saved_payment_methods(self, checkout_factory):
        allowed = checkout_factory(allow_save_payment_method=True)
        checkout_factory(allow_save_payment_method=False)

        assert list(
            PaymentLinkCheckoutSelector.get_allowing_saved_payment_methods()
        ) == [allowed]


class TestPaymentLinkCheckoutSelectorAcceptanceLookups:
    def test_get_requiring_terms_acceptance(self, checkout_factory):
        required = checkout_factory(
            require_terms_acceptance=True,
            terms_url="https://example.com/terms",
        )
        checkout_factory(require_terms_acceptance=False)

        assert list(
            PaymentLinkCheckoutSelector.get_requiring_terms_acceptance()
        ) == [required]

    def test_get_requiring_privacy_policy_acceptance(self, checkout_factory):
        required = checkout_factory(
            require_privacy_policy_acceptance=True,
            privacy_policy_url="https://example.com/privacy",
        )
        checkout_factory(require_privacy_policy_acceptance=False)

        assert list(
            PaymentLinkCheckoutSelector.get_requiring_privacy_policy_acceptance()
        ) == [required]

    def test_get_requiring_any_acceptance_matches_either_policy(
        self,
        checkout_factory,
    ):
        terms = checkout_factory(
            require_terms_acceptance=True,
            terms_url="https://example.com/terms",
        )
        privacy = checkout_factory(
            require_privacy_policy_acceptance=True,
            privacy_policy_url="https://example.com/privacy",
        )
        both = checkout_factory(
            require_terms_acceptance=True,
            terms_url="https://example.com/terms",
            require_privacy_policy_acceptance=True,
            privacy_policy_url="https://example.com/privacy",
        )
        checkout_factory()

        results = PaymentLinkCheckoutSelector.get_requiring_any_acceptance()

        assert set(results) == {terms, privacy, both}
        assert results.count() == 3


class TestPaymentLinkCheckoutSelectorExpirationLookups:
    def test_get_with_checkout_expiration(self, checkout_factory):
        configured = checkout_factory(checkout_expiration_minutes=30)
        checkout_factory(checkout_expiration_minutes=None)

        assert list(
            PaymentLinkCheckoutSelector.get_with_checkout_expiration()
        ) == [configured]

    def test_get_without_checkout_expiration(self, checkout_factory):
        unset = checkout_factory(checkout_expiration_minutes=None)
        checkout_factory(checkout_expiration_minutes=60)

        assert list(
            PaymentLinkCheckoutSelector.get_without_checkout_expiration()
        ) == [unset]


class TestPaymentLinkCheckoutSelectorLocaleAndMetadata:
    def test_get_by_locale(self, checkout_factory):
        matching = checkout_factory(locale="en-US")
        checkout_factory(locale="fr-FR")

        assert list(
            PaymentLinkCheckoutSelector.get_by_locale("en-US")
        ) == [matching]

    def test_get_with_metadata_key(self, checkout_factory):
        matching = checkout_factory(metadata={"campaign": "summer"})
        checkout_factory(metadata={"source": "website"})
        checkout_factory(metadata={})

        assert list(
            PaymentLinkCheckoutSelector.get_with_metadata_key("campaign")
        ) == [matching]


class TestPaymentLinkCheckoutSelectorSearch:
    def test_search_matches_customer_note_label(self, checkout_factory):
        matching = checkout_factory(
            allow_customer_note=True,
            customer_note_label="Delivery instructions",
        )
        checkout_factory(customer_note_label="Additional details")

        assert list(
            PaymentLinkCheckoutSelector.search("delivery")
        ) == [matching]

    def test_search_matches_terms_acceptance_label(self, checkout_factory):
        matching = checkout_factory(
            require_terms_acceptance=True,
            terms_url="https://example.com/terms",
            terms_acceptance_label="Accept service terms",
        )

        assert list(
            PaymentLinkCheckoutSelector.search("service terms")
        ) == [matching]

    def test_search_matches_privacy_acceptance_label(self, checkout_factory):
        matching = checkout_factory(
            require_privacy_policy_acceptance=True,
            privacy_policy_url="https://example.com/privacy",
            privacy_acceptance_label="Accept privacy policy",
        )

        assert list(
            PaymentLinkCheckoutSelector.search("privacy policy")
        ) == [matching]

    def test_search_matches_success_message(self, checkout_factory):
        matching = checkout_factory(
            success_message="Your payment was successful",
        )

        assert list(
            PaymentLinkCheckoutSelector.search("successful")
        ) == [matching]

    def test_search_matches_failure_message(self, checkout_factory):
        matching = checkout_factory(
            failure_message="Your payment could not be completed",
        )

        assert list(
            PaymentLinkCheckoutSelector.search("could not be completed")
        ) == [matching]

    def test_search_matches_locale(self, checkout_factory):
        matching = checkout_factory(locale="en-GB")

        assert list(
            PaymentLinkCheckoutSelector.search("en-GB")
        ) == [matching]

    def test_search_matches_policy_and_redirect_urls(self, checkout_factory):
        terms = checkout_factory(
            require_terms_acceptance=True,
            terms_url="https://example.com/legal/terms",
        )
        privacy = checkout_factory(
            require_privacy_policy_acceptance=True,
            privacy_policy_url="https://example.com/legal/privacy",
        )
        success = checkout_factory(
            success_redirect_url="https://example.com/checkout/success",
        )
        cancel = checkout_factory(
            cancel_redirect_url="https://example.com/checkout/cancel",
        )

        results = PaymentLinkCheckoutSelector.search("checkout")

        assert set(results) == {success, cancel}

        legal_results = PaymentLinkCheckoutSelector.search("legal")

        assert set(legal_results) == {terms, privacy}

    def test_search_is_case_insensitive(self, checkout_factory):
        matching = checkout_factory(
            success_message="Payment Completed Successfully",
        )

        assert list(
            PaymentLinkCheckoutSelector.search("completed successfully")
        ) == [matching]

    def test_search_can_be_scoped_to_organization(
        self,
        checkout_factory,
        organization_id,
    ):
        matching = checkout_factory(
            organization_id=organization_id,
            success_message="Special confirmation",
        )
        checkout_factory(success_message="Special confirmation")

        results = PaymentLinkCheckoutSelector.search(
            "Special confirmation",
            organization_id=organization_id,
        )

        assert list(results) == [matching]

    def test_search_can_be_scoped_to_context(
        self,
        checkout_factory,
        organization_id,
        context_id,
    ):
        matching = checkout_factory(
            organization_id=organization_id,
            context_id=context_id,
            success_message="Context-specific confirmation",
        )
        checkout_factory(
            organization_id=organization_id,
            context_id=uuid.uuid4(),
            success_message="Context-specific confirmation",
        )

        results = PaymentLinkCheckoutSelector.search(
            "Context-specific confirmation",
            organization_id=organization_id,
            context_id=context_id,
        )

        assert list(results) == [matching]

    def test_search_can_filter_enabled_configurations(self, checkout_factory):
        enabled = checkout_factory(
            is_enabled=True,
            success_message="Find this configuration",
        )
        checkout_factory(
            is_enabled=False,
            success_message="Find this configuration",
        )

        results = PaymentLinkCheckoutSelector.search(
            "Find this configuration",
            enabled_only=True,
        )

        assert list(results) == [enabled]

    def test_search_with_empty_query_returns_scoped_queryset(
        self,
        checkout_factory,
        organization_id,
    ):
        matching = checkout_factory(organization_id=organization_id)
        checkout_factory()

        results = PaymentLinkCheckoutSelector.search(
            "",
            organization_id=organization_id,
        )

        assert list(results) == [matching]

    def test_search_returns_empty_queryset_when_no_match(self, checkout_factory):
        checkout_factory()

        assert not PaymentLinkCheckoutSelector.search(
            "no matching phrase"
        ).exists()


class TestPaymentLinkCheckoutSelectorFiltering:
    def test_filter_applies_multiple_fields(self, checkout_factory):
        matching = checkout_factory(
            is_enabled=True,
            layout=PaymentLinkCheckout.Layout.COMPACT,
            customer_account_mode=(
                PaymentLinkCheckout.CustomerAccountMode.OPTIONAL
            ),
            locale="en-US",
        )
        checkout_factory(
            is_enabled=True,
            layout=PaymentLinkCheckout.Layout.STANDARD,
            customer_account_mode=(
                PaymentLinkCheckout.CustomerAccountMode.OPTIONAL
            ),
            locale="en-US",
        )

        results = PaymentLinkCheckoutSelector.filter(
            is_enabled=True,
            layout=PaymentLinkCheckout.Layout.COMPACT,
            customer_account_mode=(
                PaymentLinkCheckout.CustomerAccountMode.OPTIONAL
            ),
            locale="en-US",
        )

        assert list(results) == [matching]

    def test_filter_preserves_explicit_false_values(self, checkout_factory):
        matching = checkout_factory(
            is_enabled=False,
            allow_customer_note=False,
            allow_save_payment_method=False,
        )
        checkout_factory(
            is_enabled=True,
            allow_customer_note=False,
            allow_save_payment_method=False,
        )
        checkout_factory(
            is_enabled=False,
            allow_customer_note=True,
            allow_save_payment_method=False,
        )

        results = PaymentLinkCheckoutSelector.filter(
            is_enabled=False,
            allow_customer_note=False,
            allow_save_payment_method=False,
        )

        assert list(results) == [matching]

    def test_filter_can_scope_by_payment_link(self, checkout_factory):
        matching = checkout_factory()
        checkout_factory()

        results = PaymentLinkCheckoutSelector.filter(
            payment_link_id=matching.payment_link_id,
        )

        assert list(results) == [matching]

    def test_filter_with_no_arguments_returns_all(self, checkout_factory):
        first = checkout_factory()
        second = checkout_factory()

        results = PaymentLinkCheckoutSelector.filter()

        assert set(results) == {first, second}

    def test_filter_can_combine_tenant_and_configuration_fields(
        self,
        checkout_factory,
        organization_id,
        context_id,
    ):
        matching = checkout_factory(
            organization_id=organization_id,
            context_id=context_id,
            is_enabled=True,
            require_terms_acceptance=True,
            terms_url="https://example.com/terms",
        )
        checkout_factory(
            organization_id=organization_id,
            context_id=context_id,
            is_enabled=False,
            require_terms_acceptance=True,
            terms_url="https://example.com/terms",
        )

        results = PaymentLinkCheckoutSelector.filter(
            organization_id=organization_id,
            context_id=context_id,
            is_enabled=True,
            require_terms_acceptance=True,
        )

        assert list(results) == [matching]


class TestPaymentLinkCheckoutSelectorOrdering:
    def test_get_recent_returns_newest_first(self, checkout_factory):
        first = checkout_factory()
        second = checkout_factory()
        third = checkout_factory()

        results = list(PaymentLinkCheckoutSelector.get_recent())

        assert results == [third, second, first]

    def test_get_recent_respects_limit(self, checkout_factory):
        checkout_factory()
        second = checkout_factory()
        third = checkout_factory()

        results = list(PaymentLinkCheckoutSelector.get_recent(limit=2))

        assert results == [third, second]

    def test_get_recent_can_be_scoped_to_organization(
        self,
        checkout_factory,
        organization_id,
    ):
        matching = checkout_factory(organization_id=organization_id)
        checkout_factory()

        results = PaymentLinkCheckoutSelector.get_recent(
            organization_id=organization_id,
        )

        assert list(results) == [matching]

    def test_get_oldest_returns_oldest_first(self, checkout_factory):
        first = checkout_factory()
        second = checkout_factory()
        third = checkout_factory()

        results = list(PaymentLinkCheckoutSelector.get_oldest())

        assert results == [first, second, third]

    def test_get_oldest_respects_limit(self, checkout_factory):
        first = checkout_factory()
        checkout_factory()
        checkout_factory()

        results = list(PaymentLinkCheckoutSelector.get_oldest(limit=1))

        assert results == [first]

    def test_get_oldest_can_be_scoped_to_organization(
        self,
        checkout_factory,
        organization_id,
    ):
        matching = checkout_factory(organization_id=organization_id)
        checkout_factory()

        results = PaymentLinkCheckoutSelector.get_oldest(
            organization_id=organization_id,
        )

        assert list(results) == [matching]


class TestPaymentLinkCheckoutSelectorCounts:
    def test_count_all(self, checkout_factory):
        checkout_factory()
        checkout_factory()
        checkout_factory()

        assert PaymentLinkCheckoutSelector.count_all() == 3

    def test_count_for_organization(
        self,
        checkout_factory,
        organization_id,
    ):
        checkout_factory(organization_id=organization_id)
        checkout_factory(organization_id=organization_id)
        checkout_factory()

        assert (
            PaymentLinkCheckoutSelector.count_for_organization(
                organization_id
            )
            == 2
        )

    def test_count_enabled(self, checkout_factory):
        checkout_factory(is_enabled=True)
        checkout_factory(is_enabled=True)
        checkout_factory(is_enabled=False)

        assert PaymentLinkCheckoutSelector.count_enabled() == 2

    def test_count_disabled(self, checkout_factory):
        checkout_factory(is_enabled=False)
        checkout_factory(is_enabled=True)

        assert PaymentLinkCheckoutSelector.count_disabled() == 1

    def test_count_by_layout(self, checkout_factory):
        checkout_factory(layout=PaymentLinkCheckout.Layout.COMPACT)
        checkout_factory(layout=PaymentLinkCheckout.Layout.COMPACT)
        checkout_factory(layout=PaymentLinkCheckout.Layout.STANDARD)

        assert (
            PaymentLinkCheckoutSelector.count_by_layout(
                PaymentLinkCheckout.Layout.COMPACT
            )
            == 2
        )

    def test_count_requiring_terms_acceptance(self, checkout_factory):
        checkout_factory(
            require_terms_acceptance=True,
            terms_url="https://example.com/terms",
        )
        checkout_factory(require_terms_acceptance=False)

        assert (
            PaymentLinkCheckoutSelector.count_requiring_terms_acceptance()
            == 1
        )

    def test_count_requiring_privacy_policy_acceptance(self, checkout_factory):
        checkout_factory(
            require_privacy_policy_acceptance=True,
            privacy_policy_url="https://example.com/privacy",
        )
        checkout_factory(require_privacy_policy_acceptance=False)

        assert (
            PaymentLinkCheckoutSelector.count_requiring_privacy_policy_acceptance()
            == 1
        )


class TestPaymentLinkCheckoutSelectorStatistics:
    def test_get_statistics_returns_expected_aggregate_counts(
        self,
        checkout_factory,
    ):
        checkout_factory(
            is_enabled=True,
            layout=PaymentLinkCheckout.Layout.STANDARD,
            customer_account_mode=(
                PaymentLinkCheckout.CustomerAccountMode.GUEST_ONLY
            ),
            phone_collection_mode=(
                PaymentLinkCheckout.PhoneCollectionMode.OPTIONAL
            ),
            billing_address_collection=(
                PaymentLinkCheckout.AddressCollectionMode.DISABLED
            ),
            shipping_address_collection=(
                PaymentLinkCheckout.AddressCollectionMode.DISABLED
            ),
        )
        checkout_factory(
            is_enabled=False,
            layout=PaymentLinkCheckout.Layout.COMPACT,
            customer_account_mode=(
                PaymentLinkCheckout.CustomerAccountMode.REQUIRED
            ),
            phone_collection_mode=(
                PaymentLinkCheckout.PhoneCollectionMode.REQUIRED
            ),
            billing_address_collection=(
                PaymentLinkCheckout.AddressCollectionMode.REQUIRED
            ),
            shipping_address_collection=(
                PaymentLinkCheckout.AddressCollectionMode.OPTIONAL
            ),
            allow_customer_note=True,
            allow_save_payment_method=True,
            customer_note_required=True,
            require_terms_acceptance=True,
            terms_url="https://example.com/terms",
            require_privacy_policy_acceptance=True,
            privacy_policy_url="https://example.com/privacy",
            checkout_expiration_minutes=30,
        )

        statistics = PaymentLinkCheckoutSelector.get_statistics()

        assert statistics["total"] == 2
        assert statistics["enabled"] == 1
        assert statistics["disabled"] == 1
        assert statistics["layouts"] == {
            PaymentLinkCheckout.Layout.STANDARD: 1,
            PaymentLinkCheckout.Layout.COMPACT: 1,
            PaymentLinkCheckout.Layout.EXPANDED: 0,
        }
        assert statistics["customer_account_modes"] == {
            PaymentLinkCheckout.CustomerAccountMode.GUEST_ONLY: 1,
            PaymentLinkCheckout.CustomerAccountMode.OPTIONAL: 0,
            PaymentLinkCheckout.CustomerAccountMode.REQUIRED: 1,
        }
        assert statistics["phone_collection_modes"] == {
            PaymentLinkCheckout.PhoneCollectionMode.DISABLED: 0,
            PaymentLinkCheckout.PhoneCollectionMode.OPTIONAL: 1,
            PaymentLinkCheckout.PhoneCollectionMode.REQUIRED: 1,
        }
        assert statistics["billing_address_collection_modes"] == {
            PaymentLinkCheckout.AddressCollectionMode.DISABLED: 1,
            PaymentLinkCheckout.AddressCollectionMode.OPTIONAL: 0,
            PaymentLinkCheckout.AddressCollectionMode.REQUIRED: 1,
        }
        assert statistics["shipping_address_collection_modes"] == {
            PaymentLinkCheckout.AddressCollectionMode.DISABLED: 1,
            PaymentLinkCheckout.AddressCollectionMode.OPTIONAL: 1,
            PaymentLinkCheckout.AddressCollectionMode.REQUIRED: 0,
        }
        assert statistics["requiring_terms_acceptance"] == 1
        assert statistics["requiring_privacy_policy_acceptance"] == 1
        assert statistics["allowing_customer_notes"] == 1
        assert statistics["allowing_saved_payment_methods"] == 1
        assert statistics["with_checkout_expiration"] == 1

    def test_get_statistics_can_be_scoped_to_organization(
        self,
        checkout_factory,
        organization_id,
    ):
        checkout_factory(
            organization_id=organization_id,
            is_enabled=True,
        )
        checkout_factory(
            organization_id=organization_id,
            is_enabled=False,
        )
        checkout_factory(is_enabled=True)

        statistics = PaymentLinkCheckoutSelector.get_statistics(
            organization_id=organization_id,
        )

        assert statistics["total"] == 2
        assert statistics["enabled"] == 1
        assert statistics["disabled"] == 1

    def test_get_statistics_can_be_scoped_to_context(
        self,
        checkout_factory,
        organization_id,
        context_id,
    ):
        checkout_factory(
            organization_id=organization_id,
            context_id=context_id,
            is_enabled=True,
        )
        checkout_factory(
            organization_id=organization_id,
            context_id=context_id,
            is_enabled=False,
        )
        checkout_factory(
            organization_id=organization_id,
            context_id=uuid.uuid4(),
            is_enabled=True,
        )

        statistics = PaymentLinkCheckoutSelector.get_statistics(
            organization_id=organization_id,
            context_id=context_id,
        )

        assert statistics["total"] == 2
        assert statistics["enabled"] == 1
        assert statistics["disabled"] == 1

    def test_get_statistics_returns_zero_counts_for_empty_queryset(self):
        statistics = PaymentLinkCheckoutSelector.get_statistics(
            organization_id=uuid.uuid4(),
        )

        assert statistics["total"] == 0
        assert statistics["enabled"] == 0
        assert statistics["disabled"] == 0
        assert statistics["requiring_terms_acceptance"] == 0
        assert statistics["requiring_privacy_policy_acceptance"] == 0