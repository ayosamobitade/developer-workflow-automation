from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

import pytest
from django.core.exceptions import ObjectDoesNotExist
from django.db.models import F
from django.utils import timezone

from core.finance.payment_links.models.payments.payment_link_payment import (
    PaymentLinkPayment,
)
from core.finance.payment_links.selectors.payments.payment_link_payment_selector import (
    ALLOWED_ORDERING_FIELDS,
    DEFAULT_ORDERING,
    SEARCH_FIELDS,
    _normalize_ordering,
    get_cancelled_payment_link_payments,
    get_expired_payment_link_payments,
    get_failed_payment_link_payments,
    get_partially_refunded_payment_link_payments,
    get_payment_link_payment_amounts,
    get_payment_link_payment_by_id,
    get_payment_link_payment_by_id_or_raise,
    get_payment_link_payment_by_idempotency_key,
    get_payment_link_payment_by_provider_reference,
    get_payment_link_payment_by_reference,
    get_payment_link_payment_channel_choices,
    get_payment_link_payment_channel_counts,
    get_payment_link_payment_count,
    get_payment_link_payment_queryset,
    get_payment_link_payment_status_choices,
    get_payment_link_payment_status_counts,
    get_payment_link_payment_total_amount,
    get_payment_link_payment_total_net_amount,
    get_payment_link_payment_total_refunded_amount,
    get_payment_link_payments,
    get_payment_link_payments_by_channel,
    get_payment_link_payments_by_currency,
    get_payment_link_payments_for_context,
    get_payment_link_payments_for_customer,
    get_payment_link_payments_for_organization,
    get_payment_link_payments_for_payment_link,
    get_payment_link_payments_for_payment_method,
    get_payment_link_payments_for_provider,
    get_pending_payment_link_payments,
    get_processing_payment_link_payments,
    get_refundable_payment_link_payments,
    get_refunded_payment_link_payments,
    get_successful_payment_link_payments,
    get_terminal_payment_link_payments,
    models_f_amount,
    models_q_search,
    payment_link_payment_exists,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def payment(payment_link_payment_factory):
    return payment_link_payment_factory()


@pytest.fixture
def payment_set(payment_link_payment_factory):
    now = timezone.now()
    organization_id = uuid4()
    context_id = uuid4()

    common = {
        "organization_id": organization_id,
        "context_id": context_id,
        "amount": Decimal("1000.00"),
        "currency": "NGN",
        "provider_fee": Decimal("10.00"),
        "platform_fee": Decimal("5.00"),
        "total_fee": Decimal("15.00"),
        "net_amount": Decimal("985.00"),
    }

    pending = payment_link_payment_factory(
        **common,
        status=PaymentLinkPayment.Status.PENDING,
        payment_channel=PaymentLinkPayment.PaymentChannel.ONLINE,
        customer_name="Ada Lovelace",
        customer_email="ada@example.com",
        customer_phone="+2348010000001",
        reference="PAY-SELECTOR-PENDING",
        provider_reference="PROVIDER-PENDING",
        idempotency_key="idem-pending",
        metadata={"source": "website", "campaign": "spring"},
        expires_at=now + timedelta(hours=1),
    )

    processing = payment_link_payment_factory(
        **common,
        status=PaymentLinkPayment.Status.PROCESSING,
        payment_channel=PaymentLinkPayment.PaymentChannel.API,
        reference="PAY-SELECTOR-PROCESSING",
        provider_reference="PROVIDER-PROCESSING",
        idempotency_key="idem-processing",
        expires_at=now - timedelta(hours=1),
    )

    succeeded = payment_link_payment_factory(
        **common,
        status=PaymentLinkPayment.Status.SUCCEEDED,
        paid_at=now,
        payment_channel=PaymentLinkPayment.PaymentChannel.ONLINE,
        reference="PAY-SELECTOR-SUCCEEDED",
        provider_reference="PROVIDER-SUCCEEDED",
        idempotency_key="idem-succeeded",
        refunded_amount=Decimal("0.00"),
    )

    partially_refunded = payment_link_payment_factory(
        **common,
        status=PaymentLinkPayment.Status.PARTIALLY_REFUNDED,
        refunded_amount=Decimal("200.00"),
        paid_at=now - timedelta(days=1),
        payment_channel=PaymentLinkPayment.PaymentChannel.MANUAL,
        reference="PAY-SELECTOR-PARTIAL",
        provider_reference="PROVIDER-PARTIAL",
        idempotency_key="idem-partial",
    )

    fully_refunded = payment_link_payment_factory(
        **common,
        status=PaymentLinkPayment.Status.REFUNDED,
        refunded_amount=Decimal("1000.00"),
        paid_at=now - timedelta(days=2),
        payment_channel=PaymentLinkPayment.PaymentChannel.OTHER,
        reference="PAY-SELECTOR-REFUNDED",
        provider_reference="PROVIDER-REFUNDED",
        idempotency_key="idem-refunded",
    )

    failed = payment_link_payment_factory(
        **common,
        status=PaymentLinkPayment.Status.FAILED,
        failed_at=now,
        failure_code="DECLINED",
        failure_message="The transaction was declined.",
        reference="PAY-SELECTOR-FAILED",
        provider_reference="PROVIDER-FAILED",
        idempotency_key="idem-failed",
    )

    cancelled = payment_link_payment_factory(
        **common,
        status=PaymentLinkPayment.Status.CANCELLED,
        cancelled_at=now,
        reference="PAY-SELECTOR-CANCELLED",
        provider_reference="PROVIDER-CANCELLED",
        idempotency_key="idem-cancelled",
    )

    expired = payment_link_payment_factory(
        **common,
        status=PaymentLinkPayment.Status.EXPIRED,
        reference="PAY-SELECTOR-EXPIRED",
        provider_reference="PROVIDER-EXPIRED",
        idempotency_key="idem-expired",
        expires_at=now - timedelta(days=1),
    )

    return {
        "pending": pending,
        "processing": processing,
        "succeeded": succeeded,
        "partially_refunded": partially_refunded,
        "refunded": fully_refunded,
        "failed": failed,
        "cancelled": cancelled,
        "expired": expired,
        "organization_id": organization_id,
        "context_id": context_id,
        "now": now,
    }


def ids(queryset):
    return set(queryset.values_list("pk", flat=True))


def test_base_queryset_selects_related_by_default(payment):
    queryset = get_payment_link_payment_queryset()

    assert queryset.query.select_related is True
    assert queryset.count() >= 1


def test_base_queryset_can_disable_related_loading(payment):
    queryset = get_payment_link_payment_queryset(
        select_related=False,
        prefetch_related=False,
    )

    assert queryset.query.select_related is False
    assert not queryset._prefetch_related_lookups


def test_base_queryset_can_prefetch_allocations(payment):
    queryset = get_payment_link_payment_queryset(
        select_related=False,
        prefetch_related=True,
    )

    assert "allocations" in queryset._prefetch_related_lookups


def test_get_by_id_returns_payment(payment):
    result = get_payment_link_payment_by_id(payment.pk)

    assert result.pk == payment.pk


def test_get_by_id_returns_none_for_missing_payment():
    assert get_payment_link_payment_by_id(uuid4()) is None


def test_get_by_id_returns_none_for_none():
    assert get_payment_link_payment_by_id(None) is None


def test_get_by_id_or_raise_returns_payment(payment):
    result = get_payment_link_payment_by_id_or_raise(payment.pk)

    assert result.pk == payment.pk


def test_get_by_id_or_raise_raises_for_missing_payment():
    with pytest.raises(ObjectDoesNotExist):
        get_payment_link_payment_by_id_or_raise(uuid4())


def test_get_by_reference_returns_payment(payment):
    assert (
        get_payment_link_payment_by_reference(payment.reference).pk
        == payment.pk
    )


def test_get_by_reference_returns_none_for_empty_or_unknown_reference():
    assert get_payment_link_payment_by_reference("") is None
    assert get_payment_link_payment_by_reference("UNKNOWN-REFERENCE") is None


def test_get_by_provider_reference_returns_payment(payment):
    result = get_payment_link_payment_by_provider_reference(
        payment.provider_reference,
    )

    assert result.pk == payment.pk


def test_get_by_provider_reference_can_filter_by_provider(payment):
    if payment.provider_id is None:
        pytest.skip("Payment factory did not assign a provider.")

    result = get_payment_link_payment_by_provider_reference(
        payment.provider_reference,
        provider_id=payment.provider_id,
    )

    assert result.pk == payment.pk


def test_get_by_provider_reference_returns_none_for_mismatched_provider(
    payment,
):
    assert (
        get_payment_link_payment_by_provider_reference(
            payment.provider_reference,
            provider_id=uuid4(),
        )
        is None
    )


def test_get_by_provider_reference_returns_none_for_empty_reference():
    assert get_payment_link_payment_by_provider_reference("") is None


def test_get_by_idempotency_key_scopes_to_organization(payment):
    result = get_payment_link_payment_by_idempotency_key(
        payment.idempotency_key,
        organization_id=payment.organization_id,
    )

    assert result.pk == payment.pk


def test_get_by_idempotency_key_returns_none_for_wrong_organization(payment):
    assert (
        get_payment_link_payment_by_idempotency_key(
            payment.idempotency_key,
            organization_id=uuid4(),
        )
        is None
    )


def test_get_by_idempotency_key_requires_key_and_organization(payment):
    assert (
        get_payment_link_payment_by_idempotency_key(
            "",
            organization_id=payment.organization_id,
        )
        is None
    )
    assert (
        get_payment_link_payment_by_idempotency_key(
            payment.idempotency_key,
            organization_id=None,
        )
        is None
    )


def test_get_payments_filters_by_relationship_and_tenant(payment_set):
    pending = payment_set["pending"]

    queryset = get_payment_link_payments(
        payment_link_id=pending.payment_link_id,
        organization_id=payment_set["organization_id"],
        context_id=payment_set["context_id"],
    )

    assert pending in queryset
    assert queryset.count() == 8


@pytest.mark.parametrize(
    ("filter_name", "expected_key"),
    [
        ("reference", "pending"),
        ("provider_reference", "pending"),
        ("idempotency_key", "pending"),
        ("status", "pending"),
        ("payment_channel", "pending"),
        ("currency", "pending"),
        ("customer_name", "pending"),
        ("customer_email", "pending"),
        ("customer_phone", "pending"),
    ],
)
def test_get_payments_supports_exact_and_customer_filters(
    payment_set,
    filter_name,
    expected_key,
):
    payment = payment_set[expected_key]
    values = {
        "reference": payment.reference,
        "provider_reference": payment.provider_reference,
        "idempotency_key": payment.idempotency_key,
        "status": payment.status,
        "payment_channel": payment.payment_channel,
        "currency": payment.currency.lower(),
        "customer_name": payment.customer_name,
        "customer_email": payment.customer_email.upper(),
        "customer_phone": payment.customer_phone,
    }

    queryset = get_payment_link_payments(
        **{filter_name: values[filter_name]},
    )

    assert payment in queryset


def test_get_payments_filters_by_multiple_statuses(payment_set):
    queryset = get_payment_link_payments(
        statuses=[
            PaymentLinkPayment.Status.PENDING,
            PaymentLinkPayment.Status.SUCCEEDED,
        ],
    )

    assert ids(queryset) == {
        payment_set["pending"].pk,
        payment_set["succeeded"].pk,
    }


def test_get_payments_with_empty_status_list_returns_empty_queryset(
    payment_set,
):
    assert not get_payment_link_payments(statuses=[]).exists()


def test_get_payments_filters_by_amount_ranges(payment_set):
    queryset = get_payment_link_payments(
        min_amount=Decimal("1000.00"),
        max_amount=Decimal("1000.00"),
        min_refunded_amount=Decimal("0.00"),
        max_refunded_amount=Decimal("200.00"),
        organization_id=payment_set["organization_id"],
    )

    assert queryset.count() == 7
    assert all(payment.amount == Decimal("1000.00") for payment in queryset)


def test_get_payments_filters_by_created_updated_and_paid_dates(payment_set):
    now = payment_set["now"]

    queryset = get_payment_link_payments(
        created_from=now - timedelta(minutes=1),
        created_to=now + timedelta(minutes=1),
        updated_from=now - timedelta(minutes=1),
        updated_to=now + timedelta(minutes=1),
        paid_from=now - timedelta(days=2),
        paid_to=now + timedelta(minutes=1),
        organization_id=payment_set["organization_id"],
    )

    assert payment_set["succeeded"] in queryset
    assert payment_set["pending"] not in queryset


def test_get_payments_filters_by_expiration_date(payment_set):
    now = payment_set["now"]

    queryset = get_payment_link_payments(
        expires_from=now - timedelta(days=2),
        expires_to=now + timedelta(hours=2),
        organization_id=payment_set["organization_id"],
    )

    assert payment_set["pending"] in queryset
    assert payment_set["processing"] in queryset
    assert payment_set["expired"] in queryset


def test_get_payments_filters_expired_pending_or_processing_payments(
    payment_set,
):
    expired = get_payment_link_payments(
        is_expired=True,
        organization_id=payment_set["organization_id"],
    )
    not_expired = get_payment_link_payments(
        is_expired=False,
        organization_id=payment_set["organization_id"],
    )

    assert payment_set["processing"] in expired
    assert payment_set["pending"] not in expired
    assert payment_set["pending"] in not_expired
    assert payment_set["processing"] not in not_expired


def test_get_payments_filters_refundable_payments(payment_set):
    refundable = get_payment_link_payments(
        is_refundable=True,
        organization_id=payment_set["organization_id"],
    )
    not_refundable = get_payment_link_payments(
        is_refundable=False,
        organization_id=payment_set["organization_id"],
    )

    assert payment_set["succeeded"] in refundable
    assert payment_set["partially_refunded"] in refundable
    assert payment_set["refunded"] not in refundable
    assert payment_set["pending"] not in refundable
    assert payment_set["refunded"] in not_refundable
    assert payment_set["pending"] in not_refundable


def test_get_payments_searches_across_payment_text_fields(payment_set):
    queryset = get_payment_link_payments(
        search="Ada Lovelace",
        organization_id=payment_set["organization_id"],
    )

    assert list(queryset) == [payment_set["pending"]]


def test_get_payments_filters_json_metadata(payment_set):
    queryset = get_payment_link_payments(
        metadata={"source": "website", "campaign": "spring"},
    )

    assert payment_set["pending"] in queryset


def test_get_payments_can_disable_relationship_optimization(payment):
    queryset = get_payment_link_payments(
        select_related=False,
        prefetch_related=False,
        reference=payment.reference,
    )

    assert queryset.query.select_related is False
    assert not queryset._prefetch_related_lookups


def test_get_payments_orders_by_allowed_field(payment_set):
    queryset = get_payment_link_payments(
        organization_id=payment_set["organization_id"],
        ordering=("amount", "reference"),
    )

    assert list(queryset) == sorted(
        queryset,
        key=lambda payment: (payment.amount, payment.reference),
    )


def test_get_payments_supports_descending_ordering(payment_set):
    queryset = get_payment_link_payments(
        organization_id=payment_set["organization_id"],
        ordering="-reference",
    )

    references = list(queryset.values_list("reference", flat=True))

    assert references == sorted(references, reverse=True)


def test_get_payments_rejects_unsupported_ordering(payment):
    with pytest.raises(ValueError):
        get_payment_link_payments(ordering="organization_id")


def test_get_payments_defaults_to_newest_first(payment_set):
    queryset = get_payment_link_payments(
        organization_id=payment_set["organization_id"],
    )

    assert queryset.query.order_by == DEFAULT_ORDERING


@pytest.mark.parametrize(
    "status",
    [
        PaymentLinkPayment.Status.PENDING,
        PaymentLinkPayment.Status.PROCESSING,
        PaymentLinkPayment.Status.SUCCEEDED,
        PaymentLinkPayment.Status.FAILED,
        PaymentLinkPayment.Status.CANCELLED,
        PaymentLinkPayment.Status.EXPIRED,
        PaymentLinkPayment.Status.PARTIALLY_REFUNDED,
        PaymentLinkPayment.Status.REFUNDED,
    ],
)
def test_status_specific_selectors_return_only_matching_status(
    payment_link_payment_factory,
    status,
):
    payment = payment_link_payment_factory(status=status)

    selectors = {
        PaymentLinkPayment.Status.PENDING: get_pending_payment_link_payments,
        PaymentLinkPayment.Status.PROCESSING: (
            get_processing_payment_link_payments
        ),
        PaymentLinkPayment.Status.SUCCEEDED: (
            get_successful_payment_link_payments
        ),
        PaymentLinkPayment.Status.FAILED: get_failed_payment_link_payments,
        PaymentLinkPayment.Status.CANCELLED: (
            get_cancelled_payment_link_payments
        ),
        PaymentLinkPayment.Status.EXPIRED: get_expired_payment_link_payments,
        PaymentLinkPayment.Status.PARTIALLY_REFUNDED: (
            get_partially_refunded_payment_link_payments
        ),
        PaymentLinkPayment.Status.REFUNDED: get_refunded_payment_link_payments,
    }

    assert payment in selectors[status]()


def test_terminal_selector_excludes_pending_processing_and_partial_refunds(
    payment_set,
):
    queryset = get_terminal_payment_link_payments(
        organization_id=payment_set["organization_id"],
    )

    assert ids(queryset) == {
        payment_set["succeeded"].pk,
        payment_set["failed"].pk,
        payment_set["cancelled"].pk,
        payment_set["expired"].pk,
        payment_set["refunded"].pk,
    }


def test_refundable_selector_returns_successful_payments_with_balance(
    payment_set,
):
    queryset = get_refundable_payment_link_payments(
        organization_id=payment_set["organization_id"],
    )

    assert ids(queryset) == {
        payment_set["succeeded"].pk,
        payment_set["partially_refunded"].pk,
    }


def test_selectors_filter_by_channel_and_currency(payment_set):
    assert payment_set["pending"] in get_payment_link_payments_by_channel(
        PaymentLinkPayment.PaymentChannel.ONLINE,
    )
    assert payment_set["refunded"] in get_payment_link_payments_by_channel(
        PaymentLinkPayment.PaymentChannel.OTHER,
    )
    assert payment_set["pending"] in get_payment_link_payments_by_currency(
        "ngn",
    )


def test_selectors_filter_by_payment_link(payment_set):
    payment = payment_set["pending"]

    assert payment in get_payment_link_payments_for_payment_link(
        payment.payment_link_id,
    )


def test_selectors_filter_by_payment_method(payment):
    if payment.payment_method_id is None:
        pytest.skip("Payment factory did not assign a payment method.")

    assert payment in get_payment_link_payments_for_payment_method(
        payment.payment_method_id,
    )


def test_selectors_filter_by_provider(payment):
    if payment.provider_id is None:
        pytest.skip("Payment factory did not assign a provider.")

    assert payment in get_payment_link_payments_for_provider(
        payment.provider_id,
    )


def test_selectors_filter_by_organization_and_context(payment_set):
    assert payment_set["pending"] in get_payment_link_payments_for_organization(
        payment_set["organization_id"],
    )
    assert payment_set["pending"] in get_payment_link_payments_for_context(
        payment_set["context_id"],
    )


def test_selector_filters_by_customer_email_and_phone(payment_set):
    payment = payment_set["pending"]

    by_email = get_payment_link_payments_for_customer(
        customer_email=payment.customer_email.upper(),
    )
    by_phone = get_payment_link_payments_for_customer(
        customer_phone=payment.customer_phone,
    )
    by_both = get_payment_link_payments_for_customer(
        customer_email=payment.customer_email,
        customer_phone=payment.customer_phone,
    )

    assert payment in by_email
    assert payment in by_phone
    assert payment in by_both


def test_customer_selector_without_filters_returns_all_payments(payment_set):
    queryset = get_payment_link_payments_for_customer()

    assert queryset.count() >= 8


def test_payment_count_respects_filters(payment_set):
    assert (
        get_payment_link_payment_count(
            organization_id=payment_set["organization_id"],
            status=PaymentLinkPayment.Status.PENDING,
        )
        == 1
    )


def test_payment_amount_aggregates(payment_set):
    result = get_payment_link_payment_amounts(
        organization_id=payment_set["organization_id"],
    )

    assert result == {
        "total_amount": Decimal("8000.00"),
        "total_provider_fee": Decimal("80.00"),
        "total_platform_fee": Decimal("40.00"),
        "total_fees": Decimal("120.00"),
        "total_net_amount": Decimal("7880.00"),
        "total_refunded_amount": Decimal("1200.00"),
        "count": 8,
    }


def test_total_amount_helpers(payment_set):
    filters = {"organization_id": payment_set["organization_id"]}

    assert get_payment_link_payment_total_amount(**filters) == Decimal(
        "8000.00",
    )
    assert get_payment_link_payment_total_net_amount(**filters) == Decimal(
        "7880.00",
    )
    assert get_payment_link_payment_total_refunded_amount(**filters) == Decimal(
        "1200.00",
    )


def test_aggregates_return_zero_values_for_empty_queryset():
    result = get_payment_link_payment_amounts(
        organization_id=uuid4(),
    )

    assert result == {
        "total_amount": Decimal("0.00"),
        "total_provider_fee": Decimal("0.00"),
        "total_platform_fee": Decimal("0.00"),
        "total_fees": Decimal("0.00"),
        "total_net_amount": Decimal("0.00"),
        "total_refunded_amount": Decimal("0.00"),
        "count": 0,
    }

    assert get_payment_link_payment_total_amount(
        organization_id=uuid4(),
    ) == Decimal("0.00")
    assert get_payment_link_payment_total_net_amount(
        organization_id=uuid4(),
    ) == Decimal("0.00")
    assert get_payment_link_payment_total_refunded_amount(
        organization_id=uuid4(),
    ) == Decimal("0.00")


def test_exists_by_payment_id(payment):
    assert payment_link_payment_exists(payment_id=payment.pk)


def test_exists_by_reference(payment):
    assert payment_link_payment_exists(reference=payment.reference)


def test_exists_by_provider_reference(payment):
    assert payment_link_payment_exists(
        provider_reference=payment.provider_reference,
    )


def test_exists_by_idempotency_key_and_organization(payment):
    assert payment_link_payment_exists(
        idempotency_key=payment.idempotency_key,
        organization_id=payment.organization_id,
    )


def test_exists_combines_supplied_identifiers_with_and_semantics(payment):
    assert payment_link_payment_exists(
        payment_id=payment.pk,
        reference=payment.reference,
        organization_id=payment.organization_id,
    )

    assert not payment_link_payment_exists(
        payment_id=payment.pk,
        reference="DIFFERENT-REFERENCE",
    )


def test_exists_returns_false_without_identity_filters():
    assert payment_link_payment_exists() is False


def test_exists_returns_false_for_nonexistent_identity():
    assert payment_link_payment_exists(
        reference="UNKNOWN-PAYMENT-REFERENCE",
    ) is False


def test_status_choices_match_model():
    assert get_payment_link_payment_status_choices() == list(
        PaymentLinkPayment.Status.choices,
    )


def test_channel_choices_match_model():
    assert get_payment_link_payment_channel_choices() == list(
        PaymentLinkPayment.PaymentChannel.choices,
    )


def test_status_counts_include_all_statuses_and_zero_values(payment_set):
    counts = get_payment_link_payment_status_counts(
        organization_id=payment_set["organization_id"],
    )

    assert counts == {
        PaymentLinkPayment.Status.PENDING: 1,
        PaymentLinkPayment.Status.PROCESSING: 1,
        PaymentLinkPayment.Status.SUCCEEDED: 1,
        PaymentLinkPayment.Status.FAILED: 1,
        PaymentLinkPayment.Status.CANCELLED: 1,
        PaymentLinkPayment.Status.EXPIRED: 1,
        PaymentLinkPayment.Status.PARTIALLY_REFUNDED: 1,
        PaymentLinkPayment.Status.REFUNDED: 1,
    }


def test_channel_counts_include_all_channels_and_zero_values(payment_set):
    counts = get_payment_link_payment_channel_counts(
        organization_id=payment_set["organization_id"],
    )

    assert counts == {
        PaymentLinkPayment.PaymentChannel.ONLINE: 2,
        PaymentLinkPayment.PaymentChannel.MANUAL: 1,
        PaymentLinkPayment.PaymentChannel.API: 1,
        PaymentLinkPayment.PaymentChannel.OTHER: 1,
    }


def test_models_q_search_matches_configured_search_fields(payment_set):
    for field in SEARCH_FIELDS:
        value = getattr(payment_set["pending"], field)

        if value:
            assert PaymentLinkPayment.objects.filter(
                pk=payment_set["pending"].pk,
            ).filter(models_q_search(str(value)[:20])).exists()


def test_models_q_search_with_empty_value_matches_all_records(payment):
    assert PaymentLinkPayment.objects.filter(
        models_q_search(""),
    ).exists()


def test_models_f_amount_returns_amount_field_expression():
    expression = models_f_amount()

    assert isinstance(expression, F)
    assert expression.name == "amount"


def test_ordering_normalizer_defaults_and_accepts_allowed_fields():
    assert _normalize_ordering(None) == DEFAULT_ORDERING
    assert _normalize_ordering(()) == DEFAULT_ORDERING
    assert _normalize_ordering("amount") == ("amount",)
    assert _normalize_ordering(("-created_at", "reference")) == (
        "-created_at",
        "reference",
    )


@pytest.mark.parametrize(
    "field",
    [
        "organization_id",
        "context_id",
        "payment_link",
        "metadata",
        "unknown_field",
        "-unknown_field",
    ],
)
def test_ordering_normalizer_rejects_disallowed_fields(field):
    with pytest.raises(ValueError):
        _normalize_ordering(field)


def test_allowed_ordering_fields_are_nonempty_and_exclude_unapproved_fields():
    assert ALLOWED_ORDERING_FIELDS
    assert "created_at" in ALLOWED_ORDERING_FIELDS
    assert "organization_id" not in ALLOWED_ORDERING_FIELDS


def test_selector_search_field_configuration_is_unique():
    assert len(SEARCH_FIELDS) == len(set(SEARCH_FIELDS))
    assert "reference" in SEARCH_FIELDS
    assert "customer_email" in SEARCH_FIELDS