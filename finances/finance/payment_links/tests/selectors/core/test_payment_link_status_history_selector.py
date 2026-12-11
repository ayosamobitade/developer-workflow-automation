from __future__ import annotations

from datetime import date, timedelta
from uuid import uuid4

import pytest
from django.db import connection, transaction
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from core.finance.payment_links.models.core.payment_link import PaymentLink
from core.finance.payment_links.models.core.payment_link_status_history import (
    PaymentLinkStatusHistory,
)
from core.finance.payment_links.selectors.core.payment_link_status_history_selector import (
    PAYMENT_LINK_STATUS_HISTORY_ORDERING_FIELDS,
    PAYMENT_LINK_STATUS_HISTORY_SEARCH_FIELDS,
    get_first_payment_link_status_history,
    get_initial_payment_link_status_history,
    get_latest_payment_link_status_by_status,
    get_latest_payment_link_status_history,
    get_latest_payment_link_status_history_for_organization,
    get_payment_link_status_changes,
    get_payment_link_status_histories,
    get_payment_link_status_history_before,
    get_payment_link_status_history_by_actor,
    get_payment_link_status_history_by_id,
    get_payment_link_status_history_by_source,
    get_payment_link_status_history_by_status,
    get_payment_link_status_history_by_transition,
    get_payment_link_status_history_changed_between,
    get_payment_link_status_history_count,
    get_payment_link_status_history_created_between,
    get_payment_link_status_history_for_context,
    get_payment_link_status_history_for_date,
    get_payment_link_status_history_for_organization,
    get_payment_link_status_history_for_payment_link,
    get_payment_link_status_history_for_payment_links,
    get_payment_link_status_history_for_source,
    get_payment_link_status_history_for_status_pair,
    get_payment_link_status_history_for_update,
    get_payment_link_status_history_queryset,
    get_payment_link_status_history_since,
    get_payment_link_status_history_with_metadata,
    get_payment_link_status_history_without_actor,
    get_recent_payment_link_status_history,
    payment_link_status_history_exists,
)
from core.finance.payment_links.tests.factories.payment_link_factory import (
    PaymentLinkFactory,
)
from core.finance.payment_links.tests.factories.payment_link_status_history_factory import (
    PaymentLinkStatusHistoryFactory,
)


pytestmark = pytest.mark.django_db


def create_history(
    *,
    payment_link=None,
    organization_id=None,
    context_id=None,
    previous_status=PaymentLink.Status.DRAFT,
    new_status=PaymentLink.Status.ACTIVE,
    changed_by_id=None,
    change_source=PaymentLinkStatusHistory.ChangeSource.USER,
    reason="",
    metadata=None,
    changed_at=None,
):
    if payment_link is None:
        payment_link = PaymentLinkFactory(
            organization_id=organization_id or uuid4(),
            context_id=context_id or uuid4(),
        )

    return PaymentLinkStatusHistoryFactory(
        payment_link=payment_link,
        previous_status=previous_status,
        new_status=new_status,
        changed_by_id=changed_by_id,
        change_source=change_source,
        reason=reason,
        metadata=metadata if metadata is not None else {},
        changed_at=changed_at or timezone.now(),
    )


class TestSelectorConstants:
    def test_ordering_fields_contains_supported_fields(self):
        assert PAYMENT_LINK_STATUS_HISTORY_ORDERING_FIELDS == {
            "changed_at",
            "-changed_at",
            "created_at",
            "-created_at",
            "new_status",
            "-new_status",
            "previous_status",
            "-previous_status",
            "change_source",
            "-change_source",
        }

    def test_search_fields_contains_reason_and_payment_link_fields(self):
        assert PAYMENT_LINK_STATUS_HISTORY_SEARCH_FIELDS == (
            "reason",
            "payment_link__name",
            "payment_link__title",
            "payment_link__description",
            "payment_link__slug",
        )


class TestBaseQueryset:
    def test_returns_all_history_records(self):
        first = create_history()
        second = create_history()

        queryset = get_payment_link_status_history_queryset()

        assert queryset.count() == 2
        assert set(queryset) == {first, second}

    def test_selects_related_payment_link(self):
        history = create_history()

        with CaptureQueriesContext(connection) as queries:
            result = get_payment_link_status_history_queryset().get(
                pk=history.pk
            )
            payment_link_name = result.payment_link.name

        assert payment_link_name == history.payment_link.name
        assert len(queries) == 1


class TestGetPaymentLinkStatusHistories:
    def test_returns_all_records_without_filters(self):
        first = create_history()
        second = create_history()

        queryset = get_payment_link_status_histories()

        assert set(queryset) == {first, second}

    def test_filters_by_payment_link_id(self):
        first = create_history()
        second = create_history()

        queryset = get_payment_link_status_histories(
            payment_link_id=first.payment_link_id
        )

        assert list(queryset) == [first]
        assert second not in queryset

    def test_filters_by_multiple_payment_link_ids(self):
        first = create_history()
        second = create_history()
        third = create_history()

        queryset = get_payment_link_status_histories(
            payment_link_ids=[
                first.payment_link_id,
                second.payment_link_id,
            ]
        )

        assert set(queryset) == {first, second}
        assert third not in queryset

    def test_empty_payment_link_ids_returns_no_records(self):
        create_history()

        assert not get_payment_link_status_histories(
            payment_link_ids=[]
        ).exists()

    def test_filters_by_organization_id(self):
        organization_id = uuid4()
        matching = create_history(organization_id=organization_id)
        create_history(organization_id=uuid4())

        queryset = get_payment_link_status_histories(
            organization_id=organization_id
        )

        assert list(queryset) == [matching]

    def test_filters_by_context_id(self):
        context_id = uuid4()
        matching_link = PaymentLinkFactory(
            organization_id=uuid4(),
            context_id=context_id,
        )
        matching = create_history(payment_link=matching_link)

        other_link = PaymentLinkFactory(
            organization_id=matching_link.organization_id,
            context_id=uuid4(),
        )
        create_history(payment_link=other_link)

        queryset = get_payment_link_status_histories(
            context_id=context_id
        )

        assert list(queryset) == [matching]

    def test_filters_by_previous_status(self):
        matching = create_history(
            previous_status=PaymentLink.Status.DRAFT,
            new_status=PaymentLink.Status.ACTIVE,
        )
        create_history(
            previous_status=PaymentLink.Status.PAUSED,
            new_status=PaymentLink.Status.ACTIVE,
        )

        assert list(
            get_payment_link_status_histories(
                previous_status=PaymentLink.Status.DRAFT
            )
        ) == [matching]

    def test_filters_by_new_status(self):
        matching = create_history(
            previous_status=PaymentLink.Status.DRAFT,
            new_status=PaymentLink.Status.ACTIVE,
        )
        create_history(
            previous_status=PaymentLink.Status.DRAFT,
            new_status=PaymentLink.Status.PAUSED,
        )

        assert list(
            get_payment_link_status_histories(
                new_status=PaymentLink.Status.ACTIVE
            )
        ) == [matching]

    def test_status_alias_filters_by_new_status(self):
        matching = create_history(
            new_status=PaymentLink.Status.COMPLETED
        )
        create_history(new_status=PaymentLink.Status.PAUSED)

        assert list(
            get_payment_link_status_histories(
                status=PaymentLink.Status.COMPLETED
            )
        ) == [matching]

    def test_filters_by_change_source(self):
        matching = create_history(
            change_source=PaymentLinkStatusHistory.ChangeSource.SYSTEM
        )
        create_history(
            change_source=PaymentLinkStatusHistory.ChangeSource.USER
        )

        assert list(
            get_payment_link_status_histories(
                change_source=PaymentLinkStatusHistory.ChangeSource.SYSTEM
            )
        ) == [matching]

    def test_filters_by_changed_by_id(self):
        actor_id = uuid4()
        matching = create_history(changed_by_id=actor_id)
        create_history(changed_by_id=uuid4())

        assert list(
            get_payment_link_status_histories(changed_by_id=actor_id)
        ) == [matching]

    def test_actor_id_alias_filters_by_changed_by_id(self):
        actor_id = uuid4()
        matching = create_history(changed_by_id=actor_id)
        create_history(changed_by_id=uuid4())

        assert list(
            get_payment_link_status_histories(actor_id=actor_id)
        ) == [matching]

    def test_filters_initial_status_records(self):
        initial = create_history(
            previous_status=None,
            new_status=PaymentLink.Status.DRAFT,
        )
        create_history(
            previous_status=PaymentLink.Status.DRAFT,
            new_status=PaymentLink.Status.ACTIVE,
        )

        assert list(
            get_payment_link_status_histories(is_initial_status=True)
        ) == [initial]

    def test_filters_non_initial_status_records(self):
        transition = create_history(
            previous_status=PaymentLink.Status.DRAFT,
            new_status=PaymentLink.Status.ACTIVE,
        )
        create_history(
            previous_status=None,
            new_status=PaymentLink.Status.DRAFT,
        )

        assert list(
            get_payment_link_status_histories(is_initial_status=False)
        ) == [transition]

    def test_filters_actual_status_changes(self):
        transition = create_history(
            previous_status=PaymentLink.Status.DRAFT,
            new_status=PaymentLink.Status.ACTIVE,
        )
        create_history(
            previous_status=None,
            new_status=PaymentLink.Status.DRAFT,
        )

        assert list(
            get_payment_link_status_histories(is_status_change=True)
        ) == [transition]

    def test_false_status_change_filter_returns_initial_records(self):
        initial = create_history(
            previous_status=None,
            new_status=PaymentLink.Status.DRAFT,
        )
        create_history(
            previous_status=PaymentLink.Status.DRAFT,
            new_status=PaymentLink.Status.ACTIVE,
        )

        assert list(
            get_payment_link_status_histories(is_status_change=False)
        ) == [initial]

    def test_filters_records_with_actor(self):
        actor_record = create_history(changed_by_id=uuid4())
        create_history(changed_by_id=None)

        assert list(
            get_payment_link_status_histories(has_actor=True)
        ) == [actor_record]

    def test_filters_records_without_actor(self):
        no_actor = create_history(changed_by_id=None)
        create_history(changed_by_id=uuid4())

        assert list(
            get_payment_link_status_histories(has_actor=False)
        ) == [no_actor]

    @pytest.mark.parametrize(
        "search_field",
        [
            "reason",
            "name",
            "title",
            "description",
            "slug",
        ],
    )
    def test_search_matches_supported_fields(self, search_field):
        link = PaymentLinkFactory(
            name="UniqueSearchName",
            title="UniqueSearchTitle",
            description="UniqueSearchDescription",
            slug="unique-search-slug",
        )
        history = create_history(
            payment_link=link,
            reason="UniqueSearchReason",
        )

        search_values = {
            "reason": "UniqueSearchReason",
            "name": "UniqueSearchName",
            "title": "UniqueSearchTitle",
            "description": "UniqueSearchDescription",
            "slug": "unique-search-slug",
        }

        queryset = get_payment_link_status_histories(
            search=search_values[search_field]
        )

        assert history in queryset

    def test_search_is_case_insensitive(self):
        history = create_history(reason="Manual Status Review")

        assert history in get_payment_link_status_histories(
            search="manual status"
        )

    def test_search_does_not_return_unmatched_records(self):
        history = create_history(reason="Manual review")

        queryset = get_payment_link_status_histories(
            search="unrelated-search-term"
        )

        assert history not in queryset
        assert not queryset.exists()

    def test_filters_changed_after_inclusively(self):
        boundary = timezone.now()
        matching = create_history(changed_at=boundary)
        create_history(changed_at=boundary - timedelta(seconds=1))

        assert list(
            get_payment_link_status_histories(changed_after=boundary)
        ) == [matching]

    def test_filters_changed_before_inclusively(self):
        boundary = timezone.now()
        matching = create_history(
            changed_at=boundary - timedelta(seconds=1)
        )
        create_history(changed_at=boundary + timedelta(seconds=1))

        assert list(
            get_payment_link_status_histories(changed_before=boundary)
        ) == [matching]

    def test_filters_created_after_inclusively(self):
        history = create_history()
        boundary = history.created_at

        assert history in get_payment_link_status_histories(
            created_after=boundary
        )

    def test_filters_created_before_inclusively(self):
        history = create_history()
        boundary = history.created_at

        assert history in get_payment_link_status_histories(
            created_before=boundary
        )

    @pytest.mark.parametrize(
        "ordering",
        sorted(PAYMENT_LINK_STATUS_HISTORY_ORDERING_FIELDS),
    )
    def test_applies_supported_ordering(self, ordering):
        older = create_history(
            changed_at=timezone.now() - timedelta(days=2),
        )
        newer = create_history(
            changed_at=timezone.now() - timedelta(days=1),
        )

        queryset = get_payment_link_status_histories(ordering=ordering)

        if ordering == "changed_at":
            assert list(queryset)[:2] == [older, newer]
        elif ordering == "-changed_at":
            assert list(queryset)[:2] == [newer, older]

    def test_ignores_unsupported_ordering(self):
        older = create_history(
            changed_at=timezone.now() - timedelta(days=2),
        )
        newer = create_history(
            changed_at=timezone.now() - timedelta(days=1),
        )

        queryset = get_payment_link_status_histories(
            ordering="payment_link__name"
        )

        assert list(queryset)[:2] == [newer, older]

    def test_combines_multiple_filters(self):
        organization_id = uuid4()
        context_id = uuid4()
        actor_id = uuid4()

        link = PaymentLinkFactory(
            organization_id=organization_id,
            context_id=context_id,
        )
        matching = create_history(
            payment_link=link,
            previous_status=PaymentLink.Status.DRAFT,
            new_status=PaymentLink.Status.ACTIVE,
            changed_by_id=actor_id,
            change_source=PaymentLinkStatusHistory.ChangeSource.API,
            reason="Approved through API",
        )
        create_history(
            organization_id=organization_id,
            context_id=context_id,
            changed_by_id=uuid4(),
            change_source=PaymentLinkStatusHistory.ChangeSource.API,
        )

        queryset = get_payment_link_status_histories(
            organization_id=organization_id,
            context_id=context_id,
            previous_status=PaymentLink.Status.DRAFT,
            new_status=PaymentLink.Status.ACTIVE,
            changed_by_id=actor_id,
            change_source=PaymentLinkStatusHistory.ChangeSource.API,
            search="Approved",
        )

        assert list(queryset) == [matching]


class TestGetHistoryById:
    def test_returns_record_by_primary_key(self):
        history = create_history()

        assert (
            get_payment_link_status_history_by_id(history.pk) == history
        )

    def test_returns_none_for_unknown_primary_key(self):
        assert get_payment_link_status_history_by_id(999999999) is None

    def test_scopes_lookup_by_payment_link(self):
        matching = create_history()
        other = create_history()

        assert (
            get_payment_link_status_history_by_id(
                matching.pk,
                payment_link_id=matching.payment_link_id,
            )
            == matching
        )
        assert (
            get_payment_link_status_history_by_id(
                matching.pk,
                payment_link_id=other.payment_link_id,
            )
            is None
        )

    def test_scopes_lookup_by_organization(self):
        organization_id = uuid4()
        history = create_history(organization_id=organization_id)
        create_history(organization_id=uuid4())

        assert (
            get_payment_link_status_history_by_id(
                history.pk,
                organization_id=organization_id,
            )
            == history
        )

    def test_scopes_lookup_by_context(self):
        context_id = uuid4()
        link = PaymentLinkFactory(
            organization_id=uuid4(),
            context_id=context_id,
        )
        history = create_history(payment_link=link)

        assert (
            get_payment_link_status_history_by_id(
                history.pk,
                context_id=context_id,
            )
            == history
        )


class TestConvenienceQuerysets:
    def test_get_history_for_payment_link(self):
        history = create_history()
        create_history()

        assert list(
            get_payment_link_status_history_for_payment_link(
                history.payment_link_id
            )
        ) == [history]

    def test_get_history_for_multiple_payment_links(self):
        first = create_history()
        second = create_history()
        create_history()

        queryset = get_payment_link_status_history_for_payment_links(
            [first.payment_link_id, second.payment_link_id]
        )

        assert set(queryset) == {first, second}

    def test_get_history_for_organization(self):
        organization_id = uuid4()
        matching = create_history(organization_id=organization_id)
        create_history(organization_id=uuid4())

        assert list(
            get_payment_link_status_history_for_organization(
                organization_id
            )
        ) == [matching]

    def test_get_history_for_context_requires_organization_scope(self):
        organization_id = uuid4()
        context_id = uuid4()
        link = PaymentLinkFactory(
            organization_id=organization_id,
            context_id=context_id,
        )
        matching = create_history(payment_link=link)

        other_link = PaymentLinkFactory(
            organization_id=uuid4(),
            context_id=context_id,
        )
        create_history(payment_link=other_link)

        assert list(
            get_payment_link_status_history_for_context(
                organization_id,
                context_id,
            )
        ) == [matching]

    def test_get_history_by_actor(self):
        actor_id = uuid4()
        matching = create_history(changed_by_id=actor_id)
        create_history(changed_by_id=uuid4())

        assert list(
            get_payment_link_status_history_by_actor(actor_id)
        ) == [matching]

    def test_get_history_by_status(self):
        matching = create_history(new_status=PaymentLink.Status.PAUSED)
        create_history(new_status=PaymentLink.Status.ACTIVE)

        assert list(
            get_payment_link_status_history_by_status(
                PaymentLink.Status.PAUSED
            )
        ) == [matching]

    def test_get_history_by_source(self):
        matching = create_history(
            change_source=PaymentLinkStatusHistory.ChangeSource.PAYMENT
        )
        create_history(
            change_source=PaymentLinkStatusHistory.ChangeSource.USER
        )

        assert list(
            get_payment_link_status_history_by_source(
                PaymentLinkStatusHistory.ChangeSource.PAYMENT
            )
        ) == [matching]

    def test_get_initial_history(self):
        initial = create_history(
            previous_status=None,
            new_status=PaymentLink.Status.DRAFT,
        )
        create_history()

        assert list(
            get_initial_payment_link_status_history()
        ) == [initial]

    def test_get_status_changes_excludes_initial_records(self):
        transition = create_history(
            previous_status=PaymentLink.Status.DRAFT,
            new_status=PaymentLink.Status.ACTIVE,
        )
        create_history(
            previous_status=None,
            new_status=PaymentLink.Status.DRAFT,
        )

        assert list(get_payment_link_status_changes()) == [transition]

    def test_get_status_changes_filters_by_previous_status(self):
        matching = create_history(
            previous_status=PaymentLink.Status.PAUSED,
            new_status=PaymentLink.Status.ACTIVE,
        )
        create_history(
            previous_status=PaymentLink.Status.DRAFT,
            new_status=PaymentLink.Status.ACTIVE,
        )

        assert list(
            get_payment_link_status_changes(
                previous_status=PaymentLink.Status.PAUSED
            )
        ) == [matching]

    def test_get_status_changes_filters_by_new_status(self):
        matching = create_history(
            previous_status=PaymentLink.Status.DRAFT,
            new_status=PaymentLink.Status.COMPLETED,
        )
        create_history(
            previous_status=PaymentLink.Status.DRAFT,
            new_status=PaymentLink.Status.PAUSED,
        )

        assert list(
            get_payment_link_status_changes(
                new_status=PaymentLink.Status.COMPLETED
            )
        ) == [matching]

    def test_get_status_changes_supports_organization_scope(self):
        organization_id = uuid4()
        matching = create_history(organization_id=organization_id)
        create_history(organization_id=uuid4())

        assert list(
            get_payment_link_status_changes(
                organization_id=organization_id
            )
        ) == [matching]

    def test_get_history_by_transition(self):
        matching = create_history(
            previous_status=PaymentLink.Status.DRAFT,
            new_status=PaymentLink.Status.ACTIVE,
        )
        create_history(
            previous_status=PaymentLink.Status.PAUSED,
            new_status=PaymentLink.Status.ACTIVE,
        )

        assert list(
            get_payment_link_status_history_by_transition(
                PaymentLink.Status.DRAFT,
                PaymentLink.Status.ACTIVE,
            )
        ) == [matching]

    def test_get_latest_history_for_payment_link(self):
        payment_link = PaymentLinkFactory()
        older = create_history(
            payment_link=payment_link,
            changed_at=timezone.now() - timedelta(days=1),
        )
        newer = create_history(
            payment_link=payment_link,
            changed_at=timezone.now(),
        )
        create_history()

        assert (
            get_latest_payment_link_status_history(payment_link.pk)
            == newer
        )
        assert older != newer

    def test_latest_history_uses_primary_key_as_tiebreaker(self):
        payment_link = PaymentLinkFactory()
        timestamp = timezone.now()

        first = create_history(
            payment_link=payment_link,
            changed_at=timestamp,
        )
        second = create_history(
            payment_link=payment_link,
            changed_at=timestamp,
        )

        assert (
            get_latest_payment_link_status_history(payment_link.pk)
            == second
        )
        assert first.pk < second.pk

    def test_get_latest_history_for_organization(self):
        organization_id = uuid4()
        link = PaymentLinkFactory(organization_id=organization_id)
        matching = create_history(payment_link=link)
        create_history()

        assert (
            get_latest_payment_link_status_history_for_organization(
                link.pk,
                organization_id,
            )
            == matching
        )

    def test_latest_history_for_organization_rejects_wrong_scope(self):
        link = PaymentLinkFactory(organization_id=uuid4())
        history = create_history(payment_link=link)

        assert (
            get_latest_payment_link_status_history_for_organization(
                link.pk,
                uuid4(),
            )
            is None
        )
        assert history.pk is not None

    def test_get_latest_history_by_status(self):
        older = create_history(
            new_status=PaymentLink.Status.ACTIVE,
            changed_at=timezone.now() - timedelta(days=1),
        )
        newer = create_history(
            new_status=PaymentLink.Status.ACTIVE,
            changed_at=timezone.now(),
        )
        create_history(new_status=PaymentLink.Status.PAUSED)

        assert (
            get_latest_payment_link_status_by_status(
                PaymentLink.Status.ACTIVE
            )
            == newer
        )
        assert older != newer

    def test_get_first_history_for_payment_link(self):
        payment_link = PaymentLinkFactory()
        earliest = create_history(
            payment_link=payment_link,
            changed_at=timezone.now() - timedelta(days=2),
        )
        create_history(
            payment_link=payment_link,
            changed_at=timezone.now(),
        )

        assert (
            get_first_payment_link_status_history(payment_link.pk)
            == earliest
        )

    def test_get_first_history_uses_primary_key_as_tiebreaker(self):
        payment_link = PaymentLinkFactory()
        timestamp = timezone.now()

        first = create_history(
            payment_link=payment_link,
            changed_at=timestamp,
        )
        create_history(
            payment_link=payment_link,
            changed_at=timestamp,
        )

        assert (
            get_first_payment_link_status_history(payment_link.pk)
            == first
        )

    def test_get_history_by_status_pair(self):
        matching = create_history(
            previous_status=PaymentLink.Status.DRAFT,
            new_status=PaymentLink.Status.ACTIVE,
        )
        create_history(
            previous_status=PaymentLink.Status.PAUSED,
            new_status=PaymentLink.Status.ACTIVE,
        )

        assert list(
            get_payment_link_status_history_for_status_pair(
                PaymentLink.Status.DRAFT,
                PaymentLink.Status.ACTIVE,
            )
        ) == [matching]


class TestHistoryCountAndExistence:
    def test_count_returns_all_records(self):
        create_history()
        create_history()

        assert get_payment_link_status_history_count() == 2

    def test_count_filters_by_payment_link(self):
        first = create_history()
        create_history(payment_link=PaymentLinkFactory())

        assert (
            get_payment_link_status_history_count(
                payment_link_id=first.payment_link_id
            )
            == 1
        )

    def test_count_filters_by_organization_and_context(self):
        organization_id = uuid4()
        context_id = uuid4()
        link = PaymentLinkFactory(
            organization_id=organization_id,
            context_id=context_id,
        )
        create_history(payment_link=link)
        create_history(organization_id=organization_id, context_id=uuid4())

        assert (
            get_payment_link_status_history_count(
                organization_id=organization_id,
                context_id=context_id,
            )
            == 1
        )

    def test_count_filters_by_new_status(self):
        create_history(new_status=PaymentLink.Status.ACTIVE)
        create_history(new_status=PaymentLink.Status.PAUSED)

        assert (
            get_payment_link_status_history_count(
                new_status=PaymentLink.Status.ACTIVE
            )
            == 1
        )

    def test_count_filters_by_change_source(self):
        create_history(
            change_source=PaymentLinkStatusHistory.ChangeSource.SYSTEM
        )
        create_history(
            change_source=PaymentLinkStatusHistory.ChangeSource.USER
        )

        assert (
            get_payment_link_status_history_count(
                change_source=PaymentLinkStatusHistory.ChangeSource.SYSTEM
            )
            == 1
        )

    def test_count_filters_by_actor(self):
        actor_id = uuid4()
        create_history(changed_by_id=actor_id)
        create_history(changed_by_id=uuid4())

        assert (
            get_payment_link_status_history_count(
                changed_by_id=actor_id
            )
            == 1
        )

    def test_exists_by_history_id(self):
        history = create_history()

        assert payment_link_status_history_exists(
            history_id=history.pk
        )
        assert not payment_link_status_history_exists(
            history_id=999999999
        )

    def test_exists_by_payment_link_id(self):
        history = create_history()

        assert payment_link_status_history_exists(
            payment_link_id=history.payment_link_id
        )

    def test_exists_by_actor_id(self):
        actor_id = uuid4()
        create_history(changed_by_id=actor_id)

        assert payment_link_status_history_exists(
            changed_by_id=actor_id
        )

    def test_exists_by_new_status(self):
        create_history(new_status=PaymentLink.Status.COMPLETED)

        assert payment_link_status_history_exists(
            new_status=PaymentLink.Status.COMPLETED
        )

    def test_exists_by_change_source(self):
        create_history(
            change_source=PaymentLinkStatusHistory.ChangeSource.AUTOMATION
        )

        assert payment_link_status_history_exists(
            change_source=PaymentLinkStatusHistory.ChangeSource.AUTOMATION
        )

    def test_exists_combines_supplied_criteria(self):
        history = create_history(
            new_status=PaymentLink.Status.COMPLETED,
            change_source=PaymentLinkStatusHistory.ChangeSource.API,
        )

        assert payment_link_status_history_exists(
            history_id=history.pk,
            payment_link_id=history.payment_link_id,
            new_status=PaymentLink.Status.COMPLETED,
            change_source=PaymentLinkStatusHistory.ChangeSource.API,
        )

        assert not payment_link_status_history_exists(
            history_id=history.pk,
            new_status=PaymentLink.Status.PAUSED,
        )

    def test_exists_returns_false_without_identifying_criteria(self):
        create_history()

        assert not payment_link_status_history_exists()


class TestDateAndTimeSelectors:
    def test_get_changed_between_uses_inclusive_boundaries(self):
        start = timezone.now() - timedelta(hours=2)
        end = timezone.now()
        matching = create_history(
            changed_at=start + timedelta(hours=1)
        )
        create_history(changed_at=start - timedelta(seconds=1))
        create_history(changed_at=end + timedelta(seconds=1))

        assert list(
            get_payment_link_status_history_changed_between(start, end)
        ) == [matching]

    def test_get_changed_between_can_scope_to_payment_link(self):
        payment_link = PaymentLinkFactory()
        start = timezone.now() - timedelta(hours=1)
        end = timezone.now()
        matching = create_history(
            payment_link=payment_link,
            changed_at=start + timedelta(minutes=30),
        )
        create_history(
            changed_at=start + timedelta(minutes=30),
        )

        assert list(
            get_payment_link_status_history_changed_between(
                start,
                end,
                payment_link_id=payment_link.pk,
            )
        ) == [matching]

    def test_get_created_between_uses_inclusive_boundaries(self):
        history = create_history()
        start = history.created_at - timedelta(seconds=1)
        end = history.created_at + timedelta(seconds=1)

        assert list(
            get_payment_link_status_history_created_between(start, end)
        ) == [history]

    def test_get_history_for_date(self):
        target_date = timezone.localdate()
        matching = create_history(
            changed_at=timezone.now(),
        )
        create_history(
            changed_at=timezone.now() - timedelta(days=2),
        )

        assert matching in get_payment_link_status_history_for_date(
            target_date
        )

    def test_get_history_for_date_can_scope_to_payment_link(self):
        payment_link = PaymentLinkFactory()
        matching = create_history(
            payment_link=payment_link,
            changed_at=timezone.now(),
        )
        create_history(changed_at=timezone.now())

        assert list(
            get_payment_link_status_history_for_date(
                timezone.localdate(),
                payment_link_id=payment_link.pk,
            )
        ) == [matching]

    def test_get_history_since_includes_boundary(self):
        boundary = timezone.now()
        matching = create_history(changed_at=boundary)
        create_history(
            changed_at=boundary - timedelta(seconds=1)
        )

        assert list(
            get_payment_link_status_history_since(boundary)
        ) == [matching]

    def test_get_history_before_includes_boundary(self):
        boundary = timezone.now()
        matching = create_history(changed_at=boundary)
        create_history(
            changed_at=boundary + timedelta(seconds=1)
        )

        assert list(
            get_payment_link_status_history_before(boundary)
        ) == [matching]


class TestRecentAndSpecializedSelectors:
    def test_recent_history_returns_newest_first(self):
        older = create_history(
            changed_at=timezone.now() - timedelta(days=2)
        )
        newest = create_history(
            changed_at=timezone.now()
        )
        middle = create_history(
            changed_at=timezone.now() - timedelta(days=1)
        )

        queryset = get_recent_payment_link_status_history()

        assert list(queryset) == [newest, middle, older]

    def test_recent_history_respects_limit(self):
        histories = [
            create_history(
                changed_at=timezone.now() - timedelta(minutes=index)
            )
            for index in range(5)
        ]

        queryset = get_recent_payment_link_status_history(limit=2)

        assert len(queryset) == 2
        assert list(queryset) == list(reversed(histories[-2:]))

    @pytest.mark.parametrize("limit", [0, -1, -10])
    def test_recent_history_returns_empty_for_non_positive_limit(self, limit):
        create_history()

        assert not get_recent_payment_link_status_history(
            limit=limit
        ).exists()

    def test_recent_history_can_scope_to_payment_link(self):
        payment_link = PaymentLinkFactory()
        matching = create_history(payment_link=payment_link)
        create_history()

        assert list(
            get_recent_payment_link_status_history(
                payment_link_id=payment_link.pk
            )
        ) == [matching]

    def test_recent_history_can_scope_to_organization_and_context(self):
        organization_id = uuid4()
        context_id = uuid4()
        link = PaymentLinkFactory(
            organization_id=organization_id,
            context_id=context_id,
        )
        matching = create_history(payment_link=link)
        create_history(organization_id=organization_id, context_id=uuid4())

        assert list(
            get_recent_payment_link_status_history(
                organization_id=organization_id,
                context_id=context_id,
            )
        ) == [matching]

    def test_get_history_with_metadata_excludes_empty_metadata(self):
        populated = create_history(metadata={"source": "webhook"})
        create_history(metadata={})

        assert list(
            get_payment_link_status_history_with_metadata()
        ) == [populated]

    def test_get_history_with_metadata_supports_payment_link_scope(self):
        payment_link = PaymentLinkFactory()
        matching = create_history(
            payment_link=payment_link,
            metadata={"reference": "TX-123"},
        )
        create_history(metadata={"reference": "TX-456"})

        assert list(
            get_payment_link_status_history_with_metadata(
                payment_link_id=payment_link.pk
            )
        ) == [matching]

    def test_get_history_without_actor(self):
        without_actor = create_history(changed_by_id=None)
        create_history(changed_by_id=uuid4())

        assert list(
            get_payment_link_status_history_without_actor()
        ) == [without_actor]

    def test_get_history_for_source(self):
        matching = create_history(
            change_source=PaymentLinkStatusHistory.ChangeSource.ADMIN
        )
        create_history(
            change_source=PaymentLinkStatusHistory.ChangeSource.SYSTEM
        )

        assert list(
            get_payment_link_status_history_for_source(
                PaymentLinkStatusHistory.ChangeSource.ADMIN
            )
        ) == [matching]

    def test_get_history_for_source_can_scope_to_payment_link(self):
        payment_link = PaymentLinkFactory()
        matching = create_history(
            payment_link=payment_link,
            change_source=PaymentLinkStatusHistory.ChangeSource.API,
        )
        create_history(
            change_source=PaymentLinkStatusHistory.ChangeSource.API
        )

        assert list(
            get_payment_link_status_history_for_source(
                PaymentLinkStatusHistory.ChangeSource.API,
                payment_link_id=payment_link.pk,
            )
        ) == [matching]


class TestForUpdateSelector:
    def test_returns_only_history_for_payment_link_and_organization(self):
        organization_id = uuid4()
        payment_link = PaymentLinkFactory(
            organization_id=organization_id
        )
        matching = create_history(payment_link=payment_link)
        create_history()

        with transaction.atomic():
            queryset = get_payment_link_status_history_for_update(
                payment_link_id=payment_link.pk,
                organization_id=organization_id,
            )
            assert list(queryset) == [matching]

    def test_returns_empty_for_wrong_organization(self):
        payment_link = PaymentLinkFactory(organization_id=uuid4())
        create_history(payment_link=payment_link)

        with transaction.atomic():
            queryset = get_payment_link_status_history_for_update(
                payment_link_id=payment_link.pk,
                organization_id=uuid4(),
            )
            assert not queryset.exists()

    def test_orders_locked_records_newest_first(self):
        organization_id = uuid4()
        payment_link = PaymentLinkFactory(
            organization_id=organization_id
        )
        older = create_history(
            payment_link=payment_link,
            changed_at=timezone.now() - timedelta(days=1),
        )
        newer = create_history(
            payment_link=payment_link,
            changed_at=timezone.now(),
        )

        with transaction.atomic():
            queryset = get_payment_link_status_history_for_update(
                payment_link_id=payment_link.pk,
                organization_id=organization_id,
            )
            assert list(queryset) == [newer, older]


class TestSelectorOrderingAndDefaults:
    def test_default_queryset_ordering_is_newest_first(self):
        older = create_history(
            changed_at=timezone.now() - timedelta(days=1)
        )
        newer = create_history(changed_at=timezone.now())

        assert list(get_payment_link_status_histories()) == [
            newer,
            older,
        ]

    def test_default_ordering_uses_primary_key_for_equal_timestamps(self):
        timestamp = timezone.now()
        first = create_history(changed_at=timestamp)
        second = create_history(changed_at=timestamp)

        assert list(get_payment_link_status_histories()) == [
            second,
            first,
        ]

    def test_queryset_returns_payment_link_relation_without_extra_query(self):
        history = create_history()

        with CaptureQueriesContext(connection) as queries:
            result = get_payment_link_status_histories().get(pk=history.pk)
            _ = result.payment_link.name

        assert len(queries) == 1

    def test_queryset_returns_model_instances(self):
        history = create_history()

        result = get_payment_link_status_histories().get(pk=history.pk)

        assert isinstance(result, PaymentLinkStatusHistory)
        assert result.pk == history.pk