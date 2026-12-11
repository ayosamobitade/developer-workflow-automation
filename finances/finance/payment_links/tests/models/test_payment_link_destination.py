import uuid

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_links.models.destinations.payment_link_destination import (
    PaymentLinkDestination,
)
from core.finance.payment_links.tests.factories.payment_link_destination_factory import (
    PaymentLinkDestinationFactory,
)
from core.finance.payment_links.tests.factories.payment_link_factory import (
    PaymentLinkFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentLinkDestinationFactory:
    def test_factory_creates_valid_website_destination(self):
        destination = PaymentLinkDestinationFactory()

        assert destination.pk is not None
        assert destination.payment_link_id is not None
        assert destination.name
        assert destination.destination_type == (
            PaymentLinkDestination.DestinationType.WEBSITE
        )
        assert destination.url
        assert destination.status == PaymentLinkDestination.Status.ACTIVE

    def test_factory_generates_uuid_primary_key(self):
        destination = PaymentLinkDestinationFactory()

        assert isinstance(destination.pk, uuid.UUID)

    def test_factory_uses_payment_link_subfactory(self):
        destination = PaymentLinkDestinationFactory()

        assert destination.payment_link is not None
        assert destination.payment_link.destinations.filter(
            pk=destination.pk
        ).exists()

    def test_factory_supports_custom_payment_link(self):
        payment_link = PaymentLinkFactory()

        destination = PaymentLinkDestinationFactory(
            payment_link=payment_link
        )

        assert destination.payment_link == payment_link

    def test_factory_generates_unique_names(self):
        first = PaymentLinkDestinationFactory()
        second = PaymentLinkDestinationFactory()

        assert first.name != second.name

    def test_factory_defaults(self):
        destination = PaymentLinkDestinationFactory()

        assert destination.resource_type == ""
        assert destination.resource_id == ""
        assert destination.is_default is False
        assert destination.open_in_new_tab is False
        assert destination.display_order >= 0
        assert destination.metadata == {}

    def test_factory_traits_create_expected_destination_types(self):
        cases = [
            (
                PaymentLinkDestinationFactory.product(),
                PaymentLinkDestination.DestinationType.PRODUCT,
            ),
            (
                PaymentLinkDestinationFactory.course(),
                PaymentLinkDestination.DestinationType.COURSE,
            ),
            (
                PaymentLinkDestinationFactory.examination(),
                PaymentLinkDestination.DestinationType.EXAMINATION,
            ),
            (
                PaymentLinkDestinationFactory.enrollment(),
                PaymentLinkDestination.DestinationType.ENROLLMENT,
            ),
            (
                PaymentLinkDestinationFactory.invoice(),
                PaymentLinkDestination.DestinationType.INVOICE,
            ),
            (
                PaymentLinkDestinationFactory.document(),
                PaymentLinkDestination.DestinationType.DOCUMENT,
            ),
            (
                PaymentLinkDestinationFactory.custom_external(),
                PaymentLinkDestination.DestinationType.CUSTOM,
            ),
            (
                PaymentLinkDestinationFactory.custom_internal(),
                PaymentLinkDestination.DestinationType.CUSTOM,
            ),
        ]

        for destination, expected_type in cases:
            assert destination.destination_type == expected_type
            destination.full_clean()

    def test_factory_status_traits(self):
        assert PaymentLinkDestinationFactory.inactive().status == (
            PaymentLinkDestination.Status.INACTIVE
        )
        assert PaymentLinkDestinationFactory.archived().status == (
            PaymentLinkDestination.Status.ARCHIVED
        )

    def test_factory_default_trait(self):
        destination = PaymentLinkDestinationFactory.default()

        assert destination.is_default is True

    def test_factory_open_in_new_tab_trait(self):
        destination = PaymentLinkDestinationFactory.open_in_new_tab_enabled()

        assert destination.open_in_new_tab is True

    def test_factory_metadata_trait(self):
        destination = PaymentLinkDestinationFactory.with_metadata()

        assert isinstance(destination.metadata, dict)
        assert destination.metadata["source"] == "factory"

    def test_timestamps_are_populated(self):
        before_creation = timezone.now()
        destination = PaymentLinkDestinationFactory()
        after_creation = timezone.now()

        assert before_creation <= destination.created_at <= after_creation
        assert before_creation <= destination.updated_at <= after_creation


class TestPaymentLinkDestinationValidation:
    def test_valid_website_destination_passes_full_clean(self):
        destination = PaymentLinkDestinationFactory.build(
            destination_type=PaymentLinkDestination.DestinationType.WEBSITE,
            url="https://example.com",
            resource_type="",
            resource_id="",
        )

        destination.full_clean()

    def test_website_destination_requires_url(self):
        destination = PaymentLinkDestinationFactory.build(
            destination_type=PaymentLinkDestination.DestinationType.WEBSITE,
            url="",
            resource_type="",
            resource_id="",
        )

        with pytest.raises(ValidationError) as exc_info:
            destination.full_clean()

        assert "url" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "destination_type",
        [
            PaymentLinkDestination.DestinationType.PRODUCT,
            PaymentLinkDestination.DestinationType.COURSE,
            PaymentLinkDestination.DestinationType.EXAMINATION,
            PaymentLinkDestination.DestinationType.ENROLLMENT,
            PaymentLinkDestination.DestinationType.INVOICE,
            PaymentLinkDestination.DestinationType.DOCUMENT,
        ],
    )
    def test_internal_destination_types_require_resource_id(
        self,
        destination_type,
    ):
        destination = PaymentLinkDestinationFactory.build(
            destination_type=destination_type,
            url="",
            resource_type=destination_type,
            resource_id="",
        )

        with pytest.raises(ValidationError) as exc_info:
            destination.full_clean()

        assert "resource_id" in exc_info.value.message_dict

    def test_valid_internal_destination_passes_full_clean(self):
        destination = PaymentLinkDestinationFactory.build(
            destination_type=PaymentLinkDestination.DestinationType.PRODUCT,
            url="",
            resource_type="product",
            resource_id="product-123",
        )

        destination.full_clean()

    def test_custom_destination_requires_a_target(self):
        destination = PaymentLinkDestinationFactory.build(
            destination_type=PaymentLinkDestination.DestinationType.CUSTOM,
            url="",
            resource_type="",
            resource_id="",
        )

        with pytest.raises(ValidationError) as exc_info:
            destination.full_clean()

        assert "url" in exc_info.value.message_dict

    def test_custom_destination_accepts_external_url(self):
        destination = PaymentLinkDestinationFactory.build(
            destination_type=PaymentLinkDestination.DestinationType.CUSTOM,
            url="https://example.com/resource",
            resource_type="",
            resource_id="",
        )

        destination.full_clean()

    def test_custom_destination_accepts_internal_resource(self):
        destination = PaymentLinkDestinationFactory.build(
            destination_type=PaymentLinkDestination.DestinationType.CUSTOM,
            url="",
            resource_type="custom",
            resource_id="resource-123",
        )

        destination.full_clean()

    def test_resource_type_requires_resource_id(self):
        destination = PaymentLinkDestinationFactory.build(
            destination_type=PaymentLinkDestination.DestinationType.CUSTOM,
            url="https://example.com",
            resource_type="product",
            resource_id="",
        )

        with pytest.raises(ValidationError) as exc_info:
            destination.full_clean()

        assert "resource_id" in exc_info.value.message_dict

    def test_resource_id_requires_resource_type(self):
        destination = PaymentLinkDestinationFactory.build(
            destination_type=PaymentLinkDestination.DestinationType.CUSTOM,
            url="https://example.com",
            resource_type="",
            resource_id="resource-123",
        )

        with pytest.raises(ValidationError) as exc_info:
            destination.full_clean()

        assert "resource_type" in exc_info.value.message_dict

    def test_metadata_must_be_a_dictionary(self):
        destination = PaymentLinkDestinationFactory.build(
            metadata=["invalid"],
        )

        with pytest.raises(ValidationError) as exc_info:
            destination.full_clean()

        assert "metadata" in exc_info.value.message_dict

    def test_empty_metadata_is_valid(self):
        destination = PaymentLinkDestinationFactory.build(metadata={})

        destination.full_clean()

    def test_url_and_internal_resource_can_coexist(self):
        destination = PaymentLinkDestinationFactory.build(
            destination_type=PaymentLinkDestination.DestinationType.CUSTOM,
            url="https://example.com/resource",
            resource_type="custom",
            resource_id="resource-123",
        )

        destination.full_clean()


class TestPaymentLinkDestinationProperties:
    def test_is_active_for_active_status(self):
        destination = PaymentLinkDestinationFactory(
            status=PaymentLinkDestination.Status.ACTIVE,
        )

        assert destination.is_active is True

    @pytest.mark.parametrize(
        "status",
        [
            PaymentLinkDestination.Status.INACTIVE,
            PaymentLinkDestination.Status.ARCHIVED,
        ],
    )
    def test_is_active_for_non_active_statuses(self, status):
        destination = PaymentLinkDestinationFactory(status=status)

        assert destination.is_active is False

    def test_is_internal_when_both_resource_fields_exist(self):
        destination = PaymentLinkDestinationFactory.internal()

        assert destination.is_internal is True

    def test_is_not_internal_without_resource_fields(self):
        destination = PaymentLinkDestinationFactory.external()

        assert destination.is_internal is False

    def test_is_external_when_url_exists(self):
        destination = PaymentLinkDestinationFactory.external()

        assert destination.is_external is True

    def test_is_not_external_without_url(self):
        destination = PaymentLinkDestinationFactory.internal()

        assert destination.is_external is False

    def test_website_has_valid_target_when_url_exists(self):
        destination = PaymentLinkDestinationFactory.external()

        assert destination.has_valid_target is True

    def test_website_has_no_valid_target_without_url(self):
        destination = PaymentLinkDestinationFactory.build(
            destination_type=PaymentLinkDestination.DestinationType.WEBSITE,
            url="",
        )

        assert destination.has_valid_target is False

    def test_internal_destination_has_valid_target(self):
        destination = PaymentLinkDestinationFactory.internal()

        assert destination.has_valid_target is True

    def test_custom_destination_has_valid_external_target(self):
        destination = PaymentLinkDestinationFactory.custom_external()

        assert destination.has_valid_target is True

    def test_custom_destination_has_valid_internal_target(self):
        destination = PaymentLinkDestinationFactory.custom_internal()

        assert destination.has_valid_target is True

    def test_custom_destination_without_target_is_invalid(self):
        destination = PaymentLinkDestinationFactory.build(
            destination_type=PaymentLinkDestination.DestinationType.CUSTOM,
            url="",
            resource_type="",
            resource_id="",
        )

        assert destination.has_valid_target is False

    def test_internal_target_requires_both_resource_fields(self):
        destination = PaymentLinkDestinationFactory.build(
            destination_type=PaymentLinkDestination.DestinationType.PRODUCT,
            url="",
            resource_type="product",
            resource_id="",
        )

        assert destination.has_valid_target is False


class TestPaymentLinkDestinationGetTarget:
    def test_get_target_returns_external_url(self):
        destination = PaymentLinkDestinationFactory.external()

        assert destination.get_target() == destination.url

    def test_get_target_returns_internal_resource_id(self):
        destination = PaymentLinkDestinationFactory.internal()

        assert destination.get_target() == destination.resource_id

    def test_get_target_prefers_external_url_when_both_are_configured(self):
        destination = PaymentLinkDestinationFactory.build(
            destination_type=PaymentLinkDestination.DestinationType.CUSTOM,
            url="https://example.com/resource",
            resource_type="custom",
            resource_id="resource-123",
        )

        assert destination.get_target() == destination.url

    def test_get_target_returns_none_when_no_target_exists(self):
        destination = PaymentLinkDestinationFactory.build(
            destination_type=PaymentLinkDestination.DestinationType.CUSTOM,
            url="",
            resource_type="",
            resource_id="",
        )

        assert destination.get_target() is None


class TestPaymentLinkDestinationDatabaseConstraints:
    def test_only_one_default_destination_per_payment_link(self):
        payment_link = PaymentLinkFactory()

        PaymentLinkDestinationFactory(
            payment_link=payment_link,
            is_default=True,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentLinkDestinationFactory(
                    payment_link=payment_link,
                    is_default=True,
                )

    def test_multiple_non_default_destinations_are_allowed(self):
        payment_link = PaymentLinkFactory()

        first = PaymentLinkDestinationFactory(
            payment_link=payment_link,
            is_default=False,
        )
        second = PaymentLinkDestinationFactory(
            payment_link=payment_link,
            is_default=False,
        )

        assert first.pk != second.pk
        assert payment_link.destinations.count() == 2

    def test_different_payment_links_can_each_have_a_default_destination(self):
        first = PaymentLinkDestinationFactory(is_default=True)
        second = PaymentLinkDestinationFactory(is_default=True)

        assert first.payment_link_id != second.payment_link_id

    def test_display_order_database_constraint_rejects_negative_value(self):
        destination = PaymentLinkDestinationFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentLinkDestination.objects.filter(
                    pk=destination.pk
                ).update(display_order=-1)


class TestPaymentLinkDestinationOrdering:
    def test_queryset_orders_by_display_order(self):
        payment_link = PaymentLinkFactory()

        highest = PaymentLinkDestinationFactory(
            payment_link=payment_link,
            display_order=20,
        )
        lowest = PaymentLinkDestinationFactory(
            payment_link=payment_link,
            display_order=1,
        )
        middle = PaymentLinkDestinationFactory(
            payment_link=payment_link,
            display_order=10,
        )

        destinations = list(
            PaymentLinkDestination.objects.filter(
                payment_link=payment_link
            )
        )

        assert destinations == [lowest, middle, highest]

    def test_display_order_zero_is_valid(self):
        destination = PaymentLinkDestinationFactory(display_order=0)

        assert destination.display_order == 0


class TestPaymentLinkDestinationPersistence:
    def test_destination_can_be_updated(self):
        destination = PaymentLinkDestinationFactory()

        destination.name = "Updated destination"
        destination.description = "Updated description"
        destination.save()

        destination.refresh_from_db()

        assert destination.name == "Updated destination"
        assert destination.description == "Updated description"

    def test_destination_can_be_deleted(self):
        destination = PaymentLinkDestinationFactory()
        destination_id = destination.pk

        destination.delete()

        assert not PaymentLinkDestination.objects.filter(
            pk=destination_id
        ).exists()

    def test_deleting_payment_link_cascades_to_destinations(self):
        payment_link = PaymentLinkFactory()
        destination = PaymentLinkDestinationFactory(
            payment_link=payment_link,
        )
        destination_id = destination.pk

        payment_link.delete()

        assert not PaymentLinkDestination.objects.filter(
            pk=destination_id
        ).exists()

    def test_save_updates_updated_at(self):
        destination = PaymentLinkDestinationFactory()
        original_updated_at = destination.updated_at

        destination.name = "Changed destination"
        destination.save()
        destination.refresh_from_db()

        assert destination.updated_at >= original_updated_at

    def test_string_representation_includes_name_and_type(self):
        destination = PaymentLinkDestinationFactory()

        assert str(destination) == (
            f"{destination.name} ({destination.destination_type})"
        )