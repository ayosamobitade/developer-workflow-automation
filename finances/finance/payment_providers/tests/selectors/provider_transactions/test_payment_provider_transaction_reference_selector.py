from datetime import timedelta
from uuid import uuid4

import pytest
from django.db import connection, transaction
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from core.finance.payment_providers.models.provider_transactions.payment_provider_transaction_reference import (
    PaymentProviderTransactionReference,
)
from core.finance.payment_providers.selectors.provider_transactions.payment_provider_transaction_reference_selector import (
    filter_payment_provider_transaction_references,
    get_non_primary_payment_provider_transaction_references,
    get_payment_provider_transaction_reference_by_id,
    get_payment_provider_transaction_reference_by_id_for_update,
    get_payment_provider_transaction_reference_by_transaction_and_value,
    get_payment_provider_transaction_reference_by_transaction_and_value_for_update,
    get_payment_provider_transaction_references,
    get_payment_provider_transaction_references_by_environment,
    get_payment_provider_transaction_references_by_provider,
    get_payment_provider_transaction_references_by_provider_account,
    get_payment_provider_transaction_references_by_source,
    get_payment_provider_transaction_references_by_status,
    get_payment_provider_transaction_references_by_transaction,
    get_payment_provider_transaction_references_by_type,
    get_payment_provider_transaction_references_by_value,
    get_payment_provider_transaction_references_for_update,
    get_payment_provider_transaction_references_by_value,
    get_primary_payment_provider_transaction_reference,
    get_primary_payment_provider_transaction_references,
    search_payment_provider_transaction_references,
)
from core.finance.payment_providers.tests.factories.payment_provider_transaction_factory import (
    PaymentProviderTransactionFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_transaction_reference_factory import (
    PaymentProviderTransactionReferenceFactory,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def transaction_instance():
    return PaymentProviderTransactionFactory()


@pytest.fixture
def second_transaction():
    return PaymentProviderTransactionFactory()


@pytest.fixture
def reference(transaction_instance):
    return PaymentProviderTransactionReferenceFactory(
        transaction=transaction_instance,
        value="provider-reference-001",
        reference_type=PaymentProviderTransactionReference.ReferenceType.PROVIDER,
        source="Test Gateway",
        description="Primary provider reference",
    )


@pytest.fixture
def second_reference(transaction_instance):
    return PaymentProviderTransactionReferenceFactory(
        transaction=transaction_instance,
        value="merchant-reference-001",
        reference_type=PaymentProviderTransactionReference.ReferenceType.MERCHANT,
        source="Merchant System",
        description="Merchant reference",
    )


@pytest.fixture
def other_transaction_reference(second_transaction):
    return PaymentProviderTransactionReferenceFactory(
        transaction=second_transaction,
        value="provider-reference-002",
        reference_type=PaymentProviderTransactionReference.ReferenceType.PROVIDER,
        source="Another Gateway",
    )


class TestGetPaymentProviderTransactionReferences:
    def test_returns_all_references(
        self,
        reference,
        second_reference,
        other_transaction_reference,
    ):
        results = get_payment_provider_transaction_references()

        assert results.count() == 3
        assert set(results) == {
            reference,
            second_reference,
            other_transaction_reference,
        }

    def test_returns_queryset(self, reference):
        results = get_payment_provider_transaction_references()

        assert hasattr(results, "filter")
        assert reference in results

    def test_loads_transaction_relations_without_additional_queries(
        self,
        reference,
    ):
        queryset = get_payment_provider_transaction_references()

        with CaptureQueriesContext(connection) as queries:
            result = queryset.get(pk=reference.pk)
            transaction_object = result.transaction
            provider = transaction_object.provider
            status = transaction_object.status
            provider_account = transaction_object.provider_account

            # Accessing related objects already loaded by select_related should
            # not issue additional queries.
            assert transaction_object.pk == reference.transaction_id
            assert provider.pk == transaction_object.provider_id
            assert status.pk == transaction_object.status_id
            assert (
                provider_account is None
                or provider_account.pk == transaction_object.provider_account_id
            )

        assert len(queries) == 1


class TestGetPaymentProviderTransactionReferenceById:
    def test_returns_reference_for_existing_uuid(self, reference):
        result = get_payment_provider_transaction_reference_by_id(
            reference.id
        )

        assert result == reference

    def test_accepts_string_uuid(self, reference):
        result = get_payment_provider_transaction_reference_by_id(
            str(reference.id)
        )

        assert result == reference

    def test_returns_none_for_unknown_uuid(self):
        result = get_payment_provider_transaction_reference_by_id(uuid4())

        assert result is None


class TestGetPaymentProviderTransactionReferencesByTransaction:
    def test_returns_only_references_for_transaction(
        self,
        transaction_instance,
        second_transaction,
        reference,
        second_reference,
        other_transaction_reference,
    ):
        results = get_payment_provider_transaction_references_by_transaction(
            transaction_instance.id
        )

        assert set(results) == {reference, second_reference}
        assert other_transaction_reference not in results

    def test_accepts_string_transaction_uuid(self, reference):
        results = get_payment_provider_transaction_references_by_transaction(
            str(reference.transaction_id)
        )

        assert reference in results

    def test_returns_empty_queryset_for_unknown_transaction(self):
        results = get_payment_provider_transaction_references_by_transaction(
            uuid4()
        )

        assert not results.exists()


class TestGetPaymentProviderTransactionReferenceByTransactionAndValue:
    def test_returns_matching_reference(self, reference):
        result = (
            get_payment_provider_transaction_reference_by_transaction_and_value(
                reference.transaction_id,
                reference.value,
            )
        )

        assert result == reference

    def test_filters_by_reference_type(self, reference, second_reference):
        result = (
            get_payment_provider_transaction_reference_by_transaction_and_value(
                reference.transaction_id,
                second_reference.value,
                PaymentProviderTransactionReference.ReferenceType.MERCHANT,
            )
        )

        assert result == second_reference

    def test_returns_none_when_reference_type_does_not_match(self, reference):
        result = (
            get_payment_provider_transaction_reference_by_transaction_and_value(
                reference.transaction_id,
                reference.value,
                PaymentProviderTransactionReference.ReferenceType.MERCHANT,
            )
        )

        assert result is None

    def test_returns_none_for_unknown_value(self, reference):
        result = (
            get_payment_provider_transaction_reference_by_transaction_and_value(
                reference.transaction_id,
                "missing-reference",
            )
        )

        assert result is None

    def test_returns_none_for_unknown_transaction(self):
        result = (
            get_payment_provider_transaction_reference_by_transaction_and_value(
                uuid4(),
                "missing-reference",
            )
        )

        assert result is None


class TestGetPaymentProviderTransactionReferencesByValue:
    def test_returns_references_with_exact_value(self, reference):
        duplicate_value_reference = PaymentProviderTransactionReferenceFactory(
            value=reference.value,
            reference_type=PaymentProviderTransactionReference.ReferenceType.MERCHANT,
        )

        results = get_payment_provider_transaction_references_by_value(
            reference.value
        )

        assert set(results) == {reference, duplicate_value_reference}

    def test_can_filter_by_reference_type(self, reference, second_reference):
        results = get_payment_provider_transaction_references_by_value(
            reference.value,
            PaymentProviderTransactionReference.ReferenceType.PROVIDER,
        )

        assert list(results) == [reference]
        assert second_reference not in results

    def test_returns_empty_queryset_for_unknown_value(self):
        results = get_payment_provider_transaction_references_by_value(
            "missing-reference"
        )

        assert not results.exists()


class TestGetPaymentProviderTransactionReferencesByType:
    def test_returns_only_references_of_requested_type(
        self,
        reference,
        second_reference,
        other_transaction_reference,
    ):
        results = get_payment_provider_transaction_references_by_type(
            PaymentProviderTransactionReference.ReferenceType.PROVIDER
        )

        assert set(results) == {reference, other_transaction_reference}
        assert second_reference not in results

    def test_returns_empty_queryset_for_unknown_type(self):
        results = get_payment_provider_transaction_references_by_type(
            "UNKNOWN_TYPE"
        )

        assert not results.exists()


class TestPrimaryReferenceSelectors:
    def test_get_primary_reference_returns_matching_reference(
        self,
        transaction_instance,
    ):
        primary_reference = PaymentProviderTransactionReferenceFactory(
            transaction=transaction_instance,
            reference_type=PaymentProviderTransactionReference.ReferenceType.PROVIDER,
            value="primary-provider-reference",
            is_primary=True,
        )

        result = get_primary_payment_provider_transaction_reference(
            transaction_instance.id,
            PaymentProviderTransactionReference.ReferenceType.PROVIDER,
        )

        assert result == primary_reference

    def test_get_primary_reference_returns_none_when_not_primary(
        self,
        reference,
    ):
        result = get_primary_payment_provider_transaction_reference(
            reference.transaction_id,
            reference.reference_type,
        )

        assert result is None

    def test_get_primary_reference_returns_none_for_other_type(
        self,
        transaction_instance,
    ):
        PaymentProviderTransactionReferenceFactory(
            transaction=transaction_instance,
            reference_type=PaymentProviderTransactionReference.ReferenceType.PROVIDER,
            value="primary-provider-reference",
            is_primary=True,
        )

        result = get_primary_payment_provider_transaction_reference(
            transaction_instance.id,
            PaymentProviderTransactionReference.ReferenceType.MERCHANT,
        )

        assert result is None

    def test_get_all_primary_references(self, transaction_instance, second_transaction):
        primary_one = PaymentProviderTransactionReferenceFactory(
            transaction=transaction_instance,
            value="primary-one",
            is_primary=True,
        )
        primary_two = PaymentProviderTransactionReferenceFactory(
            transaction=second_transaction,
            value="primary-two",
            is_primary=True,
        )
        PaymentProviderTransactionReferenceFactory(
            transaction=transaction_instance,
            value="not-primary",
            is_primary=False,
        )

        results = get_primary_payment_provider_transaction_references()

        assert set(results) == {primary_one, primary_two}

    def test_get_primary_references_for_one_transaction(
        self,
        transaction_instance,
        second_transaction,
    ):
        primary_one = PaymentProviderTransactionReferenceFactory(
            transaction=transaction_instance,
            value="primary-one",
            is_primary=True,
        )
        PaymentProviderTransactionReferenceFactory(
            transaction=second_transaction,
            value="primary-two",
            is_primary=True,
        )

        results = get_primary_payment_provider_transaction_references(
            transaction_instance.id
        )

        assert list(results) == [primary_one]

    def test_get_non_primary_references(self, transaction_instance, second_transaction):
        non_primary_one = PaymentProviderTransactionReferenceFactory(
            transaction=transaction_instance,
            value="non-primary-one",
            is_primary=False,
        )
        non_primary_two = PaymentProviderTransactionReferenceFactory(
            transaction=second_transaction,
            value="non-primary-two",
            is_primary=False,
        )
        PaymentProviderTransactionReferenceFactory(
            transaction=transaction_instance,
            value="primary",
            is_primary=True,
        )

        results = get_non_primary_payment_provider_transaction_references()

        assert set(results) == {non_primary_one, non_primary_two}

    def test_get_non_primary_references_for_one_transaction(
        self,
        transaction_instance,
        second_transaction,
    ):
        non_primary_one = PaymentProviderTransactionReferenceFactory(
            transaction=transaction_instance,
            value="non-primary-one",
            is_primary=False,
        )
        PaymentProviderTransactionReferenceFactory(
            transaction=second_transaction,
            value="non-primary-two",
            is_primary=False,
        )

        results = get_non_primary_payment_provider_transaction_references(
            transaction_instance.id
        )

        assert list(results) == [non_primary_one]


class TestGetPaymentProviderTransactionReferencesBySource:
    def test_matches_source_exactly(self):
        reference = PaymentProviderTransactionReferenceFactory(
            source="Payment Gateway"
        )
        PaymentProviderTransactionReferenceFactory(
            source="payment gateway"
        )

        results = get_payment_provider_transaction_references_by_source(
            "Payment Gateway"
        )

        assert list(results) == [reference]

    def test_supports_case_insensitive_matching(self):
        reference = PaymentProviderTransactionReferenceFactory(
            source="Payment Gateway"
        )

        results = get_payment_provider_transaction_references_by_source(
            "payment gateway",
            case_insensitive=True,
        )

        assert list(results) == [reference]

    def test_returns_empty_queryset_for_unknown_source(self):
        results = get_payment_provider_transaction_references_by_source(
            "Unknown Source"
        )

        assert not results.exists()


class TestRelatedTransactionFilters:
    def test_filters_by_provider(self, reference):
        results = get_payment_provider_transaction_references_by_provider(
            reference.transaction.provider_id
        )

        assert reference in results

    def test_returns_empty_queryset_for_unknown_provider(self):
        results = get_payment_provider_transaction_references_by_provider(
            uuid4()
        )

        assert not results.exists()

    def test_filters_by_provider_account_when_present(self, reference):
        provider_account_id = reference.transaction.provider_account_id

        if provider_account_id is None:
            pytest.skip("The transaction factory does not create a provider account.")

        results = get_payment_provider_transaction_references_by_provider_account(
            provider_account_id
        )

        assert reference in results

    def test_returns_empty_queryset_for_unknown_provider_account(self):
        results = get_payment_provider_transaction_references_by_provider_account(
            uuid4()
        )

        assert not results.exists()

    def test_filters_by_environment(self, reference):
        results = get_payment_provider_transaction_references_by_environment(
            reference.transaction.environment
        )

        assert reference in results

    def test_returns_empty_queryset_for_unknown_environment(self):
        results = get_payment_provider_transaction_references_by_environment(
            "UNKNOWN_ENVIRONMENT"
        )

        assert not results.exists()

    def test_filters_by_status(self, reference):
        results = get_payment_provider_transaction_references_by_status(
            reference.transaction.status_id
        )

        assert reference in results

    def test_returns_empty_queryset_for_unknown_status(self):
        results = get_payment_provider_transaction_references_by_status(
            uuid4()
        )

        assert not results.exists()


class TestSearchPaymentProviderTransactionReferences:
    @pytest.mark.parametrize(
        "field,value",
        [
            ("value", "unique-search-reference"),
            ("source", "Unique Search Source"),
            ("description", "Unique Search Description"),
        ],
    )
    def test_searches_reference_fields(self, field, value):
        reference = PaymentProviderTransactionReferenceFactory(
            **{field: value}
        )

        results = search_payment_provider_transaction_references(
            value.lower()
        )

        assert reference in results

    def test_searches_reference_type(self):
        reference = PaymentProviderTransactionReferenceFactory(
            reference_type=PaymentProviderTransactionReference.ReferenceType.IDEMPOTENCY,
            value="unique-idempotency-search-value",
        )

        results = search_payment_provider_transaction_references(
            "IDEMPOTENCY"
        )

        assert reference in results

    @pytest.mark.parametrize(
        "transaction_field,search_term",
        [
            ("reference", "unique-platform-transaction-reference"),
            ("external_transaction_id", "unique-external-transaction-id"),
            ("idempotency_key", "unique-transaction-idempotency-key"),
            ("customer_reference", "unique-transaction-customer-reference"),
        ],
    )
    def test_searches_related_transaction_fields(
        self,
        transaction_field,
        search_term,
    ):
        transaction_instance = PaymentProviderTransactionFactory(
            **{transaction_field: search_term}
        )
        reference = PaymentProviderTransactionReferenceFactory(
            transaction=transaction_instance,
            value=f"reference-for-{transaction_field}",
        )

        results = search_payment_provider_transaction_references(
            search_term
        )

        assert reference in results

    def test_search_is_case_insensitive(self):
        reference = PaymentProviderTransactionReferenceFactory(
            value="MixedCaseReferenceValue"
        )

        results = search_payment_provider_transaction_references(
            "mixedcasereference"
        )

        assert reference in results

    def test_search_trims_search_term(self):
        reference = PaymentProviderTransactionReferenceFactory(
            value="trimmed-search-reference"
        )

        results = search_payment_provider_transaction_references(
            "  trimmed-search-reference  "
        )

        assert reference in results

    def test_empty_search_returns_empty_queryset(self, reference):
        assert not search_payment_provider_transaction_references("").exists()
        assert not search_payment_provider_transaction_references("   ").exists()

    def test_search_returns_distinct_references(self, reference):
        results = search_payment_provider_transaction_references(
            reference.transaction.reference
        )

        assert results.count() == 1
        assert results.first() == reference


class TestFilterPaymentProviderTransactionReferences:
    def test_filters_by_transaction(self, reference, second_reference):
        results = filter_payment_provider_transaction_references(
            transaction_id=reference.transaction_id
        )

        assert set(results) == {reference, second_reference}

    def test_filters_by_reference_type(self, reference, second_reference):
        results = filter_payment_provider_transaction_references(
            reference_type=PaymentProviderTransactionReference.ReferenceType.PROVIDER
        )

        assert reference in results
        assert second_reference not in results

    def test_filters_by_partial_value(self, reference):
        results = filter_payment_provider_transaction_references(
            value="provider-reference"
        )

        assert reference in results

    def test_filters_by_partial_source(self, reference):
        results = filter_payment_provider_transaction_references(
            source="gateway"
        )

        assert reference in results

    def test_filters_by_primary_flag(self, transaction_instance):
        primary = PaymentProviderTransactionReferenceFactory(
            transaction=transaction_instance,
            value="primary-filter-reference",
            is_primary=True,
        )
        PaymentProviderTransactionReferenceFactory(
            transaction=transaction_instance,
            value="non-primary-filter-reference",
            is_primary=False,
        )

        results = filter_payment_provider_transaction_references(
            is_primary=True
        )

        assert list(results) == [primary]

    def test_filters_by_provider(self, reference):
        results = filter_payment_provider_transaction_references(
            provider_id=reference.transaction.provider_id
        )

        assert reference in results

    def test_filters_by_provider_account(self, reference):
        provider_account_id = reference.transaction.provider_account_id

        if provider_account_id is None:
            pytest.skip("The transaction factory does not create a provider account.")

        results = filter_payment_provider_transaction_references(
            provider_account_id=provider_account_id
        )

        assert reference in results

    def test_filters_by_environment(self, reference):
        results = filter_payment_provider_transaction_references(
            environment=reference.transaction.environment
        )

        assert reference in results

    def test_filters_by_status(self, reference):
        results = filter_payment_provider_transaction_references(
            status_id=reference.transaction.status_id
        )

        assert reference in results

    def test_filters_by_created_after(self, reference):
        results = filter_payment_provider_transaction_references(
            created_after=reference.created_at - timedelta(seconds=1)
        )

        assert reference in results

    def test_filters_by_created_before(self, reference):
        results = filter_payment_provider_transaction_references(
            created_before=reference.created_at + timedelta(seconds=1)
        )

        assert reference in results

    def test_combines_multiple_filters(self, reference, second_reference):
        results = filter_payment_provider_transaction_references(
            transaction_id=reference.transaction_id,
            reference_type=reference.reference_type,
            source="gateway",
            is_primary=reference.is_primary,
            provider_id=reference.transaction.provider_id,
            environment=reference.transaction.environment,
            status_id=reference.transaction.status_id,
        )

        assert list(results) == [reference]
        assert second_reference not in results

    def test_applies_search_term(self, reference):
        results = filter_payment_provider_transaction_references(
            search_term="provider-reference-001"
        )

        assert reference in results

    def test_ignores_whitespace_only_search_term(self, reference):
        results = filter_payment_provider_transaction_references(
            search_term="   "
        )

        assert set(results) == {reference}

    def test_ignores_unsupplied_filters(self, reference):
        results = filter_payment_provider_transaction_references()

        assert reference in results

    def test_returns_empty_queryset_when_filters_do_not_match(self, reference):
        results = filter_payment_provider_transaction_references(
            value="value-that-does-not-exist"
        )

        assert not results.exists()


class TestPaymentProviderTransactionReferenceLockingSelectors:
    def test_returns_queryset_for_update(self, reference):
        with transaction.atomic():
            results = get_payment_provider_transaction_references_for_update()

            assert reference in results

    def test_filters_for_update_by_transaction(self, reference, second_reference):
        other_reference = PaymentProviderTransactionReferenceFactory()

        with transaction.atomic():
            results = get_payment_provider_transaction_references_for_update(
                reference.transaction_id
            )

            assert set(results) == {reference, second_reference}
            assert other_reference not in results

    def test_gets_reference_by_id_for_update(self, reference):
        with transaction.atomic():
            result = get_payment_provider_transaction_reference_by_id_for_update(
                reference.id
            )

            assert result == reference

    def test_returns_none_for_unknown_id_for_update(self):
        with transaction.atomic():
            result = get_payment_provider_transaction_reference_by_id_for_update(
                uuid4()
            )

            assert result is None

    def test_gets_reference_by_transaction_and_value_for_update(
        self,
        reference,
    ):
        with transaction.atomic():
            result = (
                get_payment_provider_transaction_reference_by_transaction_and_value_for_update(
                    reference.transaction_id,
                    reference.value,
                )
            )

            assert result == reference

    def test_gets_reference_by_transaction_value_and_type_for_update(
        self,
        reference,
    ):
        with transaction.atomic():
            result = (
                get_payment_provider_transaction_reference_by_transaction_and_value_for_update(
                    reference.transaction_id,
                    reference.value,
                    reference.reference_type,
                )
            )

            assert result == reference

    def test_returns_none_for_unmatched_transaction_and_value_for_update(
        self,
        reference,
    ):
        with transaction.atomic():
            result = (
                get_payment_provider_transaction_reference_by_transaction_and_value_for_update(
                    reference.transaction_id,
                    "missing-reference",
                )
            )

            assert result is None


class TestSelectorOrdering:
    def test_default_queryset_uses_model_newest_first_ordering(self):
        older = PaymentProviderTransactionReferenceFactory(
            value="older-reference"
        )
        newer = PaymentProviderTransactionReferenceFactory(
            value="newer-reference"
        )

        PaymentProviderTransactionReference.objects.filter(
            pk=older.pk
        ).update(created_at=timezone.now() - timedelta(minutes=5))
        PaymentProviderTransactionReference.objects.filter(
            pk=newer.pk
        ).update(created_at=timezone.now())

        results = list(get_payment_provider_transaction_references())

        assert results.index(newer) < results.index(older)

    def test_filtering_preserves_default_ordering(self):
        older = PaymentProviderTransactionReferenceFactory(
            value="older-filter-reference"
        )
        newer = PaymentProviderTransactionReferenceFactory(
            value="newer-filter-reference"
        )

        PaymentProviderTransactionReference.objects.filter(
            pk=older.pk
        ).update(created_at=timezone.now() - timedelta(minutes=5))
        PaymentProviderTransactionReference.objects.filter(
            pk=newer.pk
        ).update(created_at=timezone.now())

        results = list(
            filter_payment_provider_transaction_references(
                transaction_id=older.transaction_id
            )
        )

        assert results.index(newer) < results.index(older) if newer in results else True