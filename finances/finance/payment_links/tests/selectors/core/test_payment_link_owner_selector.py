from datetime import timedelta
from uuid import uuid4

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from core.finance.payment_links.selectors.core.payment_link_owner_selector import (
    count_active_payment_links_for_owner,
    count_payment_link_owners,
    get_active_payment_link_owners,
    get_inactive_payment_link_owners,
    get_payment_link_owner_by_id,
    get_payment_link_owner_for_user,
    get_payment_link_owner_history,
    get_payment_link_owner_queryset,
    get_payment_link_owners,
    get_payment_link_owners_assigned_by,
    get_payment_link_owners_for_user,
    get_payment_link_primary_owner_history,
    get_primary_payment_link_owner,
    get_recent_payment_link_owner_assignments,
    has_active_payment_link_owner,
    has_primary_payment_link_owner,
    payment_link_owner_exists,
)
from core.finance.payment_links.tests.factories.payment_link_factory import (
    PaymentLinkFactory,
)
from core.finance.payment_links.tests.factories.payment_link_owner_factory import (
    PaymentLinkOwnerFactory,
)


pytestmark = pytest.mark.django_db


class TestGetPaymentLinkOwnerQueryset:
    def test_returns_all_payment_link_owners(self):
        first = PaymentLinkOwnerFactory()
        second = PaymentLinkOwnerFactory()

        queryset = get_payment_link_owner_queryset()

        assert set(queryset) == {first, second}

    def test_selects_related_payment_link_by_default(self):
        owner = PaymentLinkOwnerFactory()

        queryset = get_payment_link_owner_queryset()

        with CaptureQueriesContext(connection) as queries:
            result = queryset.get(pk=owner.pk)
            payment_link_id = result.payment_link.pk

        assert payment_link_id == owner.payment_link_id
        assert len(queries) == 1

    def test_can_disable_select_related(self):
        owner = PaymentLinkOwnerFactory()

        queryset = get_payment_link_owner_queryset(
            select_related=False,
        )

        assert queryset.query.select_related is False

        with CaptureQueriesContext(connection) as queries:
            result = queryset.get(pk=owner.pk)
            result.payment_link

        assert len(queries) == 2

    def test_can_prefetch_payment_link_owners(self):
        payment_link = PaymentLinkFactory()
        first = PaymentLinkOwnerFactory(payment_link=payment_link)
        second = PaymentLinkOwnerFactory(payment_link=payment_link)

        queryset = get_payment_link_owner_queryset(
            prefetch_related=True,
        )

        with CaptureQueriesContext(connection) as queries:
            result = queryset.get(pk=first.pk)
            related_owners = list(result.payment_link.owners.all())

        assert set(related_owners) == {first, second}
        assert len(queries) == 2

    def test_can_combine_select_related_and_prefetch_related(self):
        payment_link = PaymentLinkFactory()
        owner = PaymentLinkOwnerFactory(payment_link=payment_link)

        queryset = get_payment_link_owner_queryset(
            select_related=True,
            prefetch_related=True,
        )

        with CaptureQueriesContext(connection) as queries:
            result = queryset.get(pk=owner.pk)
            related_owners = list(result.payment_link.owners.all())

        assert result.payment_link_id == payment_link.pk
        assert owner in related_owners
        assert len(queries) == 2


class TestGetPaymentLinkOwnerById:
    def test_returns_owner_for_existing_id(self):
        owner = PaymentLinkOwnerFactory()

        result = get_payment_link_owner_by_id(owner.pk)

        assert result == owner

    def test_accepts_string_uuid(self):
        owner = PaymentLinkOwnerFactory()

        result = get_payment_link_owner_by_id(str(owner.pk))

        assert result == owner

    def test_returns_none_for_unknown_id(self):
        assert get_payment_link_owner_by_id(uuid4()) is None

    def test_returns_owner_with_payment_link_selected(self):
        owner = PaymentLinkOwnerFactory()

        with CaptureQueriesContext(connection) as queries:
            result = get_payment_link_owner_by_id(owner.pk)
            payment_link_id = result.payment_link.pk

        assert payment_link_id == owner.payment_link_id
        assert len(queries) == 1


class TestGetPaymentLinkOwners:
    def test_returns_all_owners_without_filters(self):
        first = PaymentLinkOwnerFactory()
        second = PaymentLinkOwnerFactory()

        results = get_payment_link_owners()

        assert set(results) == {first, second}

    def test_filters_by_payment_link_id(self):
        payment_link = PaymentLinkFactory()
        matching = PaymentLinkOwnerFactory(payment_link=payment_link)
        PaymentLinkOwnerFactory()

        results = get_payment_link_owners(
            payment_link_id=payment_link.pk,
        )

        assert list(results) == [matching]

    def test_filters_by_owner_id(self):
        owner_id = uuid4()
        matching = PaymentLinkOwnerFactory(owner_id=owner_id)
        PaymentLinkOwnerFactory()

        results = get_payment_link_owners(owner_id=owner_id)

        assert list(results) == [matching]

    def test_filters_by_assigned_by_id(self):
        assigned_by_id = uuid4()
        matching = PaymentLinkOwnerFactory(
            assigned_by_id=assigned_by_id,
        )
        PaymentLinkOwnerFactory(assigned_by_id=uuid4())

        results = get_payment_link_owners(
            assigned_by_id=assigned_by_id,
        )

        assert list(results) == [matching]

    @pytest.mark.parametrize("is_active", [True, False])
    def test_filters_by_active_status(self, is_active):
        matching = PaymentLinkOwnerFactory(is_active=is_active)
        PaymentLinkOwnerFactory(is_active=not is_active)

        results = get_payment_link_owners(is_active=is_active)

        assert list(results) == [matching]

    def test_filters_by_primary_status(self):
        primary = PaymentLinkOwnerFactory(primary=True)
        PaymentLinkOwnerFactory()

        results = get_payment_link_owners(is_primary=True)

        assert list(results) == [primary]

    def test_filters_by_revoked_status(self):
        revoked = PaymentLinkOwnerFactory(revoked=True)
        PaymentLinkOwnerFactory()

        results = get_payment_link_owners(is_revoked=True)

        assert list(results) == [revoked]

    def test_filters_for_non_revoked_assignments(self):
        active = PaymentLinkOwnerFactory()
        PaymentLinkOwnerFactory(revoked=True)

        results = get_payment_link_owners(is_revoked=False)

        assert list(results) == [active]

    def test_filters_by_assigned_after_inclusive_boundary(self):
        boundary = timezone.now()
        matching = PaymentLinkOwnerFactory(assigned_at=boundary)
        PaymentLinkOwnerFactory(
            assigned_at=boundary - timedelta(seconds=1),
        )

        results = get_payment_link_owners(assigned_after=boundary)

        assert list(results) == [matching]

    def test_filters_by_assigned_before_inclusive_boundary(self):
        boundary = timezone.now()
        matching = PaymentLinkOwnerFactory(assigned_at=boundary)
        PaymentLinkOwnerFactory(
            assigned_at=boundary + timedelta(seconds=1),
        )

        results = get_payment_link_owners(assigned_before=boundary)

        assert list(results) == [matching]

    def test_filters_by_revoked_after_inclusive_boundary(self):
        boundary = timezone.now()
        matching = PaymentLinkOwnerFactory(
            is_active=False,
            revoked_at=boundary,
        )
        PaymentLinkOwnerFactory(
            is_active=False,
            revoked_at=boundary - timedelta(seconds=1),
        )

        results = get_payment_link_owners(revoked_after=boundary)

        assert list(results) == [matching]

    def test_filters_by_revoked_before_inclusive_boundary(self):
        boundary = timezone.now()
        matching = PaymentLinkOwnerFactory(
            is_active=False,
            revoked_at=boundary,
        )
        PaymentLinkOwnerFactory(
            is_active=False,
            revoked_at=boundary + timedelta(seconds=1),
        )

        results = get_payment_link_owners(revoked_before=boundary)

        assert list(results) == [matching]

    def test_combines_multiple_filters(self):
        payment_link = PaymentLinkFactory()
        owner_id = uuid4()
        assigned_by_id = uuid4()
        assigned_at = timezone.now()

        matching = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            owner_id=owner_id,
            assigned_by_id=assigned_by_id,
            is_active=True,
            is_primary=True,
            assigned_at=assigned_at,
        )
        PaymentLinkOwnerFactory(
            payment_link=payment_link,
            owner_id=uuid4(),
            assigned_by_id=assigned_by_id,
            is_active=True,
            assigned_at=assigned_at,
        )
        PaymentLinkOwnerFactory(
            payment_link=payment_link,
            owner_id=owner_id,
            assigned_by_id=uuid4(),
            is_active=True,
            assigned_at=assigned_at,
        )

        results = get_payment_link_owners(
            payment_link_id=payment_link.pk,
            owner_id=owner_id,
            assigned_by_id=assigned_by_id,
            is_active=True,
            is_primary=True,
            assigned_after=assigned_at,
            assigned_before=assigned_at,
        )

        assert list(results) == [matching]

    def test_preserves_model_default_ordering(self):
        payment_link = PaymentLinkFactory()
        ordinary = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            assigned_at=timezone.now() - timedelta(days=1),
        )
        primary = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            primary=True,
            assigned_at=timezone.now(),
        )

        results = list(
            get_payment_link_owners(
                payment_link_id=payment_link.pk,
            )
        )

        assert results == [primary, ordinary]

    def test_returns_queryset(self):
        from django.db.models import QuerySet

        assert isinstance(get_payment_link_owners(), QuerySet)


class TestGetActivePaymentLinkOwners:
    def test_returns_only_active_owners_for_payment_link(self):
        payment_link = PaymentLinkFactory()
        active = PaymentLinkOwnerFactory(payment_link=payment_link)
        PaymentLinkOwnerFactory(
            payment_link=payment_link,
            revoked=True,
        )
        PaymentLinkOwnerFactory()

        results = get_active_payment_link_owners(payment_link.pk)

        assert list(results) == [active]

    def test_returns_empty_queryset_when_no_active_owners_exist(self):
        payment_link = PaymentLinkFactory()
        PaymentLinkOwnerFactory(
            payment_link=payment_link,
            revoked=True,
        )

        assert not get_active_payment_link_owners(payment_link.pk).exists()


class TestGetInactivePaymentLinkOwners:
    def test_returns_only_inactive_owners_for_payment_link(self):
        payment_link = PaymentLinkFactory()
        inactive = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            revoked=True,
        )
        PaymentLinkOwnerFactory(payment_link=payment_link)
        PaymentLinkOwnerFactory(revoked=True)

        results = get_inactive_payment_link_owners(payment_link.pk)

        assert list(results) == [inactive]

    def test_returns_empty_queryset_when_no_inactive_owners_exist(self):
        payment_link = PaymentLinkFactory()
        PaymentLinkOwnerFactory(payment_link=payment_link)

        assert not get_inactive_payment_link_owners(payment_link.pk).exists()


class TestGetPrimaryPaymentLinkOwner:
    def test_returns_active_primary_owner(self):
        payment_link = PaymentLinkFactory()
        primary = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            primary=True,
        )
        PaymentLinkOwnerFactory(payment_link=payment_link)

        result = get_primary_payment_link_owner(payment_link.pk)

        assert result == primary

    def test_returns_none_when_no_primary_owner_exists(self):
        payment_link = PaymentLinkFactory()
        PaymentLinkOwnerFactory(payment_link=payment_link)

        assert get_primary_payment_link_owner(payment_link.pk) is None

    def test_returns_none_when_primary_owner_does_not_belong_to_payment_link(self):
        PaymentLinkOwnerFactory(primary=True)
        another_payment_link = PaymentLinkFactory()

        assert (
            get_primary_payment_link_owner(another_payment_link.pk)
            is None
        )


class TestGetPaymentLinkOwnerForUser:
    def test_returns_matching_active_owner(self):
        payment_link = PaymentLinkFactory()
        owner_id = uuid4()
        matching = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            owner_id=owner_id,
        )
        PaymentLinkOwnerFactory(owner_id=uuid4())

        result = get_payment_link_owner_for_user(
            payment_link_id=payment_link.pk,
            owner_id=owner_id,
        )

        assert result == matching

    def test_filters_by_active_status_when_provided(self):
        payment_link = PaymentLinkFactory()
        owner_id = uuid4()
        inactive = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            owner_id=owner_id,
            revoked=True,
        )
        active = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            owner_id=owner_id,
        )

        active_result = get_payment_link_owner_for_user(
            payment_link_id=payment_link.pk,
            owner_id=owner_id,
            is_active=True,
        )
        inactive_result = get_payment_link_owner_for_user(
            payment_link_id=payment_link.pk,
            owner_id=owner_id,
            is_active=False,
        )

        assert active_result == active
        assert inactive_result == inactive

    def test_returns_none_for_unknown_user_assignment(self):
        payment_link = PaymentLinkFactory()

        result = get_payment_link_owner_for_user(
            payment_link_id=payment_link.pk,
            owner_id=uuid4(),
        )

        assert result is None

    def test_returns_none_for_different_payment_link(self):
        owner = PaymentLinkOwnerFactory()

        result = get_payment_link_owner_for_user(
            payment_link_id=PaymentLinkFactory().pk,
            owner_id=owner.owner_id,
        )

        assert result is None


class TestGetPaymentLinkOwnersForUser:
    def test_returns_all_assignments_for_user(self):
        owner_id = uuid4()
        first = PaymentLinkOwnerFactory(owner_id=owner_id)
        second = PaymentLinkOwnerFactory(owner_id=owner_id)
        PaymentLinkOwnerFactory(owner_id=uuid4())

        results = get_payment_link_owners_for_user(owner_id)

        assert set(results) == {first, second}

    def test_filters_assignments_by_active_status(self):
        owner_id = uuid4()
        active = PaymentLinkOwnerFactory(owner_id=owner_id)
        PaymentLinkOwnerFactory(
            owner_id=owner_id,
            revoked=True,
        )

        results = get_payment_link_owners_for_user(
            owner_id,
            is_active=True,
        )

        assert list(results) == [active]

    def test_filters_assignments_by_primary_status(self):
        owner_id = uuid4()
        primary = PaymentLinkOwnerFactory(
            owner_id=owner_id,
            primary=True,
        )
        PaymentLinkOwnerFactory(owner_id=owner_id)

        results = get_payment_link_owners_for_user(
            owner_id,
            is_primary=True,
        )

        assert list(results) == [primary]

    def test_combines_active_and_primary_filters(self):
        owner_id = uuid4()
        matching = PaymentLinkOwnerFactory(
            owner_id=owner_id,
            primary=True,
        )
        PaymentLinkOwnerFactory(
            owner_id=owner_id,
            is_active=False,
            is_primary=False,
        )

        results = get_payment_link_owners_for_user(
            owner_id,
            is_active=True,
            is_primary=True,
        )

        assert list(results) == [matching]


class TestGetPaymentLinkOwnersAssignedBy:
    def test_returns_assignments_created_by_user(self):
        assigned_by_id = uuid4()
        first = PaymentLinkOwnerFactory(
            assigned_by_id=assigned_by_id,
        )
        second = PaymentLinkOwnerFactory(
            assigned_by_id=assigned_by_id,
        )
        PaymentLinkOwnerFactory(assigned_by_id=uuid4())

        results = get_payment_link_owners_assigned_by(assigned_by_id)

        assert set(results) == {first, second}

    def test_can_filter_assignments_by_active_status(self):
        assigned_by_id = uuid4()
        active = PaymentLinkOwnerFactory(
            assigned_by_id=assigned_by_id,
        )
        PaymentLinkOwnerFactory(
            assigned_by_id=assigned_by_id,
            revoked=True,
        )

        results = get_payment_link_owners_assigned_by(
            assigned_by_id,
            is_active=True,
        )

        assert list(results) == [active]

    def test_returns_empty_queryset_for_user_with_no_assignments(self):
        assert not get_payment_link_owners_assigned_by(uuid4()).exists()


class TestGetPaymentLinkOwnerHistory:
    def test_returns_active_and_inactive_assignments(self):
        payment_link = PaymentLinkFactory()
        active = PaymentLinkOwnerFactory(payment_link=payment_link)
        inactive = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            revoked=True,
        )
        PaymentLinkOwnerFactory()

        results = get_payment_link_owner_history(payment_link.pk)

        assert set(results) == {active, inactive}

    def test_returns_empty_queryset_for_unknown_payment_link(self):
        assert not get_payment_link_owner_history(uuid4()).exists()


class TestGetPaymentLinkPrimaryOwnerHistory:
    def test_returns_primary_assignments_for_payment_link(self):
        payment_link = PaymentLinkFactory()
        primary = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            primary=True,
        )
        PaymentLinkOwnerFactory(payment_link=payment_link)
        PaymentLinkOwnerFactory(primary=True)

        results = get_payment_link_primary_owner_history(
            payment_link.pk,
        )

        assert list(results) == [primary]

    def test_returns_empty_queryset_when_no_primary_assignment_exists(self):
        payment_link = PaymentLinkFactory()
        PaymentLinkOwnerFactory(payment_link=payment_link)

        assert not get_payment_link_primary_owner_history(
            payment_link.pk,
        ).exists()


class TestGetRecentPaymentLinkOwnerAssignments:
    def test_returns_recent_assignments_first(self):
        now = timezone.now()
        oldest = PaymentLinkOwnerFactory(
            assigned_at=now - timedelta(days=3),
        )
        newest = PaymentLinkOwnerFactory(
            assigned_at=now - timedelta(days=1),
        )
        middle = PaymentLinkOwnerFactory(
            assigned_at=now - timedelta(days=2),
        )

        results = list(get_recent_payment_link_owner_assignments())

        assert results == [newest, middle, oldest]

    def test_applies_default_limit(self):
        now = timezone.now()

        for day in range(25):
            PaymentLinkOwnerFactory(
                assigned_at=now - timedelta(days=day),
            )

        results = get_recent_payment_link_owner_assignments()

        assert results.count() == 20

    def test_applies_custom_limit(self):
        now = timezone.now()

        for day in range(5):
            PaymentLinkOwnerFactory(
                assigned_at=now - timedelta(days=day),
            )

        results = get_recent_payment_link_owner_assignments(limit=3)

        assert results.count() == 3

    @pytest.mark.parametrize("limit", [0, -1, -10])
    def test_non_positive_limit_returns_empty_queryset(self, limit):
        PaymentLinkOwnerFactory()

        results = get_recent_payment_link_owner_assignments(
            limit=limit,
        )

        assert list(results) == []

    def test_filters_by_payment_link_id(self):
        payment_link = PaymentLinkFactory()
        matching = PaymentLinkOwnerFactory(
            payment_link=payment_link,
        )
        PaymentLinkOwnerFactory()

        results = get_recent_payment_link_owner_assignments(
            payment_link_id=payment_link.pk,
        )

        assert list(results) == [matching]

    def test_filters_by_owner_id(self):
        owner_id = uuid4()
        matching = PaymentLinkOwnerFactory(owner_id=owner_id)
        PaymentLinkOwnerFactory(owner_id=uuid4())

        results = get_recent_payment_link_owner_assignments(
            owner_id=owner_id,
        )

        assert list(results) == [matching]

    def test_combines_filters_and_limit(self):
        payment_link = PaymentLinkFactory()
        owner_id = uuid4()
        first = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            owner_id=owner_id,
            assigned_at=timezone.now() - timedelta(days=1),
        )
        second = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            owner_id=owner_id,
            assigned_at=timezone.now(),
        )
        PaymentLinkOwnerFactory(
            payment_link=payment_link,
            owner_id=uuid4(),
        )
        PaymentLinkOwnerFactory(owner_id=owner_id)

        results = get_recent_payment_link_owner_assignments(
            limit=1,
            payment_link_id=payment_link.pk,
            owner_id=owner_id,
        )

        assert list(results) == [second]
        assert first.pk != second.pk


class TestPaymentLinkOwnerExists:
    def test_returns_true_for_existing_assignment(self):
        owner = PaymentLinkOwnerFactory()

        assert payment_link_owner_exists(
            payment_link_id=owner.payment_link_id,
            owner_id=owner.owner_id,
        )

    def test_returns_false_for_unknown_assignment(self):
        assert not payment_link_owner_exists(
            payment_link_id=uuid4(),
            owner_id=uuid4(),
        )

    def test_checks_any_status_when_active_filter_is_omitted(self):
        owner = PaymentLinkOwnerFactory(revoked=True)

        assert payment_link_owner_exists(
            payment_link_id=owner.payment_link_id,
            owner_id=owner.owner_id,
        )

    def test_filters_by_active_status(self):
        owner = PaymentLinkOwnerFactory(revoked=True)

        assert not payment_link_owner_exists(
            payment_link_id=owner.payment_link_id,
            owner_id=owner.owner_id,
            is_active=True,
        )
        assert payment_link_owner_exists(
            payment_link_id=owner.payment_link_id,
            owner_id=owner.owner_id,
            is_active=False,
        )

    def test_returns_false_for_matching_user_on_different_payment_link(self):
        owner = PaymentLinkOwnerFactory()

        assert not payment_link_owner_exists(
            payment_link_id=PaymentLinkFactory().pk,
            owner_id=owner.owner_id,
        )


class TestHasActivePaymentLinkOwner:
    def test_returns_true_for_active_owner(self):
        owner = PaymentLinkOwnerFactory()

        assert has_active_payment_link_owner(
            payment_link_id=owner.payment_link_id,
            owner_id=owner.owner_id,
        )

    def test_returns_false_for_inactive_owner(self):
        owner = PaymentLinkOwnerFactory(revoked=True)

        assert not has_active_payment_link_owner(
            payment_link_id=owner.payment_link_id,
            owner_id=owner.owner_id,
        )

    def test_returns_false_for_unknown_owner(self):
        assert not has_active_payment_link_owner(
            payment_link_id=uuid4(),
            owner_id=uuid4(),
        )


class TestHasPrimaryPaymentLinkOwner:
    def test_returns_true_when_active_primary_owner_exists(self):
        owner = PaymentLinkOwnerFactory(primary=True)

        assert has_primary_payment_link_owner(owner.payment_link_id)

    def test_returns_false_when_only_non_primary_owners_exist(self):
        owner = PaymentLinkOwnerFactory()

        assert not has_primary_payment_link_owner(owner.payment_link_id)

    def test_returns_false_for_payment_link_without_owners(self):
        payment_link = PaymentLinkFactory()

        assert not has_primary_payment_link_owner(payment_link.pk)


class TestCountPaymentLinkOwners:
    def test_counts_all_assignments_for_payment_link(self):
        payment_link = PaymentLinkFactory()
        PaymentLinkOwnerFactory(payment_link=payment_link)
        PaymentLinkOwnerFactory(payment_link=payment_link, revoked=True)
        PaymentLinkOwnerFactory()

        assert count_payment_link_owners(
            payment_link_id=payment_link.pk,
        ) == 2

    def test_counts_active_assignments(self):
        payment_link = PaymentLinkFactory()
        PaymentLinkOwnerFactory(payment_link=payment_link)
        PaymentLinkOwnerFactory(payment_link=payment_link, revoked=True)

        assert count_payment_link_owners(
            payment_link_id=payment_link.pk,
            is_active=True,
        ) == 1

    def test_counts_inactive_assignments(self):
        payment_link = PaymentLinkFactory()
        PaymentLinkOwnerFactory(payment_link=payment_link)
        PaymentLinkOwnerFactory(payment_link=payment_link, revoked=True)

        assert count_payment_link_owners(
            payment_link_id=payment_link.pk,
            is_active=False,
        ) == 1

    def test_counts_primary_assignments(self):
        payment_link = PaymentLinkFactory()
        PaymentLinkOwnerFactory(
            payment_link=payment_link,
            primary=True,
        )
        PaymentLinkOwnerFactory(payment_link=payment_link)

        assert count_payment_link_owners(
            payment_link_id=payment_link.pk,
            is_primary=True,
        ) == 1

    def test_combines_active_and_primary_filters(self):
        payment_link = PaymentLinkFactory()
        PaymentLinkOwnerFactory(
            payment_link=payment_link,
            primary=True,
        )
        PaymentLinkOwnerFactory(payment_link=payment_link)

        assert count_payment_link_owners(
            payment_link_id=payment_link.pk,
            is_active=True,
            is_primary=True,
        ) == 1

    def test_returns_zero_for_payment_link_without_owners(self):
        payment_link = PaymentLinkFactory()

        assert count_payment_link_owners(
            payment_link_id=payment_link.pk,
        ) == 0


class TestCountActivePaymentLinksForOwner:
    def test_counts_distinct_active_payment_links(self):
        owner_id = uuid4()
        PaymentLinkOwnerFactory(owner_id=owner_id)
        PaymentLinkOwnerFactory(owner_id=owner_id)
        PaymentLinkOwnerFactory(
            owner_id=owner_id,
            revoked=True,
        )

        assert count_active_payment_links_for_owner(owner_id) == 2

    def test_does_not_count_inactive_assignments(self):
        owner_id = uuid4()
        PaymentLinkOwnerFactory(
            owner_id=owner_id,
            revoked=True,
        )

        assert count_active_payment_links_for_owner(owner_id) == 0

    def test_does_not_count_other_users_payment_links(self):
        owner_id = uuid4()
        PaymentLinkOwnerFactory(owner_id=owner_id)
        PaymentLinkOwnerFactory(owner_id=uuid4())

        assert count_active_payment_links_for_owner(owner_id) == 1

    def test_returns_zero_when_user_has_no_assignments(self):
        assert count_active_payment_links_for_owner(uuid4()) == 0