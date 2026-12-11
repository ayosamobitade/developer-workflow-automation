from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

import pytest
from django.db.models.query import QuerySet
from django.utils import timezone

from core.finance.payment_links.models.checkout.payment_link_checkout_session import (
    PaymentLinkCheckoutSession,
)
from core.finance.payment_links.selectors.checkout.payment_link_checkout_session_selector import (
    PaymentLinkCheckoutSessionSelector,
)
from core.finance.payment_links.tests.factories.payment_link_checkout_session_factory import (
    PaymentLinkCheckoutSessionFactory,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def base_session():
    return PaymentLinkCheckoutSessionFactory()


@pytest.fixture
def checkout(base_session):
    return base_session.checkout


@pytest.fixture
def organization_id(base_session):
    return base_session.organization_id


@pytest.fixture
def context_id(base_session):
    return base_session.context_id


def create_session(checkout, **overrides):
    defaults = {
        "checkout": checkout,
        "customer_type": PaymentLinkCheckoutSession.CustomerType.GUEST,
        "status": PaymentLinkCheckoutSession.Status.CREATED,
        "customer_email": "customer@example.com",
        "customer_name": "Test Customer",
        "expires_at": timezone.now() + timedelta(hours=1),
    }
    defaults.update(overrides)
    return PaymentLinkCheckoutSessionFactory.create(**defaults)


class TestGetQueryset:
    def test_returns_queryset(self, organization_id):
        queryset = PaymentLinkCheckoutSessionSelector.get_queryset(
            organization_id=organization_id,
        )

        assert isinstance(queryset, QuerySet)
        assert queryset.model is PaymentLinkCheckoutSession

    def test_selects_checkout_related_object(self, organization_id):
        queryset = PaymentLinkCheckoutSessionSelector.get_queryset(
            organization_id=organization_id,
        )

        assert "checkout" in queryset.query.select_related

    def test_applies_organization_scope(
        self,
        base_session,
        organization_id,
    ):
        other_session = PaymentLinkCheckoutSessionFactory()
        queryset = PaymentLinkCheckoutSessionSelector.get_queryset(
            organization_id=organization_id,
        )

        assert base_session in queryset
        assert other_session not in queryset

    def test_applies_context_scope(
        self,
        base_session,
        context_id,
    ):
        queryset = PaymentLinkCheckoutSessionSelector.get_queryset(
            context_id=context_id,
        )

        assert base_session in queryset

    def test_can_filter_by_organization_and_context(
        self,
        base_session,
        organization_id,
        context_id,
    ):
        queryset = PaymentLinkCheckoutSessionSelector.get_queryset(
            organization_id=organization_id,
            context_id=context_id,
        )

        assert list(queryset) == [base_session]

    def test_omitted_scope_returns_all_sessions(self, base_session):
        assert base_session in PaymentLinkCheckoutSessionSelector.get_queryset()


class TestGetById:
    def test_returns_session_by_id(self, base_session):
        result = PaymentLinkCheckoutSessionSelector.get_by_id(base_session.pk)

        assert result == base_session

    def test_returns_none_for_unknown_id(self):
        result = PaymentLinkCheckoutSessionSelector.get_by_id(uuid4())

        assert result is None

    def test_respects_organization_scope(self, base_session):
        result = PaymentLinkCheckoutSessionSelector.get_by_id(
            base_session.pk,
            organization_id=uuid4(),
        )

        assert result is None

    def test_respects_context_scope(self, base_session):
        result = PaymentLinkCheckoutSessionSelector.get_by_id(
            base_session.pk,
            context_id=uuid4(),
        )

        assert result is None

    def test_returns_checkout_without_additional_query(self, base_session):
        with pytest.django_assert_num_queries(1):
            result = PaymentLinkCheckoutSessionSelector.get_by_id(base_session.pk)
            assert result.checkout.pk == base_session.checkout_id


class TestGetBySessionKey:
    def test_returns_session_by_session_key(self, base_session):
        result = PaymentLinkCheckoutSessionSelector.get_by_session_key(
            base_session.session_key,
        )

        assert result == base_session

    def test_returns_none_for_unknown_session_key(self):
        result = PaymentLinkCheckoutSessionSelector.get_by_session_key(
            "unknown-session-key",
        )

        assert result is None

    def test_respects_organization_scope(self, base_session):
        result = PaymentLinkCheckoutSessionSelector.get_by_session_key(
            base_session.session_key,
            organization_id=uuid4(),
        )

        assert result is None

    def test_respects_context_scope(self, base_session):
        result = PaymentLinkCheckoutSessionSelector.get_by_session_key(
            base_session.session_key,
            context_id=uuid4(),
        )

        assert result is None


class TestGetByIdempotencyKey:
    def test_returns_session_by_idempotency_key(self, checkout):
        session = create_session(
            checkout,
            idempotency_key="request-unique-001",
        )

        result = PaymentLinkCheckoutSessionSelector.get_by_idempotency_key(
            "request-unique-001",
            organization_id=session.organization_id,
        )

        assert result == session

    def test_returns_none_for_unknown_key(self, organization_id):
        result = PaymentLinkCheckoutSessionSelector.get_by_idempotency_key(
            "unknown-idempotency-key",
            organization_id=organization_id,
        )

        assert result is None

    def test_filters_by_checkout(self, checkout):
        session = create_session(
            checkout,
            idempotency_key="checkout-specific-key",
        )

        result = PaymentLinkCheckoutSessionSelector.get_by_idempotency_key(
            "checkout-specific-key",
            organization_id=session.organization_id,
            checkout_id=checkout.pk,
        )

        assert result == session

    def test_excludes_sessions_from_another_checkout(
        self,
        checkout,
        base_session,
    ):
        session = create_session(
            checkout,
            idempotency_key="checkout-specific-key-2",
        )

        result = PaymentLinkCheckoutSessionSelector.get_by_idempotency_key(
            "checkout-specific-key-2",
            organization_id=session.organization_id,
            checkout_id=base_session.checkout_id,
        )

        assert result is None

    def test_respects_context_scope(self, base_session):
        result = PaymentLinkCheckoutSessionSelector.get_by_idempotency_key(
            base_session.idempotency_key,
            organization_id=base_session.organization_id,
            context_id=uuid4(),
        )

        assert result is None


class TestGetByPaymentReference:
    def test_returns_session_by_payment_reference(self, checkout):
        session = create_session(
            checkout,
            payment_reference="PAY-REFERENCE-001",
        )

        result = PaymentLinkCheckoutSessionSelector.get_by_payment_reference(
            "PAY-REFERENCE-001",
            organization_id=session.organization_id,
        )

        assert result == session

    def test_returns_none_for_unknown_reference(self, organization_id):
        result = PaymentLinkCheckoutSessionSelector.get_by_payment_reference(
            "UNKNOWN-REFERENCE",
            organization_id=organization_id,
        )

        assert result is None

    def test_respects_organization_scope(self, base_session):
        result = PaymentLinkCheckoutSessionSelector.get_by_payment_reference(
            base_session.payment_reference,
            organization_id=uuid4(),
        )

        assert result is None

    def test_respects_context_scope(self, base_session):
        result = PaymentLinkCheckoutSessionSelector.get_by_payment_reference(
            base_session.payment_reference,
            organization_id=base_session.organization_id,
            context_id=uuid4(),
        )

        assert result is None


class TestGetByPaymentId:
    def test_returns_session_by_payment_id(self, checkout):
        payment_id = uuid4()
        session = create_session(checkout, payment_id=payment_id)

        result = PaymentLinkCheckoutSessionSelector.get_by_payment_id(
            payment_id,
            organization_id=session.organization_id,
        )

        assert result == session

    def test_returns_none_for_unknown_payment_id(self, organization_id):
        result = PaymentLinkCheckoutSessionSelector.get_by_payment_id(
            uuid4(),
            organization_id=organization_id,
        )

        assert result is None

    def test_respects_tenant_scope(self, base_session):
        result = PaymentLinkCheckoutSessionSelector.get_by_payment_id(
            base_session.payment_id,
            organization_id=uuid4(),
        )

        assert result is None


class TestGetForCheckout:
    def test_returns_sessions_for_checkout(self, checkout, organization_id):
        first = create_session(checkout)
        second = create_session(checkout)

        results = PaymentLinkCheckoutSessionSelector.get_for_checkout(
            checkout.pk,
            organization_id=organization_id,
        )

        assert set(results) >= {first, second}

    def test_excludes_other_checkouts(self, base_session, organization_id):
        other_session = PaymentLinkCheckoutSessionFactory()
        results = PaymentLinkCheckoutSessionSelector.get_for_checkout(
            base_session.checkout_id,
            organization_id=organization_id,
        )

        assert base_session in results
        assert other_session not in results

    def test_respects_context_scope(self, base_session):
        results = PaymentLinkCheckoutSessionSelector.get_for_checkout(
            base_session.checkout_id,
            organization_id=base_session.organization_id,
            context_id=uuid4(),
        )

        assert not results

    def test_orders_newest_first(self, checkout, organization_id):
        older = create_session(checkout)
        newer = create_session(checkout)

        results = list(
            PaymentLinkCheckoutSessionSelector.get_for_checkout(
                checkout.pk,
                organization_id=organization_id,
            )
        )

        assert results.index(newer) < results.index(older)


class TestGetForCustomer:
    def test_returns_registered_customer_sessions(self, checkout):
        customer_id = uuid4()
        session = create_session(
            checkout,
            customer_type=PaymentLinkCheckoutSession.CustomerType.REGISTERED,
            customer_id=customer_id,
        )

        results = PaymentLinkCheckoutSessionSelector.get_for_customer(
            customer_id,
            organization_id=session.organization_id,
        )

        assert session in results

    def test_excludes_guest_sessions(self, checkout):
        guest = create_session(checkout)

        results = PaymentLinkCheckoutSessionSelector.get_for_customer(
            guest.customer_id or uuid4(),
            organization_id=guest.organization_id,
        )

        assert guest not in results

    def test_respects_organization_scope(self, base_session):
        customer_id = uuid4()
        session = create_session(
            base_session.checkout,
            customer_type=PaymentLinkCheckoutSession.CustomerType.REGISTERED,
            customer_id=customer_id,
        )

        results = PaymentLinkCheckoutSessionSelector.get_for_customer(
            customer_id,
            organization_id=uuid4(),
        )

        assert session not in results

    def test_respects_context_scope(self, base_session):
        customer_id = uuid4()
        session = create_session(
            base_session.checkout,
            customer_type=PaymentLinkCheckoutSession.CustomerType.REGISTERED,
            customer_id=customer_id,
        )

        results = PaymentLinkCheckoutSessionSelector.get_for_customer(
            customer_id,
            organization_id=session.organization_id,
            context_id=uuid4(),
        )

        assert session not in results


class TestGetForCustomerEmail:
    def test_returns_sessions_matching_email_case_insensitively(
        self,
        checkout,
    ):
        session = create_session(
            checkout,
            customer_email="Customer@Example.com",
        )

        results = PaymentLinkCheckoutSessionSelector.get_for_customer_email(
            "  customer@example.com  ",
            organization_id=session.organization_id,
        )

        assert session in results

    def test_returns_empty_queryset_for_unknown_email(self, organization_id):
        results = PaymentLinkCheckoutSessionSelector.get_for_customer_email(
            "missing@example.com",
            organization_id=organization_id,
        )

        assert not results.exists()

    def test_respects_context_scope(self, base_session):
        results = PaymentLinkCheckoutSessionSelector.get_for_customer_email(
            base_session.customer_email,
            organization_id=base_session.organization_id,
            context_id=uuid4(),
        )

        assert not results.exists()


class TestGetByStatus:
    def test_returns_sessions_with_requested_status(self, checkout):
        session = create_session(
            checkout,
            status=PaymentLinkCheckoutSession.Status.IN_PROGRESS,
        )

        results = PaymentLinkCheckoutSessionSelector.get_by_status(
            PaymentLinkCheckoutSession.Status.IN_PROGRESS,
            organization_id=session.organization_id,
        )

        assert session in results
        assert all(
            item.status == PaymentLinkCheckoutSession.Status.IN_PROGRESS
            for item in results
        )

    def test_returns_empty_queryset_when_status_has_no_matches(
        self,
        organization_id,
    ):
        results = PaymentLinkCheckoutSessionSelector.get_by_status(
            PaymentLinkCheckoutSession.Status.EXPIRED,
            organization_id=organization_id,
        )

        assert not results.exists()

    def test_respects_context_scope(self, base_session):
        results = PaymentLinkCheckoutSessionSelector.get_by_status(
            base_session.status,
            organization_id=base_session.organization_id,
            context_id=uuid4(),
        )

        assert not results.exists()


class TestGetOpenSessions:
    @pytest.mark.parametrize(
        "status",
        [
            PaymentLinkCheckoutSession.Status.CREATED,
            PaymentLinkCheckoutSession.Status.IN_PROGRESS,
            PaymentLinkCheckoutSession.Status.PENDING_PAYMENT,
        ],
    )
    def test_includes_each_open_status(self, checkout, status):
        session = create_session(checkout, status=status)

        results = PaymentLinkCheckoutSessionSelector.get_open_sessions(
            organization_id=session.organization_id,
        )

        assert session in results

    @pytest.mark.parametrize(
        "status",
        [
            PaymentLinkCheckoutSession.Status.COMPLETED,
            PaymentLinkCheckoutSession.Status.FAILED,
            PaymentLinkCheckoutSession.Status.CANCELLED,
            PaymentLinkCheckoutSession.Status.EXPIRED,
        ],
    )
    def test_excludes_terminal_statuses(self, checkout, status):
        overrides = {"status": status}
        if status == PaymentLinkCheckoutSession.Status.COMPLETED:
            overrides["completed_at"] = timezone.now()
        if status == PaymentLinkCheckoutSession.Status.CANCELLED:
            overrides["cancelled_at"] = timezone.now()

        session = create_session(checkout, **overrides)

        results = PaymentLinkCheckoutSessionSelector.get_open_sessions(
            organization_id=session.organization_id,
        )

        assert session not in results

    def test_can_filter_by_checkout(self, base_session, checkout):
        session = create_session(checkout)

        results = PaymentLinkCheckoutSessionSelector.get_open_sessions(
            organization_id=session.organization_id,
            checkout_id=checkout.pk,
        )

        assert session in results
        assert base_session in results

    def test_respects_context_scope(self, base_session):
        results = PaymentLinkCheckoutSessionSelector.get_open_sessions(
            organization_id=base_session.organization_id,
            context_id=uuid4(),
        )

        assert not results.exists()


class TestGetTerminalSessions:
    @pytest.mark.parametrize(
        "status,extra_fields",
        [
            (PaymentLinkCheckoutSession.Status.COMPLETED, {"completed_at": timezone.now()}),
            (PaymentLinkCheckoutSession.Status.FAILED, {}),
            (PaymentLinkCheckoutSession.Status.CANCELLED, {"cancelled_at": timezone.now()}),
            (PaymentLinkCheckoutSession.Status.EXPIRED, {}),
        ],
    )
    def test_includes_terminal_statuses(self, checkout, status, extra_fields):
        session = create_session(
            checkout,
            status=status,
            **extra_fields,
        )

        results = PaymentLinkCheckoutSessionSelector.get_terminal_sessions(
            organization_id=session.organization_id,
        )

        assert session in results

    def test_excludes_open_sessions(self, base_session):
        results = PaymentLinkCheckoutSessionSelector.get_terminal_sessions(
            organization_id=base_session.organization_id,
        )

        assert base_session not in results

    def test_can_filter_by_checkout(self, checkout):
        session = create_session(checkout, status=PaymentLinkCheckoutSession.Status.FAILED)

        results = PaymentLinkCheckoutSessionSelector.get_terminal_sessions(
            organization_id=session.organization_id,
            checkout_id=checkout.pk,
        )

        assert session in results


class TestGetExpiredOpenSessions:
    def test_returns_expired_open_sessions(self, checkout):
        expired = create_session(
            checkout,
            expires_at=timezone.now() - timedelta(minutes=5),
        )

        results = PaymentLinkCheckoutSessionSelector.get_expired_open_sessions(
            organization_id=expired.organization_id,
        )

        assert expired in results

    def test_excludes_open_sessions_not_yet_expired(self, checkout):
        active = create_session(
            checkout,
            expires_at=timezone.now() + timedelta(hours=1),
        )

        results = PaymentLinkCheckoutSessionSelector.get_expired_open_sessions(
            organization_id=active.organization_id,
        )

        assert active not in results

    def test_excludes_terminal_sessions(self, checkout):
        terminal = create_session(
            checkout,
            status=PaymentLinkCheckoutSession.Status.FAILED,
            expires_at=timezone.now() - timedelta(minutes=5),
        )

        results = PaymentLinkCheckoutSessionSelector.get_expired_open_sessions(
            organization_id=terminal.organization_id,
        )

        assert terminal not in results

    def test_uses_supplied_as_of_time(self, checkout):
        reference_time = timezone.now()
        session = create_session(
            checkout,
            expires_at=reference_time - timedelta(seconds=1),
        )

        results = PaymentLinkCheckoutSessionSelector.get_expired_open_sessions(
            organization_id=session.organization_id,
            as_of=reference_time,
        )

        assert session in results

    def test_can_filter_by_checkout(self, checkout):
        session = create_session(
            checkout,
            expires_at=timezone.now() - timedelta(minutes=1),
        )

        results = PaymentLinkCheckoutSessionSelector.get_expired_open_sessions(
            organization_id=session.organization_id,
            checkout_id=checkout.pk,
        )

        assert session in results

    def test_can_run_without_tenant_scope(self, checkout):
        session = create_session(
            checkout,
            expires_at=timezone.now() - timedelta(minutes=1),
        )

        results = PaymentLinkCheckoutSessionSelector.get_expired_open_sessions(
            as_of=timezone.now(),
        )

        assert session in results


class TestGetExpiringSessions:
    def test_returns_sessions_expiring_within_duration(self, checkout):
        reference_time = timezone.now()
        session = create_session(
            checkout,
            expires_at=reference_time + timedelta(minutes=10),
        )

        results = PaymentLinkCheckoutSessionSelector.get_expiring_sessions(
            organization_id=session.organization_id,
            within=timedelta(minutes=15),
            as_of=reference_time,
        )

        assert session in results

    def test_excludes_sessions_expiring_after_window(self, checkout):
        reference_time = timezone.now()
        session = create_session(
            checkout,
            expires_at=reference_time + timedelta(hours=2),
        )

        results = PaymentLinkCheckoutSessionSelector.get_expiring_sessions(
            organization_id=session.organization_id,
            within=timedelta(minutes=15),
            as_of=reference_time,
        )

        assert session not in results

    def test_excludes_sessions_already_expired(self, checkout):
        reference_time = timezone.now()
        session = create_session(
            checkout,
            expires_at=reference_time - timedelta(minutes=1),
        )

        results = PaymentLinkCheckoutSessionSelector.get_expiring_sessions(
            organization_id=session.organization_id,
            within=timedelta(minutes=15),
            as_of=reference_time,
        )

        assert session not in results

    def test_excludes_terminal_sessions(self, checkout):
        reference_time = timezone.now()
        session = create_session(
            checkout,
            status=PaymentLinkCheckoutSession.Status.FAILED,
            expires_at=reference_time + timedelta(minutes=5),
        )

        results = PaymentLinkCheckoutSessionSelector.get_expiring_sessions(
            organization_id=session.organization_id,
            within=timedelta(minutes=15),
            as_of=reference_time,
        )

        assert session not in results


class TestGetPendingPaymentSessions:
    def test_returns_pending_payment_sessions(self, checkout):
        session = create_session(
            checkout,
            status=PaymentLinkCheckoutSession.Status.PENDING_PAYMENT,
        )

        results = PaymentLinkCheckoutSessionSelector.get_pending_payment_sessions(
            organization_id=session.organization_id,
        )

        assert session in results

    def test_excludes_other_statuses(self, base_session):
        results = PaymentLinkCheckoutSessionSelector.get_pending_payment_sessions(
            organization_id=base_session.organization_id,
        )

        assert base_session not in results

    def test_can_filter_by_checkout(self, checkout):
        session = create_session(
            checkout,
            status=PaymentLinkCheckoutSession.Status.PENDING_PAYMENT,
        )

        results = PaymentLinkCheckoutSessionSelector.get_pending_payment_sessions(
            organization_id=session.organization_id,
            checkout_id=checkout.pk,
        )

        assert session in results


class TestGetCompletedSessions:
    def test_returns_completed_sessions(self, checkout):
        session = create_session(
            checkout,
            status=PaymentLinkCheckoutSession.Status.COMPLETED,
            completed_at=timezone.now(),
        )

        results = PaymentLinkCheckoutSessionSelector.get_completed_sessions(
            organization_id=session.organization_id,
        )

        assert session in results

    def test_excludes_non_completed_sessions(self, base_session):
        results = PaymentLinkCheckoutSessionSelector.get_completed_sessions(
            organization_id=base_session.organization_id,
        )

        assert base_session not in results

    def test_can_filter_by_checkout(self, checkout):
        session = create_session(
            checkout,
            status=PaymentLinkCheckoutSession.Status.COMPLETED,
            completed_at=timezone.now(),
        )

        results = PaymentLinkCheckoutSessionSelector.get_completed_sessions(
            organization_id=session.organization_id,
            checkout_id=checkout.pk,
        )

        assert session in results


class TestGetFailedSessions:
    def test_returns_failed_sessions(self, checkout):
        session = create_session(
            checkout,
            status=PaymentLinkCheckoutSession.Status.FAILED,
        )

        results = PaymentLinkCheckoutSessionSelector.get_failed_sessions(
            organization_id=session.organization_id,
        )

        assert session in results

    def test_excludes_other_statuses(self, base_session):
        results = PaymentLinkCheckoutSessionSelector.get_failed_sessions(
            organization_id=base_session.organization_id,
        )

        assert base_session not in results

    def test_can_filter_by_checkout(self, checkout):
        session = create_session(
            checkout,
            status=PaymentLinkCheckoutSession.Status.FAILED,
        )

        results = PaymentLinkCheckoutSessionSelector.get_failed_sessions(
            organization_id=session.organization_id,
            checkout_id=checkout.pk,
        )

        assert session in results


class TestGetCancelledSessions:
    def test_returns_cancelled_sessions(self, checkout):
        session = create_session(
            checkout,
            status=PaymentLinkCheckoutSession.Status.CANCELLED,
            cancelled_at=timezone.now(),
        )

        results = PaymentLinkCheckoutSessionSelector.get_cancelled_sessions(
            organization_id=session.organization_id,
        )

        assert session in results

    def test_excludes_other_statuses(self, base_session):
        results = PaymentLinkCheckoutSessionSelector.get_cancelled_sessions(
            organization_id=base_session.organization_id,
        )

        assert base_session not in results

    def test_can_filter_by_checkout(self, checkout):
        session = create_session(
            checkout,
            status=PaymentLinkCheckoutSession.Status.CANCELLED,
            cancelled_at=timezone.now(),
        )

        results = PaymentLinkCheckoutSessionSelector.get_cancelled_sessions(
            organization_id=session.organization_id,
            checkout_id=checkout.pk,
        )

        assert session in results


class TestGetGuestSessions:
    def test_returns_guest_sessions(self, base_session):
        results = PaymentLinkCheckoutSessionSelector.get_guest_sessions(
            organization_id=base_session.organization_id,
        )

        assert base_session in results

    def test_excludes_registered_customer_sessions(self, checkout):
        registered = create_session(
            checkout,
            customer_type=PaymentLinkCheckoutSession.CustomerType.REGISTERED,
            customer_id=uuid4(),
        )

        results = PaymentLinkCheckoutSessionSelector.get_guest_sessions(
            organization_id=registered.organization_id,
        )

        assert registered not in results

    def test_can_filter_by_checkout(self, base_session):
        results = PaymentLinkCheckoutSessionSelector.get_guest_sessions(
            organization_id=base_session.organization_id,
            checkout_id=base_session.checkout_id,
        )

        assert base_session in results


class TestGetRegisteredCustomerSessions:
    def test_returns_registered_customer_sessions(self, checkout):
        session = create_session(
            checkout,
            customer_type=PaymentLinkCheckoutSession.CustomerType.REGISTERED,
            customer_id=uuid4(),
        )

        results = (
            PaymentLinkCheckoutSessionSelector.get_registered_customer_sessions(
                organization_id=session.organization_id,
            )
        )

        assert session in results

    def test_excludes_guest_sessions(self, base_session):
        results = (
            PaymentLinkCheckoutSessionSelector.get_registered_customer_sessions(
                organization_id=base_session.organization_id,
            )
        )

        assert base_session not in results

    def test_can_filter_by_checkout(self, checkout):
        session = create_session(
            checkout,
            customer_type=PaymentLinkCheckoutSession.CustomerType.REGISTERED,
            customer_id=uuid4(),
        )

        results = (
            PaymentLinkCheckoutSessionSelector.get_registered_customer_sessions(
                organization_id=session.organization_id,
                checkout_id=checkout.pk,
            )
        )

        assert session in results


class TestSearch:
    @pytest.mark.parametrize(
        "field,value",
        [
            ("customer_email", "searchable@example.com"),
            ("customer_name", "Searchable Customer"),
            ("customer_phone", "+2348012345678"),
            ("session_key", "searchable-session-key"),
            ("payment_reference", "SEARCH-PAY-001"),
            ("idempotency_key", "search-idempotency-001"),
        ],
    )
    def test_searches_supported_fields(self, checkout, field, value):
        session = create_session(checkout, **{field: value})

        results = PaymentLinkCheckoutSessionSelector.search(
            value,
            organization_id=session.organization_id,
        )

        assert session in results

    def test_search_is_case_insensitive_for_email(self, checkout):
        session = create_session(
            checkout,
            customer_email="Searchable@Example.com",
        )

        results = PaymentLinkCheckoutSessionSelector.search(
            "searchable@example.com",
            organization_id=session.organization_id,
        )

        assert session in results

    def test_search_strips_surrounding_whitespace(self, checkout):
        session = create_session(
            checkout,
            customer_name="Searchable Customer",
        )

        results = PaymentLinkCheckoutSessionSelector.search(
            "  Searchable Customer  ",
            organization_id=session.organization_id,
        )

        assert session in results

    def test_empty_search_returns_empty_queryset(self, base_session):
        results = PaymentLinkCheckoutSessionSelector.search(
            "   ",
            organization_id=base_session.organization_id,
        )

        assert not results.exists()

    def test_none_search_returns_empty_queryset(self, base_session):
        results = PaymentLinkCheckoutSessionSelector.search(
            None,
            organization_id=base_session.organization_id,
        )

        assert not results.exists()

    def test_search_respects_organization_scope(self, base_session):
        results = PaymentLinkCheckoutSessionSelector.search(
            base_session.customer_email,
            organization_id=uuid4(),
        )

        assert base_session not in results

    def test_search_respects_context_scope(self, base_session):
        results = PaymentLinkCheckoutSessionSelector.search(
            base_session.customer_email,
            organization_id=base_session.organization_id,
            context_id=uuid4(),
        )

        assert base_session not in results

    def test_search_can_filter_by_checkout(self, checkout):
        session = create_session(
            checkout,
            customer_name="Checkout Scoped Search",
        )

        results = PaymentLinkCheckoutSessionSelector.search(
            "Checkout Scoped Search",
            organization_id=session.organization_id,
            checkout_id=checkout.pk,
        )

        assert session in results


class TestFilterSessions:
    def test_filters_by_checkout(self, base_session):
        results = PaymentLinkCheckoutSessionSelector.filter_sessions(
            organization_id=base_session.organization_id,
            checkout_id=base_session.checkout_id,
        )

        assert base_session in results

    def test_filters_by_customer_id(self, checkout):
        customer_id = uuid4()
        session = create_session(
            checkout,
            customer_type=PaymentLinkCheckoutSession.CustomerType.REGISTERED,
            customer_id=customer_id,
        )

        results = PaymentLinkCheckoutSessionSelector.filter_sessions(
            organization_id=session.organization_id,
            customer_id=customer_id,
        )

        assert session in results

    def test_filters_by_customer_email_case_insensitively(self, checkout):
        session = create_session(
            checkout,
            customer_email="Filter@Example.com",
        )

        results = PaymentLinkCheckoutSessionSelector.filter_sessions(
            organization_id=session.organization_id,
            customer_email="  filter@example.com  ",
        )

        assert session in results

    def test_filters_by_customer_type(self, base_session):
        results = PaymentLinkCheckoutSessionSelector.filter_sessions(
            organization_id=base_session.organization_id,
            customer_type=PaymentLinkCheckoutSession.CustomerType.GUEST,
        )

        assert base_session in results

    def test_filters_by_status(self, base_session):
        results = PaymentLinkCheckoutSessionSelector.filter_sessions(
            organization_id=base_session.organization_id,
            status=base_session.status,
        )

        assert base_session in results

    def test_filters_by_current_step(self, base_session):
        results = PaymentLinkCheckoutSessionSelector.filter_sessions(
            organization_id=base_session.organization_id,
            current_step=base_session.current_step,
        )

        assert base_session in results

    def test_filters_by_payment_reference(self, checkout):
        session = create_session(
            checkout,
            payment_reference="FILTER-PAYMENT-REF",
        )

        results = PaymentLinkCheckoutSessionSelector.filter_sessions(
            organization_id=session.organization_id,
            payment_reference="FILTER-PAYMENT-REF",
        )

        assert session in results

    def test_filters_by_payment_id(self, checkout):
        payment_id = uuid4()
        session = create_session(checkout, payment_id=payment_id)

        results = PaymentLinkCheckoutSessionSelector.filter_sessions(
            organization_id=session.organization_id,
            payment_id=payment_id,
        )

        assert session in results

    def test_filters_by_created_date_range(self, base_session):
        results = PaymentLinkCheckoutSessionSelector.filter_sessions(
            organization_id=base_session.organization_id,
            created_after=base_session.created_at - timedelta(seconds=1),
            created_before=base_session.created_at + timedelta(seconds=1),
        )

        assert base_session in results

    def test_filters_by_expiration_date_range(self, base_session):
        results = PaymentLinkCheckoutSessionSelector.filter_sessions(
            organization_id=base_session.organization_id,
            expires_after=base_session.expires_at - timedelta(seconds=1),
            expires_before=base_session.expires_at + timedelta(seconds=1),
        )

        assert base_session in results

    def test_filters_by_completion_date_range(self, checkout):
        completed_at = timezone.now()
        session = create_session(
            checkout,
            status=PaymentLinkCheckoutSession.Status.COMPLETED,
            completed_at=completed_at,
        )

        results = PaymentLinkCheckoutSessionSelector.filter_sessions(
            organization_id=session.organization_id,
            completed_after=completed_at - timedelta(seconds=1),
            completed_before=completed_at + timedelta(seconds=1),
        )

        assert session in results

    def test_combines_multiple_filters(self, checkout):
        customer_id = uuid4()
        session = create_session(
            checkout,
            customer_type=PaymentLinkCheckoutSession.CustomerType.REGISTERED,
            customer_id=customer_id,
            status=PaymentLinkCheckoutSession.Status.IN_PROGRESS,
            current_step=PaymentLinkCheckoutSession.Step.REVIEW,
            customer_email="combined@example.com",
        )

        results = PaymentLinkCheckoutSessionSelector.filter_sessions(
            organization_id=session.organization_id,
            context_id=session.context_id,
            checkout_id=checkout.pk,
            customer_id=customer_id,
            customer_email="COMBINED@example.com",
            customer_type=PaymentLinkCheckoutSession.CustomerType.REGISTERED,
            status=PaymentLinkCheckoutSession.Status.IN_PROGRESS,
            current_step=PaymentLinkCheckoutSession.Step.REVIEW,
        )

        assert list(results) == [session]

    def test_returns_queryset_without_evaluating_it(self, organization_id):
        queryset = PaymentLinkCheckoutSessionSelector.filter_sessions(
            organization_id=organization_id,
        )

        assert isinstance(queryset, QuerySet)
        assert queryset.model is PaymentLinkCheckoutSession


class TestGetRecentSessions:
    def test_returns_recent_sessions(self, checkout):
        first = create_session(checkout)
        second = create_session(checkout)

        results = list(
            PaymentLinkCheckoutSessionSelector.get_recent_sessions(
                organization_id=first.organization_id,
            )
        )

        assert first in results
        assert second in results
        assert results.index(second) < results.index(first)

    def test_respects_limit(self, checkout):
        session = create_session(checkout)

        results = PaymentLinkCheckoutSessionSelector.get_recent_sessions(
            organization_id=session.organization_id,
            limit=1,
        )

        assert len(results) == 1

    def test_zero_limit_returns_empty_queryset(self, base_session):
        results = PaymentLinkCheckoutSessionSelector.get_recent_sessions(
            organization_id=base_session.organization_id,
            limit=0,
        )

        assert list(results) == []

    def test_negative_limit_returns_empty_queryset(self, base_session):
        results = PaymentLinkCheckoutSessionSelector.get_recent_sessions(
            organization_id=base_session.organization_id,
            limit=-5,
        )

        assert list(results) == []

    def test_can_filter_by_checkout(self, base_session):
        results = PaymentLinkCheckoutSessionSelector.get_recent_sessions(
            organization_id=base_session.organization_id,
            checkout_id=base_session.checkout_id,
        )

        assert base_session in results


class TestCountByStatus:
    def test_returns_grouped_status_counts(self, checkout):
        first = create_session(
            checkout,
            status=PaymentLinkCheckoutSession.Status.CREATED,
        )
        second = create_session(
            checkout,
            status=PaymentLinkCheckoutSession.Status.CREATED,
        )
        create_session(
            checkout,
            status=PaymentLinkCheckoutSession.Status.FAILED,
        )

        counts = {
            item["status"]: item["total"]
            for item in PaymentLinkCheckoutSessionSelector.count_by_status(
                organization_id=first.organization_id,
            )
        }

        assert counts[PaymentLinkCheckoutSession.Status.CREATED] >= 2
        assert counts[PaymentLinkCheckoutSession.Status.FAILED] >= 1

    def test_returns_empty_result_for_unmatched_scope(self):
        results = list(
            PaymentLinkCheckoutSessionSelector.count_by_status(
                organization_id=uuid4(),
            )
        )

        assert results == []

    def test_can_filter_by_checkout(self, base_session):
        counts = list(
            PaymentLinkCheckoutSessionSelector.count_by_status(
                organization_id=base_session.organization_id,
                checkout_id=base_session.checkout_id,
            )
        )

        assert counts
        assert sum(item["total"] for item in counts) >= 1

    def test_returns_queryset_of_aggregated_rows(self, organization_id):
        results = PaymentLinkCheckoutSessionSelector.count_by_status(
            organization_id=organization_id,
        )

        assert isinstance(results, QuerySet)


class TestGetSessionStatistics:
    def test_returns_expected_aggregate_keys(self, organization_id):
        statistics = PaymentLinkCheckoutSessionSelector.get_session_statistics(
            organization_id=organization_id,
        )

        assert set(statistics) == {
            "total_sessions",
            "completed_sessions",
            "failed_sessions",
            "cancelled_sessions",
            "expired_sessions",
            "open_sessions",
            "total_amount",
            "average_amount",
            "earliest_session",
            "latest_session",
        }

    def test_counts_sessions_by_lifecycle_status(self, checkout):
        completed = create_session(
            checkout,
            status=PaymentLinkCheckoutSession.Status.COMPLETED,
            completed_at=timezone.now(),
            amount=Decimal("125.5000"),
        )
        failed = create_session(
            checkout,
            status=PaymentLinkCheckoutSession.Status.FAILED,
            amount=Decimal("25.0000"),
        )
        open_session = create_session(
            checkout,
            status=PaymentLinkCheckoutSession.Status.IN_PROGRESS,
            amount=Decimal("50.0000"),
        )

        statistics = PaymentLinkCheckoutSessionSelector.get_session_statistics(
            organization_id=completed.organization_id,
            checkout_id=checkout.pk,
        )

        assert statistics["total_sessions"] >= 3
        assert statistics["completed_sessions"] >= 1
        assert statistics["failed_sessions"] >= 1
        assert statistics["open_sessions"] >= 1
        assert statistics["total_amount"] >= Decimal("200.5000")
        assert statistics["average_amount"] is not None
        assert statistics["earliest_session"] is not None
        assert statistics["latest_session"] is not None

    def test_counts_cancelled_and_expired_sessions(self, checkout):
        cancelled = create_session(
            checkout,
            status=PaymentLinkCheckoutSession.Status.CANCELLED,
            cancelled_at=timezone.now(),
        )
        expired = create_session(
            checkout,
            status=PaymentLinkCheckoutSession.Status.EXPIRED,
        )

        statistics = PaymentLinkCheckoutSessionSelector.get_session_statistics(
            organization_id=cancelled.organization_id,
            checkout_id=checkout.pk,
        )

        assert statistics["cancelled_sessions"] >= 1
        assert statistics["expired_sessions"] >= 1

    def test_applies_created_date_range(self, checkout):
        session = create_session(checkout)

        statistics = PaymentLinkCheckoutSessionSelector.get_session_statistics(
            organization_id=session.organization_id,
            created_after=session.created_at - timedelta(seconds=1),
            created_before=session.created_at + timedelta(seconds=1),
        )

        assert statistics["total_sessions"] == 1

    def test_can_filter_by_checkout(self, base_session):
        statistics = PaymentLinkCheckoutSessionSelector.get_session_statistics(
            organization_id=base_session.organization_id,
            checkout_id=base_session.checkout_id,
        )

        assert statistics["total_sessions"] >= 1

    def test_returns_zero_counts_for_empty_scope(self):
        statistics = PaymentLinkCheckoutSessionSelector.get_session_statistics(
            organization_id=uuid4(),
        )

        assert statistics["total_sessions"] == 0
        assert statistics["completed_sessions"] == 0
        assert statistics["failed_sessions"] == 0
        assert statistics["cancelled_sessions"] == 0
        assert statistics["expired_sessions"] == 0
        assert statistics["open_sessions"] == 0
        assert statistics["total_amount"] is None
        assert statistics["average_amount"] is None
        assert statistics["earliest_session"] is None
        assert statistics["latest_session"] is None