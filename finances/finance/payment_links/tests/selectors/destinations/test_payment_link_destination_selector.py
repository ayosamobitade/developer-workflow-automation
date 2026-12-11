PythonRunfrom __future__ import annotations

from datetime import timedelta

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from core.finance.payment_links.models.destinations.payment_link_destination import (
    PaymentLinkDestination,
)
from core.finance.payment_links.selectors.destinations.payment_link_destination_selector import (
    PAYMENT_LINK_DESTINATION_ORDERING_FIELDS,
    PAYMENT_LINK_DESTINATION_SEARCH_FIELDS,
    _valid_target_query,
    get_active_payment_link_destinations,
    get_archived_payment_link_destinations,
    get_default_payment_link_destination,
    get_external_payment_link_destinations,
    get_inactive_payment_link_destinations,
    get_internal_payment_link_destinations,
    get_payment_link_destination_by_id,
    get_payment_link_destination_count,
    get_payment_link_destination_for_update,
    get_payment_link_destination_queryset,
    get_payment_link_destinations,
    get_payment_link_destinations_by_resource,
    get_payment_link_destinations_by_status,
    get_payment_link_destinations_by_type,
    get_payment_link_destinations_created_between,
    get_payment_link_destinations_for_payment_link,
    get_payment_link_destinations_for_payment_links,
    get_payment_link_destinations_for_update,
    get_payment_link_destinations_opening_in_new_tab,
    get_payment_link_destinations_updated_since,
    get_payment_link_destinations_with_invalid_targets,
    get_payment_link_destinations_with_metadata,
    get_payment_link_destinations_with_valid_targets,
    payment_link_destination_exists,
)
from core.finance.payment_links.tests.factories.payment_link_destination_factory import (
    PaymentLinkDestinationFactory,
)
from core.finance.payment_links.tests.factories.payment_link_factory import (
    PaymentLinkFactory,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def payment_link():
    return PaymentLinkFactory()


@pytest.fixture
def destination(payment_link):
    return PaymentLinkDestinationFactory(payment_link=payment_link)


class TestPaymentLinkDestinationSelectorConstants:
    def test_ordering_fields_include_supported_fields(self):
        expected_fields = {
            "created_at",
            "-created_at",
            "updated_at",
            "-updated_at",
            "name",
            "-name",
            "destination_type",
            "-destination_type",
            "status",
            "-status",
            "display_order",
            "-display_order",
        }

        assert PAYMENT_LINK_DESTINATION_ORDERING_FIELDS == expected_fields

    def test_search_fields_include_destination_text_fields(self):
        assert PAYMENT_LINK_DESTINATION_SEARCH_FIELDS == (
            "name",
            "description",
            "url",
            "resource_type",
            "resource_id",
        )

    def test_valid_target_query_returns_a_queryset_expression(self):
        expression = _valid_target_query()

        assert expression is not None


class TestPaymentLinkDestinationBaseQueryset:
    def test_returns_all_destinations(self, destination):
        queryset = get_payment_link_destination_queryset()

        assert queryset.count() == 1
        assert queryset.get() == destination

    def test_selects_related_payment_link(self, destination):
        queryset = get_payment_link_destination_queryset()

        with CaptureQueriesContext(connection) as queries:
            result = queryset.get(pk=destination.pk)
            payment_link_id = result.payment_link.pk

        assert payment_link_id == destination.payment_link_id
        assert len(queries) == 1


class TestGetPaymentLinkDestinations:
    def test_returns_all_destinations_without_filters(
        self,
        payment_link,
    ):
        first = PaymentLinkDestinationFactory(payment_link=payment_link)
        second = PaymentLinkDestinationFactory(payment_link=payment_link)

        results = get_payment_link_destinations()

        assert set(results) == {first, second}

    def test_filters_by_payment_link_id(self, payment_link):
        matching = PaymentLinkDestinationFactory(payment_link=payment_link)
        other_link = PaymentLinkFactory()
        PaymentLinkDestinationFactory(payment_link=other_link)

        results = get_payment_link_destinations(
            payment_link_id=payment_link.pk
        )

        assert list(results) == [matching]

    def test_filters_by_multiple_payment_link_ids(self):
        first_link = PaymentLinkFactory()
        second_link = PaymentLinkFactory()
        third_link = PaymentLinkFactory()

        first = PaymentLinkDestinationFactory(payment_link=first_link)
        second = PaymentLinkDestinationFactory(payment_link=second_link)
        PaymentLinkDestinationFactory(payment_link=third_link)

        results = get_payment_link_destinations(
            payment_link_ids=[first_link.pk, second_link.pk]
        )

        assert set(results) == {first, second}

    def test_empty_payment_link_ids_returns_empty_queryset(self, destination):
        results = get_payment_link_destinations(payment_link_ids=[])

        assert not results.exists()

    @pytest.mark.parametrize(
        "destination_type",
        PaymentLinkDestination.DestinationType.values,
    )
    def test_filters_by_destination_type(
        self,
        payment_link,
        destination_type,
    ):
        matching = PaymentLinkDestinationFactory(
            payment_link=payment_link,
            destination_type=destination_type,
            url="https://example.com/destination",
            resource_type="resource",
            resource_id="resource-123",
        )
        PaymentLinkDestinationFactory(
            payment_link=payment_link,
            destination_type=PaymentLinkDestination.DestinationType.WEBSITE,
            url="https://example.com/other",
        )

        results = get_payment_link_destinations(
            destination_type=destination_type
        )

        assert matching in results

    @pytest.mark.parametrize(
        "status",
        PaymentLinkDestination.Status.values,
    )
    def test_filters_by_status(self, payment_link, status):
        matching = PaymentLinkDestinationFactory(
            payment_link=payment_link,
            status=status,
        )
        PaymentLinkDestinationFactory(
            payment_link=payment_link,
            status=PaymentLinkDestination.Status.ACTIVE,
        )

        results = get_payment_link_destinations(status=status)

        assert matching in results
        assert all(item.status == status for item in results)

    @pytest.mark.parametrize("is_default", [True, False])
    def test_filters_by_default_flag(
        self,
        payment_link,
        is_default,
    ):
        matching = PaymentLinkDestinationFactory(
            payment_link=payment_link,
            is_default=is_default,
        )
        PaymentLinkDestinationFactory(
            payment_link=payment_link,
            is_default=not is_default,
        )

        results = get_payment_link_destinations(is_default=is_default)

        assert matching in results
        assert all(item.is_default is is_default for item in results)

    @pytest.mark.parametrize("open_in_new_tab", [True, False])
    def test_filters_by_open_in_new_tab(
        self,
        payment_link,
        open_in_new_tab,
    ):
        matching = PaymentLinkDestinationFactory(
            payment_link=payment_link,
            open_in_new_tab=open_in_new_tab,
        )
        PaymentLinkDestinationFactory(
            payment_link=payment_link,
            open_in_new_tab=not open_in_new_tab,
        )

        results = get_payment_link_destinations(
            open_in_new_tab=open_in_new_tab
        )

        assert matching in results
        assert all(
            item.open_in_new_tab is open_in_new_tab
            for item in results
        )

    def test_filters_by_resource_type_and_resource_id(self, payment_link):
        matching = PaymentLinkDestinationFactory(
            payment_link=payment_link,
            destination_type=PaymentLinkDestination.DestinationType.PRODUCT,
            url="",
            resource_type="product",
            resource_id="product-123",
        )
        PaymentLinkDestinationFactory(
            payment_link=payment_link,
            destination_type=PaymentLinkDestination.DestinationType.PRODUCT,
            url="",
            resource_type="product",
            resource_id="product-456",
        )

        results = get_payment_link_destinations(
            resource_type="product",
            resource_id="product-123",
        )

        assert list(results) == [matching]

    @pytest.mark.parametrize("has_url", [True, False])
    def test_filters_by_url_presence(self, payment_link, has_url):
        matching = PaymentLinkDestinationFactory(
            payment_link=payment_link,
            url=(
                "https://example.com/destination"
                if has_url
                else ""
            ),
            destination_type=(
                PaymentLinkDestination.DestinationType.WEBSITE
                if has_url
                else PaymentLinkDestination.DestinationType.PRODUCT
            ),
            resource_type="" if has_url else "product",
            resource_id="" if has_url else "product-123",
        )
        PaymentLinkDestinationFactory(
            payment_link=payment_link,
            url=(
                ""
                if has_url
                else "https://example.com/other"
            ),
            destination_type=(
                PaymentLinkDestination.DestinationType.PRODUCT
                if has_url
                else PaymentLinkDestination.DestinationType.WEBSITE
            ),
            resource_type="product" if has_url else "",
            resource_id="product-456" if has_url else "",
        )

        results = get_payment_link_destinations(has_url=has_url)

        assert matching in results
        assert all(bool(item.url) is has_url for item in results)

    @pytest.mark.parametrize("has_internal_resource", [True, False])
    def test_filters_by_internal_resource_presence(
        self,
        payment_link,
        has_internal_resource,
    ):
        matching = PaymentLinkDestinationFactory(
            payment_link=payment_link,
            destination_type=PaymentLinkDestination.DestinationType.PRODUCT,
            url="",
            resource_type="product" if has_internal_resource else "",
            resource_id="product-123" if has_internal_resource else "",
        )
        PaymentLinkDestinationFactory(
            payment_link=payment_link,
            destination_type=PaymentLinkDestination.DestinationType.WEBSITE,
            url="https://example.com/other",
            resource_type="",
            resource_id="",
        )

        results = get_payment_link_destinations(
            has_internal_resource=has_internal_resource
        )

        assert matching in results
        assert all(
            bool(item.resource_type and item.resource_id)
            is has_internal_resource
            for item in results
        )

    @pytest.mark.parametrize("has_valid_target", [True, False])
    def test_filters_by_valid_target(self, payment_link, has_valid_target):
        if has_valid_target:
            matching = PaymentLinkDestinationFactory(
                payment_link=payment_link,
                destination_type=PaymentLinkDestination.DestinationType.WEBSITE,
                url="https://example.com/valid",
                resource_type="",
                resource_id="",
            )
            PaymentLinkDestinationFactory(
                payment_link=payment_link,
                destination_type=PaymentLinkDestination.DestinationType.PRODUCT,
                url="",
                resource_type="product",
                resource_id="product-123",
            )
        else:
            matching = PaymentLinkDestinationFactory(
                payment_link=payment_link,
                destination_type=PaymentLinkDestination.DestinationType.WEBSITE,
                url="",
                resource_type="",
                resource_id="",
            )
            PaymentLinkDestinationFactory(
                payment_link=payment_link,
                destination_type=PaymentLinkDestination.DestinationType.PRODUCT,
                url="",
                resource_type="product",
                resource_id="",
            )

        results = get_payment_link_destinations(
            has_valid_target=has_valid_target
        )

        assert matching in results
        assert all(
            item.has_valid_target is has_valid_target
            for item in results
        )

    @pytest.mark.parametrize("has_metadata", [True, False])
    def test_filters_by_metadata_presence(
        self,
        payment_link,
        has_metadata,
    ):
        matching = PaymentLinkDestinationFactory(
            payment_link=payment_link,
            metadata={"source": "campaign"} if has_metadata else {},
        )
        PaymentLinkDestinationFactory(
            payment_link=payment_link,
            metadata={} if has_metadata else {"source": "campaign"},
        )

        results = get_payment_link_destinations(
            has_metadata=has_metadata
        )

        assert matching in results
        assert all(bool(item.metadata) is has_metadata for item in results)

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("name", "summer campaign"),
            ("description", "summer campaign description"),
            ("url", "https://example.com/summer-campaign"),
            ("resource_type", "summer_campaign"),
            ("resource_id", "summer-campaign-123"),
        ],
    )
    def test_searches_across_configured_fields(
        self,
        payment_link,
        field,
        value,
    ):
        matching_values = {
            "name": "Summer Campaign",
            "description": "Summer Campaign description",
            "url": "https://example.com/summer-campaign",
            "resource_type": "summer_campaign",
            "resource_id": "summer-campaign-123",
        }
        matching_values.update(
            {
                "payment_link": payment_link,
                "destination_type": (
                    PaymentLinkDestination.DestinationType.CUSTOM
                ),
                "resource_type": "resource",
                "resource_id": "resource-123",
                "url": "https://example.com/default",
            }
        )
        matching_values[field] = value

        matching = PaymentLinkDestinationFactory(**matching_values)
        PaymentLinkDestinationFactory(
            payment_link=payment_link,
            name="Unrelated destination",
            description="Unrelated description",
            url="https://example.com/unrelated",
            resource_type="unrelated",
            resource_id="unrelated-123",
        )

        results = get_payment_link_destinations(search="summer campaign")

        assert matching in results

    def test_search_is_case_insensitive(self, payment_link):
        matching = PaymentLinkDestinationFactory(
            payment_link=payment_link,
            name="Summer Campaign",
        )

        results = get_payment_link_destinations(search="SUMMER")

        assert matching in results

    def test_created_datetime_filters(self, payment_link):
        matching = PaymentLinkDestinationFactory(
            payment_link=payment_link
        )
        PaymentLinkDestinationFactory(payment_link=payment_link)

        results = get_payment_link_destinations(
            created_after=matching.created_at,
            created_before=matching.created_at,
        )

        assert matching in results
        assert all(
            matching.created_at <= item.created_at <= matching.created_at
            for item in results
        )

    def test_updated_datetime_filters(self, payment_link):
        matching = PaymentLinkDestinationFactory(
            payment_link=payment_link
        )
        PaymentLinkDestinationFactory(payment_link=payment_link)

        results = get_payment_link_destinations(
            updated_after=matching.updated_at,
            updated_before=matching.updated_at,
        )

        assert matching in results
        assert all(
            matching.updated_at <= item.updated_at <= matching.updated_at
            for item in results
        )

    @pytest.mark.parametrize(
        "ordering",
        sorted(PAYMENT_LINK_DESTINATION_ORDERING_FIELDS),
    )
    def test_accepts_supported_ordering_fields(
        self,
        payment_link,
        ordering,
    ):
        PaymentLinkDestinationFactory(
            payment_link=payment_link,
            name="Alpha",
            display_order=2,
        )
        PaymentLinkDestinationFactory(
            payment_link=payment_link,
            name="Beta",
            display_order=1,
        )

        results = get_payment_link_destinations(ordering=ordering)

        assert results.query.order_by == (ordering,)

    def test_ignores_unsupported_ordering_field(self, payment_link):
        PaymentLinkDestinationFactory(payment_link=payment_link)

        results = get_payment_link_destinations(
            ordering="payment_link__name"
        )

        assert results.query.order_by == ()

    def test_default_ordering_uses_model_meta(self, payment_link):
        PaymentLinkDestinationFactory(payment_link=payment_link)

        results = get_payment_link_destinations()

        assert results.query.order_by == ()


class TestPaymentLinkDestinationLookupSelectors:
    def test_get_by_id_returns_matching_destination(self, destination):
        result = get_payment_link_destination_by_id(destination.pk)

        assert result == destination

    def test_get_by_id_returns_none_for_unknown_id(self):
        result = get_payment_link_destination_by_id(
            "00000000-0000-0000-0000-000000000001"
        )

        assert result is None

    def test_get_by_id_can_be_scoped_to_payment_link(self, destination):
        other_link = PaymentLinkFactory()

        result = get_payment_link_destination_by_id(
            destination.pk,
            payment_link_id=other_link.pk,
        )

        assert result is None

    def test_get_by_id_returns_destination_with_matching_parent(
        self,
        destination,
    ):
        result = get_payment_link_destination_by_id(
            destination.pk,
            payment_link_id=destination.payment_link_id,
        )

        assert result == destination

    def test_get_for_payment_link_returns_only_its_destinations(
        self,
        payment_link,
    ):
        matching = PaymentLinkDestinationFactory(
            payment_link=payment_link
        )
        other_link = PaymentLinkFactory()
        PaymentLinkDestinationFactory(payment_link=other_link)

        results = get_payment_link_destinations_for_payment_link(
            payment_link.pk
        )

        assert list(results) == [matching]

    def test_get_for_payment_link_passes_additional_filters(
        self,
        payment_link,
    ):
        matching = PaymentLinkDestinationFactory(
            payment_link=payment_link,
            status=PaymentLinkDestination.Status.ACTIVE,
        )
        PaymentLinkDestinationFactory(
            payment_link=payment_link,
            status=PaymentLinkDestination.Status.INACTIVE,
        )

        results = get_payment_link_destinations_for_payment_link(
            payment_link.pk,
            status=PaymentLinkDestination.Status.ACTIVE,
        )

        assert list(results) == [matching]

    def test_get_for_multiple_payment_links(self):
        first_link = PaymentLinkFactory()
        second_link = PaymentLinkFactory()
        third_link = PaymentLinkFactory()

        first = PaymentLinkDestinationFactory(payment_link=first_link)
        second = PaymentLinkDestinationFactory(payment_link=second_link)
        PaymentLinkDestinationFactory(payment_link=third_link)

        results = get_payment_link_destinations_for_payment_links(
            [first_link.pk, second_link.pk]
        )

        assert set(results) == {first, second}

    def test_get_for_multiple_payment_links_with_empty_list(self, destination):
        results = get_payment_link_destinations_for_payment_links([])

        assert not results.exists()


class TestPaymentLinkDestinationStatusSelectors:
    @pytest.mark.parametrize(
        ("selector", "status"),
        [
            (
                get_active_payment_link_destinations,
                PaymentLinkDestination.Status.ACTIVE,
            ),
            (
                get_inactive_payment_link_destinations,
                PaymentLinkDestination.Status.INACTIVE,
            ),
            (
                get_archived_payment_link_destinations,
                PaymentLinkDestination.Status.ARCHIVED,
            ),
        ],
    )
    def test_status_selector_returns_only_matching_destinations(
        self,
        payment_link,
        selector,
        status,
    ):
        matching = PaymentLinkDestinationFactory(
            payment_link=payment_link,
            status=status,
        )
        PaymentLinkDestinationFactory(
            payment_link=payment_link,
            status=PaymentLinkDestination.Status.ACTIVE,
            is_default=False,
        )

        results = selector(payment_link_id=payment_link.pk)

        assert matching in results
        assert all(item.status == status for item in results)

    def test_active_selector_can_return_destinations_across_links(
        self,
        payment_link,
    ):
        matching = PaymentLinkDestinationFactory(
            payment_link=payment_link,
            status=PaymentLinkDestination.Status.ACTIVE,
        )
        other_link = PaymentLinkFactory()
        other_matching = PaymentLinkDestinationFactory(
            payment_link=other_link,
            status=PaymentLinkDestination.Status.ACTIVE,
        )
        PaymentLinkDestinationFactory(
            payment_link=other_link,
            status=PaymentLinkDestination.Status.INACTIVE,
        )

        results = get_active_payment_link_destinations()

        assert set(results) == {matching, other_matching}

    def test_get_by_status(self, payment_link):
        matching = PaymentLinkDestinationFactory(
            payment_link=payment_link,
            status=PaymentLinkDestination.Status.ARCHIVED,
        )

        results = get_payment_link_destinations_by_status(
            PaymentLinkDestination.Status.ARCHIVED,
            payment_link_id=payment_link.pk,
        )

        assert list(results) == [matching]


class TestPaymentLinkDestinationDefaultSelector:
    def test_returns_default_destination(self, payment_link):
        default = PaymentLinkDestinationFactory(
            payment_link=payment_link,
            is_default=True,
        )
        PaymentLinkDestinationFactory(
            payment_link=payment_link,
            is_default=False,
        )

        result = get_default_payment_link_destination(payment_link.pk)

        assert result == default

    def test_returns_none_when_no_default_exists(self, payment_link):
        PaymentLinkDestinationFactory(
            payment_link=payment_link,
            is_default=False,
        )

        result = get_default_payment_link_destination(payment_link.pk)

        assert result is None

    def test_active_only_excludes_inactive_default(self, payment_link):
        PaymentLinkDestinationFactory(
            payment_link=payment_link,
            is_default=True,
            status=PaymentLinkDestination.Status.INACTIVE,
        )

        result = get_default_payment_link_destination(
            payment_link.pk,
            active_only=True,
        )

        assert result is None

    def test_active_only_returns_active_default(self, payment_link):
        default = PaymentLinkDestinationFactory(
            payment_link=payment_link,
            is_default=True,
            status=PaymentLinkDestination.Status.ACTIVE,
        )

        result = get_default_payment_link_destination(
            payment_link.pk,
            active_only=True,
        )

        assert result == default


class TestPaymentLinkDestinationTypeSelectors:
    @pytest.mark.parametrize(
        "destination_type",
        PaymentLinkDestination.DestinationType.values,
    )
    def test_get_by_type(self, payment_link, destination_type):
        matching = PaymentLinkDestinationFactory(
            payment_link=payment_link,
            destination_type=destination_type,
            url="https://example.com/destination",
            resource_type="resource",
            resource_id="resource-123",
        )

        results = get_payment_link_destinations_by_type(
            destination_type,
            payment_link_id=payment_link.pk,
        )

        assert matching in results
        assert all(
            item.destination_type == destination_type
            for item in results
        )

    def test_get_by_type_active_only(self, payment_link):
        matching = PaymentLinkDestinationFactory(
            payment_link=payment_link,
            destination_type=PaymentLinkDestination.DestinationType.PRODUCT,
            status=PaymentLinkDestination.Status.ACTIVE,
            url="",
            resource_type="product",
            resource_id="product-123",
        )
        PaymentLinkDestinationFactory(
            payment_link=payment_link,
            destination_type=PaymentLinkDestination.DestinationType.PRODUCT,
            status=PaymentLinkDestination.Status.INACTIVE,
            url="",
            resource_type="product",
            resource_id="product-456",
        )

        results = get_payment_link_destinations_by_type(
            PaymentLinkDestination.DestinationType.PRODUCT,
            payment_link_id=payment_link.pk,
            active_only=True,
        )

        assert list(results) == [matching]


class TestPaymentLinkDestinationTargetSelectors:
    def test_external_selector_returns_destinations_with_urls(
        self,
        payment_link,
    ):
        matching = PaymentLinkDestinationFactory(
            payment_link=payment_link,
            url="https://example.com/external",
        )
        PaymentLinkDestinationFactory(
            payment_link=payment_link,
            destination_type=PaymentLinkDestination.DestinationType.PRODUCT,
            url="",
            resource_type="product",
            resource_id="product-123",
        )

        results = get_external_payment_link_destinations(
            payment_link_id=payment_link.pk
        )

        assert list(results) == [matching]

    def test_external_selector_can_filter_active_only(self, payment_link):
        matching = PaymentLinkDestinationFactory(
            payment_link=payment_link,
            url="https://example.com/active",
            status=PaymentLinkDestination.Status.ACTIVE,
        )
        PaymentLinkDestinationFactory(
            payment_link=payment_link,
            url="https://example.com/inactive",
            status=PaymentLinkDestination.Status.INACTIVE,
        )

        results = get_external_payment_link_destinations(
            payment_link_id=payment_link.pk,
            active_only=True,
        )

        assert list(results) == [matching]

    def test_internal_selector_returns_destinations_with_resources(
        self,
        payment_link,
    ):
        matching = PaymentLinkDestinationFactory(
            payment_link=payment_link,
            destination_type=PaymentLinkDestination.DestinationType.PRODUCT,
            url="",
            resource_type="product",
            resource_id="product-123",
        )
        PaymentLinkDestinationFactory(
            payment_link=payment_link,
            url="https://example.com/external",
            resource_type="",
            resource_id="",
        )

        results = get_internal_payment_link_destinations(
            payment_link_id=payment_link.pk
        )

        assert list(results) == [matching]

    def test_internal_selector_can_filter_active_only(self, payment_link):
        matching = PaymentLinkDestinationFactory(
            payment_link=payment_link,
            destination_type=PaymentLinkDestination.DestinationType.PRODUCT,
            url="",
            resource_type="product",
            resource_id="product-123",
            status=PaymentLinkDestination.Status.ACTIVE,
        )
        PaymentLinkDestinationFactory(
            payment_link=payment_link,
            destination_type=PaymentLinkDestination.DestinationType.PRODUCT,
            url="",
            resource_type="product",
            resource_id="product-456",
            status=PaymentLinkDestination.Status.ARCHIVED,
        )

        results = get_internal_payment_link_destinations(
            payment_link_id=payment_link.pk,
            active_only=True,
        )

        assert list(results) == [matching]

    def test_valid_target_selector_returns_valid_targets(self, payment_link):
        website = PaymentLinkDestinationFactory(
            payment_link=payment_link,
            destination_type=PaymentLinkDestination.DestinationType.WEBSITE,
            url="https://example.com",
            resource_type="",
            resource_id="",
        )
        product = PaymentLinkDestinationFactory(
            payment_link=payment_link,
            destination_type=PaymentLinkDestination.DestinationType.PRODUCT,
            url="",
            resource_type="product",
            resource_id="product-123",
        )
        PaymentLinkDestinationFactory(
            payment_link=payment_link,
            destination_type=PaymentLinkDestination.DestinationType.WEBSITE,
            url="",
            resource_type="",
            resource_id="",
        )

        results = get_payment_link_destinations_with_valid_targets(
            payment_link_id=payment_link.pk
        )

        assert set(results) == {website, product}

    def test_valid_target_selector_can_filter_active_only(self, payment_link):
        matching = PaymentLinkDestinationFactory(
            payment_link=payment_link,
            destination_type=PaymentLinkDestination.DestinationType.WEBSITE,
            url="https://example.com/active",
            status=PaymentLinkDestination.Status.ACTIVE,
        )
        PaymentLinkDestinationFactory(
            payment_link=payment_link,
            destination_type=PaymentLinkDestination.DestinationType.WEBSITE,
            url="https://example.com/inactive",
            status=PaymentLinkDestination.Status.INACTIVE,
        )

        results = get_payment_link_destinations_with_valid_targets(
            payment_link_id=payment_link.pk,
            active_only=True,
        )

        assert list(results) == [matching]

    def test_invalid_target_selector_returns_invalid_targets(
        self,
        payment_link,
    ):
        invalid_website = PaymentLinkDestinationFactory(
            payment_link=payment_link,
            destination_type=PaymentLinkDestination.DestinationType.WEBSITE,
            url="",
            resource_type="",
            resource_id="",
        )
        invalid_product = PaymentLinkDestinationFactory(
            payment_link=payment_link,
            destination_type=PaymentLinkDestination.DestinationType.PRODUCT,
            url="",
            resource_type="",
            resource_id="",
        )
        PaymentLinkDestinationFactory(
            payment_link=payment_link,
            destination_type=PaymentLinkDestination.DestinationType.WEBSITE,
            url="https://example.com/valid",
            resource_type="",
            resource_id="",
        )

        results = get_payment_link_destinations_with_invalid_targets(
            payment_link_id=payment_link.pk
        )

        assert set(results) == {invalid_website, invalid_product}

    def test_custom_destination_with_internal_target_is_valid(
        self,
        payment_link,
    ):
        matching = PaymentLinkDestinationFactory(
            payment_link=payment_link,
            destination_type=PaymentLinkDestination.DestinationType.CUSTOM,
            url="",
            resource_type="custom_resource",
            resource_id="custom-123",
        )

        results = get_payment_link_destinations_with_valid_targets(
            payment_link_id=payment_link.pk
        )

        assert matching in results

    def test_custom_destination_with_external_target_is_valid(
        self,
        payment_link,
    ):
        matching = PaymentLinkDestinationFactory(
            payment_link=payment_link,
            destination_type=PaymentLinkDestination.DestinationType.CUSTOM,
            url="https://example.com/custom",
            resource_type="",
            resource_id="",
        )

        results = get_payment_link_destinations_with_valid_targets(
            payment_link_id=payment_link.pk
        )

        assert matching in results


class TestPaymentLinkDestinationAdditionalSelectors:
    def test_opening_in_new_tab_selector(self, payment_link):
        matching = PaymentLinkDestinationFactory(
            payment_link=payment_link,
            open_in_new_tab=True,
        )
        PaymentLinkDestinationFactory(
            payment_link=payment_link,
            open_in_new_tab=False,
        )

        results = get_payment_link_destinations_opening_in_new_tab(
            payment_link_id=payment_link.pk
        )

        assert list(results) == [matching]

    def test_opening_in_new_tab_selector_active_only(self, payment_link):
        matching = PaymentLinkDestinationFactory(
            payment_link=payment_link,
            open_in_new_tab=True,
            status=PaymentLinkDestination.Status.ACTIVE,
        )
        PaymentLinkDestinationFactory(
            payment_link=payment_link,
            open_in_new_tab=True,
            status=PaymentLinkDestination.Status.INACTIVE,
        )

        results = get_payment_link_destinations_opening_in_new_tab(
            payment_link_id=payment_link.pk,
            active_only=True,
        )

        assert list(results) == [matching]

    def test_with_metadata_selector(self, payment_link):
        matching = PaymentLinkDestinationFactory(
            payment_link=payment_link,
            metadata={"campaign": "summer"},
        )
        PaymentLinkDestinationFactory(
            payment_link=payment_link,
            metadata={},
        )

        results = get_payment_link_destinations_with_metadata(
            payment_link_id=payment_link.pk
        )

        assert list(results) == [matching]

    def test_by_resource_selector(self, payment_link):
        matching = PaymentLinkDestinationFactory(
            payment_link=payment_link,
            destination_type=PaymentLinkDestination.DestinationType.PRODUCT,
            url="",
            resource_type="product",
            resource_id="product-123",
        )
        PaymentLinkDestinationFactory(
            payment_link=payment_link,
            destination_type=PaymentLinkDestination.DestinationType.PRODUCT,
            url="",
            resource_type="product",
            resource_id="product-456",
        )

        results = get_payment_link_destinations_by_resource(
            "product",
            "product-123",
            payment_link_id=payment_link.pk,
        )

        assert list(results) == [matching]

    def test_by_resource_selector_active_only(self, payment_link):
        matching = PaymentLinkDestinationFactory(
            payment_link=payment_link,
            destination_type=PaymentLinkDestination.DestinationType.PRODUCT,
            url="",
            resource_type="product",
            resource_id="product-123",
            status=PaymentLinkDestination.Status.ACTIVE,
        )
        PaymentLinkDestinationFactory(
            payment_link=payment_link,
            destination_type=PaymentLinkDestination.DestinationType.PRODUCT,
            url="",
            resource_type="product",
            resource_id="product-123",
            status=PaymentLinkDestination.Status.INACTIVE,
        )

        results = get_payment_link_destinations_by_resource(
            "product",
            "product-123",
            payment_link_id=payment_link.pk,
            active_only=True,
        )

        assert list(results) == [matching]


class TestPaymentLinkDestinationAggregateSelectors:
    def test_count_without_filters(self, payment_link):
        PaymentLinkDestinationFactory(payment_link=payment_link)
        PaymentLinkDestinationFactory(payment_link=payment_link)

        assert get_payment_link_destination_count() == 2

    def test_count_by_payment_link(self, payment_link):
        PaymentLinkDestinationFactory(payment_link=payment_link)
        PaymentLinkDestinationFactory(payment_link=payment_link)
        PaymentLinkDestinationFactory(payment_link=PaymentLinkFactory())

        assert (
            get_payment_link_destination_count(
                payment_link_id=payment_link.pk
            )
            == 2
        )

    def test_count_by_destination_type(self, payment_link):
        PaymentLinkDestinationFactory(
            payment_link=payment_link,
            destination_type=PaymentLinkDestination.DestinationType.WEBSITE,
        )
        PaymentLinkDestinationFactory(
            payment_link=payment_link,
            destination_type=PaymentLinkDestination.DestinationType.PRODUCT,
            url="",
            resource_type="product",
            resource_id="product-123",
        )

        assert (
            get_payment_link_destination_count(
                destination_type=PaymentLinkDestination.DestinationType.PRODUCT
            )
            == 1
        )

    def test_count_by_status_and_default_flag(self, payment_link):
        PaymentLinkDestinationFactory(
            payment_link=payment_link,
            status=PaymentLinkDestination.Status.ACTIVE,
            is_default=True,
        )
        PaymentLinkDestinationFactory(
            payment_link=payment_link,
            status=PaymentLinkDestination.Status.INACTIVE,
            is_default=False,
        )

        assert (
            get_payment_link_destination_count(
                status=PaymentLinkDestination.Status.ACTIVE,
                is_default=True,
            )
            == 1
        )

    def test_exists_by_destination_id(self, destination):
        assert payment_link_destination_exists(
            destination_id=destination.pk
        )

    def test_exists_by_payment_link_id(self, destination):
        assert payment_link_destination_exists(
            payment_link_id=destination.payment_link_id
        )

    def test_exists_by_resource(self, payment_link):
        destination = PaymentLinkDestinationFactory(
            payment_link=payment_link,
            destination_type=PaymentLinkDestination.DestinationType.PRODUCT,
            url="",
            resource_type="product",
            resource_id="product-123",
        )

        assert payment_link_destination_exists(
            resource_type="product",
            resource_id="product-123",
        )
        assert destination

    def test_exists_by_default_flag(self, payment_link):
        PaymentLinkDestinationFactory(
            payment_link=payment_link,
            is_default=True,
        )

        assert payment_link_destination_exists(is_default=True)

    def test_exists_returns_false_when_no_identifiers_are_supplied(
        self,
        destination,
    ):
        assert payment_link_destination_exists() is False

    def test_exists_returns_false_for_unknown_identifier(self):
        assert payment_link_destination_exists(
            destination_id="00000000-0000-0000-0000-000000000001"
        ) is False


class TestPaymentLinkDestinationDatetimeSelectors:
    def test_created_between_returns_inclusive_range(
        self,
        payment_link,
    ):
        first = PaymentLinkDestinationFactory(
            payment_link=payment_link
        )
        middle = PaymentLinkDestinationFactory(
            payment_link=payment_link
        )
        last = PaymentLinkDestinationFactory(
            payment_link=payment_link
        )

        results = get_payment_link_destinations_created_between(
            first.created_at,
            last.created_at,
            payment_link_id=payment_link.pk,
        )

        assert set(results) == {first, middle, last}

    def test_created_between_respects_payment_link_scope(
        self,
        payment_link,
    ):
        matching = PaymentLinkDestinationFactory(
            payment_link=payment_link
        )
        other = PaymentLinkDestinationFactory(
            payment_link=PaymentLinkFactory()
        )

        results = get_payment_link_destinations_created_between(
            matching.created_at - timedelta(seconds=1),
            other.created_at + timedelta(seconds=1),
            payment_link_id=payment_link.pk,
        )

        assert matching in results
        assert other not in results

    def test_updated_since_returns_matching_destinations(
        self,
        payment_link,
    ):
        matching = PaymentLinkDestinationFactory(
            payment_link=payment_link
        )
        cutoff = matching.updated_at
        older = PaymentLinkDestinationFactory(
            payment_link=payment_link
        )

        PaymentLinkDestination.objects.filter(pk=older.pk).update(
            updated_at=cutoff - timedelta(days=1)
        )

        results = get_payment_link_destinations_updated_since(
            cutoff,
            payment_link_id=payment_link.pk,
        )

        assert matching in results
        assert older not in results

    def test_updated_since_without_payment_link_scope(
        self,
        payment_link,
    ):
        first = PaymentLinkDestinationFactory(
            payment_link=payment_link
        )
        second = PaymentLinkDestinationFactory(
            payment_link=PaymentLinkFactory()
        )

        cutoff = min(first.updated_at, second.updated_at)

        results = get_payment_link_destinations_updated_since(cutoff)

        assert first in results
        assert second in results


class TestPaymentLinkDestinationWriteLockSelectors:
    def test_get_for_update_filters_by_payment_link(self, payment_link):
        matching = PaymentLinkDestinationFactory(
            payment_link=payment_link
        )
        other = PaymentLinkDestinationFactory(
            payment_link=PaymentLinkFactory()
        )

        results = get_payment_link_destinations_for_update(
            payment_link_id=payment_link.pk
        )

        assert list(results) == [matching]
        assert other not in results

    def test_get_for_update_filters_by_destination_ids(
        self,
        payment_link,
    ):
        matching = PaymentLinkDestinationFactory(
            payment_link=payment_link
        )
        excluded = PaymentLinkDestinationFactory(
            payment_link=payment_link
        )

        results = get_payment_link_destinations_for_update(
            payment_link_id=payment_link.pk,
            destination_ids=[matching.pk],
        )

        assert list(results) == [matching]
        assert excluded not in results

    def test_get_for_update_with_empty_ids_returns_empty_queryset(
        self,
        payment_link,
        destination,
    ):
        results = get_payment_link_destinations_for_update(
            payment_link_id=payment_link.pk,
            destination_ids=[],
        )

        assert not results.exists()

    def test_get_one_for_update_returns_matching_destination(
        self,
        destination,
    ):
        result = get_payment_link_destination_for_update(
            destination.pk,
            payment_link_id=destination.payment_link_id,
        )

        assert result == destination

    def test_get_one_for_update_returns_none_for_wrong_parent(
        self,
        destination,
    ):
        other_link = PaymentLinkFactory()

        result = get_payment_link_destination_for_update(
            destination.pk,
            payment_link_id=other_link.pk,
        )

        assert result is None

    def test_get_one_for_update_returns_none_for_unknown_id(
        self,
        payment_link,
    ):
        result = get_payment_link_destination_for_update(
            "00000000-0000-0000-0000-000000000001",
            payment_link_id=payment_link.pk,
        )

        assert result is None