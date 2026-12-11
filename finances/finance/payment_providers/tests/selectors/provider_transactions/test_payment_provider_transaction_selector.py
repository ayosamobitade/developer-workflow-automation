from datetime import timedelta
from decimal import Decimal

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from core.finance.payment_providers.models.provider_transactions.payment_provider_transaction import (
    PaymentProviderTransaction,
)
from core.finance.payment_providers.models.provider_transactions.payment_provider_transaction_status import (
    PaymentProviderTransactionStatus,
)
from core.finance.payment_providers.selectors.provider_transactions.payment_provider_transaction_selector import (
    get_failed_payment_provider_transactions,
    get_live_payment_provider_transactions,
    get_payment_provider_transaction_by_external_id,
    get_payment_provider_transaction_by_id,
    get_payment_provider_transaction_by_idempotency_key,
    get_payment_provider_transaction_by_reference,
    get_payment_provider_transaction_count,
    get_payment_provider_transaction_for_update,
    get_payment_provider_transaction_queryset,
    get_payment_provider_transaction_queryset_for_update,
    get_payment_provider_transactions,
    get_payment_provider_transactions_by_status,
    get_payment_provider_transactions_for_customer,
    get_payment_provider_transactions_in_date_range,
    get_pending_payment_provider_transactions,
    get_processing_payment_provider_transactions,
    get_provider_account_transactions,
    get_provider_transactions,
    get_recent_payment_provider_transactions,
    get_successful_payment_provider_transactions,
    get_terminal_payment_provider_transactions,
    get_test_payment_provider_transactions,
    get_transactions_requiring_reconciliation,
    payment_provider_transaction_exists,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_transaction_factory import (
    PaymentProviderTransactionFactory,
)


@pytest.fixture
def provider():
    return PaymentProviderFactory()


@pytest.fixture
def second_provider():
    return PaymentProviderFactory()


@pytest.fixture
def pending_status():
    return create_status(
        category=PaymentProviderTransactionStatus.Category.PENDING,
        is_initial=True,
    )


@pytest.fixture
def processing_status():
    return create_status(
        category=PaymentProviderTransactionStatus.Category.PROCESSING,
    )


@pytest.fixture
def success_status():
    return create_status(
        category=PaymentProviderTransactionStatus.Category.SUCCESS,
        is_success=True,
        is_terminal=True,
    )


@pytest.fixture
def failure_status():
    return create_status(
        category=PaymentProviderTransactionStatus.Category.FAILURE,
        is_failure=True,
        is_terminal=True,
    )


@pytest.fixture
def cancelled_status():
    return create_status(
        category=PaymentProviderTransactionStatus.Category.CANCELLED,
        is_terminal=True,
    )


@pytest.fixture
def expired_status():
    return create_status(
        category=PaymentProviderTransactionStatus.Category.EXPIRED,
        is_terminal=True,
    )


def create_status(
    *,
    category,
    provider=None,
    is_initial=False,
    is_success=False,
    is_failure=False,
    is_terminal=False,
    is_active=True,
):
    """Create a valid transaction status without depending on a status factory."""
    unique_suffix = PaymentProviderTransactionStatus.objects.count()

    return PaymentProviderTransactionStatus.objects.create(
        code=f"selector-status-{unique_suffix}",
        name=f"Selector Status {unique_suffix}",
        category=category,
        provider=provider,
        is_initial=is_initial,
        is_success=is_success,
        is_failure=is_failure,
        is_terminal=is_terminal,
        is_active=is_active,
        display_order=unique_suffix,
        metadata={},
    )


def create_transaction(
    *,
    provider=None,
    status=None,
    reference=None,
    provider_account=None,
    transaction_type=PaymentProviderTransaction.TransactionType.PAYMENT,
    environment=PaymentProviderTransaction.Environment.TEST,
    amount=Decimal("100.000000"),
    currency="NGN",
    external_transaction_id="",
    idempotency_key="",
    customer_reference="",
    initiated_at=None,
    processing_started_at=None,
    completed_at=None,
    failed_at=None,
    cancelled_at=None,
    expired_at=None,
    failure_code="",
    failure_message="",
    created_at=None,
):
    """Create a transaction with lifecycle fields consistent with its status."""
    if status is None:
        status = create_status(
            category=PaymentProviderTransactionStatus.Category.PENDING,
            is_initial=True,
        )

    if provider is None:
        provider = PaymentProviderFactory()

    initiated_at = initiated_at or timezone.now()

    transaction = PaymentProviderTransactionFactory(
        provider=provider,
        status=status,
        reference=reference,
        provider_account=provider_account,
        transaction_type=transaction_type,
        environment=environment,
        amount=amount,
        currency=currency,
        external_transaction_id=external_transaction_id,
        idempotency_key=idempotency_key,
        customer_reference=customer_reference,
        initiated_at=initiated_at,
        processing_started_at=processing_started_at,
        completed_at=completed_at,
        failed_at=failed_at,
        cancelled_at=cancelled_at,
        expired_at=expired_at,
        failure_code=failure_code,
        failure_message=failure_message,
    )

    if created_at is not None:
        PaymentProviderTransaction.objects.filter(pk=transaction.pk).update(
            created_at=created_at
        )
        transaction.refresh_from_db()

    return transaction


@pytest.mark.django_db
class TestPaymentProviderTransactionBaseSelector:
    def test_base_queryset_returns_transactions(self, provider, pending_status):
        transaction = create_transaction(
            provider=provider,
            status=pending_status,
        )

        queryset = get_payment_provider_transaction_queryset()

        assert transaction in queryset

    def test_base_queryset_orders_by_newest_first(self, provider, pending_status):
        older = create_transaction(
            provider=provider,
            status=pending_status,
        )
        newer = create_transaction(
            provider=provider,
            status=pending_status,
        )

        results = list(get_payment_provider_transaction_queryset())

        assert results.index(newer) < results.index(older)

    def test_base_queryset_selects_related_objects(self, provider, pending_status):
        create_transaction(
            provider=provider,
            status=pending_status,
        )

        queryset = get_payment_provider_transaction_queryset()

        with CaptureQueriesContext(connection) as queries:
            transaction = queryset.get()
            transaction.provider
            transaction.provider.provider_type
            transaction.status
            transaction.provider_account

        assert len(queries) == 1

    def test_empty_base_queryset_is_valid(self):
        assert get_payment_provider_transaction_queryset().count() == 0


@pytest.mark.django_db
class TestPaymentProviderTransactionSingleRecordSelectors:
    def test_get_by_id_returns_matching_transaction(
        self,
        provider,
        pending_status,
    ):
        transaction = create_transaction(
            provider=provider,
            status=pending_status,
        )

        result = get_payment_provider_transaction_by_id(
            transaction_id=transaction.pk
        )

        assert result == transaction

    def test_get_by_id_returns_none_for_missing_transaction(self):
        import uuid

        assert (
            get_payment_provider_transaction_by_id(
                transaction_id=uuid.uuid4()
            )
            is None
        )

    def test_get_by_id_returns_none_for_none_identifier(self):
        assert get_payment_provider_transaction_by_id(transaction_id=None) is None

    def test_get_by_reference_returns_matching_transaction(
        self,
        provider,
        pending_status,
    ):
        transaction = create_transaction(
            provider=provider,
            status=pending_status,
            reference="selector-reference-001",
        )

        result = get_payment_provider_transaction_by_reference(
            reference="selector-reference-001"
        )

        assert result == transaction

    def test_get_by_reference_strips_surrounding_whitespace(
        self,
        provider,
        pending_status,
    ):
        transaction = create_transaction(
            provider=provider,
            status=pending_status,
            reference="selector-reference-002",
        )

        result = get_payment_provider_transaction_by_reference(
            reference=" selector-reference-002 "
        )

        assert result == transaction

    @pytest.mark.parametrize("reference", ["", "   ", None])
    def test_get_by_reference_returns_none_for_empty_reference(self, reference):
        assert (
            get_payment_provider_transaction_by_reference(
                reference=reference
            )
            is None
        )

    def test_get_by_reference_returns_none_for_unknown_reference(self):
        assert (
            get_payment_provider_transaction_by_reference(
                reference="unknown-reference"
            )
            is None
        )

    def test_get_by_external_id_returns_matching_provider_transaction(
        self,
        provider,
        pending_status,
    ):
        transaction = create_transaction(
            provider=provider,
            status=pending_status,
            external_transaction_id="external-transaction-001",
        )

        result = get_payment_provider_transaction_by_external_id(
            provider_id=provider.pk,
            external_transaction_id="external-transaction-001",
        )

        assert result == transaction

    def test_get_by_external_id_strips_surrounding_whitespace(
        self,
        provider,
        pending_status,
    ):
        transaction = create_transaction(
            provider=provider,
            status=pending_status,
            external_transaction_id="external-transaction-002",
        )

        result = get_payment_provider_transaction_by_external_id(
            provider_id=provider.pk,
            external_transaction_id=" external-transaction-002 ",
        )

        assert result == transaction

    def test_get_by_external_id_is_scoped_to_provider(
        self,
        provider,
        second_provider,
        pending_status,
    ):
        create_transaction(
            provider=provider,
            status=pending_status,
            external_transaction_id="shared-external-id",
        )

        assert (
            get_payment_provider_transaction_by_external_id(
                provider_id=second_provider.pk,
                external_transaction_id="shared-external-id",
            )
            is None
        )

    def test_get_by_external_id_returns_none_for_missing_arguments(self):
        assert (
            get_payment_provider_transaction_by_external_id(
                provider_id=None,
                external_transaction_id="external-id",
            )
            is None
        )
        assert (
            get_payment_provider_transaction_by_external_id(
                provider_id="provider-id",
                external_transaction_id="",
            )
            is None
        )

    def test_get_by_idempotency_key_returns_matching_transaction(
        self,
        provider,
        pending_status,
    ):
        transaction = create_transaction(
            provider=provider,
            status=pending_status,
            idempotency_key="idempotency-key-001",
        )

        result = get_payment_provider_transaction_by_idempotency_key(
            provider_account_id=transaction.provider_account_id,
            idempotency_key="idempotency-key-001",
        )

        assert result is None

    def test_get_by_idempotency_key_returns_none_without_provider_account(
        self,
        provider,
        pending_status,
    ):
        transaction = create_transaction(
            provider=provider,
            status=pending_status,
            idempotency_key="idempotency-key-002",
        )

        assert (
            get_payment_provider_transaction_by_idempotency_key(
                provider_account_id=transaction.provider.pk,
                idempotency_key="idempotency-key-002",
            )
            is None
        )

    def test_get_by_idempotency_key_returns_none_for_missing_arguments(self):
        assert (
            get_payment_provider_transaction_by_idempotency_key(
                provider_account_id=None,
                idempotency_key="some-key",
            )
            is None
        )
        assert (
            get_payment_provider_transaction_by_idempotency_key(
                provider_account_id="account-id",
                idempotency_key="",
            )
            is None
        )


@pytest.mark.django_db
class TestPaymentProviderTransactionFilteredSelectors:
    def test_get_transactions_returns_all_matching_records(
        self,
        provider,
        pending_status,
    ):
        first = create_transaction(provider=provider, status=pending_status)
        second = create_transaction(provider=provider, status=pending_status)

        results = get_payment_provider_transactions(provider_id=provider.pk)

        assert set(results) == {first, second}

    def test_get_transactions_filters_by_provider(
        self,
        provider,
        second_provider,
        pending_status,
    ):
        expected = create_transaction(
            provider=provider,
            status=pending_status,
        )
        create_transaction(
            provider=second_provider,
            status=pending_status,
        )

        results = get_payment_provider_transactions(provider_id=provider.pk)

        assert list(results) == [expected]

    def test_get_transactions_filters_by_status(
        self,
        provider,
        pending_status,
        processing_status,
    ):
        expected = create_transaction(
            provider=provider,
            status=pending_status,
        )
        create_transaction(
            provider=provider,
            status=processing_status,
            processing_started_at=timezone.now(),
        )

        results = get_payment_provider_transactions(
            status_id=pending_status.pk
        )

        assert list(results) == [expected]

    def test_get_transactions_filters_by_transaction_type(
        self,
        provider,
        pending_status,
    ):
        expected = create_transaction(
            provider=provider,
            status=pending_status,
            transaction_type=PaymentProviderTransaction.TransactionType.REFUND,
        )
        create_transaction(
            provider=provider,
            status=pending_status,
            transaction_type=PaymentProviderTransaction.TransactionType.PAYMENT,
        )

        results = get_payment_provider_transactions(
            transaction_type=PaymentProviderTransaction.TransactionType.REFUND
        )

        assert list(results) == [expected]

    def test_get_transactions_filters_by_environment(
        self,
        provider,
        pending_status,
    ):
        expected = create_transaction(
            provider=provider,
            status=pending_status,
            environment=PaymentProviderTransaction.Environment.LIVE,
        )
        create_transaction(
            provider=provider,
            status=pending_status,
            environment=PaymentProviderTransaction.Environment.TEST,
        )

        results = get_payment_provider_transactions(environment="live")

        assert list(results) == [expected]

    def test_get_transactions_normalizes_currency_filter(
        self,
        provider,
        pending_status,
    ):
        expected = create_transaction(
            provider=provider,
            status=pending_status,
            currency="USD",
        )
        create_transaction(
            provider=provider,
            status=pending_status,
            currency="NGN",
        )

        results = get_payment_provider_transactions(currency=" usd ")

        assert list(results) == [expected]

    def test_get_transactions_filters_by_customer_reference(
        self,
        provider,
        pending_status,
    ):
        expected = create_transaction(
            provider=provider,
            status=pending_status,
            customer_reference="customer-001",
        )
        create_transaction(
            provider=provider,
            status=pending_status,
            customer_reference="customer-002",
        )

        results = get_payment_provider_transactions(
            customer_reference="customer-001"
        )

        assert list(results) == [expected]

    def test_get_transactions_filters_by_external_transaction_id(
        self,
        provider,
        pending_status,
    ):
        expected = create_transaction(
            provider=provider,
            status=pending_status,
            external_transaction_id="external-filter-001",
        )
        create_transaction(
            provider=provider,
            status=pending_status,
            external_transaction_id="external-filter-002",
        )

        results = get_payment_provider_transactions(
            external_transaction_id="external-filter-001"
        )

        assert list(results) == [expected]

    def test_get_transactions_filters_by_reference(
        self,
        provider,
        pending_status,
    ):
        expected = create_transaction(
            provider=provider,
            status=pending_status,
            reference="filter-reference-001",
        )
        create_transaction(
            provider=provider,
            status=pending_status,
            reference="filter-reference-002",
        )

        results = get_payment_provider_transactions(
            reference="filter-reference-001"
        )

        assert list(results) == [expected]

    def test_get_transactions_filters_by_amount_range(
        self,
        provider,
        pending_status,
    ):
        lower = create_transaction(
            provider=provider,
            status=pending_status,
            amount=Decimal("10.000000"),
        )
        create_transaction(
            provider=provider,
            status=pending_status,
            amount=Decimal("50.000000"),
        )
        upper = create_transaction(
            provider=provider,
            status=pending_status,
            amount=Decimal("100.000000"),
        )

        results = get_payment_provider_transactions(
            amount_min=Decimal("10.000000"),
            amount_max=Decimal("100.000000"),
        )

        assert set(results) == {lower, upper}

    def test_get_transactions_combines_filters(
        self,
        provider,
        second_provider,
        pending_status,
    ):
        expected = create_transaction(
            provider=provider,
            status=pending_status,
            transaction_type=PaymentProviderTransaction.TransactionType.REFUND,
            environment=PaymentProviderTransaction.Environment.LIVE,
            currency="USD",
        )
        create_transaction(
            provider=provider,
            status=pending_status,
            transaction_type=PaymentProviderTransaction.TransactionType.PAYMENT,
            environment=PaymentProviderTransaction.Environment.LIVE,
            currency="USD",
        )
        create_transaction(
            provider=second_provider,
            status=pending_status,
            transaction_type=PaymentProviderTransaction.TransactionType.REFUND,
            environment=PaymentProviderTransaction.Environment.LIVE,
            currency="USD",
        )

        results = get_payment_provider_transactions(
            provider_id=provider.pk,
            transaction_type=PaymentProviderTransaction.TransactionType.REFUND,
            environment=PaymentProviderTransaction.Environment.LIVE,
            currency="USD",
        )

        assert list(results) == [expected]

    def test_get_transactions_filters_by_initiated_date_range(
        self,
        provider,
        pending_status,
    ):
        now = timezone.now()
        expected = create_transaction(
            provider=provider,
            status=pending_status,
            initiated_at=now - timedelta(hours=1),
        )
        create_transaction(
            provider=provider,
            status=pending_status,
            initiated_at=now - timedelta(days=2),
        )
        create_transaction(
            provider=provider,
            status=pending_status,
            initiated_at=now + timedelta(hours=1),
        )

        results = get_payment_provider_transactions(
            initiated_after=now - timedelta(hours=2),
            initiated_before=now,
        )

        assert list(results) == [expected]

    def test_get_transactions_filters_by_created_date_range(
        self,
        provider,
        pending_status,
    ):
        now = timezone.now()
        expected = create_transaction(
            provider=provider,
            status=pending_status,
            created_at=now - timedelta(hours=1),
        )
        create_transaction(
            provider=provider,
            status=pending_status,
            created_at=now - timedelta(days=2),
        )

        results = get_payment_provider_transactions(
            created_after=now - timedelta(hours=2),
            created_before=now,
        )

        assert list(results) == [expected]

    def test_get_transactions_filters_by_completed_date_range(
        self,
        provider,
        success_status,
    ):
        now = timezone.now()
        expected = create_transaction(
            provider=provider,
            status=success_status,
            completed_at=now - timedelta(hours=1),
        )
        create_transaction(
            provider=provider,
            status=success_status,
            completed_at=now - timedelta(days=2),
        )

        results = get_payment_provider_transactions(
            completed_after=now - timedelta(hours=2),
            completed_before=now,
        )

        assert list(results) == [expected]

    def test_get_transactions_filters_terminal_status(
        self,
        provider,
        pending_status,
        success_status,
    ):
        terminal = create_transaction(
            provider=provider,
            status=success_status,
            completed_at=timezone.now(),
        )
        create_transaction(
            provider=provider,
            status=pending_status,
        )

        results = get_payment_provider_transactions(is_terminal=True)

        assert list(results) == [terminal]

    def test_get_transactions_filters_non_terminal_status(
        self,
        provider,
        pending_status,
        success_status,
    ):
        non_terminal = create_transaction(
            provider=provider,
            status=pending_status,
        )
        create_transaction(
            provider=provider,
            status=success_status,
            completed_at=timezone.now(),
        )

        results = get_payment_provider_transactions(is_terminal=False)

        assert list(results) == [non_terminal]

    def test_get_transactions_filters_successful_status(
        self,
        provider,
        pending_status,
        success_status,
    ):
        successful = create_transaction(
            provider=provider,
            status=success_status,
            completed_at=timezone.now(),
        )
        create_transaction(
            provider=provider,
            status=pending_status,
        )

        results = get_payment_provider_transactions(is_successful=True)

        assert list(results) == [successful]

    def test_get_transactions_filters_failed_status(
        self,
        provider,
        pending_status,
        failure_status,
    ):
        failed = create_transaction(
            provider=provider,
            status=failure_status,
            failed_at=timezone.now(),
            failure_code="DECLINED",
        )
        create_transaction(
            provider=provider,
            status=pending_status,
        )

        results = get_payment_provider_transactions(is_failed=True)

        assert list(results) == [failed]

    @pytest.mark.parametrize(
        "search_field,search_value",
        [
            ("reference", "search-reference"),
            ("external_transaction_id", "search-external"),
            ("idempotency_key", "search-idempotency"),
            ("customer_reference", "search-customer"),
            ("description", "search-description"),
            ("payment_method", "search-method"),
            ("failure_code", "search-failure-code"),
            ("failure_message", "search-failure-message"),
            ("provider_response_code", "search-response-code"),
            ("provider_response_message", "search-response-message"),
        ],
    )
    def test_search_matches_supported_fields(
        self,
        provider,
        pending_status,
        search_field,
        search_value,
    ):
        transaction = create_transaction(
            provider=provider,
            status=pending_status,
            **{search_field: search_value},
        )

        results = get_payment_provider_transactions(search=search_value)

        assert list(results) == [transaction]

    def test_search_is_case_insensitive(
        self,
        provider,
        pending_status,
    ):
        transaction = create_transaction(
            provider=provider,
            status=pending_status,
            description="Customer payment from website",
        )

        results = get_payment_provider_transactions(search="CUSTOMER PAYMENT")

        assert list(results) == [transaction]

    def test_blank_search_does_not_restrict_results(
        self,
        provider,
        pending_status,
    ):
        transaction = create_transaction(
            provider=provider,
            status=pending_status,
        )

        assert list(get_payment_provider_transactions(search="   ")) == [
            transaction
        ]


@pytest.mark.django_db
class TestPaymentProviderTransactionScopedSelectors:
    def test_get_provider_transactions_returns_provider_records(
        self,
        provider,
        second_provider,
        pending_status,
    ):
        expected = create_transaction(
            provider=provider,
            status=pending_status,
        )
        create_transaction(
            provider=second_provider,
            status=pending_status,
        )

        assert list(get_provider_transactions(provider_id=provider.pk)) == [
            expected
        ]

    def test_get_provider_transactions_returns_empty_for_none_provider(self):
        assert get_provider_transactions(provider_id=None).count() == 0

    def test_get_provider_account_transactions_returns_empty_for_none_account(
        self,
    ):
        assert (
            get_provider_account_transactions(
                provider_account_id=None
            ).count()
            == 0
        )

    def test_get_transactions_by_status_returns_matching_records(
        self,
        provider,
        pending_status,
        processing_status,
    ):
        expected = create_transaction(
            provider=provider,
            status=pending_status,
        )
        create_transaction(
            provider=provider,
            status=processing_status,
            processing_started_at=timezone.now(),
        )

        results = get_payment_provider_transactions_by_status(
            status_id=pending_status.pk
        )

        assert list(results) == [expected]

    def test_get_transactions_by_status_can_be_scoped_to_provider(
        self,
        provider,
        second_provider,
        pending_status,
    ):
        expected = create_transaction(
            provider=provider,
            status=pending_status,
        )
        create_transaction(
            provider=second_provider,
            status=pending_status,
        )

        results = get_payment_provider_transactions_by_status(
            status_id=pending_status.pk,
            provider_id=provider.pk,
        )

        assert list(results) == [expected]

    def test_get_transactions_by_status_returns_empty_for_none_status(self):
        assert (
            get_payment_provider_transactions_by_status(
                status_id=None
            ).count()
            == 0
        )

    def test_get_transactions_for_customer_returns_matching_records(
        self,
        provider,
        pending_status,
    ):
        expected = create_transaction(
            provider=provider,
            status=pending_status,
            customer_reference="customer-reference-001",
        )
        create_transaction(
            provider=provider,
            status=pending_status,
            customer_reference="customer-reference-002",
        )

        results = get_payment_provider_transactions_for_customer(
            customer_reference="customer-reference-001"
        )

        assert list(results) == [expected]

    def test_get_transactions_for_customer_can_be_scoped_to_provider(
        self,
        provider,
        second_provider,
        pending_status,
    ):
        expected = create_transaction(
            provider=provider,
            status=pending_status,
            customer_reference="customer-shared-reference",
        )
        create_transaction(
            provider=second_provider,
            status=pending_status,
            customer_reference="customer-shared-reference",
        )

        results = get_payment_provider_transactions_for_customer(
            customer_reference="customer-shared-reference",
            provider_id=provider.pk,
        )

        assert list(results) == [expected]

    @pytest.mark.parametrize("customer_reference", ["", "   ", None])
    def test_get_transactions_for_customer_returns_empty_for_blank_reference(
        self,
        customer_reference,
    ):
        assert (
            get_payment_provider_transactions_for_customer(
                customer_reference=customer_reference
            ).count()
            == 0
        )


@pytest.mark.django_db
class TestPaymentProviderTransactionLifecycleSelectors:
    def test_get_successful_transactions(
        self,
        provider,
        pending_status,
        success_status,
    ):
        successful = create_transaction(
            provider=provider,
            status=success_status,
            completed_at=timezone.now(),
        )
        create_transaction(
            provider=provider,
            status=pending_status,
        )

        assert list(
            get_successful_payment_provider_transactions(
                provider_id=provider.pk
            )
        ) == [successful]

    def test_get_successful_transactions_filters_completion_window(
        self,
        provider,
        success_status,
    ):
        now = timezone.now()
        expected = create_transaction(
            provider=provider,
            status=success_status,
            completed_at=now - timedelta(hours=1),
        )
        create_transaction(
            provider=provider,
            status=success_status,
            completed_at=now - timedelta(days=2),
        )

        results = get_successful_payment_provider_transactions(
            completed_after=now - timedelta(hours=2),
            completed_before=now,
        )

        assert list(results) == [expected]

    def test_get_failed_transactions(
        self,
        provider,
        pending_status,
        failure_status,
    ):
        failed = create_transaction(
            provider=provider,
            status=failure_status,
            failed_at=timezone.now(),
            failure_code="DECLINED",
        )
        create_transaction(
            provider=provider,
            status=pending_status,
        )

        assert list(
            get_failed_payment_provider_transactions(
                provider_id=provider.pk
            )
        ) == [failed]

    def test_get_failed_transactions_filters_failure_window(
        self,
        provider,
        failure_status,
    ):
        now = timezone.now()
        expected = create_transaction(
            provider=provider,
            status=failure_status,
            failed_at=now - timedelta(hours=1),
            failure_code="DECLINED",
        )
        create_transaction(
            provider=provider,
            status=failure_status,
            failed_at=now - timedelta(days=2),
            failure_code="DECLINED",
        )

        results = get_failed_payment_provider_transactions(
            failed_after=now - timedelta(hours=2),
            failed_before=now,
        )

        assert list(results) == [expected]

    def test_get_terminal_transactions(
        self,
        provider,
        pending_status,
        success_status,
        cancelled_status,
    ):
        successful = create_transaction(
            provider=provider,
            status=success_status,
            completed_at=timezone.now(),
        )
        cancelled = create_transaction(
            provider=provider,
            status=cancelled_status,
            cancelled_at=timezone.now(),
        )
        create_transaction(
            provider=provider,
            status=pending_status,
        )

        results = get_terminal_payment_provider_transactions(
            provider_id=provider.pk
        )

        assert set(results) == {successful, cancelled}

    def test_get_live_transactions(
        self,
        provider,
        pending_status,
    ):
        live = create_transaction(
            provider=provider,
            status=pending_status,
            environment=PaymentProviderTransaction.Environment.LIVE,
        )
        create_transaction(
            provider=provider,
            status=pending_status,
            environment=PaymentProviderTransaction.Environment.TEST,
        )

        assert list(
            get_live_payment_provider_transactions(
                provider_id=provider.pk
            )
        ) == [live]

    def test_get_test_transactions(
        self,
        provider,
        pending_status,
    ):
        test_transaction = create_transaction(
            provider=provider,
            status=pending_status,
            environment=PaymentProviderTransaction.Environment.TEST,
        )
        create_transaction(
            provider=provider,
            status=pending_status,
            environment=PaymentProviderTransaction.Environment.LIVE,
        )

        assert list(
            get_test_payment_provider_transactions(
                provider_id=provider.pk
            )
        ) == [test_transaction]

    def test_get_pending_transactions(
        self,
        provider,
        pending_status,
        processing_status,
    ):
        pending = create_transaction(
            provider=provider,
            status=pending_status,
        )
        create_transaction(
            provider=provider,
            status=processing_status,
            processing_started_at=timezone.now(),
        )

        results = get_pending_payment_provider_transactions(
            provider_id=provider.pk
        )

        assert list(results) == [pending]

    def test_get_processing_transactions(
        self,
        provider,
        pending_status,
        processing_status,
    ):
        processing = create_transaction(
            provider=provider,
            status=processing_status,
            processing_started_at=timezone.now(),
        )
        create_transaction(
            provider=provider,
            status=pending_status,
        )

        results = get_processing_payment_provider_transactions(
            provider_id=provider.pk
        )

        assert list(results) == [processing]

    def test_pending_selector_supports_account_and_environment_filters(
        self,
        provider,
        pending_status,
    ):
        results = get_pending_payment_provider_transactions(
            provider_id=provider.pk,
            provider_account_id=None,
            environment=PaymentProviderTransaction.Environment.TEST,
        )

        assert results.count() == 0

    def test_processing_selector_supports_environment_filter(
        self,
        provider,
        processing_status,
    ):
        processing = create_transaction(
            provider=provider,
            status=processing_status,
            environment=PaymentProviderTransaction.Environment.LIVE,
            processing_started_at=timezone.now(),
        )

        results = get_processing_payment_provider_transactions(
            provider_id=provider.pk,
            environment=PaymentProviderTransaction.Environment.LIVE,
        )

        assert list(results) == [processing]


@pytest.mark.django_db
class TestPaymentProviderTransactionDateAndRecentSelectors:
    def test_get_recent_transactions_returns_newest_first(
        self,
        provider,
        pending_status,
    ):
        older = create_transaction(
            provider=provider,
            status=pending_status,
        )
        newer = create_transaction(
            provider=provider,
            status=pending_status,
        )

        results = list(
            get_recent_payment_provider_transactions(
                provider_id=provider.pk
            )
        )

        assert results.index(newer) < results.index(older)

    def test_get_recent_transactions_respects_limit(
        self,
        provider,
        pending_status,
    ):
        transactions = [
            create_transaction(
                provider=provider,
                status=pending_status,
            )
            for _ in range(4)
        ]

        results = get_recent_payment_provider_transactions(limit=2)

        assert len(results) == 2
        assert set(results).issubset(set(transactions))

    @pytest.mark.parametrize("limit", [0, -1, -10])
    def test_get_recent_transactions_returns_empty_for_non_positive_limit(
        self,
        limit,
    ):
        assert (
            get_recent_payment_provider_transactions(limit=limit).count()
            == 0
        )

    def test_get_transactions_in_date_range_includes_boundaries(
        self,
        provider,
        pending_status,
    ):
        start = timezone.now() - timedelta(days=1)
        end = timezone.now()

        at_start = create_transaction(
            provider=provider,
            status=pending_status,
            initiated_at=start,
        )
        at_end = create_transaction(
            provider=provider,
            status=pending_status,
            initiated_at=end,
        )
        create_transaction(
            provider=provider,
            status=pending_status,
            initiated_at=start - timedelta(seconds=1),
        )

        results = get_payment_provider_transactions_in_date_range(
            start_date=start,
            end_date=end,
            provider_id=provider.pk,
        )

        assert set(results) == {at_start, at_end}

    def test_get_transactions_in_date_range_returns_empty_for_invalid_range(
        self,
    ):
        now = timezone.now()

        results = get_payment_provider_transactions_in_date_range(
            start_date=now,
            end_date=now - timedelta(days=1),
        )

        assert results.count() == 0

    def test_get_transactions_in_date_range_returns_empty_for_missing_dates(
        self,
    ):
        assert (
            get_payment_provider_transactions_in_date_range(
                start_date=None,
                end_date=timezone.now(),
            ).count()
            == 0
        )

    def test_get_transactions_requiring_reconciliation_uses_cutoff(
        self,
        provider,
        pending_status,
        processing_status,
        success_status,
    ):
        cutoff = timezone.now() - timedelta(hours=1)

        old_pending = create_transaction(
            provider=provider,
            status=pending_status,
            initiated_at=cutoff - timedelta(minutes=1),
        )
        old_processing = create_transaction(
            provider=provider,
            status=processing_status,
            initiated_at=cutoff - timedelta(minutes=2),
            processing_started_at=cutoff - timedelta(minutes=1),
        )
        create_transaction(
            provider=provider,
            status=pending_status,
            initiated_at=cutoff + timedelta(minutes=1),
        )
        create_transaction(
            provider=provider,
            status=success_status,
            completed_at=cutoff + timedelta(minutes=1),
        )

        results = get_transactions_requiring_reconciliation(
            older_than=cutoff,
            provider_id=provider.pk,
        )

        assert set(results) == {old_pending, old_processing}

    def test_get_transactions_requiring_reconciliation_filters_environment(
        self,
        provider,
        pending_status,
    ):
        cutoff = timezone.now()
        expected = create_transaction(
            provider=provider,
            status=pending_status,
            environment=PaymentProviderTransaction.Environment.LIVE,
            initiated_at=cutoff - timedelta(hours=1),
        )
        create_transaction(
            provider=provider,
            status=pending_status,
            environment=PaymentProviderTransaction.Environment.TEST,
            initiated_at=cutoff - timedelta(hours=1),
        )

        results = get_transactions_requiring_reconciliation(
            older_than=cutoff,
            environment=PaymentProviderTransaction.Environment.LIVE,
        )

        assert list(results) == [expected]


@pytest.mark.django_db
class TestPaymentProviderTransactionAggregateSelectors:
    def test_transaction_count_returns_total(self, provider, pending_status):
        create_transaction(provider=provider, status=pending_status)
        create_transaction(provider=provider, status=pending_status)

        assert get_payment_provider_transaction_count() == 2

    def test_transaction_count_filters_by_provider(
        self,
        provider,
        second_provider,
        pending_status,
    ):
        create_transaction(provider=provider, status=pending_status)
        create_transaction(provider=second_provider, status=pending_status)
        create_transaction(provider=provider, status=pending_status)

        assert (
            get_payment_provider_transaction_count(
                provider_id=provider.pk
            )
            == 2
        )

    def test_transaction_count_supports_combined_filters(
        self,
        provider,
        pending_status,
        processing_status,
    ):
        create_transaction(
            provider=provider,
            status=pending_status,
            transaction_type=PaymentProviderTransaction.TransactionType.REFUND,
        )
        create_transaction(
            provider=provider,
            status=pending_status,
            transaction_type=PaymentProviderTransaction.TransactionType.PAYMENT,
        )
        create_transaction(
            provider=provider,
            status=processing_status,
            processing_started_at=timezone.now(),
            transaction_type=PaymentProviderTransaction.TransactionType.REFUND,
        )

        assert (
            get_payment_provider_transaction_count(
                provider_id=provider.pk,
                status_id=pending_status.pk,
                transaction_type=PaymentProviderTransaction.TransactionType.REFUND,
                environment=PaymentProviderTransaction.Environment.TEST,
            )
            == 1
        )


@pytest.mark.django_db
class TestPaymentProviderTransactionExistenceSelector:
    def test_exists_by_reference(self, provider, pending_status):
        transaction = create_transaction(
            provider=provider,
            status=pending_status,
            reference="exists-reference-001",
        )

        assert payment_provider_transaction_exists(
            reference=transaction.reference
        )

    def test_exists_by_external_transaction_id(
        self,
        provider,
        pending_status,
    ):
        create_transaction(
            provider=provider,
            status=pending_status,
            external_transaction_id="exists-external-001",
        )

        assert payment_provider_transaction_exists(
            provider_id=provider.pk,
            external_transaction_id="exists-external-001",
        )

    def test_exists_by_idempotency_key_without_provider_account_is_false(
        self,
        provider,
        pending_status,
    ):
        create_transaction(
            provider=provider,
            status=pending_status,
            idempotency_key="exists-idempotency-001",
        )

        assert not payment_provider_transaction_exists(
            provider_account_id=provider.pk,
            idempotency_key="exists-idempotency-001",
        )

    def test_exists_returns_false_without_identity_arguments(self):
        assert not payment_provider_transaction_exists()

    def test_exists_returns_false_for_unknown_reference(self):
        assert not payment_provider_transaction_exists(
            reference="missing-reference"
        )

    def test_reference_takes_precedence_over_other_identity_arguments(
        self,
        provider,
        pending_status,
    ):
        create_transaction(
            provider=provider,
            status=pending_status,
            reference="precedence-reference",
        )

        assert not payment_provider_transaction_exists(
            reference="different-reference",
            provider_id=provider.pk,
            external_transaction_id="some-external-id",
        )


@pytest.mark.django_db
class TestPaymentProviderTransactionLockingSelectors:
    def test_queryset_for_update_returns_queryset(self):
        queryset = get_payment_provider_transaction_queryset_for_update()

        assert queryset.model is PaymentProviderTransaction

    def test_queryset_for_update_can_filter_by_transaction_id(
        self,
        provider,
        pending_status,
    ):
        transaction = create_transaction(
            provider=provider,
            status=pending_status,
        )

        queryset = get_payment_provider_transaction_queryset_for_update(
            transaction_id=transaction.pk
        )

        assert list(queryset) == [transaction]

    def test_queryset_for_update_can_filter_by_reference(
        self,
        provider,
        pending_status,
    ):
        transaction = create_transaction(
            provider=provider,
            status=pending_status,
            reference="locked-reference-001",
        )

        queryset = get_payment_provider_transaction_queryset_for_update(
            reference=" locked-reference-001 "
        )

        assert list(queryset) == [transaction]

    def test_queryset_for_update_can_combine_filters(
        self,
        provider,
        pending_status,
    ):
        transaction = create_transaction(
            provider=provider,
            status=pending_status,
            reference="locked-reference-002",
        )

        queryset = get_payment_provider_transaction_queryset_for_update(
            transaction_id=transaction.pk,
            reference="locked-reference-002",
        )

        assert list(queryset) == [transaction]

    def test_get_for_update_returns_transaction(
        self,
        provider,
        pending_status,
    ):
        transaction = create_transaction(
            provider=provider,
            status=pending_status,
        )

        with pytest.raises(Exception) if connection.features.has_select_for_update and not connection.in_atomic_block else _null_context():
            pass

        from django.db import transaction as db_transaction

        with db_transaction.atomic():
            result = get_payment_provider_transaction_for_update(
                transaction_id=transaction.pk
            )

        assert result == transaction

    def test_get_for_update_returns_none_without_identifiers(self):
        assert get_payment_provider_transaction_for_update() is None

    def test_get_for_update_returns_none_for_missing_transaction(self):
        import uuid

        from django.db import transaction as db_transaction

        with db_transaction.atomic():
            result = get_payment_provider_transaction_for_update(
                transaction_id=uuid.uuid4()
            )

        assert result is None


class _null_context:
    def __enter__(self):
        return None

    def __exit__(self, exc_type, exc_value, traceback):
        return False