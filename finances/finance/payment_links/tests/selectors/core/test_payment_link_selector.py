from __future__ import annotations

import uuid
from datetime import timedelta
from decimal import Decimal

import pytest
from django.db import connection, transaction
from django.utils import timezone

from core.finance.payment_links.models.core.payment_link import PaymentLink
from core.finance.payment_links.selectors.core.payment_link_selector import (
    PAYMENT_LINK_ORDERING_FIELDS,
    PAYMENT_LINK_SEARCH_FIELDS,
    get_active_payment_links,
    get_expired_payment_links,
    get_payment_link_amount_range,
    get_payment_link_by_id,
    get_payment_link_by_name,
    get_payment_link_by_public_id,
    get_payment_link_by_public_token,
    get_payment_link_by_slug,
    get_payment_link_count,
    get_payment_link_for_update,
    get_payment_link_queryset,
    get_payment_links,
    get_payment_links_accepting_payments,
    get_payment_links_at_usage_limit,
    get_payment_links_by_currency,
    get_payment_links_by_purpose,
    get_payment_links_by_status,
    get_payment_links_by_type,
    get_payment_links_created_between,
    get_payment_links_created_by,
    get_payment_links_expiring_between,
    get_payment_links_for_context,
    get_payment_links_for_organization,
    get_payment_links_for_update,
    get_payment_links_requiring_authentication,
    get_payment_links_updated_since,
    get_payment_links_with_metadata,
    get_payment_links_with_overpayment,
    get_payment_links_with_partial_payments,
    get_payment_links_with_remaining_uses,
    get_payment_links_with_usage,
    get_public_payment_links,
    get_scheduled_payment_links,
    payment_link_exists,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def organization_id():
    return uuid.uuid4()


@pytest.fixture
def context_id():
    return uuid.uuid4()


@pytest.fixture
def created_by_id():
    return uuid.uuid4()


@pytest.fixture
def payment_link_factory(organization_id, context_id, created_by_id):
    def create_payment_link(**overrides):
        values = {
            "organization_id": organization_id,
            "context_id": context_id,
            "created_by_id": created_by_id,
            "name": "Test Payment Link",
            "title": "Test Payment",
            "slug": f"payment-{uuid.uuid4().hex[:12]}",
            "amount_type": PaymentLink.AmountType.FIXED,
            "amount": Decimal("1500.0000"),
            "currency": "NGN",
            "status": PaymentLink.Status.DRAFT,
            "is_active": False,
            "is_public": True,
        }
        values.update(overrides)
        return PaymentLink.objects.create(**values)

    return create_payment_link


def ids(queryset):
    return set(queryset.values_list("pk", flat=True))


class TestPaymentLinkSelectorConstants:
    def test_ordering_fields_are_allowlisted(self):
        assert PAYMENT_LINK_ORDERING_FIELDS == {
            "created_at",
            "-created_at",
            "updated_at",
            "-updated_at",
            "name",
            "-name",
            "title",
            "-title",
            "amount",
            "-amount",
            "expires_at",
            "-expires_at",
            "usage_count",
            "-usage_count",
        }

    def test_search_fields_cover_expected_text_fields(self):
        assert PAYMENT_LINK_SEARCH_FIELDS == (
            "name",
            "title",
            "description",
            "slug",
        )


class TestPaymentLinkBaseQueryset:
    def test_returns_payment_link_queryset(self, payment_link_factory):
        payment_link = payment_link_factory()

        queryset = get_payment_link_queryset()

        assert queryset.model is PaymentLink
        assert payment_link in queryset

    def test_base_queryset_uses_model_default_ordering(
        self,
        payment_link_factory,
    ):
        first = payment_link_factory(name="First")
        second = payment_link_factory(name="Second")

        queryset = get_payment_link_queryset()

        assert list(queryset[:2]) == [second, first]


class TestGetPaymentLinks:
    def test_returns_all_links_without_filters(
        self,
        payment_link_factory,
    ):
        first = payment_link_factory()
        second = payment_link_factory()

        assert ids(get_payment_links()) == {first.pk, second.pk}

    def test_filters_by_organization(
        self,
        payment_link_factory,
        organization_id,
    ):
        matching = payment_link_factory()
        other = payment_link_factory(organization_id=uuid.uuid4())

        queryset = get_payment_links(organization_id=organization_id)

        assert ids(queryset) == {matching.pk}
        assert other.pk not in ids(queryset)

    def test_filters_by_context(
        self,
        payment_link_factory,
        context_id,
    ):
        matching = payment_link_factory()
        other = payment_link_factory(context_id=uuid.uuid4())

        queryset = get_payment_links(context_id=context_id)

        assert ids(queryset) == {matching.pk}
        assert other.pk not in ids(queryset)

    def test_filters_by_creator(
        self,
        payment_link_factory,
        created_by_id,
    ):
        matching = payment_link_factory()
        other = payment_link_factory(created_by_id=uuid.uuid4())

        queryset = get_payment_links(created_by_id=created_by_id)

        assert ids(queryset) == {matching.pk}
        assert other.pk not in ids(queryset)

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("status", PaymentLink.Status.ACTIVE),
            ("link_type", PaymentLink.LinkType.REUSABLE),
            ("purpose", PaymentLink.Purpose.ENROLLMENT),
            ("amount_type", PaymentLink.AmountType.CUSTOMER_DEFINED),
            ("currency", "USD"),
        ],
    )
    def test_filters_by_choice_and_currency_fields(
        self,
        payment_link_factory,
        field,
        value,
    ):
        matching_values = {field: value}
        if field == "amount_type":
            matching_values["amount"] = None

        matching = payment_link_factory(**matching_values)
        payment_link_factory()

        queryset = get_payment_links(**{field: value.lower()})

        assert ids(queryset) == {matching.pk}

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("is_active", True),
            ("is_public", False),
            ("requires_authentication", True),
            ("allow_partial_payment", True),
            ("allow_overpayment", True),
        ],
    )
    def test_filters_boolean_fields(
        self,
        payment_link_factory,
        field,
        value,
    ):
        matching = payment_link_factory(**{field: value})
        payment_link_factory(**{field: not value})

        queryset = get_payment_links(**{field: value})

        assert ids(queryset) == {matching.pk}

    def test_false_boolean_filters_are_applied(
        self,
        payment_link_factory,
    ):
        matching = payment_link_factory(is_active=False)
        payment_link_factory(is_active=True)

        assert ids(get_payment_links(is_active=False)) == {matching.pk}

    def test_search_matches_name_title_description_and_slug(
        self,
        payment_link_factory,
    ):
        name_match = payment_link_factory(name="Annual Tuition")
        title_match = payment_link_factory(title="Annual Tuition Payment")
        description_match = payment_link_factory(
            description="Payment for annual tuition"
        )
        slug_match = payment_link_factory(slug="annual-tuition-payment")
        payment_link_factory(
            name="Miscellaneous",
            title="General Payment",
            description="Other charges",
            slug="miscellaneous",
        )

        queryset = get_payment_links(search="annual tuition")

        assert ids(queryset) == {
            name_match.pk,
            title_match.pk,
            description_match.pk,
            slug_match.pk,
        }

    def test_search_is_case_insensitive(self, payment_link_factory):
        matching = payment_link_factory(name="Annual Tuition")
        payment_link_factory(name="Other Payment")

        assert ids(get_payment_links(search="ANNUAL")) == {matching.pk}

    def test_empty_search_does_not_filter(self, payment_link_factory):
        first = payment_link_factory()
        second = payment_link_factory()

        assert ids(get_payment_links(search="")) == {
            first.pk,
            second.pk,
        }

    def test_start_date_filters_include_links_without_start_date(
        self,
        payment_link_factory,
    ):
        reference = timezone.now()
        without_start = payment_link_factory(starts_at=None)
        after = payment_link_factory(
            starts_at=reference + timedelta(days=2)
        )
        payment_link_factory(
            starts_at=reference - timedelta(days=2)
        )

        queryset = get_payment_links(starts_after=reference)

        assert ids(queryset) == {without_start.pk, after.pk}

    def test_starts_before_filter_includes_null_start_dates(
        self,
        payment_link_factory,
    ):
        reference = timezone.now()
        without_start = payment_link_factory(starts_at=None)
        before = payment_link_factory(
            starts_at=reference - timedelta(days=2)
        )
        payment_link_factory(
            starts_at=reference + timedelta(days=2)
        )

        queryset = get_payment_links(starts_before=reference)

        assert ids(queryset) == {without_start.pk, before.pk}

    def test_expiration_filters_include_links_without_expiration(
        self,
        payment_link_factory,
    ):
        reference = timezone.now()
        without_expiration = payment_link_factory(expires_at=None)
        after = payment_link_factory(
            expires_at=reference + timedelta(days=2)
        )
        payment_link_factory(
            expires_at=reference - timedelta(days=2)
        )

        queryset = get_payment_links(expires_after=reference)

        assert ids(queryset) == {
            without_expiration.pk,
            after.pk,
        }

    def test_expires_before_filter_includes_null_expiration(
        self,
        payment_link_factory,
    ):
        reference = timezone.now()
        without_expiration = payment_link_factory(expires_at=None)
        before = payment_link_factory(
            expires_at=reference - timedelta(days=2)
        )
        payment_link_factory(
            expires_at=reference + timedelta(days=2)
        )

        queryset = get_payment_links(expires_before=reference)

        assert ids(queryset) == {
            without_expiration.pk,
            before.pk,
        }

    def test_created_date_filters(self, payment_link_factory):
        reference = timezone.now()
        matching = payment_link_factory()
        payment_link_factory()

        queryset = get_payment_links(
            created_after=reference - timedelta(minutes=1),
            created_before=reference + timedelta(minutes=1),
        )

        assert matching in queryset

    def test_filters_by_minimum_amount(
        self,
        payment_link_factory,
    ):
        matching = payment_link_factory(
            amount=Decimal("2500.0000")
        )
        payment_link_factory(
            amount=Decimal("500.0000")
        )

        queryset = get_payment_links(
            minimum_amount=Decimal("2000.0000")
        )

        assert ids(queryset) == {matching.pk}

    def test_filters_by_maximum_amount(
        self,
        payment_link_factory,
    ):
        matching = payment_link_factory(
            amount=Decimal("500.0000")
        )
        payment_link_factory(
            amount=Decimal("2500.0000")
        )

        queryset = get_payment_links(
            maximum_amount=Decimal("1000.0000")
        )

        assert ids(queryset) == {matching.pk}

    def test_filters_links_with_expiration(
        self,
        payment_link_factory,
    ):
        matching = payment_link_factory(
            expires_at=timezone.now() + timedelta(days=1)
        )
        payment_link_factory(expires_at=None)

        assert ids(get_payment_links(has_expiration=True)) == {
            matching.pk
        }

    def test_filters_links_without_expiration(
        self,
        payment_link_factory,
    ):
        matching = payment_link_factory(expires_at=None)
        payment_link_factory(
            expires_at=timezone.now() + timedelta(days=1)
        )

        assert ids(get_payment_links(has_expiration=False)) == {
            matching.pk
        }

    def test_filters_links_with_usage_limit(
        self,
        payment_link_factory,
    ):
        matching = payment_link_factory(max_uses=5)
        payment_link_factory(max_uses=None)

        assert ids(get_payment_links(has_usage_limit=True)) == {
            matching.pk
        }

    def test_filters_links_without_usage_limit(
        self,
        payment_link_factory,
    ):
        matching = payment_link_factory(max_uses=None)
        payment_link_factory(max_uses=5)

        assert ids(get_payment_links(has_usage_limit=False)) == {
            matching.pk
        }

    def test_filters_links_with_remaining_uses(
        self,
        payment_link_factory,
    ):
        unlimited = payment_link_factory(max_uses=None)
        remaining = payment_link_factory(
            max_uses=5,
            usage_count=4,
        )
        payment_link_factory(max_uses=5, usage_count=5)

        assert ids(get_payment_links(has_remaining_uses=True)) == {
            unlimited.pk,
            remaining.pk,
        }

    def test_filters_links_without_remaining_uses(
        self,
        payment_link_factory,
    ):
        exhausted = payment_link_factory(
            max_uses=3,
            usage_count=3,
        )
        payment_link_factory(max_uses=None)
        payment_link_factory(max_uses=3, usage_count=2)

        assert ids(get_payment_links(has_remaining_uses=False)) == {
            exhausted.pk
        }

    @pytest.mark.parametrize(
        "ordering",
        sorted(PAYMENT_LINK_ORDERING_FIELDS),
    )
    def test_accepts_allowlisted_ordering(
        self,
        payment_link_factory,
        ordering,
    ):
        payment_link_factory(name="Alpha")
        payment_link_factory(name="Zulu")

        queryset = get_payment_links(ordering=ordering)

        assert queryset.query.order_by == (ordering,)

    def test_ignores_unapproved_ordering(
        self,
        payment_link_factory,
    ):
        payment_link_factory()

        queryset = get_payment_links(ordering="organization_id")

        assert queryset.query.order_by == ()

    def test_combines_multiple_filters(
        self,
        payment_link_factory,
        organization_id,
        context_id,
    ):
        matching = payment_link_factory(
            status=PaymentLink.Status.ACTIVE,
            is_active=True,
            purpose=PaymentLink.Purpose.COURSE,
            currency="USD",
        )
        payment_link_factory(
            status=PaymentLink.Status.DRAFT,
            is_active=True,
            purpose=PaymentLink.Purpose.COURSE,
            currency="USD",
        )

        queryset = get_payment_links(
            organization_id=organization_id,
            context_id=context_id,
            status=PaymentLink.Status.ACTIVE,
            is_active=True,
            purpose=PaymentLink.Purpose.COURSE,
            currency="usd",
        )

        assert ids(queryset) == {matching.pk}


class TestPaymentLinkLookups:
    def test_get_payment_link_by_id(self, payment_link_factory):
        payment_link = payment_link_factory()

        assert get_payment_link_by_id(payment_link.pk) == payment_link

    def test_get_payment_link_by_id_returns_none_for_missing_id(self):
        assert get_payment_link_by_id(uuid.uuid4()) is None

    def test_get_payment_link_by_id_can_scope_organization(
        self,
        payment_link_factory,
        organization_id,
    ):
        payment_link = payment_link_factory()
        other = payment_link_factory(organization_id=uuid.uuid4())

        assert (
            get_payment_link_by_id(
                payment_link.pk,
                organization_id=organization_id,
            )
            == payment_link
        )
        assert (
            get_payment_link_by_id(
                other.pk,
                organization_id=organization_id,
            )
            is None
        )

    def test_get_payment_link_by_id_can_scope_context(
        self,
        payment_link_factory,
        context_id,
    ):
        payment_link = payment_link_factory()
        other = payment_link_factory(context_id=uuid.uuid4())

        assert (
            get_payment_link_by_id(
                payment_link.pk,
                context_id=context_id,
            )
            == payment_link
        )
        assert (
            get_payment_link_by_id(
                other.pk,
                context_id=context_id,
            )
            is None
        )

    def test_get_payment_link_by_public_id(
        self,
        payment_link_factory,
    ):
        payment_link = payment_link_factory()

        assert (
            get_payment_link_by_public_id(payment_link.public_id)
            == payment_link
        )

    def test_get_payment_link_by_public_id_can_scope_organization(
        self,
        payment_link_factory,
        organization_id,
    ):
        payment_link = payment_link_factory()

        assert (
            get_payment_link_by_public_id(
                payment_link.public_id,
                organization_id=organization_id,
            )
            == payment_link
        )

    def test_get_payment_link_by_public_token(
        self,
        payment_link_factory,
    ):
        payment_link = payment_link_factory()

        assert (
            get_payment_link_by_public_token(payment_link.public_token)
            == payment_link
        )

    def test_public_token_lookup_can_require_public_visibility(
        self,
        payment_link_factory,
    ):
        public_link = payment_link_factory(is_public=True)
        private_link = payment_link_factory(is_public=False)

        assert (
            get_payment_link_by_public_token(
                public_link.public_token,
                require_public=True,
            )
            == public_link
        )
        assert (
            get_payment_link_by_public_token(
                private_link.public_token,
                require_public=True,
            )
            is None
        )

    def test_public_token_lookup_can_require_payment_acceptance(
        self,
        payment_link_factory,
    ):
        now = timezone.now()
        accepting = payment_link_factory(
            status=PaymentLink.Status.ACTIVE,
            is_active=True,
            is_public=True,
            starts_at=now - timedelta(minutes=1),
            expires_at=now + timedelta(days=1),
        )
        inactive = payment_link_factory(
            status=PaymentLink.Status.ACTIVE,
            is_active=False,
        )

        assert (
            get_payment_link_by_public_token(
                accepting.public_token,
                require_payment_acceptance=True,
            )
            == accepting
        )
        assert (
            get_payment_link_by_public_token(
                inactive.public_token,
                require_payment_acceptance=True,
            )
            is None
        )

    def test_get_payment_link_by_slug(
        self,
        payment_link_factory,
        organization_id,
    ):
        payment_link = payment_link_factory(slug="unique-payment")

        assert (
            get_payment_link_by_slug(
                "unique-payment",
                organization_id=organization_id,
            )
            == payment_link
        )

    def test_slug_lookup_can_scope_context(
        self,
        payment_link_factory,
        organization_id,
        context_id,
    ):
        payment_link = payment_link_factory(slug="context-payment")
        other = payment_link_factory(
            slug="context-payment",
            context_id=uuid.uuid4(),
        )

        assert (
            get_payment_link_by_slug(
                "context-payment",
                organization_id=organization_id,
                context_id=context_id,
            )
            == payment_link
        )
        assert other.pk not in ids(
            get_payment_links(context_id=context_id)
        )

    def test_slug_lookup_can_require_public_visibility(
        self,
        payment_link_factory,
        organization_id,
    ):
        private_link = payment_link_factory(
            slug="private-payment",
            is_public=False,
        )

        assert (
            get_payment_link_by_slug(
                "private-payment",
                organization_id=organization_id,
                public_only=True,
            )
            is None
        )
        assert (
            get_payment_link_by_slug(
                "private-payment",
                organization_id=organization_id,
            )
            == private_link
        )

    def test_get_payment_link_by_name(
        self,
        payment_link_factory,
        organization_id,
    ):
        payment_link = payment_link_factory(name="Tuition Payment")

        assert (
            get_payment_link_by_name(
                "Tuition Payment",
                organization_id=organization_id,
            )
            == payment_link
        )


class TestPaymentLinkConvenienceSelectors:
    def test_get_payment_links_for_organization(
        self,
        payment_link_factory,
        organization_id,
    ):
        matching = payment_link_factory()
        payment_link_factory(organization_id=uuid.uuid4())

        assert ids(
            get_payment_links_for_organization(organization_id)
        ) == {matching.pk}

    def test_get_payment_links_for_context(
        self,
        payment_link_factory,
        organization_id,
        context_id,
    ):
        matching = payment_link_factory()
        payment_link_factory(context_id=uuid.uuid4())

        assert ids(
            get_payment_links_for_context(
                organization_id,
                context_id,
            )
        ) == {matching.pk}

    def test_get_payment_links_created_by(
        self,
        payment_link_factory,
        created_by_id,
        organization_id,
    ):
        matching = payment_link_factory()
        payment_link_factory(created_by_id=uuid.uuid4())

        assert ids(
            get_payment_links_created_by(
                created_by_id,
                organization_id=organization_id,
            )
        ) == {matching.pk}

    def test_get_active_payment_links(
        self,
        payment_link_factory,
        organization_id,
        context_id,
    ):
        active = payment_link_factory(
            status=PaymentLink.Status.ACTIVE,
            is_active=True,
        )
        payment_link_factory(
            status=PaymentLink.Status.DRAFT,
            is_active=True,
        )
        payment_link_factory(
            status=PaymentLink.Status.ACTIVE,
            is_active=False,
        )

        assert ids(
            get_active_payment_links(
                organization_id=organization_id,
                context_id=context_id,
            )
        ) == {active.pk}

    def test_get_active_payment_links_can_filter_public_only(
        self,
        payment_link_factory,
    ):
        public = payment_link_factory(
            status=PaymentLink.Status.ACTIVE,
            is_active=True,
            is_public=True,
        )
        payment_link_factory(
            status=PaymentLink.Status.ACTIVE,
            is_active=True,
            is_public=False,
        )

        assert ids(
            get_active_payment_links(public_only=True)
        ) == {public.pk}

    def test_get_payment_links_by_purpose(
        self,
        payment_link_factory,
    ):
        matching = payment_link_factory(
            purpose=PaymentLink.Purpose.INVOICE
        )
        payment_link_factory(purpose=PaymentLink.Purpose.COURSE)

        assert ids(
            get_payment_links_by_purpose(
                PaymentLink.Purpose.INVOICE
            )
        ) == {matching.pk}

    def test_get_payment_links_by_type(self, payment_link_factory):
        matching = payment_link_factory(
            link_type=PaymentLink.LinkType.RECURRING
        )
        payment_link_factory(link_type=PaymentLink.LinkType.ONE_TIME)

        assert ids(
            get_payment_links_by_type(
                PaymentLink.LinkType.RECURRING
            )
        ) == {matching.pk}

    def test_get_payment_links_by_status(self, payment_link_factory):
        matching = payment_link_factory(
            status=PaymentLink.Status.PAUSED
        )
        payment_link_factory(status=PaymentLink.Status.DRAFT)

        assert ids(
            get_payment_links_by_status(PaymentLink.Status.PAUSED)
        ) == {matching.pk}

    def test_get_payment_links_requiring_authentication(
        self,
        payment_link_factory,
    ):
        matching = payment_link_factory(requires_authentication=True)
        payment_link_factory(requires_authentication=False)

        assert ids(
            get_payment_links_requiring_authentication()
        ) == {matching.pk}

    def test_get_payment_links_with_partial_payments(
        self,
        payment_link_factory,
    ):
        matching = payment_link_factory(allow_partial_payment=True)
        payment_link_factory(allow_partial_payment=False)

        assert ids(
            get_payment_links_with_partial_payments()
        ) == {matching.pk}

    def test_get_payment_links_with_overpayment(
        self,
        payment_link_factory,
    ):
        matching = payment_link_factory(allow_overpayment=True)
        payment_link_factory(allow_overpayment=False)

        assert ids(
            get_payment_links_with_overpayment()
        ) == {matching.pk}

    def test_get_payment_links_by_currency(
        self,
        payment_link_factory,
    ):
        matching = payment_link_factory(currency="USD")
        payment_link_factory(currency="NGN")

        assert ids(get_payment_links_by_currency("usd")) == {
            matching.pk
        }


class TestPaymentLinkAvailabilitySelectors:
    def test_get_payment_links_accepting_payments(
        self,
        payment_link_factory,
    ):
        now = timezone.now()
        accepting = payment_link_factory(
            status=PaymentLink.Status.ACTIVE,
            is_active=True,
            starts_at=now - timedelta(days=1),
            expires_at=now + timedelta(days=1),
            max_uses=5,
            usage_count=2,
        )
        payment_link_factory(
            status=PaymentLink.Status.DRAFT,
            is_active=True,
        )
        payment_link_factory(
            status=PaymentLink.Status.ACTIVE,
            is_active=False,
        )
        payment_link_factory(
            status=PaymentLink.Status.ACTIVE,
            is_active=True,
            starts_at=now + timedelta(days=1),
        )
        payment_link_factory(
            status=PaymentLink.Status.ACTIVE,
            is_active=True,
            expires_at=now - timedelta(seconds=1),
        )
        payment_link_factory(
            status=PaymentLink.Status.ACTIVE,
            is_active=True,
            max_uses=2,
            usage_count=2,
        )

        assert ids(get_payment_links_accepting_payments(at=now)) == {
            accepting.pk
        }

    def test_accepting_payments_selector_includes_unbounded_dates_and_usage(
        self,
        payment_link_factory,
    ):
        unlimited = payment_link_factory(
            status=PaymentLink.Status.ACTIVE,
            is_active=True,
            starts_at=None,
            expires_at=None,
            max_uses=None,
        )

        assert ids(
            get_payment_links_accepting_payments()
        ) == {unlimited.pk}

    def test_accepting_payments_selector_can_scope_organization(
        self,
        payment_link_factory,
        organization_id,
    ):
        matching = payment_link_factory(
            status=PaymentLink.Status.ACTIVE,
            is_active=True,
        )
        payment_link_factory(
            organization_id=uuid.uuid4(),
            status=PaymentLink.Status.ACTIVE,
            is_active=True,
        )

        assert ids(
            get_payment_links_accepting_payments(
                organization_id=organization_id
            )
        ) == {matching.pk}

    def test_accepting_payments_selector_can_scope_context(
        self,
        payment_link_factory,
        context_id,
    ):
        matching = payment_link_factory(
            status=PaymentLink.Status.ACTIVE,
            is_active=True,
        )
        payment_link_factory(
            context_id=uuid.uuid4(),
            status=PaymentLink.Status.ACTIVE,
            is_active=True,
        )

        assert ids(
            get_payment_links_accepting_payments(
                context_id=context_id
            )
        ) == {matching.pk}

    def test_accepting_payments_selector_can_require_public_links(
        self,
        payment_link_factory,
    ):
        public = payment_link_factory(
            status=PaymentLink.Status.ACTIVE,
            is_active=True,
            is_public=True,
        )
        payment_link_factory(
            status=PaymentLink.Status.ACTIVE,
            is_active=True,
            is_public=False,
        )

        assert ids(
            get_payment_links_accepting_payments(public_only=True)
        ) == {public.pk}

    def test_accepting_payments_selector_can_refine_existing_queryset(
        self,
        payment_link_factory,
    ):
        matching = payment_link_factory(
            status=PaymentLink.Status.ACTIVE,
            is_active=True,
        )
        excluded = payment_link_factory(
            status=PaymentLink.Status.ACTIVE,
            is_active=True,
        )

        initial_queryset = PaymentLink.objects.filter(pk=matching.pk)

        queryset = get_payment_links_accepting_payments(
            queryset=initial_queryset
        )

        assert ids(queryset) == {matching.pk}
        assert excluded.pk not in ids(queryset)

    def test_get_public_payment_links(
        self,
        payment_link_factory,
    ):
        public = payment_link_factory(is_public=True)
        payment_link_factory(is_public=False)

        assert ids(get_public_payment_links()) == {public.pk}

    def test_public_links_can_be_restricted_to_accepting_payments(
        self,
        payment_link_factory,
    ):
        accepting = payment_link_factory(
            is_public=True,
            status=PaymentLink.Status.ACTIVE,
            is_active=True,
        )
        payment_link_factory(
            is_public=True,
            status=PaymentLink.Status.DRAFT,
            is_active=False,
        )
        payment_link_factory(
            is_public=False,
            status=PaymentLink.Status.ACTIVE,
            is_active=True,
        )

        assert ids(
            get_public_payment_links(accepting_payments_only=True)
        ) == {accepting.pk}

    def test_get_expired_payment_links(
        self,
        payment_link_factory,
    ):
        now = timezone.now()
        expired_by_status = payment_link_factory(
            status=PaymentLink.Status.EXPIRED
        )
        expired_by_date = payment_link_factory(
            expires_at=now - timedelta(seconds=1)
        )
        payment_link_factory(
            status=PaymentLink.Status.ACTIVE,
            expires_at=now + timedelta(days=1),
        )

        assert ids(get_expired_payment_links(at=now)) == {
            expired_by_status.pk,
            expired_by_date.pk,
        }

    def test_expired_selector_can_scope_organization(
        self,
        payment_link_factory,
        organization_id,
    ):
        matching = payment_link_factory(
            status=PaymentLink.Status.EXPIRED
        )
        payment_link_factory(
            organization_id=uuid.uuid4(),
            status=PaymentLink.Status.EXPIRED,
        )

        assert ids(
            get_expired_payment_links(
                organization_id=organization_id
            )
        ) == {matching.pk}

    def test_get_scheduled_payment_links(
        self,
        payment_link_factory,
    ):
        now = timezone.now()
        scheduled = payment_link_factory(
            starts_at=now + timedelta(days=1)
        )
        payment_link_factory(starts_at=now - timedelta(days=1))
        payment_link_factory(starts_at=None)

        assert ids(get_scheduled_payment_links(at=now)) == {
            scheduled.pk
        }

    def test_scheduled_selector_can_scope_context(
        self,
        payment_link_factory,
        context_id,
    ):
        matching = payment_link_factory(
            starts_at=timezone.now() + timedelta(days=1)
        )
        payment_link_factory(
            context_id=uuid.uuid4(),
            starts_at=timezone.now() + timedelta(days=1),
        )

        assert ids(
            get_scheduled_payment_links(context_id=context_id)
        ) == {matching.pk}

    def test_get_payment_links_with_remaining_uses(
        self,
        payment_link_factory,
    ):
        unlimited = payment_link_factory(max_uses=None)
        remaining = payment_link_factory(
            max_uses=5,
            usage_count=4,
        )
        payment_link_factory(max_uses=5, usage_count=5)

        assert ids(get_payment_links_with_remaining_uses()) == {
            unlimited.pk,
            remaining.pk,
        }

    def test_get_payment_links_at_usage_limit(
        self,
        payment_link_factory,
    ):
        exhausted = payment_link_factory(
            max_uses=5,
            usage_count=5,
        )
        payment_link_factory(max_uses=None)
        payment_link_factory(max_uses=5, usage_count=4)

        assert ids(get_payment_links_at_usage_limit()) == {
            exhausted.pk
        }


class TestPaymentLinkAggregationAndExistence:
    def test_get_payment_link_count_without_filters(
        self,
        payment_link_factory,
    ):
        payment_link_factory()
        payment_link_factory()

        assert get_payment_link_count() == 2

    def test_get_payment_link_count_with_filters(
        self,
        payment_link_factory,
        organization_id,
        context_id,
    ):
        payment_link_factory(
            status=PaymentLink.Status.ACTIVE,
            purpose=PaymentLink.Purpose.COURSE,
            link_type=PaymentLink.LinkType.REUSABLE,
        )
        payment_link_factory(
            status=PaymentLink.Status.DRAFT,
            purpose=PaymentLink.Purpose.COURSE,
            link_type=PaymentLink.LinkType.REUSABLE,
        )
        payment_link_factory(
            organization_id=uuid.uuid4(),
            status=PaymentLink.Status.ACTIVE,
            purpose=PaymentLink.Purpose.COURSE,
            link_type=PaymentLink.LinkType.REUSABLE,
        )

        assert get_payment_link_count(
            organization_id=organization_id,
            context_id=context_id,
            status=PaymentLink.Status.ACTIVE,
            purpose=PaymentLink.Purpose.COURSE,
            link_type=PaymentLink.LinkType.REUSABLE,
        ) == 1

    def test_payment_link_exists_by_primary_key(
        self,
        payment_link_factory,
    ):
        payment_link = payment_link_factory()

        assert payment_link_exists(payment_link_id=payment_link.pk)
        assert not payment_link_exists(payment_link_id=uuid.uuid4())

    def test_payment_link_exists_by_public_id(
        self,
        payment_link_factory,
    ):
        payment_link = payment_link_factory()

        assert payment_link_exists(public_id=payment_link.public_id)
        assert not payment_link_exists(public_id=uuid.uuid4())

    def test_payment_link_exists_by_public_token(
        self,
        payment_link_factory,
    ):
        payment_link = payment_link_factory()

        assert payment_link_exists(
            public_token=payment_link.public_token
        )
        assert not payment_link_exists(public_token="unknown-token")

    def test_payment_link_exists_by_slug(
        self,
        payment_link_factory,
    ):
        payment_link = payment_link_factory(slug="exists-slug")

        assert payment_link_exists(slug="exists-slug")
        assert not payment_link_exists(slug="missing-slug")
        assert payment_link.pk

    def test_payment_link_exists_can_combine_identifier_and_scope(
        self,
        payment_link_factory,
        organization_id,
        context_id,
    ):
        payment_link = payment_link_factory()

        assert payment_link_exists(
            payment_link_id=payment_link.pk,
            organization_id=organization_id,
            context_id=context_id,
        )
        assert not payment_link_exists(
            payment_link_id=payment_link.pk,
            organization_id=uuid.uuid4(),
        )

    def test_payment_link_exists_returns_false_without_identifier(self):
        assert payment_link_exists() is False

    def test_payment_link_exists_does_not_match_when_scope_conflicts(
        self,
        payment_link_factory,
    ):
        payment_link = payment_link_factory()

        assert not payment_link_exists(
            public_id=payment_link.public_id,
            organization_id=uuid.uuid4(),
        )


class TestPaymentLinkAmountAndMetadataSelectors:
    def test_get_payment_link_amount_range(
        self,
        payment_link_factory,
    ):
        fixed = payment_link_factory(
            amount_type=PaymentLink.AmountType.FIXED,
            amount=Decimal("1000.0000"),
        )
        ranged = payment_link_factory(
            amount_type=PaymentLink.AmountType.RANGE,
            amount=None,
            minimum_amount=Decimal("500.0000"),
            maximum_amount=Decimal("2000.0000"),
        )
        payment_link_factory(
            amount_type=PaymentLink.AmountType.CUSTOMER_DEFINED,
            amount=None,
        )

        assert ids(get_payment_link_amount_range()) == {
            fixed.pk,
            ranged.pk,
        }

    def test_amount_range_selector_can_filter_amount_type(
        self,
        payment_link_factory,
    ):
        matching = payment_link_factory(
            amount_type=PaymentLink.AmountType.RANGE,
            amount=None,
            minimum_amount=Decimal("100.0000"),
            maximum_amount=Decimal("500.0000"),
        )
        payment_link_factory(
            amount_type=PaymentLink.AmountType.FIXED,
            amount=Decimal("100.0000"),
        )

        assert ids(
            get_payment_link_amount_range(
                amount_type=PaymentLink.AmountType.RANGE
            )
        ) == {matching.pk}

    def test_get_payment_links_with_metadata(
        self,
        payment_link_factory,
    ):
        matching = payment_link_factory(
            metadata={"source": "website"}
        )
        payment_link_factory(metadata={})

        assert ids(get_payment_links_with_metadata()) == {
            matching.pk
        }

    def test_metadata_selector_can_scope_organization(
        self,
        payment_link_factory,
        organization_id,
    ):
        matching = payment_link_factory(
            metadata={"source": "website"}
        )
        payment_link_factory(
            organization_id=uuid.uuid4(),
            metadata={"source": "website"},
        )

        assert ids(
            get_payment_links_with_metadata(
                organization_id=organization_id
            )
        ) == {matching.pk}


class TestPaymentLinkDateAndUsageSelectors:
    def test_get_payment_links_updated_since(
        self,
        payment_link_factory,
    ):
        reference = timezone.now()
        matching = payment_link_factory()

        queryset = get_payment_links_updated_since(
            reference - timedelta(minutes=1)
        )

        assert matching in queryset

    def test_updated_since_can_scope_organization(
        self,
        payment_link_factory,
        organization_id,
    ):
        matching = payment_link_factory()
        payment_link_factory(organization_id=uuid.uuid4())

        queryset = get_payment_links_updated_since(
            timezone.now() - timedelta(minutes=1),
            organization_id=organization_id,
        )

        assert ids(queryset) == {matching.pk}

    def test_get_payment_links_created_between(
        self,
        payment_link_factory,
    ):
        start = timezone.now() - timedelta(minutes=1)
        matching = payment_link_factory()
        end = timezone.now() + timedelta(minutes=1)

        queryset = get_payment_links_created_between(start, end)

        assert matching in queryset

    def test_created_between_excludes_records_outside_range(
        self,
        payment_link_factory,
    ):
        payment_link = payment_link_factory()
        future = timezone.now() + timedelta(days=2)

        queryset = get_payment_links_created_between(
            future,
            future + timedelta(days=1),
        )

        assert payment_link.pk not in ids(queryset)

    def test_get_payment_links_expiring_between(
        self,
        payment_link_factory,
    ):
        start = timezone.now()
        matching = payment_link_factory(
            expires_at=start + timedelta(days=2)
        )
        payment_link_factory(
            expires_at=start + timedelta(days=5)
        )

        queryset = get_payment_links_expiring_between(
            start + timedelta(days=1),
            start + timedelta(days=3),
        )

        assert ids(queryset) == {matching.pk}

    def test_expiring_between_excludes_null_expiration(
        self,
        payment_link_factory,
    ):
        payment_link_factory(expires_at=None)
        start = timezone.now()

        assert not get_payment_links_expiring_between(
            start,
            start + timedelta(days=2),
        ).exists()

    def test_get_payment_links_with_usage(
        self,
        payment_link_factory,
    ):
        matching = payment_link_factory(usage_count=5)
        payment_link_factory(usage_count=1)
        payment_link_factory(usage_count=9)

        queryset = get_payment_links_with_usage(
            minimum_usage=4,
            maximum_usage=6,
        )

        assert ids(queryset) == {matching.pk}

    def test_usage_selector_can_scope_organization(
        self,
        payment_link_factory,
        organization_id,
    ):
        matching = payment_link_factory(usage_count=3)
        payment_link_factory(
            organization_id=uuid.uuid4(),
            usage_count=3,
        )

        queryset = get_payment_links_with_usage(
            organization_id=organization_id,
            minimum_usage=2,
        )

        assert ids(queryset) == {matching.pk}

    def test_usage_selector_supports_minimum_only(
        self,
        payment_link_factory,
    ):
        matching = payment_link_factory(usage_count=5)
        payment_link_factory(usage_count=2)

        assert ids(
            get_payment_links_with_usage(minimum_usage=4)
        ) == {matching.pk}

    def test_usage_selector_supports_maximum_only(
        self,
        payment_link_factory,
    ):
        matching = payment_link_factory(usage_count=2)
        payment_link_factory(usage_count=5)

        assert ids(
            get_payment_links_with_usage(maximum_usage=3)
        ) == {matching.pk}


class TestPaymentLinkRowLockSelectors:
    def test_get_payment_links_for_update_is_organization_scoped(
        self,
        payment_link_factory,
        organization_id,
    ):
        matching = payment_link_factory()
        payment_link_factory(organization_id=uuid.uuid4())

        with transaction.atomic():
            queryset = get_payment_links_for_update(
                organization_id=organization_id
            )
            assert ids(queryset) == {matching.pk}

    def test_get_payment_links_for_update_filters_selected_ids(
        self,
        payment_link_factory,
        organization_id,
    ):
        first = payment_link_factory()
        second = payment_link_factory()

        with transaction.atomic():
            queryset = get_payment_links_for_update(
                organization_id=organization_id,
                payment_link_ids=[first.pk],
            )

            assert ids(queryset) == {first.pk}
            assert second.pk not in ids(queryset)

    def test_empty_id_list_returns_no_records(
        self,
        payment_link_factory,
        organization_id,
    ):
        payment_link_factory()

        with transaction.atomic():
            queryset = get_payment_links_for_update(
                organization_id=organization_id,
                payment_link_ids=[],
            )

            assert not queryset.exists()

    def test_get_payment_link_for_update_returns_matching_record(
        self,
        payment_link_factory,
        organization_id,
    ):
        payment_link = payment_link_factory()

        with transaction.atomic():
            result = get_payment_link_for_update(
                payment_link.pk,
                organization_id=organization_id,
            )

        assert result == payment_link

    def test_get_payment_link_for_update_returns_none_for_wrong_organization(
        self,
        payment_link_factory,
    ):
        payment_link = payment_link_factory()

        with transaction.atomic():
            result = get_payment_link_for_update(
                payment_link.pk,
                organization_id=uuid.uuid4(),
            )

        assert result is None

    @pytest.mark.skipif(
        not connection.features.has_select_for_update,
        reason="Database backend does not support SELECT FOR UPDATE.",
    )
    def test_for_update_queryset_uses_row_locking(
        self,
        payment_link_factory,
        organization_id,
    ):
        payment_link_factory()

        with transaction.atomic():
            queryset = get_payment_links_for_update(
                organization_id=organization_id
            )

            assert queryset.query.select_for_update is True