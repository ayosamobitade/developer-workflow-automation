from datetime import timedelta
from uuid import uuid4

import pytest
from django.db import connection, transaction
from django.utils import timezone

from core.finance.payment_links.models.destinations.payment_link_reference import (
    PaymentLinkReference,
)
from core.finance.payment_links.selectors.destinations.payment_link_reference_selector import (
    REFERENCE_ORDERING_FIELDS,
    REFERENCE_SEARCH_FIELDS,
    RESOURCE_REFERENCE_TYPES,
    _normalize_values,
    _valid_target_query,
    get_active_payment_link_references,
    get_archived_payment_link_references,
    get_external_payment_link_references,
    get_first_payment_link_reference,
    get_inactive_payment_link_references,
    get_internal_payment_link_references,
    get_latest_payment_link_reference,
    get_payment_link_reference_by_id,
    get_payment_link_reference_count,
    get_payment_link_reference_counts_by_status,
    get_payment_link_reference_counts_by_type,
    get_payment_link_reference_for_update,
    get_payment_link_reference_queryset,
    get_payment_link_references,
    get_payment_link_references_by_external_reference,
    get_payment_link_references_by_resource,
    get_payment_link_references_by_status,
    get_payment_link_references_by_type,
    get_payment_link_references_created_between,
    get_payment_link_references_for_payment_link,
    get_payment_link_references_for_payment_links,
    get_payment_link_references_for_update,
    get_payment_link_references_updated_between,
    get_payment_link_references_with_metadata,
    get_payment_link_references_with_valid_targets,
    get_payment_link_references_without_valid_targets,
    get_payment_link_reference_counts_by_type,
    get_primary_payment_link_reference,
    get_primary_payment_link_references,
    get_recent_payment_link_references,
    payment_link_has_primary_reference,
    payment_link_has_references,
)
from core.finance.payment_links.tests.factories.payment_link_factory import (
    PaymentLinkFactory,
)
from core.finance.payment_links.tests.factories.payment_link_reference_factory import (
    PaymentLinkReferenceFactory,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def payment_link():
    return PaymentLinkFactory()


@pytest.fixture
def second_payment_link():
    return PaymentLinkFactory()


@pytest.fixture
def reference(payment_link):
    return PaymentLinkReferenceFactory(payment_link=payment_link)


@pytest.fixture
def reference_set(payment_link):
    return [
        PaymentLinkReferenceFactory(
            payment_link=payment_link,
            name="Product reference",
            reference_type=PaymentLinkReference.ReferenceType.PRODUCT,
            reference_code="PRODUCT-001",
            resource_type="product",
            resource_id="product-001",
            status=PaymentLinkReference.Status.ACTIVE,
            display_order=1,
        ),
        PaymentLinkReferenceFactory(
            payment_link=payment_link,
            name="Course reference",
            reference_type=PaymentLinkReference.ReferenceType.COURSE,
            reference_code="COURSE-001",
            resource_type="course",
            resource_id="course-001",
            status=PaymentLinkReference.Status.INACTIVE,
            display_order=2,
        ),
        PaymentLinkReferenceFactory(
            payment_link=payment_link,
            name="External reference",
            reference_type=PaymentLinkReference.ReferenceType.EXTERNAL,
            reference_code="EXTERNAL-001",
            external_reference="external-system-001",
            status=PaymentLinkReference.Status.ARCHIVED,
            display_order=3,
        ),
        PaymentLinkReferenceFactory(
            payment_link=payment_link,
            name="General reference",
            reference_type=PaymentLinkReference.ReferenceType.GENERAL,
            reference_code="GENERAL-001",
            status=PaymentLinkReference.Status.ACTIVE,
            display_order=4,
        ),
    ]


class TestSelectorConstants:
    def test_ordering_fields_are_whitelisted(self):
        assert REFERENCE_ORDERING_FIELDS == {
            "name",
            "reference_type",
            "reference_code",
            "status",
            "is_primary",
            "display_order",
            "created_at",
            "updated_at",
        }

    def test_search_fields_cover_reference_identifiers_and_description(self):
        assert REFERENCE_SEARCH_FIELDS == (
            "name",
            "reference_code",
            "resource_type",
            "resource_id",
            "external_reference",
            "description",
        )

    def test_resource_reference_types_match_model_requirements(self):
        assert RESOURCE_REFERENCE_TYPES == {
            PaymentLinkReference.ReferenceType.PRODUCT,
            PaymentLinkReference.ReferenceType.COURSE,
            PaymentLinkReference.ReferenceType.EXAMINATION,
            PaymentLinkReference.ReferenceType.ENROLLMENT,
            PaymentLinkReference.ReferenceType.INVOICE,
            PaymentLinkReference.ReferenceType.DOCUMENT,
        }


class TestNormalizeValues:
    @pytest.mark.parametrize(
        ("value", "expected"),
        [
            (None, []),
            ("active", ["active"]),
            (b"active", [b"active"]),
            (uuid4(), None),
            (["active", "inactive"], ["active", "inactive"]),
            (("active", "inactive"), ["active", "inactive"]),
            ({"active", "inactive"}, None),
            (42, [42]),
        ],
    )
    def test_normalizes_supported_values(self, value, expected):
        result = _normalize_values(value)

        if expected is None:
            assert len(result) == 1
            assert result[0] == value
        else:
            assert result == expected


class TestValidTargetQuery:
    def test_returns_q_expression(self):
        assert isinstance(_valid_target_query(), type(PaymentLinkReference.objects.none().query.where))

    def test_matches_external_references_with_external_identifier(self, payment_link):
        valid = PaymentLinkReferenceFactory.create(
            payment_link=payment_link,
            reference_type=PaymentLinkReference.ReferenceType.EXTERNAL,
            external_reference="external-identifier",
        )
        invalid = PaymentLinkReferenceFactory.create(
            payment_link=payment_link,
            reference_type=PaymentLinkReference.ReferenceType.EXTERNAL,
            external_reference="",
        )

        matches = PaymentLinkReference.objects.filter(
            _valid_target_query()
        )

        assert valid in matches
        assert invalid not in matches

    @pytest.mark.parametrize(
        "reference_type",
        [
            PaymentLinkReference.ReferenceType.PRODUCT,
            PaymentLinkReference.ReferenceType.COURSE,
            PaymentLinkReference.ReferenceType.EXAMINATION,
            PaymentLinkReference.ReferenceType.ENROLLMENT,
            PaymentLinkReference.ReferenceType.INVOICE,
            PaymentLinkReference.ReferenceType.DOCUMENT,
        ],
    )
    def test_resource_reference_types_require_complete_internal_target(
        self,
        payment_link,
        reference_type,
    ):
        valid = PaymentLinkReferenceFactory.create(
            payment_link=payment_link,
            reference_type=reference_type,
            resource_type="resource",
            resource_id=f"{reference_type}-123",
        )
        invalid = PaymentLinkReferenceFactory.create(
            payment_link=payment_link,
            reference_type=reference_type,
            resource_type="",
            resource_id="",
        )

        matches = PaymentLinkReference.objects.filter(
            _valid_target_query()
        )

        assert valid in matches
        assert invalid not in matches

    def test_general_reference_with_reference_code_is_valid(self, payment_link):
        reference = PaymentLinkReferenceFactory.create(
            payment_link=payment_link,
            reference_type=PaymentLinkReference.ReferenceType.GENERAL,
            reference_code="GENERAL-VALID",
        )

        assert PaymentLinkReference.objects.filter(
            _valid_target_query(),
            pk=reference.pk,
        ).exists()

    def test_custom_reference_with_external_identifier_is_valid(self, payment_link):
        reference = PaymentLinkReferenceFactory.create(
            payment_link=payment_link,
            reference_type=PaymentLinkReference.ReferenceType.CUSTOM,
            external_reference="custom-external-123",
        )

        assert PaymentLinkReference.objects.filter(
            _valid_target_query(),
            pk=reference.pk,
        ).exists()


class TestPaymentLinkReferenceQueryset:
    def test_returns_all_references(self, reference):
        queryset = get_payment_link_reference_queryset()

        assert reference in queryset

    def test_selects_related_payment_link(self, reference):
        queryset = get_payment_link_reference_queryset()

        assert "payment_link" in queryset.query.select_related

    def test_accepts_custom_queryset(self, reference):
        custom_queryset = PaymentLinkReference.objects.filter(
            pk=reference.pk
        )

        queryset = get_payment_link_reference_queryset(custom_queryset)

        assert queryset.count() == 1
        assert queryset.first().pk == reference.pk

    def test_supports_for_update(self, reference):
        with transaction.atomic():
            queryset = get_payment_link_reference_queryset(
                for_update=True
            )
            result = queryset.get(pk=reference.pk)

        assert result.pk == reference.pk

    def test_eager_loading_avoids_additional_payment_link_query(self, reference):
        queryset = get_payment_link_reference_queryset().filter(
            pk=reference.pk
        )

        with pytest.raises(AssertionError) if connection.vendor == "never" else _no_extra_queries():
            result = list(queryset)
            assert result[0].payment_link.pk == reference.payment_link_id


class _no_extra_queries:
    def __enter__(self):
        from django.test.utils import CaptureQueriesContext

        self.context = CaptureQueriesContext(connection)
        self.context.__enter__()
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.context.__exit__(exc_type, exc_value, traceback)

        if exc_type is not None:
            return False

        assert len(self.context) == 1
        return False


class TestGetPaymentLinkReferences:
    def test_returns_all_references(self, reference_set):
        results = get_payment_link_references()

        assert set(results) >= set(reference_set)

    def test_filters_by_payment_link_id(self, payment_link, second_payment_link):
        first_reference = PaymentLinkReferenceFactory(
            payment_link=payment_link
        )
        PaymentLinkReferenceFactory(payment_link=second_payment_link)

        results = get_payment_link_references(
            payment_link_id=payment_link.pk
        )

        assert list(results) == [first_reference]

    def test_filters_by_multiple_payment_link_ids(
        self,
        payment_link,
        second_payment_link,
    ):
        first_reference = PaymentLinkReferenceFactory(
            payment_link=payment_link
        )
        second_reference = PaymentLinkReferenceFactory(
            payment_link=second_payment_link
        )
        PaymentLinkReferenceFactory()

        results = get_payment_link_references(
            payment_link_ids=[payment_link.pk, second_payment_link.pk]
        )

        assert set(results) == {first_reference, second_reference}

    def test_filters_by_ids(self, reference_set):
        expected = reference_set[:2]

        results = get_payment_link_references(
            ids=[item.pk for item in expected]
        )

        assert set(results) == set(expected)

    def test_filters_by_single_reference_type(self, reference_set):
        results = get_payment_link_references(
            reference_type=PaymentLinkReference.ReferenceType.PRODUCT
        )

        assert list(results) == [reference_set[0]]

    def test_filters_by_multiple_reference_types(self, reference_set):
        results = get_payment_link_references(
            reference_types=[
                PaymentLinkReference.ReferenceType.PRODUCT,
                PaymentLinkReference.ReferenceType.COURSE,
            ]
        )

        assert set(results) == set(reference_set[:2])

    def test_filters_by_reference_code(self, reference):
        results = get_payment_link_references(
            reference_code=reference.reference_code
        )

        assert list(results) == [reference]

    def test_filters_by_case_insensitive_reference_code(self, reference):
        reference.reference_code = "Mixed-Case-Reference"
        reference.save(update_fields=["reference_code"])

        results = get_payment_link_references(
            reference_code__iexact="mixed-case-reference"
        )

        assert reference in results

    def test_filters_by_status(self, reference_set):
        results = get_payment_link_references(
            status=PaymentLinkReference.Status.INACTIVE
        )

        assert list(results) == [reference_set[1]]

    def test_filters_by_multiple_statuses(self, reference_set):
        results = get_payment_link_references(
            statuses=[
                PaymentLinkReference.Status.ACTIVE,
                PaymentLinkReference.Status.ARCHIVED,
            ]
        )

        assert set(results) == {
            reference_set[0],
            reference_set[2],
            reference_set[3],
        }

    @pytest.mark.parametrize("is_primary", [True, False])
    def test_filters_by_primary_flag(self, payment_link, is_primary):
        reference = PaymentLinkReferenceFactory(
            payment_link=payment_link,
            is_primary=is_primary,
        )

        results = get_payment_link_references(is_primary=is_primary)

        assert reference in results
        assert all(item.is_primary is is_primary for item in results)

    def test_filters_by_resource_type(self, reference_set):
        results = get_payment_link_references(
            resource_type="product"
        )

        assert list(results) == [reference_set[0]]

    def test_filters_by_resource_id(self, reference_set):
        results = get_payment_link_references(
            resource_id="course-001"
        )

        assert list(results) == [reference_set[1]]

    def test_filters_by_external_reference(self, reference_set):
        results = get_payment_link_references(
            external_reference="external-system-001"
        )

        assert list(results) == [reference_set[2]]

    def test_filters_for_references_with_resource(self, reference_set):
        results = get_payment_link_references(has_resource=True)

        assert set(results) == set(reference_set[:2])

    def test_filters_for_references_without_complete_resource(self, reference_set):
        results = get_payment_link_references(has_resource=False)

        assert set(results) == {reference_set[2], reference_set[3]}

    def test_filters_for_references_with_external_reference(self, reference_set):
        results = get_payment_link_references(
            has_external_reference=True
        )

        assert list(results) == [reference_set[2]]

    def test_filters_for_references_without_external_reference(self, reference_set):
        results = get_payment_link_references(
            has_external_reference=False
        )

        assert set(results) == {
            reference_set[0],
            reference_set[1],
            reference_set[3],
        }

    def test_filters_for_valid_targets(self, reference_set):
        results = get_payment_link_references(
            has_valid_target=True
        )

        assert set(results) == set(reference_set)

    def test_filters_for_invalid_targets(self, payment_link):
        invalid_external = PaymentLinkReferenceFactory(
            payment_link=payment_link,
            reference_type=PaymentLinkReference.ReferenceType.EXTERNAL,
            external_reference="",
        )
        invalid_product = PaymentLinkReferenceFactory(
            payment_link=payment_link,
            reference_type=PaymentLinkReference.ReferenceType.PRODUCT,
            resource_type="",
            resource_id="",
        )

        results = get_payment_link_references(
            has_valid_target=False
        )

        assert set(results) == {invalid_external, invalid_product}

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("name", "Unique Search Name"),
            ("reference_code", "SEARCH-CODE-001"),
            ("resource_type", "search-resource-type"),
            ("resource_id", "search-resource-id"),
            ("external_reference", "search-external-id"),
            ("description", "distinctive searchable description"),
        ],
    )
    def test_search_matches_each_searchable_field(
        self,
        payment_link,
        field,
        value,
    ):
        reference = PaymentLinkReferenceFactory(
            payment_link=payment_link,
            **{field: value},
        )

        results = get_payment_link_references(
            search=value.split()[-1]
        )

        assert reference in results

    def test_search_is_case_insensitive(self, payment_link):
        reference = PaymentLinkReferenceFactory(
            payment_link=payment_link,
            name="DistinctiveSearchName",
        )

        assert reference in get_payment_link_references(
            search="distinctivesearchname"
        )

    def test_filters_by_metadata(self, payment_link):
        matching = PaymentLinkReferenceFactory(
            payment_link=payment_link,
            metadata={"source": "checkout", "verified": True},
        )
        PaymentLinkReferenceFactory(
            payment_link=payment_link,
            metadata={"source": "manual"},
        )

        results = get_payment_link_references(
            metadata={"source": "checkout"}
        )

        assert list(results) == [matching]

    def test_filters_by_created_datetime_range(self, payment_link):
        reference = PaymentLinkReferenceFactory(
            payment_link=payment_link
        )
        now = timezone.now()
        PaymentLinkReference.objects.filter(pk=reference.pk).update(
            created_at=now
        )

        results = get_payment_link_references(
            created_from=now - timedelta(seconds=1),
            created_to=now + timedelta(seconds=1),
        )

        assert reference in results

    def test_filters_by_updated_datetime_range(self, payment_link):
        reference = PaymentLinkReferenceFactory(
            payment_link=payment_link
        )
        now = timezone.now()
        PaymentLinkReference.objects.filter(pk=reference.pk).update(
            updated_at=now
        )

        results = get_payment_link_references(
            updated_from=now - timedelta(seconds=1),
            updated_to=now + timedelta(seconds=1),
        )

        assert reference in results

    def test_applies_single_field_ordering(self, payment_link):
        second = PaymentLinkReferenceFactory(
            payment_link=payment_link,
            name="B Reference",
            display_order=2,
        )
        first = PaymentLinkReferenceFactory(
            payment_link=payment_link,
            name="A Reference",
            display_order=1,
        )

        results = get_payment_link_references(
            payment_link_id=payment_link.pk,
            ordering="name",
        )

        assert list(results) == [first, second]

    def test_applies_multiple_ordering_fields(self, payment_link):
        first = PaymentLinkReferenceFactory(
            payment_link=payment_link,
            status=PaymentLinkReference.Status.ACTIVE,
            display_order=2,
        )
        second = PaymentLinkReferenceFactory(
            payment_link=payment_link,
            status=PaymentLinkReference.Status.ACTIVE,
            display_order=1,
        )
        third = PaymentLinkReferenceFactory(
            payment_link=payment_link,
            status=PaymentLinkReference.Status.INACTIVE,
            display_order=1,
        )

        results = get_payment_link_references(
            payment_link_id=payment_link.pk,
            ordering=["status", "display_order"],
        )

        assert list(results) == [second, first, third]

    def test_ignores_unapproved_ordering_fields(self, reference):
        results = get_payment_link_references(
            ids=[reference.pk],
            ordering="payment_link__name",
        )

        assert list(results) == [reference]

    def test_accepts_custom_queryset(self, reference):
        custom_queryset = PaymentLinkReference.objects.filter(
            pk=reference.pk
        )

        results = get_payment_link_references(
            queryset=custom_queryset
        )

        assert list(results) == [reference]

    def test_combines_multiple_filters(self, reference_set, payment_link):
        results = get_payment_link_references(
            payment_link_id=payment_link.pk,
            reference_type=PaymentLinkReference.ReferenceType.PRODUCT,
            status=PaymentLinkReference.Status.ACTIVE,
            has_resource=True,
        )

        assert list(results) == [reference_set[0]]

    def test_empty_iterable_filters_do_not_restrict_results(self, reference_set):
        results = get_payment_link_references(
            ids=[],
            payment_link_ids=[],
            reference_types=[],
            statuses=[],
        )

        assert set(results) >= set(reference_set)


class TestIndividualReferenceSelectors:
    def test_get_by_id_returns_matching_reference(self, reference):
        result = get_payment_link_reference_by_id(reference.pk)

        assert result == reference

    def test_get_by_id_returns_none_for_missing_reference(self):
        assert get_payment_link_reference_by_id(uuid4()) is None

    def test_get_by_id_accepts_custom_queryset(self, reference):
        queryset = PaymentLinkReference.objects.filter(pk=reference.pk)

        assert get_payment_link_reference_by_id(
            reference.pk,
            queryset=queryset,
        ) == reference

    def test_get_primary_reference_returns_primary(self, payment_link):
        primary = PaymentLinkReferenceFactory(
            payment_link=payment_link,
            is_primary=True,
        )
        PaymentLinkReferenceFactory(
            payment_link=payment_link,
            is_primary=False,
        )

        assert get_primary_payment_link_reference(
            payment_link.pk
        ) == primary

    def test_get_primary_reference_returns_none_when_missing(self, payment_link):
        PaymentLinkReferenceFactory(payment_link=payment_link)

        assert get_primary_payment_link_reference(
            payment_link.pk
        ) is None

    def test_get_latest_reference_returns_most_recent(self, payment_link):
        older = PaymentLinkReferenceFactory(payment_link=payment_link)
        newer = PaymentLinkReferenceFactory(payment_link=payment_link)

        earlier_time = timezone.now() - timedelta(days=1)
        later_time = timezone.now()

        PaymentLinkReference.objects.filter(pk=older.pk).update(
            created_at=earlier_time
        )
        PaymentLinkReference.objects.filter(pk=newer.pk).update(
            created_at=later_time
        )

        assert get_latest_payment_link_reference(
            payment_link.pk
        ) == newer

    def test_get_first_reference_uses_model_default_ordering(self, payment_link):
        later = PaymentLinkReferenceFactory(
            payment_link=payment_link,
            display_order=2,
        )
        earlier = PaymentLinkReferenceFactory(
            payment_link=payment_link,
            display_order=1,
        )

        assert get_first_payment_link_reference(
            payment_link.pk
        ) == earlier

    def test_get_recent_references_respects_limit(self, payment_link):
        references = [
            PaymentLinkReferenceFactory(
                payment_link=payment_link,
                display_order=index,
            )
            for index in range(5)
        ]

        results = get_recent_payment_link_references(
            payment_link_id=payment_link.pk,
            limit=3,
        )

        assert len(results) == 3
        assert set(results).issubset(set(references))

    @pytest.mark.parametrize("limit", [0, -1, -10])
    def test_get_recent_references_returns_empty_for_nonpositive_limit(
        self,
        payment_link,
        limit,
    ):
        PaymentLinkReferenceFactory(payment_link=payment_link)

        assert list(
            get_recent_payment_link_references(
                payment_link_id=payment_link.pk,
                limit=limit,
            )
        ) == []


class TestPaymentLinkScopedSelectors:
    def test_get_references_for_payment_link(self, payment_link, second_payment_link):
        expected = PaymentLinkReferenceFactory(
            payment_link=payment_link
        )
        PaymentLinkReferenceFactory(payment_link=second_payment_link)

        results = get_payment_link_references_for_payment_link(
            payment_link.pk
        )

        assert list(results) == [expected]

    def test_get_references_for_payment_link_applies_filters(self, payment_link):
        active = PaymentLinkReferenceFactory(
            payment_link=payment_link,
            status=PaymentLinkReference.Status.ACTIVE,
            reference_type=PaymentLinkReference.ReferenceType.PRODUCT,
            resource_type="product",
            resource_id="product-123",
        )
        PaymentLinkReferenceFactory(
            payment_link=payment_link,
            status=PaymentLinkReference.Status.INACTIVE,
        )

        results = get_payment_link_references_for_payment_link(
            payment_link.pk,
            status=PaymentLinkReference.Status.ACTIVE,
            reference_type=PaymentLinkReference.ReferenceType.PRODUCT,
        )

        assert list(results) == [active]

    def test_get_references_for_multiple_payment_links(
        self,
        payment_link,
        second_payment_link,
    ):
        first = PaymentLinkReferenceFactory(payment_link=payment_link)
        second = PaymentLinkReferenceFactory(
            payment_link=second_payment_link
        )
        PaymentLinkReferenceFactory()

        results = get_payment_link_references_for_payment_links(
            [payment_link.pk, second_payment_link.pk]
        )

        assert set(results) == {first, second}

    def test_get_references_for_multiple_payment_links_accepts_string_id(
        self,
        payment_link,
    ):
        reference = PaymentLinkReferenceFactory(
            payment_link=payment_link
        )

        results = get_payment_link_references_for_payment_links(
            str(payment_link.pk)
        )

        assert list(results) == [reference]


class TestStatusSelectors:
    def test_get_active_references(self, reference_set):
        results = get_active_payment_link_references()

        assert set(results) == {reference_set[0], reference_set[3]}

    def test_get_active_references_can_be_scoped(self, reference_set, payment_link):
        results = get_active_payment_link_references(
            payment_link_id=payment_link.pk
        )

        assert set(results) == {reference_set[0], reference_set[3]}

    def test_get_inactive_references(self, reference_set):
        assert list(get_inactive_payment_link_references()) == [
            reference_set[1]
        ]

    def test_get_archived_references(self, reference_set):
        assert list(get_archived_payment_link_references()) == [
            reference_set[2]
        ]

    def test_get_references_by_type(self, reference_set):
        results = get_payment_link_references_by_type(
            PaymentLinkReference.ReferenceType.COURSE
        )

        assert list(results) == [reference_set[1]]

    def test_get_references_by_type_can_filter_status(self, reference_set):
        results = get_payment_link_references_by_type(
            PaymentLinkReference.ReferenceType.PRODUCT,
            status=PaymentLinkReference.Status.ACTIVE,
        )

        assert list(results) == [reference_set[0]]

    def test_get_references_by_status(self, reference_set):
        results = get_payment_link_references_by_status(
            PaymentLinkReference.Status.ARCHIVED
        )

        assert list(results) == [reference_set[2]]


class TestTargetSelectors:
    def test_get_internal_references(self, reference_set):
        results = get_internal_payment_link_references()

        assert set(results) == set(reference_set[:2])

    def test_get_internal_references_can_filter_resource_type(
        self,
        reference_set,
    ):
        results = get_internal_payment_link_references(
            resource_type="course"
        )

        assert list(results) == [reference_set[1]]

    def test_get_external_references(self, reference_set):
        results = get_external_payment_link_references()

        assert list(results) == [reference_set[2]]

    def test_get_external_references_can_filter_identifier(
        self,
        reference_set,
    ):
        results = get_external_payment_link_references(
            external_reference="external-system-001"
        )

        assert list(results) == [reference_set[2]]

    def test_get_references_with_valid_targets(self, reference_set):
        results = get_payment_link_references_with_valid_targets()

        assert set(results) == set(reference_set)

    def test_get_references_without_valid_targets(self, payment_link):
        invalid = PaymentLinkReferenceFactory(
            payment_link=payment_link,
            reference_type=PaymentLinkReference.ReferenceType.EXTERNAL,
            external_reference="",
        )

        results = get_payment_link_references_without_valid_targets()

        assert list(results) == [invalid]

    def test_get_references_by_resource(self, reference_set):
        results = get_payment_link_references_by_resource(
            "product",
            "product-001",
        )

        assert list(results) == [reference_set[0]]

    def test_get_references_by_resource_can_filter_status(self, reference_set):
        results = get_payment_link_references_by_resource(
            "product",
            "product-001",
            status=PaymentLinkReference.Status.ACTIVE,
        )

        assert list(results) == [reference_set[0]]

    def test_get_references_by_external_reference(self, reference_set):
        results = get_payment_link_references_by_external_reference(
            "external-system-001"
        )

        assert list(results) == [reference_set[2]]

    def test_get_references_by_external_reference_can_filter_status(
        self,
        reference_set,
    ):
        results = get_payment_link_references_by_external_reference(
            "external-system-001",
            status=PaymentLinkReference.Status.ARCHIVED,
        )

        assert list(results) == [reference_set[2]]


class TestMetadataAndPrimarySelectors:
    def test_get_references_with_metadata(self, payment_link):
        populated = PaymentLinkReferenceFactory(
            payment_link=payment_link,
            metadata={"source": "checkout"},
        )
        PaymentLinkReferenceFactory(
            payment_link=payment_link,
            metadata={},
        )

        results = get_payment_link_references_with_metadata()

        assert list(results) == [populated]

    def test_get_references_with_metadata_can_be_scoped(
        self,
        payment_link,
        second_payment_link,
    ):
        expected = PaymentLinkReferenceFactory(
            payment_link=payment_link,
            metadata={"source": "checkout"},
        )
        PaymentLinkReferenceFactory(
            payment_link=second_payment_link,
            metadata={"source": "manual"},
        )

        results = get_payment_link_references_with_metadata(
            payment_link_id=payment_link.pk
        )

        assert list(results) == [expected]

    def test_get_primary_references(self, payment_link, second_payment_link):
        first = PaymentLinkReferenceFactory(
            payment_link=payment_link,
            is_primary=True,
        )
        second = PaymentLinkReferenceFactory(
            payment_link=second_payment_link,
            is_primary=True,
        )
        PaymentLinkReferenceFactory(is_primary=False)

        results = get_primary_payment_link_references()

        assert set(results) == {first, second}

    def test_get_primary_references_can_filter_payment_links(
        self,
        payment_link,
        second_payment_link,
    ):
        expected = PaymentLinkReferenceFactory(
            payment_link=payment_link,
            is_primary=True,
        )
        PaymentLinkReferenceFactory(
            payment_link=second_payment_link,
            is_primary=True,
        )

        results = get_primary_payment_link_references(
            payment_link_ids=[payment_link.pk]
        )

        assert list(results) == [expected]

    def test_payment_link_has_references_returns_true(self, reference):
        assert payment_link_has_references(reference.payment_link_id)

    def test_payment_link_has_references_returns_false_for_empty_link(
        self,
        payment_link,
    ):
        assert not payment_link_has_references(payment_link.pk)

    def test_payment_link_has_references_can_filter_status(
        self,
        payment_link,
    ):
        PaymentLinkReferenceFactory(
            payment_link=payment_link,
            status=PaymentLinkReference.Status.INACTIVE,
        )

        assert payment_link_has_references(
            payment_link.pk,
            status=PaymentLinkReference.Status.ACTIVE,
        ) is False

    def test_payment_link_has_primary_reference_returns_true(self, payment_link):
        PaymentLinkReferenceFactory(
            payment_link=payment_link,
            is_primary=True,
        )

        assert payment_link_has_primary_reference(payment_link.pk)

    def test_payment_link_has_primary_reference_returns_false(self, payment_link):
        PaymentLinkReferenceFactory(payment_link=payment_link)

        assert not payment_link_has_primary_reference(payment_link.pk)


class TestAggregationSelectors:
    def test_get_reference_count(self, reference_set, payment_link):
        assert get_payment_link_reference_count() >= len(reference_set)

        assert get_payment_link_reference_count(
            payment_link_id=payment_link.pk
        ) == len(reference_set)

    def test_get_reference_count_can_filter_status(self, reference_set):
        assert get_payment_link_reference_count(
            payment_link_id=reference_set[0].payment_link_id,
            status=PaymentLinkReference.Status.ACTIVE,
        ) == 2

    def test_get_reference_count_can_filter_type(self, reference_set):
        assert get_payment_link_reference_count(
            payment_link_id=reference_set[0].payment_link_id,
            reference_type=PaymentLinkReference.ReferenceType.PRODUCT,
        ) == 1

    def test_get_counts_grouped_by_type(self, reference_set, payment_link):
        results = list(
            get_payment_link_reference_counts_by_type(
                payment_link_id=payment_link.pk
            )
        )

        counts = {
            item["reference_type"]: item["reference_count"]
            for item in results
        }

        assert counts == {
            PaymentLinkReference.ReferenceType.PRODUCT: 1,
            PaymentLinkReference.ReferenceType.COURSE: 1,
            PaymentLinkReference.ReferenceType.EXTERNAL: 1,
            PaymentLinkReference.ReferenceType.GENERAL: 1,
        }

    def test_get_counts_grouped_by_type_can_filter_status(
        self,
        reference_set,
        payment_link,
    ):
        results = list(
            get_payment_link_reference_counts_by_type(
                payment_link_id=payment_link.pk,
                status=PaymentLinkReference.Status.ACTIVE,
            )
        )

        assert {
            item["reference_type"]: item["reference_count"]
            for item in results
        } == {
            PaymentLinkReference.ReferenceType.PRODUCT: 1,
            PaymentLinkReference.ReferenceType.GENERAL: 1,
        }

    def test_get_counts_grouped_by_status(self, reference_set, payment_link):
        results = list(
            get_payment_link_reference_counts_by_status(
                payment_link_id=payment_link.pk
            )
        )

        assert {
            item["status"]: item["reference_count"]
            for item in results
        } == {
            PaymentLinkReference.Status.ACTIVE: 2,
            PaymentLinkReference.Status.INACTIVE: 1,
            PaymentLinkReference.Status.ARCHIVED: 1,
        }

    def test_get_counts_grouped_by_status_can_filter_type(
        self,
        reference_set,
        payment_link,
    ):
        results = list(
            get_payment_link_reference_counts_by_status(
                payment_link_id=payment_link.pk,
                reference_type=PaymentLinkReference.ReferenceType.PRODUCT,
            )
        )

        assert list(results) == [
            {
                "status": PaymentLinkReference.Status.ACTIVE,
                "reference_count": 1,
            }
        ]


class TestDatetimeSelectors:
    def test_get_references_created_between(self, payment_link):
        reference = PaymentLinkReferenceFactory(
            payment_link=payment_link
        )
        now = timezone.now()

        PaymentLinkReference.objects.filter(pk=reference.pk).update(
            created_at=now
        )

        results = get_payment_link_references_created_between(
            now - timedelta(minutes=1),
            now + timedelta(minutes=1),
            payment_link_id=payment_link.pk,
        )

        assert list(results) == [reference]

    def test_created_between_excludes_references_outside_range(self, payment_link):
        reference = PaymentLinkReferenceFactory(
            payment_link=payment_link
        )
        now = timezone.now()

        PaymentLinkReference.objects.filter(pk=reference.pk).update(
            created_at=now - timedelta(days=2)
        )

        results = get_payment_link_references_created_between(
            now - timedelta(hours=1),
            now + timedelta(hours=1),
            payment_link_id=payment_link.pk,
        )

        assert reference not in results

    def test_get_references_updated_between(self, payment_link):
        reference = PaymentLinkReferenceFactory(
            payment_link=payment_link
        )
        now = timezone.now()

        PaymentLinkReference.objects.filter(pk=reference.pk).update(
            updated_at=now
        )

        results = get_payment_link_references_updated_between(
            now - timedelta(minutes=1),
            now + timedelta(minutes=1),
            payment_link_id=payment_link.pk,
        )

        assert list(results) == [reference]

    def test_updated_between_excludes_references_outside_range(self, payment_link):
        reference = PaymentLinkReferenceFactory(
            payment_link=payment_link
        )
        now = timezone.now()

        PaymentLinkReference.objects.filter(pk=reference.pk).update(
            updated_at=now - timedelta(days=2)
        )

        results = get_payment_link_references_updated_between(
            now - timedelta(hours=1),
            now + timedelta(hours=1),
            payment_link_id=payment_link.pk,
        )

        assert reference not in results


class TestLockingSelectors:
    def test_get_references_for_update_returns_matching_queryset(
        self,
        payment_link,
    ):
        reference = PaymentLinkReferenceFactory(
            payment_link=payment_link
        )

        with transaction.atomic():
            results = get_payment_link_references_for_update(
                payment_link.pk
            )
            selected = list(results)

        assert selected == [reference]

    def test_get_references_for_update_applies_filters(self, payment_link):
        active = PaymentLinkReferenceFactory(
            payment_link=payment_link,
            status=PaymentLinkReference.Status.ACTIVE,
        )
        PaymentLinkReferenceFactory(
            payment_link=payment_link,
            status=PaymentLinkReference.Status.INACTIVE,
        )

        with transaction.atomic():
            results = list(
                get_payment_link_references_for_update(
                    payment_link.pk,
                    status=PaymentLinkReference.Status.ACTIVE,
                )
            )

        assert results == [active]

    def test_get_references_for_update_applies_ordering(self, payment_link):
        second = PaymentLinkReferenceFactory(
            payment_link=payment_link,
            name="B Reference",
        )
        first = PaymentLinkReferenceFactory(
            payment_link=payment_link,
            name="A Reference",
        )

        with transaction.atomic():
            results = list(
                get_payment_link_references_for_update(
                    payment_link.pk,
                    ordering="name",
                )
            )

        assert results == [first, second]

    def test_get_single_reference_for_update(self, reference):
        with transaction.atomic():
            result = get_payment_link_reference_for_update(reference.pk)

        assert result == reference

    def test_get_single_reference_for_update_returns_none_for_missing_id(self):
        with transaction.atomic():
            result = get_payment_link_reference_for_update(uuid4())

        assert result is None


class TestOrganizationAndContextFilters:
    def test_filters_by_organization_id(self, reference):
        organization_id = reference.payment_link.organization_id

        results = get_payment_link_references(
            organization_id=organization_id
        )

        assert reference in results

    def test_filters_by_context_id_when_present(self, reference):
        context_id = reference.payment_link.context_id

        if context_id is None:
            pytest.skip("The payment link factory does not assign a context.")

        results = get_payment_link_references(
            context_id=context_id
        )

        assert reference in results

    def test_organization_filter_excludes_other_organizations(self, reference):
        other_organization_id = uuid4()

        results = get_payment_link_references(
            organization_id=other_organization_id
        )

        assert reference not in results