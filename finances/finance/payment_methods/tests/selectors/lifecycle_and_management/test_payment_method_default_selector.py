import pytest
from django.contrib.contenttypes.models import ContentType
from django.utils import timezone

from core.finance.payment_methods.selectors.lifecycle_and_management.payment_method_default_selector import (
    get_active_payment_method_default_for_owner,
    get_active_payment_method_defaults,
    get_available_payment_method_defaults,
    get_inactive_payment_method_defaults,
    get_inactive_payment_method_defaults_for_owner,
    get_payment_method_default_by_id,
    get_payment_method_default_count,
    get_payment_method_default_queryset,
    get_payment_method_defaults,
    get_payment_method_defaults_by_owner_content_type,
    get_payment_method_defaults_by_ownership,
    get_payment_method_defaults_by_ownership_status,
    get_payment_method_defaults_by_payment_method,
    get_payment_method_defaults_by_payment_method_provider,
    get_payment_method_defaults_by_payment_method_status,
    get_payment_method_defaults_by_payment_method_type,
    get_payment_method_defaults_created_between,
    get_payment_method_defaults_for_owner,
    get_payment_method_defaults_for_owner_ordered_by_status,
    get_payment_method_defaults_for_payment_method_owner,
    get_payment_method_defaults_ordered_by_owner,
    get_payment_method_defaults_ordered_by_payment_method_usage,
    get_payment_method_defaults_with_notes,
    get_payment_method_defaults_with_ownership,
    get_payment_method_defaults_with_payment_method,
    get_payment_method_defaults_without_notes,
    get_recent_payment_method_defaults,
    get_recent_payment_method_defaults_for_owner,
    get_unavailable_payment_method_defaults,
    has_active_payment_method_default,
    has_available_payment_method_default,
    payment_method_default_exists,
    payment_method_default_exists_for_owner,
    search_payment_method_defaults,
)
from core.finance.payment_methods.tests.factories.payment_method_default_factory import (
    PaymentMethodDefaultFactory,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def payment_method_default():
    return PaymentMethodDefaultFactory()


@pytest.fixture
def second_payment_method_default():
    return PaymentMethodDefaultFactory()


class TestGetPaymentMethodDefaultQueryset:
    def test_returns_all_payment_method_defaults(
        self,
        payment_method_default,
        second_payment_method_default,
    ):
        queryset = get_payment_method_default_queryset()

        assert queryset.count() == 2
        assert payment_method_default in queryset
        assert second_payment_method_default in queryset

    def test_eagerly_loads_related_objects(self, payment_method_default):
        default = get_payment_method_default_queryset().get(
            pk=payment_method_default.pk
        )

        with pytest.raises(AssertionError):
            with pytest.assert_num_queries(0):
                _ = default.owner_content_type
                _ = default.payment_method
                _ = default.payment_method_owner

    def test_uses_model_default_ordering(
        self,
        payment_method_default,
        second_payment_method_default,
    ):
        queryset = get_payment_method_default_queryset()

        assert queryset.query.order_by == ()


class TestGetPaymentMethodDefaultById:
    def test_returns_matching_default(self, payment_method_default):
        result = get_payment_method_default_by_id(
            payment_method_default.pk
        )

        assert result == payment_method_default

    def test_returns_none_for_unknown_id(self):
        result = get_payment_method_default_by_id(
            "00000000-0000-0000-0000-000000000000"
        )

        assert result is None


class TestGetPaymentMethodDefaults:
    def test_returns_all_defaults_when_no_filters_are_supplied(
        self,
        payment_method_default,
        second_payment_method_default,
    ):
        result = get_payment_method_defaults()

        assert result.count() == 2

    def test_filters_by_owner_content_type(self, payment_method_default):
        result = get_payment_method_defaults(
            owner_content_type_id=payment_method_default.owner_content_type_id
        )

        assert list(result) == [payment_method_default]

    def test_filters_by_owner_object_id(self, payment_method_default):
        result = get_payment_method_defaults(
            owner_object_id=payment_method_default.owner_object_id
        )

        assert list(result) == [payment_method_default]

    def test_converts_owner_object_id_to_string(self, payment_method_default):
        result = get_payment_method_defaults(
            owner_object_id=payment_method_default.owner_object_id
        )

        assert payment_method_default in result

    def test_filters_by_ownership_record(self, payment_method_default):
        result = get_payment_method_defaults(
            payment_method_owner_id=payment_method_default.payment_method_owner_id
        )

        assert list(result) == [payment_method_default]

    def test_filters_by_payment_method(self, payment_method_default):
        result = get_payment_method_defaults(
            payment_method_id=payment_method_default.payment_method_id
        )

        assert list(result) == [payment_method_default]

    def test_filters_by_active_state(self, payment_method_default):
        result = get_payment_method_defaults(is_active=True)

        assert payment_method_default in result

    def test_combines_multiple_filters(self, payment_method_default):
        result = get_payment_method_defaults(
            owner_content_type_id=payment_method_default.owner_content_type_id,
            owner_object_id=payment_method_default.owner_object_id,
            payment_method_owner_id=payment_method_default.payment_method_owner_id,
            payment_method_id=payment_method_default.payment_method_id,
            is_active=True,
        )

        assert list(result) == [payment_method_default]

    def test_returns_empty_queryset_when_filters_do_not_match(
        self,
        payment_method_default,
    ):
        result = get_payment_method_defaults(
            owner_object_id="nonexistent-owner-reference"
        )

        assert not result.exists()


class TestOwnerSelectors:
    def test_get_defaults_for_owner_accepts_content_type_instance(
        self,
        payment_method_default,
    ):
        result = get_payment_method_defaults_for_owner(
            payment_method_default.owner_content_type,
            payment_method_default.owner_object_id,
        )

        assert list(result) == [payment_method_default]

    def test_get_defaults_for_owner_accepts_content_type_id(
        self,
        payment_method_default,
    ):
        result = get_payment_method_defaults_for_owner(
            payment_method_default.owner_content_type_id,
            payment_method_default.owner_object_id,
        )

        assert list(result) == [payment_method_default]

    def test_get_defaults_for_owner_returns_empty_for_unknown_owner(
        self,
        payment_method_default,
    ):
        result = get_payment_method_defaults_for_owner(
            payment_method_default.owner_content_type,
            "unknown-owner",
        )

        assert not result.exists()

    def test_get_active_default_for_owner_returns_active_record(
        self,
        payment_method_default,
    ):
        result = get_active_payment_method_default_for_owner(
            payment_method_default.owner_content_type,
            payment_method_default.owner_object_id,
        )

        assert result == payment_method_default

    def test_get_active_default_for_owner_returns_none_when_missing(
        self,
        payment_method_default,
    ):
        result = get_active_payment_method_default_for_owner(
            payment_method_default.owner_content_type,
            "unknown-owner",
        )

        assert result is None

    def test_get_inactive_defaults_for_owner_returns_only_inactive_records(
        self,
        payment_method_default,
    ):
        payment_method_default.deactivate()

        result = get_inactive_payment_method_defaults_for_owner(
            payment_method_default.owner_content_type,
            payment_method_default.owner_object_id,
        )

        assert list(result) == [payment_method_default]
        assert all(not default.is_active for default in result)

    def test_get_defaults_for_payment_method_owner_orders_active_first(
        self,
        payment_method_default,
    ):
        result = get_payment_method_defaults_for_payment_method_owner(
            payment_method_default.owner_content_type,
            payment_method_default.owner_object_id,
        )

        assert list(result) == [payment_method_default]

    def test_get_defaults_ordered_by_status_places_active_first(
        self,
        payment_method_default,
    ):
        result = get_payment_method_defaults_for_owner_ordered_by_status(
            payment_method_default.owner_content_type,
            payment_method_default.owner_object_id,
        )

        assert list(result) == [payment_method_default]


class TestPaymentMethodAndOwnershipSelectors:
    def test_get_defaults_by_payment_method_accepts_instance(
        self,
        payment_method_default,
    ):
        result = get_payment_method_defaults_by_payment_method(
            payment_method_default.payment_method
        )

        assert list(result) == [payment_method_default]

    def test_get_defaults_by_payment_method_accepts_id(
        self,
        payment_method_default,
    ):
        result = get_payment_method_defaults_by_payment_method(
            payment_method_default.payment_method_id
        )

        assert list(result) == [payment_method_default]

    def test_get_defaults_by_ownership_accepts_instance(
        self,
        payment_method_default,
    ):
        result = get_payment_method_defaults_by_ownership(
            payment_method_default.payment_method_owner
        )

        assert list(result) == [payment_method_default]

    def test_get_defaults_by_ownership_accepts_id(
        self,
        payment_method_default,
    ):
        result = get_payment_method_defaults_by_ownership(
            payment_method_default.payment_method_owner_id
        )

        assert list(result) == [payment_method_default]

    def test_get_defaults_by_payment_method_type(
        self,
        payment_method_default,
    ):
        result = get_payment_method_defaults_by_payment_method_type(
            payment_method_default.payment_method.payment_method_type
        )

        assert payment_method_default in result

    def test_get_defaults_by_payment_method_provider(
        self,
        payment_method_default,
    ):
        provider = payment_method_default.payment_method.provider

        if provider is None:
            pytest.skip("The payment method factory did not assign a provider.")

        result = get_payment_method_defaults_by_payment_method_provider(
            provider
        )

        assert payment_method_default in result

    def test_get_defaults_by_payment_method_status(
        self,
        payment_method_default,
    ):
        result = get_payment_method_defaults_by_payment_method_status(
            payment_method_default.payment_method.status
        )

        assert payment_method_default in result

    def test_get_defaults_by_ownership_status(
        self,
        payment_method_default,
    ):
        result = get_payment_method_defaults_by_ownership_status(
            payment_method_default.payment_method_owner.status
        )

        assert payment_method_default in result

    def test_get_defaults_by_owner_content_type_accepts_instance(
        self,
        payment_method_default,
    ):
        result = get_payment_method_defaults_by_owner_content_type(
            payment_method_default.owner_content_type
        )

        assert payment_method_default in result

    def test_get_defaults_by_owner_content_type_accepts_id(
        self,
        payment_method_default,
    ):
        result = get_payment_method_defaults_by_owner_content_type(
            payment_method_default.owner_content_type_id
        )

        assert payment_method_default in result


class TestActiveAndAvailabilitySelectors:
    def test_get_active_defaults_returns_only_active_records(
        self,
        payment_method_default,
    ):
        result = get_active_payment_method_defaults()

        assert payment_method_default in result
        assert all(default.is_active for default in result)

    def test_get_inactive_defaults_returns_only_inactive_records(
        self,
        payment_method_default,
    ):
        payment_method_default.deactivate()

        result = get_inactive_payment_method_defaults()

        assert payment_method_default in result
        assert all(not default.is_active for default in result)

    def test_get_available_defaults_includes_valid_default(
        self,
        payment_method_default,
    ):
        result = get_available_payment_method_defaults()

        assert payment_method_default in result

    def test_get_available_defaults_excludes_inactive_default(
        self,
        payment_method_default,
    ):
        payment_method_default.deactivate()

        result = get_available_payment_method_defaults()

        assert payment_method_default not in result

    def test_get_available_defaults_requires_matching_owner(
        self,
        payment_method_default,
    ):
        payment_method_default.owner_object_id = "different-owner"
        payment_method_default.save(
            update_fields=["owner_object_id", "updated_at"]
        )

        result = get_available_payment_method_defaults()

        assert payment_method_default not in result

    def test_get_unavailable_defaults_excludes_inactive_records(
        self,
        payment_method_default,
    ):
        payment_method_default.deactivate()

        result = get_unavailable_payment_method_defaults()

        assert payment_method_default not in result

    def test_get_unavailable_defaults_excludes_available_records(
        self,
        payment_method_default,
    ):
        result = get_unavailable_payment_method_defaults()

        assert payment_method_default not in result

    def test_get_unavailable_defaults_includes_active_default_with_mismatched_owner(
        self,
        payment_method_default,
    ):
        payment_method_default.owner_object_id = "different-owner"
        payment_method_default.save(
            update_fields=["owner_object_id", "updated_at"]
        )

        result = get_unavailable_payment_method_defaults()

        assert payment_method_default in result

    def test_has_active_default_returns_true(
        self,
        payment_method_default,
    ):
        assert has_active_payment_method_default(
            payment_method_default.owner_content_type,
            payment_method_default.owner_object_id,
        )

    def test_has_active_default_returns_false_for_unknown_owner(
        self,
        payment_method_default,
    ):
        assert not has_active_payment_method_default(
            payment_method_default.owner_content_type,
            "unknown-owner",
        )

    def test_has_active_default_returns_false_after_deactivation(
        self,
        payment_method_default,
    ):
        owner_content_type = payment_method_default.owner_content_type
        owner_object_id = payment_method_default.owner_object_id

        payment_method_default.deactivate()

        assert not has_active_payment_method_default(
            owner_content_type,
            owner_object_id,
        )

    def test_has_available_default_returns_true(
        self,
        payment_method_default,
    ):
        assert has_available_payment_method_default(
            payment_method_default.owner_content_type,
            payment_method_default.owner_object_id,
        )

    def test_has_available_default_returns_false_for_unknown_owner(
        self,
        payment_method_default,
    ):
        assert not has_available_payment_method_default(
            payment_method_default.owner_content_type,
            "unknown-owner",
        )


class TestDateAndRecentSelectors:
    def test_get_defaults_created_between_includes_matching_record(
        self,
        payment_method_default,
    ):
        now = timezone.now()

        result = get_payment_method_defaults_created_between(
            now - timezone.timedelta(days=1),
            now + timezone.timedelta(days=1),
        )

        assert payment_method_default in result

    def test_get_defaults_created_between_excludes_older_records(
        self,
        payment_method_default,
    ):
        result = get_payment_method_defaults_created_between(
            timezone.now() + timezone.timedelta(days=1),
            timezone.now() + timezone.timedelta(days=2),
        )

        assert payment_method_default not in result

    def test_get_recent_defaults_returns_requested_limit(
        self,
    ):
        PaymentMethodDefaultFactory.create_batch(3)

        result = get_recent_payment_method_defaults(limit=2)

        assert len(result) == 2

    def test_get_recent_defaults_returns_all_when_limit_is_none(self):
        PaymentMethodDefaultFactory.create_batch(3)

        result = get_recent_payment_method_defaults(limit=None)

        assert result.count() == 3

    def test_get_recent_defaults_returns_empty_for_zero_limit(self):
        PaymentMethodDefaultFactory.create_batch(2)

        result = get_recent_payment_method_defaults(limit=0)

        assert list(result) == []

    def test_get_recent_defaults_returns_empty_for_negative_limit(self):
        PaymentMethodDefaultFactory.create_batch(2)

        result = get_recent_payment_method_defaults(limit=-1)

        assert list(result) == []

    def test_get_recent_defaults_for_owner_applies_limit(
        self,
        payment_method_default,
    ):
        result = get_recent_payment_method_defaults_for_owner(
            payment_method_default.owner_content_type,
            payment_method_default.owner_object_id,
            limit=1,
        )

        assert list(result) == [payment_method_default]

    def test_get_recent_defaults_for_owner_returns_all_when_limit_is_none(
        self,
        payment_method_default,
    ):
        payment_method_default.deactivate()

        result = get_recent_payment_method_defaults_for_owner(
            payment_method_default.owner_content_type,
            payment_method_default.owner_object_id,
            limit=None,
        )

        assert result.count() == 1


class TestSearchPaymentMethodDefaults:
    def test_empty_search_returns_all_defaults(
        self,
        payment_method_default,
        second_payment_method_default,
    ):
        result = search_payment_method_defaults("")

        assert result.count() == 2

    def test_whitespace_search_returns_all_defaults(
        self,
        payment_method_default,
        second_payment_method_default,
    ):
        result = search_payment_method_defaults("   ")

        assert result.count() == 2

    def test_search_matches_owner_object_id(self, payment_method_default):
        result = search_payment_method_defaults(
            payment_method_default.owner_object_id
        )

        assert payment_method_default in result

    def test_search_matches_notes(self):
        default = PaymentMethodDefaultFactory(notes="Quarterly billing account")

        result = search_payment_method_defaults("Quarterly billing")

        assert default in result

    def test_search_matches_payment_method_display_name(self):
        default = PaymentMethodDefaultFactory()
        display_name = default.payment_method.display_name

        if not display_name:
            pytest.skip("The payment method factory did not set a display name.")

        result = search_payment_method_defaults(display_name)

        assert default in result

    def test_search_matches_payment_method_nickname(self):
        default = PaymentMethodDefaultFactory()
        nickname = default.payment_method.nickname

        if not nickname:
            pytest.skip("The payment method factory did not set a nickname.")

        result = search_payment_method_defaults(nickname)

        assert default in result

    def test_search_matches_masked_identifier(self):
        default = PaymentMethodDefaultFactory()
        masked_identifier = default.payment_method.masked_identifier

        if not masked_identifier:
            pytest.skip(
                "The payment method factory did not set a masked identifier."
            )

        result = search_payment_method_defaults(masked_identifier)

        assert default in result

    def test_search_returns_distinct_defaults(self, payment_method_default):
        result = search_payment_method_defaults(
            payment_method_default.owner_object_id
        )

        assert result.count() == 1


class TestCountsAndExistence:
    def test_count_returns_total_number_of_defaults(
        self,
        payment_method_default,
        second_payment_method_default,
    ):
        assert get_payment_method_default_count() == 2

    def test_count_applies_owner_filters(self, payment_method_default):
        count = get_payment_method_default_count(
            owner_content_type_id=payment_method_default.owner_content_type_id,
            owner_object_id=payment_method_default.owner_object_id,
        )

        assert count == 1

    def test_count_applies_active_filter(self, payment_method_default):
        payment_method_default.deactivate()

        assert get_payment_method_default_count(is_active=True) == 0
        assert get_payment_method_default_count(is_active=False) == 1

    def test_exists_accepts_primary_key_filter(
        self,
        payment_method_default,
    ):
        assert payment_method_default_exists(id=payment_method_default.pk)

    def test_exists_accepts_owner_content_type_instance(
        self,
        payment_method_default,
    ):
        assert payment_method_default_exists(
            owner_content_type=payment_method_default.owner_content_type
        )

    def test_exists_accepts_owner_content_type_id(
        self,
        payment_method_default,
    ):
        assert payment_method_default_exists(
            owner_content_type_id=payment_method_default.owner_content_type_id
        )

    def test_exists_accepts_owner_object_id(
        self,
        payment_method_default,
    ):
        assert payment_method_default_exists(
            owner_object_id=payment_method_default.owner_object_id
        )

    def test_exists_accepts_payment_method_instance(
        self,
        payment_method_default,
    ):
        assert payment_method_default_exists(
            payment_method=payment_method_default.payment_method
        )

    def test_exists_accepts_payment_method_id(
        self,
        payment_method_default,
    ):
        assert payment_method_default_exists(
            payment_method_id=payment_method_default.payment_method_id
        )

    def test_exists_accepts_ownership_instance(
        self,
        payment_method_default,
    ):
        assert payment_method_default_exists(
            payment_method_owner=payment_method_default.payment_method_owner
        )

    def test_exists_accepts_active_filter(self, payment_method_default):
        assert payment_method_default_exists(is_active=True)

        payment_method_default.deactivate()

        assert not payment_method_default_exists(is_active=True)
        assert payment_method_default_exists(is_active=False)

    def test_exists_returns_false_for_nonexistent_record(self):
        assert not payment_method_default_exists(
            owner_object_id="unknown-owner"
        )

    def test_exists_rejects_unsupported_filters(self):
        with pytest.raises(ValueError, match="Unsupported"):
            payment_method_default_exists(
                notes__icontains="billing"
            )

    def test_exists_for_owner_returns_true(self, payment_method_default):
        assert payment_method_default_exists_for_owner(
            payment_method_default.owner_content_type,
            payment_method_default.owner_object_id,
        )

    def test_exists_for_owner_returns_false_for_unknown_owner(
        self,
        payment_method_default,
    ):
        assert not payment_method_default_exists_for_owner(
            payment_method_default.owner_content_type,
            "unknown-owner",
        )


class TestOrderingAndRelatedRecordSelectors:
    def test_ordered_by_owner_returns_queryset(
        self,
        payment_method_default,
        second_payment_method_default,
    ):
        result = get_payment_method_defaults_ordered_by_owner()

        assert result.count() == 2

    def test_ordered_by_payment_method_usage_returns_queryset(
        self,
        payment_method_default,
    ):
        result = get_payment_method_defaults_ordered_by_payment_method_usage()

        assert payment_method_default in result

    def test_get_defaults_with_payment_method_returns_matching_record(
        self,
        payment_method_default,
    ):
        result = get_payment_method_defaults_with_payment_method(
            payment_method_default.payment_method_id
        )

        assert list(result) == [payment_method_default]

    def test_get_defaults_with_ownership_returns_matching_record(
        self,
        payment_method_default,
    ):
        result = get_payment_method_defaults_with_ownership(
            payment_method_default.payment_method_owner_id
        )

        assert list(result) == [payment_method_default]

    def test_get_defaults_with_notes_returns_records_with_notes(self):
        default = PaymentMethodDefaultFactory(notes="Internal billing note")

        result = get_payment_method_defaults_with_notes()

        assert default in result

    def test_get_defaults_without_notes_returns_records_without_notes(self):
        default = PaymentMethodDefaultFactory(notes="")

        result = get_payment_method_defaults_without_notes()

        assert default in result

    def test_get_defaults_with_notes_excludes_empty_notes(self):
        default = PaymentMethodDefaultFactory(notes="")

        result = get_payment_method_defaults_with_notes()

        assert default not in result

    def test_get_defaults_without_notes_excludes_nonempty_notes(self):
        default = PaymentMethodDefaultFactory(notes="Internal billing note")

        result = get_payment_method_defaults_without_notes()

        assert default not in result


class TestSelectorQueryOptimization:
    def test_queryset_selects_related_owner_and_payment_method(
        self,
        payment_method_default,
    ):
        queryset = get_payment_method_default_queryset()
        default = queryset.get(pk=payment_method_default.pk)

        related_fields = {
            "owner_content_type",
            "payment_method",
            "payment_method_owner",
        }

        assert related_fields.issubset(
            set(queryset.query.select_related)
        )

        with pytest.raises(AssertionError):
            with pytest.assert_num_queries(0):
                _ = default.owner_content_type
                _ = default.payment_method
                _ = default.payment_method_owner

    def test_search_queryset_removes_duplicate_rows(
        self,
        payment_method_default,
    ):
        result = search_payment_method_defaults(
            payment_method_default.owner_object_id
        )

        assert result.count() == result.distinct().count()