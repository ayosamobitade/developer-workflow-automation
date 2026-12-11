from __future__ import annotations

import uuid
from datetime import timedelta

import pytest
from django.core.exceptions import FieldError
from django.db.models import QuerySet
from django.utils import timezone

from core.finance.payment_links.models.core.payment_link_version import (
    PaymentLinkVersion,
)
from core.finance.payment_links.selectors.core.payment_link_version_selector import (
    get_first_payment_link_version,
    get_latest_payment_link_version,
    get_latest_payment_link_version_number,
    get_latest_payment_link_version_or_raise,
    get_payment_link_version,
    get_payment_link_version_by_checksum,
    get_payment_link_version_by_id,
    get_payment_link_version_by_id_or_raise,
    get_payment_link_version_changed_fields,
    get_payment_link_version_count,
    get_payment_link_version_history,
    get_payment_link_version_or_raise,
    get_payment_link_version_queryset,
    get_payment_link_version_queryset_for_export,
    get_payment_link_version_snapshot,
    list_payment_link_versions,
    list_payment_link_versions_by_creator,
    list_payment_link_versions_created_between,
    list_payment_link_versions_for_organization,
    list_payment_link_versions_for_payment_links,
    list_payment_link_versions_with_field_changes,
    payment_link_version_exists,
)
from core.finance.payment_links.tests.factories.payment_link_version_factory import (
    PaymentLinkVersionFactory,
)


pytestmark = pytest.mark.django_db


def create_payment_link():
    """
    Create a persisted payment link using the existing version factory's
    payment-link construction behavior.
    """
    return PaymentLinkVersionFactory.build().payment_link


def create_version(
    *,
    payment_link=None,
    version_number: int = 1,
    snapshot: dict | None = None,
    changed_fields: list[str] | None = None,
    created_by_id=None,
    change_summary: str = "",
    change_reason: str = "",
) -> PaymentLinkVersion:
    if payment_link is None:
        payment_link = create_payment_link()

    if snapshot is None:
        snapshot = {"title": f"Version {version_number}"}

    if changed_fields is None:
        changed_fields = ["title"]

    return PaymentLinkVersionFactory.create(
        payment_link=payment_link,
        version_number=version_number,
        snapshot=snapshot,
        changed_fields=changed_fields,
        created_by_id=created_by_id,
        change_summary=change_summary,
        change_reason=change_reason,
    )


class TestGetPaymentLinkVersionQueryset:
    def test_returns_payment_link_version_queryset(self):
        queryset = get_payment_link_version_queryset()

        assert isinstance(queryset, QuerySet)
        assert queryset.model is PaymentLinkVersion

    def test_selects_related_payment_link(self):
        version = create_version()

        with pytest.django.assert_num_queries(1):
            result = get_payment_link_version_queryset().get(
                pk=version.pk,
            )
            payment_link_name = result.payment_link.name

        assert payment_link_name == version.payment_link.name

    def test_returns_all_versions(self):
        payment_link = create_payment_link()
        create_version(payment_link=payment_link, version_number=1)
        create_version(payment_link=payment_link, version_number=2)

        assert get_payment_link_version_queryset().count() == 2


class TestGetPaymentLinkVersionById:
    def test_returns_existing_version(self):
        version = create_version()

        result = get_payment_link_version_by_id(version.pk)

        assert result == version

    def test_returns_none_for_unknown_id(self):
        result = get_payment_link_version_by_id(999999)

        assert result is None

    def test_returns_none_for_another_payment_link_version(self):
        version = create_version()
        another_payment_link = create_payment_link()

        result = get_payment_link_version_by_id(
            version.pk + 999999,
        )

        assert result is None
        assert another_payment_link.pk != version.payment_link_id

    def test_eagerly_loads_payment_link(self):
        version = create_version()

        with pytest.django.assert_num_queries(1):
            result = get_payment_link_version_by_id(version.pk)
            payment_link_name = result.payment_link.name

        assert payment_link_name == version.payment_link.name


class TestGetPaymentLinkVersionByIdOrRaise:
    def test_returns_existing_version(self):
        version = create_version()

        result = get_payment_link_version_by_id_or_raise(version.pk)

        assert result == version

    def test_raises_does_not_exist_for_unknown_id(self):
        with pytest.raises(PaymentLinkVersion.DoesNotExist):
            get_payment_link_version_by_id_or_raise(999999)


class TestGetPaymentLinkVersion:
    def test_returns_matching_payment_link_version(self):
        payment_link = create_payment_link()
        version = create_version(
            payment_link=payment_link,
            version_number=3,
        )

        result = get_payment_link_version(
            payment_link_id=payment_link.pk,
            version_number=3,
        )

        assert result == version

    def test_returns_none_when_version_number_does_not_match(self):
        payment_link = create_payment_link()
        create_version(
            payment_link=payment_link,
            version_number=1,
        )

        result = get_payment_link_version(
            payment_link_id=payment_link.pk,
            version_number=2,
        )

        assert result is None

    def test_does_not_return_version_from_another_payment_link(self):
        first_payment_link = create_payment_link()
        second_payment_link = create_payment_link()

        first_version = create_version(
            payment_link=first_payment_link,
            version_number=1,
        )
        create_version(
            payment_link=second_payment_link,
            version_number=1,
        )

        result = get_payment_link_version(
            payment_link_id=second_payment_link.pk,
            version_number=1,
        )

        assert result.payment_link_id == second_payment_link.pk
        assert result.pk != first_version.pk


class TestGetPaymentLinkVersionOrRaise:
    def test_returns_matching_version(self):
        payment_link = create_payment_link()
        version = create_version(
            payment_link=payment_link,
            version_number=2,
        )

        result = get_payment_link_version_or_raise(
            payment_link_id=payment_link.pk,
            version_number=2,
        )

        assert result == version

    def test_raises_when_version_does_not_exist(self):
        payment_link = create_payment_link()

        with pytest.raises(PaymentLinkVersion.DoesNotExist):
            get_payment_link_version_or_raise(
                payment_link_id=payment_link.pk,
                version_number=1,
            )


class TestListPaymentLinkVersions:
    def test_returns_versions_for_requested_payment_link(self):
        payment_link = create_payment_link()
        other_payment_link = create_payment_link()

        first = create_version(
            payment_link=payment_link,
            version_number=1,
        )
        second = create_version(
            payment_link=payment_link,
            version_number=2,
        )
        create_version(
            payment_link=other_payment_link,
            version_number=1,
        )

        result = list_payment_link_versions(
            payment_link_id=payment_link.pk,
        )

        assert set(result) == {first, second}

    def test_uses_descending_version_number_ordering(self):
        payment_link = create_payment_link()

        first = create_version(
            payment_link=payment_link,
            version_number=1,
        )
        second = create_version(
            payment_link=payment_link,
            version_number=2,
        )
        third = create_version(
            payment_link=payment_link,
            version_number=3,
        )

        result = list(
            list_payment_link_versions(
                payment_link_id=payment_link.pk,
            )
        )

        assert result == [third, second, first]

    def test_filters_by_creator(self):
        payment_link = create_payment_link()
        creator_id = uuid.uuid4()

        matching = create_version(
            payment_link=payment_link,
            version_number=1,
            created_by_id=creator_id,
        )
        create_version(
            payment_link=payment_link,
            version_number=2,
            created_by_id=uuid.uuid4(),
        )

        result = list_payment_link_versions(
            payment_link_id=payment_link.pk,
            created_by_id=creator_id,
        )

        assert list(result) == [matching]

    def test_filters_by_checksum(self):
        payment_link = create_payment_link()
        matching = create_version(
            payment_link=payment_link,
            version_number=1,
            snapshot={"title": "Matching snapshot"},
        )
        create_version(
            payment_link=payment_link,
            version_number=2,
            snapshot={"title": "Different snapshot"},
        )

        result = list_payment_link_versions(
            payment_link_id=payment_link.pk,
            checksum=matching.checksum,
        )

        assert list(result) == [matching]

    def test_filters_by_minimum_version_number(self):
        payment_link = create_payment_link()
        create_version(payment_link=payment_link, version_number=1)
        second = create_version(
            payment_link=payment_link,
            version_number=2,
        )
        third = create_version(
            payment_link=payment_link,
            version_number=3,
        )

        result = list_payment_link_versions(
            payment_link_id=payment_link.pk,
            version_number_min=2,
        )

        assert set(result) == {second, third}

    def test_filters_by_maximum_version_number(self):
        payment_link = create_payment_link()
        first = create_version(
            payment_link=payment_link,
            version_number=1,
        )
        second = create_version(
            payment_link=payment_link,
            version_number=2,
        )
        create_version(payment_link=payment_link, version_number=3)

        result = list_payment_link_versions(
            payment_link_id=payment_link.pk,
            version_number_max=2,
        )

        assert set(result) == {first, second}

    def test_filters_by_version_number_range(self):
        payment_link = create_payment_link()
        create_version(payment_link=payment_link, version_number=1)
        second = create_version(
            payment_link=payment_link,
            version_number=2,
        )
        third = create_version(
            payment_link=payment_link,
            version_number=3,
        )
        create_version(payment_link=payment_link, version_number=4)

        result = list_payment_link_versions(
            payment_link_id=payment_link.pk,
            version_number_min=2,
            version_number_max=3,
        )

        assert set(result) == {second, third}

    def test_filters_by_creation_datetime_range(self):
        payment_link = create_payment_link()
        first = create_version(
            payment_link=payment_link,
            version_number=1,
        )
        second = create_version(
            payment_link=payment_link,
            version_number=2,
        )
        third = create_version(
            payment_link=payment_link,
            version_number=3,
        )

        base_time = timezone.now()
        PaymentLinkVersion.objects.filter(pk=first.pk).update(
            created_at=base_time - timedelta(days=3),
        )
        PaymentLinkVersion.objects.filter(pk=second.pk).update(
            created_at=base_time - timedelta(days=1),
        )
        PaymentLinkVersion.objects.filter(pk=third.pk).update(
            created_at=base_time + timedelta(days=1),
        )

        result = list_payment_link_versions(
            payment_link_id=payment_link.pk,
            created_after=base_time - timedelta(days=2),
            created_before=base_time,
        )

        assert list(result) == [second]

    def test_filters_by_changed_field(self):
        payment_link = create_payment_link()
        matching = create_version(
            payment_link=payment_link,
            version_number=1,
            changed_fields=["title", "amount"],
        )
        create_version(
            payment_link=payment_link,
            version_number=2,
            changed_fields=["description"],
        )

        result = list_payment_link_versions(
            payment_link_id=payment_link.pk,
            changed_field="amount",
        )

        assert list(result) == [matching]

    def test_search_matches_change_summary(self):
        payment_link = create_payment_link()
        matching = create_version(
            payment_link=payment_link,
            version_number=1,
            change_summary="Updated payment amount",
        )
        create_version(
            payment_link=payment_link,
            version_number=2,
            change_summary="Changed payment description",
        )

        result = list_payment_link_versions(
            payment_link_id=payment_link.pk,
            search="amount",
        )

        assert list(result) == [matching]

    def test_search_matches_change_reason(self):
        payment_link = create_payment_link()
        matching = create_version(
            payment_link=payment_link,
            version_number=1,
            change_reason="The customer requested a price adjustment.",
        )
        create_version(
            payment_link=payment_link,
            version_number=2,
            change_reason="Updated the public description.",
        )

        result = list_payment_link_versions(
            payment_link_id=payment_link.pk,
            search="customer requested",
        )

        assert list(result) == [matching]

    def test_search_matches_summary_or_reason(self):
        payment_link = create_payment_link()
        summary_match = create_version(
            payment_link=payment_link,
            version_number=1,
            change_summary="Updated subscription amount",
        )
        reason_match = create_version(
            payment_link=payment_link,
            version_number=2,
            change_reason="Subscription terms were revised.",
        )

        result = list_payment_link_versions(
            payment_link_id=payment_link.pk,
            search="subscription",
        )

        assert set(result) == {summary_match, reason_match}

    def test_combines_optional_filters(self):
        payment_link = create_payment_link()
        creator_id = uuid.uuid4()

        matching = create_version(
            payment_link=payment_link,
            version_number=2,
            created_by_id=creator_id,
            changed_fields=["amount"],
            change_summary="Updated amount",
        )
        create_version(
            payment_link=payment_link,
            version_number=1,
            created_by_id=creator_id,
            changed_fields=["title"],
            change_summary="Updated title",
        )
        create_version(
            payment_link=payment_link,
            version_number=3,
            created_by_id=uuid.uuid4(),
            changed_fields=["amount"],
            change_summary="Updated amount",
        )

        result = list_payment_link_versions(
            payment_link_id=payment_link.pk,
            created_by_id=creator_id,
            version_number_min=2,
            changed_field="amount",
            search="amount",
        )

        assert list(result) == [matching]

    def test_returns_empty_queryset_when_no_versions_match(self):
        payment_link = create_payment_link()

        result = list_payment_link_versions(
            payment_link_id=payment_link.pk,
            version_number_min=10,
        )

        assert isinstance(result, QuerySet)
        assert not result.exists()


class TestGetLatestPaymentLinkVersion:
    def test_returns_highest_numbered_version(self):
        payment_link = create_payment_link()
        create_version(payment_link=payment_link, version_number=1)
        latest = create_version(
            payment_link=payment_link,
            version_number=3,
        )
        create_version(payment_link=payment_link, version_number=2)

        result = get_latest_payment_link_version(payment_link.pk)

        assert result == latest

    def test_returns_none_when_no_versions_exist(self):
        payment_link = create_payment_link()

        result = get_latest_payment_link_version(payment_link.pk)

        assert result is None

    def test_does_not_return_another_payment_links_version(self):
        payment_link = create_payment_link()
        other_payment_link = create_payment_link()

        create_version(
            payment_link=payment_link,
            version_number=1,
        )
        other_latest = create_version(
            payment_link=other_payment_link,
            version_number=5,
        )

        result = get_latest_payment_link_version(payment_link.pk)

        assert result.payment_link_id == payment_link.pk
        assert result != other_latest


class TestGetLatestPaymentLinkVersionOrRaise:
    def test_returns_latest_version_when_available(self):
        payment_link = create_payment_link()
        create_version(payment_link=payment_link, version_number=1)
        latest = create_version(
            payment_link=payment_link,
            version_number=2,
        )

        result = get_latest_payment_link_version_or_raise(
            payment_link.pk,
        )

        assert result == latest

    def test_raises_does_not_exist_when_no_versions_exist(self):
        payment_link = create_payment_link()

        with pytest.raises(PaymentLinkVersion.DoesNotExist):
            get_latest_payment_link_version_or_raise(
                payment_link.pk,
            )


class TestGetFirstPaymentLinkVersion:
    def test_returns_lowest_numbered_version(self):
        payment_link = create_payment_link()
        create_version(payment_link=payment_link, version_number=3)
        first = create_version(
            payment_link=payment_link,
            version_number=1,
        )
        create_version(payment_link=payment_link, version_number=2)

        result = get_first_payment_link_version(payment_link.pk)

        assert result == first

    def test_returns_none_when_no_versions_exist(self):
        payment_link = create_payment_link()

        assert get_first_payment_link_version(payment_link.pk) is None


class TestGetPaymentLinkVersionByChecksum:
    def test_returns_version_matching_checksum(self):
        version = create_version(
            snapshot={"title": "Unique checksum snapshot"},
        )

        result = get_payment_link_version_by_checksum(
            version.checksum,
        )

        assert result == version

    def test_returns_none_for_unknown_checksum(self):
        result = get_payment_link_version_by_checksum(
            "0" * 64,
        )

        assert result is None

    def test_can_scope_checksum_lookup_to_payment_link(self):
        first_payment_link = create_payment_link()
        second_payment_link = create_payment_link()

        first = create_version(
            payment_link=first_payment_link,
            version_number=1,
            snapshot={"title": "Same snapshot"},
        )
        second = create_version(
            payment_link=second_payment_link,
            version_number=1,
            snapshot={"title": "Same snapshot"},
        )

        result = get_payment_link_version_by_checksum(
            first.checksum,
            payment_link_id=second_payment_link.pk,
        )

        assert result == second
        assert result.payment_link_id != first.payment_link_id


class TestListPaymentLinkVersionsByCreator:
    def test_returns_versions_created_by_creator(self):
        payment_link = create_payment_link()
        creator_id = uuid.uuid4()

        first = create_version(
            payment_link=payment_link,
            version_number=1,
            created_by_id=creator_id,
        )
        second = create_version(
            payment_link=payment_link,
            version_number=2,
            created_by_id=creator_id,
        )
        create_version(
            payment_link=payment_link,
            version_number=3,
            created_by_id=uuid.uuid4(),
        )

        result = list_payment_link_versions_by_creator(
            creator_id,
        )

        assert set(result) == {first, second}

    def test_can_filter_creator_versions_by_payment_link(self):
        first_payment_link = create_payment_link()
        second_payment_link = create_payment_link()
        creator_id = uuid.uuid4()

        first = create_version(
            payment_link=first_payment_link,
            version_number=1,
            created_by_id=creator_id,
        )
        create_version(
            payment_link=second_payment_link,
            version_number=1,
            created_by_id=creator_id,
        )

        result = list_payment_link_versions_by_creator(
            creator_id,
            payment_link_id=first_payment_link.pk,
        )

        assert list(result) == [first]

    def test_orders_results_by_creation_time_descending(self):
        payment_link = create_payment_link()
        creator_id = uuid.uuid4()

        first = create_version(
            payment_link=payment_link,
            version_number=1,
            created_by_id=creator_id,
        )
        second = create_version(
            payment_link=payment_link,
            version_number=2,
            created_by_id=creator_id,
        )

        base_time = timezone.now()
        PaymentLinkVersion.objects.filter(pk=first.pk).update(
            created_at=base_time - timedelta(days=1),
        )
        PaymentLinkVersion.objects.filter(pk=second.pk).update(
            created_at=base_time,
        )

        result = list(
            list_payment_link_versions_by_creator(creator_id)
        )

        assert result == [second, first]


class TestPaymentLinkVersionCount:
    def test_returns_number_of_versions_for_payment_link(self):
        payment_link = create_payment_link()
        create_version(payment_link=payment_link, version_number=1)
        create_version(payment_link=payment_link, version_number=2)
        create_version(payment_link=payment_link, version_number=3)

        assert get_payment_link_version_count(payment_link.pk) == 3

    def test_returns_zero_when_payment_link_has_no_versions(self):
        payment_link = create_payment_link()

        assert get_payment_link_version_count(payment_link.pk) == 0

    def test_count_is_scoped_to_payment_link(self):
        first_payment_link = create_payment_link()
        second_payment_link = create_payment_link()

        create_version(
            payment_link=first_payment_link,
            version_number=1,
        )
        create_version(
            payment_link=second_payment_link,
            version_number=1,
        )
        create_version(
            payment_link=second_payment_link,
            version_number=2,
        )

        assert get_payment_link_version_count(first_payment_link.pk) == 1


class TestGetLatestPaymentLinkVersionNumber:
    def test_returns_highest_version_number(self):
        payment_link = create_payment_link()
        create_version(payment_link=payment_link, version_number=1)
        create_version(payment_link=payment_link, version_number=4)
        create_version(payment_link=payment_link, version_number=2)

        assert get_latest_payment_link_version_number(
            payment_link.pk,
        ) == 4

    def test_returns_zero_when_no_versions_exist(self):
        payment_link = create_payment_link()

        assert get_latest_payment_link_version_number(
            payment_link.pk,
        ) == 0

    def test_does_not_include_other_payment_links(self):
        payment_link = create_payment_link()
        other_payment_link = create_payment_link()

        create_version(
            payment_link=payment_link,
            version_number=2,
        )
        create_version(
            payment_link=other_payment_link,
            version_number=10,
        )

        assert get_latest_payment_link_version_number(
            payment_link.pk,
        ) == 2


class TestPaymentLinkVersionExists:
    def test_returns_true_when_payment_link_has_versions(self):
        payment_link = create_payment_link()
        create_version(payment_link=payment_link, version_number=1)

        assert payment_link_version_exists(
            payment_link_id=payment_link.pk,
        )

    def test_returns_false_when_payment_link_has_no_versions(self):
        payment_link = create_payment_link()

        assert not payment_link_version_exists(
            payment_link_id=payment_link.pk,
        )

    def test_filters_by_version_number(self):
        payment_link = create_payment_link()
        create_version(payment_link=payment_link, version_number=2)

        assert payment_link_version_exists(
            payment_link_id=payment_link.pk,
            version_number=2,
        )
        assert not payment_link_version_exists(
            payment_link_id=payment_link.pk,
            version_number=1,
        )

    def test_filters_by_checksum(self):
        payment_link = create_payment_link()
        version = create_version(
            payment_link=payment_link,
            version_number=1,
        )

        assert payment_link_version_exists(
            payment_link_id=payment_link.pk,
            checksum=version.checksum,
        )
        assert not payment_link_version_exists(
            payment_link_id=payment_link.pk,
            checksum="0" * 64,
        )

    def test_combines_version_number_and_checksum_filters(self):
        payment_link = create_payment_link()
        version = create_version(
            payment_link=payment_link,
            version_number=2,
        )

        assert payment_link_version_exists(
            payment_link_id=payment_link.pk,
            version_number=2,
            checksum=version.checksum,
        )
        assert not payment_link_version_exists(
            payment_link_id=payment_link.pk,
            version_number=1,
            checksum=version.checksum,
        )

    def test_does_not_match_another_payment_links_version(self):
        payment_link = create_payment_link()
        other_payment_link = create_payment_link()
        other_version = create_version(
            payment_link=other_payment_link,
            version_number=1,
        )

        assert not payment_link_version_exists(
            payment_link_id=payment_link.pk,
            checksum=other_version.checksum,
        )


class TestListPaymentLinkVersionsForOrganization:
    def test_returns_versions_for_organization(self):
        organization_id = uuid.uuid4()
        payment_link = create_payment_link()
        payment_link.organization_id = organization_id
        payment_link.save()

        matching = create_version(
            payment_link=payment_link,
            version_number=1,
        )

        other_payment_link = create_payment_link()
        create_version(
            payment_link=other_payment_link,
            version_number=1,
        )

        result = list_payment_link_versions_for_organization(
            organization_id,
        )

        assert list(result) == [matching]

    def test_filters_by_context(self):
        organization_id = uuid.uuid4()
        context_id = uuid.uuid4()

        matching_link = create_payment_link()
        matching_link.organization_id = organization_id
        matching_link.context_id = context_id
        matching_link.save()
        matching = create_version(
            payment_link=matching_link,
            version_number=1,
        )

        other_link = create_payment_link()
        other_link.organization_id = organization_id
        other_link.context_id = uuid.uuid4()
        other_link.save()
        create_version(
            payment_link=other_link,
            version_number=1,
        )

        result = list_payment_link_versions_for_organization(
            organization_id,
            context_id=context_id,
        )

        assert list(result) == [matching]

    def test_filters_by_payment_link(self):
        organization_id = uuid.uuid4()

        first_link = create_payment_link()
        first_link.organization_id = organization_id
        first_link.save()
        first = create_version(
            payment_link=first_link,
            version_number=1,
        )

        second_link = create_payment_link()
        second_link.organization_id = organization_id
        second_link.save()
        create_version(
            payment_link=second_link,
            version_number=1,
        )

        result = list_payment_link_versions_for_organization(
            organization_id,
            payment_link_id=first_link.pk,
        )

        assert list(result) == [first]

    def test_filters_by_creator(self):
        organization_id = uuid.uuid4()
        creator_id = uuid.uuid4()

        payment_link = create_payment_link()
        payment_link.organization_id = organization_id
        payment_link.save()

        matching = create_version(
            payment_link=payment_link,
            version_number=1,
            created_by_id=creator_id,
        )
        create_version(
            payment_link=payment_link,
            version_number=2,
            created_by_id=uuid.uuid4(),
        )

        result = list_payment_link_versions_for_organization(
            organization_id,
            created_by_id=creator_id,
        )

        assert list(result) == [matching]

    def test_eagerly_loads_payment_link(self):
        organization_id = uuid.uuid4()
        payment_link = create_payment_link()
        payment_link.organization_id = organization_id
        payment_link.save()
        create_version(
            payment_link=payment_link,
            version_number=1,
        )

        with pytest.django.assert_num_queries(1):
            result = list(
                list_payment_link_versions_for_organization(
                    organization_id,
                )
            )
            names = [version.payment_link.name for version in result]

        assert names == [payment_link.name]


class TestListPaymentLinkVersionsForPaymentLinks:
    def test_returns_versions_for_supplied_payment_link_ids(self):
        first_link = create_payment_link()
        second_link = create_payment_link()
        third_link = create_payment_link()

        first = create_version(
            payment_link=first_link,
            version_number=1,
        )
        second = create_version(
            payment_link=second_link,
            version_number=1,
        )
        create_version(
            payment_link=third_link,
            version_number=1,
        )

        result = list_payment_link_versions_for_payment_links(
            [first_link.pk, second_link.pk],
        )

        assert set(result) == {first, second}

    def test_returns_empty_queryset_for_empty_id_list(self):
        create_version()

        result = list_payment_link_versions_for_payment_links([])

        assert isinstance(result, QuerySet)
        assert not result.exists()

    def test_returns_empty_queryset_for_unknown_ids(self):
        result = list_payment_link_versions_for_payment_links(
            [uuid.uuid4()],
        )

        assert not result.exists()


class TestGetPaymentLinkVersionHistory:
    def test_returns_complete_history_in_ascending_version_order(self):
        payment_link = create_payment_link()
        second = create_version(
            payment_link=payment_link,
            version_number=2,
        )
        first = create_version(
            payment_link=payment_link,
            version_number=1,
        )
        third = create_version(
            payment_link=payment_link,
            version_number=3,
        )

        result = list(
            get_payment_link_version_history(payment_link.pk)
        )

        assert result == [first, second, third]

    def test_history_is_scoped_to_payment_link(self):
        payment_link = create_payment_link()
        other_payment_link = create_payment_link()

        version = create_version(
            payment_link=payment_link,
            version_number=1,
        )
        create_version(
            payment_link=other_payment_link,
            version_number=1,
        )

        result = list(
            get_payment_link_version_history(payment_link.pk)
        )

        assert result == [version]

    def test_returns_empty_queryset_when_no_history_exists(self):
        payment_link = create_payment_link()

        result = get_payment_link_version_history(payment_link.pk)

        assert isinstance(result, QuerySet)
        assert not result.exists()


class TestGetPaymentLinkVersionSnapshot:
    def test_returns_snapshot_for_requested_version(self):
        payment_link = create_payment_link()
        snapshot = {
            "title": "Updated payment link",
            "amount": "50000.00",
            "settings": {"allow_partial": True},
        }
        create_version(
            payment_link=payment_link,
            version_number=2,
            snapshot=snapshot,
        )

        result = get_payment_link_version_snapshot(
            payment_link_id=payment_link.pk,
            version_number=2,
        )

        assert result == snapshot

    def test_returns_none_for_unknown_version(self):
        payment_link = create_payment_link()

        result = get_payment_link_version_snapshot(
            payment_link_id=payment_link.pk,
            version_number=99,
        )

        assert result is None

    def test_does_not_return_snapshot_from_another_payment_link(self):
        first_link = create_payment_link()
        second_link = create_payment_link()

        create_version(
            payment_link=first_link,
            version_number=1,
            snapshot={"title": "First link"},
        )
        create_version(
            payment_link=second_link,
            version_number=1,
            snapshot={"title": "Second link"},
        )

        result = get_payment_link_version_snapshot(
            payment_link_id=first_link.pk,
            version_number=1,
        )

        assert result == {"title": "First link"}


class TestGetPaymentLinkVersionChangedFields:
    def test_returns_changed_fields_for_requested_version(self):
        payment_link = create_payment_link()
        changed_fields = ["title", "amount", "currency"]
        create_version(
            payment_link=payment_link,
            version_number=2,
            changed_fields=changed_fields,
        )

        result = get_payment_link_version_changed_fields(
            payment_link_id=payment_link.pk,
            version_number=2,
        )

        assert result == changed_fields

    def test_returns_none_for_unknown_version(self):
        payment_link = create_payment_link()

        result = get_payment_link_version_changed_fields(
            payment_link_id=payment_link.pk,
            version_number=10,
        )

        assert result is None

    def test_returns_empty_list_when_version_has_no_changed_fields(self):
        payment_link = create_payment_link()
        create_version(
            payment_link=payment_link,
            version_number=1,
            changed_fields=[],
        )

        result = get_payment_link_version_changed_fields(
            payment_link_id=payment_link.pk,
            version_number=1,
        )

        assert result == []


class TestListPaymentLinkVersionsWithFieldChanges:
    def test_returns_versions_containing_requested_field(self):
        payment_link = create_payment_link()
        matching = create_version(
            payment_link=payment_link,
            version_number=1,
            changed_fields=["title", "amount"],
        )
        create_version(
            payment_link=payment_link,
            version_number=2,
            changed_fields=["description"],
        )

        result = list_payment_link_versions_with_field_changes(
            payment_link.pk,
            ["amount"],
        )

        assert list(result) == [matching]

    def test_requires_all_supplied_fields_to_be_present(self):
        payment_link = create_payment_link()
        matching = create_version(
            payment_link=payment_link,
            version_number=1,
            changed_fields=["title", "amount", "currency"],
        )
        create_version(
            payment_link=payment_link,
            version_number=2,
            changed_fields=["title", "amount"],
        )
        create_version(
            payment_link=payment_link,
            version_number=3,
            changed_fields=["title", "currency"],
        )

        result = list_payment_link_versions_with_field_changes(
            payment_link.pk,
            ["title", "amount", "currency"],
        )

        assert list(result) == [matching]

    def test_returns_empty_queryset_for_empty_field_names(self):
        payment_link = create_payment_link()
        create_version(payment_link=payment_link, version_number=1)

        result = list_payment_link_versions_with_field_changes(
            payment_link.pk,
            [],
        )

        assert isinstance(result, QuerySet)
        assert not result.exists()

    def test_returns_empty_queryset_when_no_fields_match(self):
        payment_link = create_payment_link()
        create_version(
            payment_link=payment_link,
            version_number=1,
            changed_fields=["title"],
        )

        result = list_payment_link_versions_with_field_changes(
            payment_link.pk,
            ["nonexistent_field"],
        )

        assert not result.exists()


class TestListPaymentLinkVersionsCreatedBetween:
    def test_returns_versions_within_inclusive_datetime_range(self):
        payment_link = create_payment_link()
        first = create_version(
            payment_link=payment_link,
            version_number=1,
        )
        second = create_version(
            payment_link=payment_link,
            version_number=2,
        )
        third = create_version(
            payment_link=payment_link,
            version_number=3,
        )

        start = timezone.now()
        end = start + timedelta(days=2)

        PaymentLinkVersion.objects.filter(pk=first.pk).update(
            created_at=start - timedelta(seconds=1),
        )
        PaymentLinkVersion.objects.filter(pk=second.pk).update(
            created_at=start,
        )
        PaymentLinkVersion.objects.filter(pk=third.pk).update(
            created_at=end,
        )

        result = list_payment_link_versions_created_between(
            created_after=start,
            created_before=end,
        )

        assert set(result) == {second, third}

    def test_can_filter_by_payment_link(self):
        first_link = create_payment_link()
        second_link = create_payment_link()

        first = create_version(
            payment_link=first_link,
            version_number=1,
        )
        create_version(
            payment_link=second_link,
            version_number=1,
        )

        start = timezone.now() - timedelta(days=1)
        end = timezone.now() + timedelta(days=1)

        result = list_payment_link_versions_created_between(
            created_after=start,
            created_before=end,
            payment_link_id=first_link.pk,
        )

        assert list(result) == [first]

    def test_can_filter_by_creator(self):
        payment_link = create_payment_link()
        creator_id = uuid.uuid4()

        matching = create_version(
            payment_link=payment_link,
            version_number=1,
            created_by_id=creator_id,
        )
        create_version(
            payment_link=payment_link,
            version_number=2,
            created_by_id=uuid.uuid4(),
        )

        start = timezone.now() - timedelta(days=1)
        end = timezone.now() + timedelta(days=1)

        result = list_payment_link_versions_created_between(
            created_after=start,
            created_before=end,
            created_by_id=creator_id,
        )

        assert list(result) == [matching]

    def test_orders_results_by_creation_time_descending(self):
        payment_link = create_payment_link()
        first = create_version(
            payment_link=payment_link,
            version_number=1,
        )
        second = create_version(
            payment_link=payment_link,
            version_number=2,
        )

        base_time = timezone.now()
        PaymentLinkVersion.objects.filter(pk=first.pk).update(
            created_at=base_time - timedelta(days=1),
        )
        PaymentLinkVersion.objects.filter(pk=second.pk).update(
            created_at=base_time,
        )

        result = list_payment_link_versions_created_between(
            created_after=base_time - timedelta(days=2),
            created_before=base_time + timedelta(days=1),
        )

        assert result == [second, first]


class TestGetPaymentLinkVersionQuerysetForExport:
    def test_returns_queryset(self):
        queryset = get_payment_link_version_queryset_for_export()

        assert isinstance(queryset, QuerySet)
        assert queryset.model is PaymentLinkVersion

    def test_returns_versions_for_requested_payment_link(self):
        payment_link = create_payment_link()
        matching = create_version(
            payment_link=payment_link,
            version_number=1,
        )
        other_link = create_payment_link()
        create_version(
            payment_link=other_link,
            version_number=1,
        )

        queryset = get_payment_link_version_queryset_for_export(
            payment_link_id=payment_link.pk,
        )

        assert list(queryset) == [matching]

    def test_filters_by_organization(self):
        organization_id = uuid.uuid4()
        payment_link = create_payment_link()
        payment_link.organization_id = organization_id
        payment_link.save()

        matching = create_version(
            payment_link=payment_link,
            version_number=1,
        )

        other_link = create_payment_link()
        other_link.organization_id = uuid.uuid4()
        other_link.save()
        create_version(
            payment_link=other_link,
            version_number=1,
        )

        queryset = get_payment_link_version_queryset_for_export(
            organization_id=organization_id,
        )

        assert list(queryset) == [matching]

    def test_orders_by_payment_link_then_version_number(self):
        first_link = create_payment_link()
        second_link = create_payment_link()

        first_link_versions = [
            create_version(
                payment_link=first_link,
                version_number=number,
            )
            for number in (2, 1)
        ]
        second_link_versions = [
            create_version(
                payment_link=second_link,
                version_number=number,
            )
            for number in (2, 1)
        ]

        queryset = get_payment_link_version_queryset_for_export()

        result = list(queryset)

        expected = sorted(
            first_link_versions + second_link_versions,
            key=lambda version: (
                str(version.payment_link_id),
                version.version_number,
            ),
        )

        assert result == expected

    def test_eagerly_loads_payment_link(self):
        version = create_version()

        try:
            with pytest.django.assert_num_queries(1):
                result = list(
                    get_payment_link_version_queryset_for_export(
                        payment_link_id=version.payment_link_id,
                    )
                )
                names = [
                    item.payment_link.name
                    for item in result
                ]
        except FieldError:
            pytest.fail(
                "The export selector references a PaymentLink field "
                "that does not exist in the supplied model."
            )

        assert names == [version.payment_link.name]

    def test_export_queryset_includes_snapshot_and_audit_fields(self):
        version = create_version(
            snapshot={"title": "Export snapshot"},
            changed_fields=["title"],
            change_summary="Updated title",
            change_reason="Requested by account owner",
        )

        try:
            result = list(
                get_payment_link_version_queryset_for_export(
                    payment_link_id=version.payment_link_id,
                )
            )
        except FieldError:
            pytest.fail(
                "The export selector references a PaymentLink field "
                "that does not exist in the supplied model."
            )

        exported_version = result[0]

        assert exported_version.snapshot == {"title": "Export snapshot"}
        assert exported_version.changed_fields == ["title"]
        assert exported_version.change_summary == "Updated title"
        assert exported_version.change_reason == "Requested by account owner"
        assert exported_version.checksum == version.checksum
        assert exported_version.created_by_id == version.created_by_id