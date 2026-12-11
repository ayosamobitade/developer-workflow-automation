from __future__ import annotations

from uuid import uuid4

import pytest
from django.core.exceptions import ValidationError

from core.finance.payment_links.models.destinations.payment_link_destination import (
    PaymentLinkDestination,
)
from core.finance.payment_links.services.destinations.payment_link_destination_service import (
    DESTINATION_STATUSES,
    DESTINATION_UPDATE_FIELDS,
    activate_payment_link_destination,
    archive_payment_link_destination,
    clear_payment_link_destination_default,
    create_payment_link_destination,
    deactivate_payment_link_destination,
    delete_payment_link_destination,
    delete_payment_link_destinations,
    duplicate_payment_link_destination,
    get_payment_link_destination,
    list_payment_link_destinations,
    move_payment_link_destination,
    reorder_payment_link_destinations,
    restore_payment_link_destination,
    set_payment_link_destination_default,
    set_payment_link_destination_status,
    update_payment_link_destination,
)
from core.finance.payment_links.tests.factories.payment_link_destination_factory import (
    PaymentLinkDestinationFactory,
)


pytestmark = pytest.mark.django_db


def create_destination_for_link(payment_link, **overrides):
    defaults = {
        "name": "Test destination",
        "destination_type": PaymentLinkDestination.DestinationType.WEBSITE,
        "url": "https://example.com/destination",
        "status": PaymentLinkDestination.Status.ACTIVE,
        "is_default": False,
        "display_order": 0,
        "metadata": {},
    }
    defaults.update(overrides)
    return PaymentLinkDestinationFactory.create(
        payment_link=payment_link,
        **defaults,
    )


class TestDestinationServiceConstants:
    def test_update_fields_contains_only_supported_configuration_fields(self):
        assert DESTINATION_UPDATE_FIELDS == {
            "name",
            "destination_type",
            "url",
            "resource_type",
            "resource_id",
            "description",
            "open_in_new_tab",
            "display_order",
            "metadata",
        }

    def test_destination_statuses_contains_all_model_statuses(self):
        assert DESTINATION_STATUSES == {
            PaymentLinkDestination.Status.ACTIVE,
            PaymentLinkDestination.Status.INACTIVE,
            PaymentLinkDestination.Status.ARCHIVED,
        }


class TestCreatePaymentLinkDestination:
    def test_creates_website_destination_with_supplied_values(self):
        existing = PaymentLinkDestinationFactory.create()
        payment_link = existing.payment_link

        destination = create_payment_link_destination(
            payment_link_id=payment_link.pk,
            name="Main website",
            url="https://example.com/main",
            description="Main destination",
            open_in_new_tab=True,
            metadata={"source": "campaign"},
        )

        assert destination.pk is not None
        assert destination.payment_link_id == payment_link.pk
        assert destination.name == "Main website"
        assert destination.destination_type == PaymentLinkDestination.DestinationType.WEBSITE
        assert destination.url == "https://example.com/main"
        assert destination.description == "Main destination"
        assert destination.status == PaymentLinkDestination.Status.ACTIVE
        assert destination.open_in_new_tab is True
        assert destination.metadata == {"source": "campaign"}
        assert destination.is_default is False

    def test_uses_default_values_when_optional_arguments_are_omitted(self):
        existing = PaymentLinkDestinationFactory.create()

        destination = create_payment_link_destination(
            payment_link_id=existing.payment_link_id,
            name="Default configuration",
            url="https://example.com/default",
        )

        assert destination.destination_type == PaymentLinkDestination.DestinationType.WEBSITE
        assert destination.status == PaymentLinkDestination.Status.ACTIVE
        assert destination.is_default is False
        assert destination.open_in_new_tab is False
        assert destination.metadata == {}

    def test_assigns_zero_display_order_to_first_destination(self):
        existing = PaymentLinkDestinationFactory.create()

        destination = create_payment_link_destination(
            payment_link_id=existing.payment_link_id,
            name="First service-created destination",
            url="https://example.com/first",
        )

        assert destination.display_order == 0

    def test_appends_destination_after_existing_destinations(self):
        existing = PaymentLinkDestinationFactory.create(display_order=2)
        payment_link_id = existing.payment_link_id

        create_destination_for_link(
            existing.payment_link,
            name="Earlier destination",
            display_order=0,
        )

        destination = create_payment_link_destination(
            payment_link_id=payment_link_id,
            name="Appended destination",
            url="https://example.com/appended",
        )

        assert destination.display_order == 3

    def test_respects_explicit_display_order(self):
        existing = PaymentLinkDestinationFactory.create(display_order=4)

        destination = create_payment_link_destination(
            payment_link_id=existing.payment_link_id,
            name="Explicit position",
            url="https://example.com/explicit",
            display_order=1,
        )

        assert destination.display_order == 1

    def test_rejects_negative_display_order(self):
        existing = PaymentLinkDestinationFactory.create()

        with pytest.raises(ValidationError) as exc_info:
            create_payment_link_destination(
                payment_link_id=existing.payment_link_id,
                name="Invalid order",
                url="https://example.com/invalid",
                display_order=-1,
            )

        assert "display_order" in exc_info.value.message_dict

    def test_rejects_website_destination_without_url(self):
        existing = PaymentLinkDestinationFactory.create()

        with pytest.raises(ValidationError) as exc_info:
            create_payment_link_destination(
                payment_link_id=existing.payment_link_id,
                name="Missing URL",
            )

        assert "url" in exc_info.value.message_dict
        assert not PaymentLinkDestination.objects.filter(
            payment_link=existing.payment_link,
            name="Missing URL",
        ).exists()

    def test_creates_internal_product_destination(self):
        existing = PaymentLinkDestinationFactory.create()

        destination = create_payment_link_destination(
            payment_link_id=existing.payment_link_id,
            name="Product destination",
            destination_type=PaymentLinkDestination.DestinationType.PRODUCT,
            resource_type="product",
            resource_id="product-123",
        )

        assert destination.destination_type == PaymentLinkDestination.DestinationType.PRODUCT
        assert destination.resource_type == "product"
        assert destination.resource_id == "product-123"
        assert destination.url == ""

    def test_creates_custom_internal_destination(self):
        existing = PaymentLinkDestinationFactory.create()

        destination = create_payment_link_destination(
            payment_link_id=existing.payment_link_id,
            name="Custom internal destination",
            destination_type=PaymentLinkDestination.DestinationType.CUSTOM,
            resource_type="custom_resource",
            resource_id="resource-123",
        )

        assert destination.destination_type == PaymentLinkDestination.DestinationType.CUSTOM
        assert destination.resource_type == "custom_resource"
        assert destination.resource_id == "resource-123"

    def test_creates_custom_external_destination(self):
        existing = PaymentLinkDestinationFactory.create()

        destination = create_payment_link_destination(
            payment_link_id=existing.payment_link_id,
            name="Custom external destination",
            destination_type=PaymentLinkDestination.DestinationType.CUSTOM,
            url="https://example.com/custom",
        )

        assert destination.destination_type == PaymentLinkDestination.DestinationType.CUSTOM
        assert destination.url == "https://example.com/custom"

    def test_replaces_existing_default_when_creating_new_default(self):
        existing = PaymentLinkDestinationFactory.create(
            is_default=True,
        )

        new_default = create_payment_link_destination(
            payment_link_id=existing.payment_link_id,
            name="New default",
            url="https://example.com/new-default",
            is_default=True,
        )

        existing.refresh_from_db()
        new_default.refresh_from_db()

        assert existing.is_default is False
        assert new_default.is_default is True
        assert PaymentLinkDestination.objects.filter(
            payment_link_id=existing.payment_link_id,
            is_default=True,
        ).count() == 1

    def test_does_not_change_default_on_another_payment_link(self):
        existing_default = PaymentLinkDestinationFactory.create(
            is_default=True,
        )
        other_default = PaymentLinkDestinationFactory.create(
            is_default=True,
        )

        create_payment_link_destination(
            payment_link_id=existing_default.payment_link_id,
            name="Replacement default",
            url="https://example.com/replacement",
            is_default=True,
        )

        existing_default.refresh_from_db()
        other_default.refresh_from_db()

        assert existing_default.is_default is False
        assert other_default.is_default is True

    def test_metadata_defaults_to_empty_dictionary(self):
        existing = PaymentLinkDestinationFactory.create()

        destination = create_payment_link_destination(
            payment_link_id=existing.payment_link_id,
            name="Metadata default",
            url="https://example.com/metadata",
            metadata=None,
        )

        assert destination.metadata == {}

    def test_rejects_invalid_metadata(self):
        existing = PaymentLinkDestinationFactory.create()

        with pytest.raises(ValidationError) as exc_info:
            create_payment_link_destination(
                payment_link_id=existing.payment_link_id,
                name="Invalid metadata",
                url="https://example.com/invalid-metadata",
                metadata=["not", "a", "dictionary"],
            )

        assert "metadata" in exc_info.value.message_dict


class TestUpdatePaymentLinkDestination:
    def test_updates_supported_fields(self):
        destination = PaymentLinkDestinationFactory.create()

        updated = update_payment_link_destination(
            destination.pk,
            payment_link_id=destination.payment_link_id,
            name="Updated destination",
            description="Updated description",
            url="https://example.com/updated",
            open_in_new_tab=True,
            metadata={"updated": True},
        )

        destination.refresh_from_db()

        assert updated.pk == destination.pk
        assert destination.name == "Updated destination"
        assert destination.description == "Updated description"
        assert destination.url == "https://example.com/updated"
        assert destination.open_in_new_tab is True
        assert destination.metadata == {"updated": True}

    def test_updates_destination_type_and_internal_resource(self):
        destination = PaymentLinkDestinationFactory.create()

        updated = update_payment_link_destination(
            destination.pk,
            payment_link_id=destination.payment_link_id,
            destination_type=PaymentLinkDestination.DestinationType.PRODUCT,
            url="",
            resource_type="product",
            resource_id="product-456",
        )

        assert updated.destination_type == PaymentLinkDestination.DestinationType.PRODUCT
        assert updated.url == ""
        assert updated.resource_type == "product"
        assert updated.resource_id == "product-456"

    def test_returns_existing_destination_when_no_changes_are_supplied(self):
        destination = PaymentLinkDestinationFactory.create()

        result = update_payment_link_destination(
            destination.pk,
            payment_link_id=destination.payment_link_id,
        )

        assert result.pk == destination.pk

    @pytest.mark.parametrize(
        "unsupported_field,value",
        [
            ("payment_link_id", uuid4()),
            ("status", PaymentLinkDestination.Status.ARCHIVED),
            ("is_default", True),
            ("id", uuid4()),
            ("created_at", None),
            ("updated_at", None),
        ],
    )
    def test_rejects_unsupported_fields(self, unsupported_field, value):
        destination = PaymentLinkDestinationFactory.create()

        with pytest.raises(ValidationError) as exc_info:
            update_payment_link_destination(
                destination.pk,
                payment_link_id=destination.payment_link_id,
                **{unsupported_field: value},
            )

        assert unsupported_field in exc_info.value.message_dict

    def test_rejects_negative_display_order(self):
        destination = PaymentLinkDestinationFactory.create()

        with pytest.raises(ValidationError) as exc_info:
            update_payment_link_destination(
                destination.pk,
                payment_link_id=destination.payment_link_id,
                display_order=-1,
            )

        assert "display_order" in exc_info.value.message_dict

    def test_rejects_invalid_destination_configuration(self):
        destination = PaymentLinkDestinationFactory.create()

        with pytest.raises(ValidationError) as exc_info:
            update_payment_link_destination(
                destination.pk,
                payment_link_id=destination.payment_link_id,
                url="",
            )

        assert "url" in exc_info.value.message_dict

        destination.refresh_from_db()
        assert destination.url != ""

    def test_rejects_invalid_metadata(self):
        destination = PaymentLinkDestinationFactory.create()

        with pytest.raises(ValidationError) as exc_info:
            update_payment_link_destination(
                destination.pk,
                payment_link_id=destination.payment_link_id,
                metadata="invalid",
            )

        assert "metadata" in exc_info.value.message_dict

    def test_rejects_destination_from_another_payment_link(self):
        destination = PaymentLinkDestinationFactory.create()
        other_destination = PaymentLinkDestinationFactory.create()

        with pytest.raises(PaymentLinkDestination.DoesNotExist):
            update_payment_link_destination(
                destination.pk,
                payment_link_id=other_destination.payment_link_id,
                name="Unauthorized update",
            )

        destination.refresh_from_db()
        assert destination.name != "Unauthorized update"


class TestDefaultDestinationOperations:
    def test_sets_destination_as_default(self):
        existing_default = PaymentLinkDestinationFactory.create(
            is_default=True,
        )
        new_destination = create_destination_for_link(
            existing_default.payment_link,
            name="New default candidate",
        )

        result = set_payment_link_destination_default(
            new_destination.pk,
            payment_link_id=new_destination.payment_link_id,
        )

        existing_default.refresh_from_db()

        assert result.is_default is True
        assert existing_default.is_default is False
        assert PaymentLinkDestination.objects.filter(
            payment_link_id=new_destination.payment_link_id,
            is_default=True,
        ).count() == 1

    def test_setting_current_default_again_is_safe(self):
        destination = PaymentLinkDestinationFactory.create(
            is_default=True,
        )

        result = set_payment_link_destination_default(
            destination.pk,
            payment_link_id=destination.payment_link_id,
        )

        assert result.is_default is True
        assert PaymentLinkDestination.objects.filter(
            payment_link_id=destination.payment_link_id,
            is_default=True,
        ).count() == 1

    def test_clears_default_for_payment_link(self):
        destination = PaymentLinkDestinationFactory.create(
            is_default=True,
        )

        count = clear_payment_link_destination_default(
            payment_link_id=destination.payment_link_id,
        )

        destination.refresh_from_db()

        assert count == 1
        assert destination.is_default is False

    def test_clear_default_returns_zero_when_no_default_exists(self):
        destination = PaymentLinkDestinationFactory.create(
            is_default=False,
        )

        count = clear_payment_link_destination_default(
            payment_link_id=destination.payment_link_id,
        )

        assert count == 0

    def test_default_operation_does_not_affect_other_payment_links(self):
        destination = PaymentLinkDestinationFactory.create(
            is_default=True,
        )
        other_default = PaymentLinkDestinationFactory.create(
            is_default=True,
        )
        new_destination = create_destination_for_link(
            destination.payment_link,
            name="Replacement",
        )

        set_payment_link_destination_default(
            new_destination.pk,
            payment_link_id=destination.payment_link_id,
        )

        other_default.refresh_from_db()
        assert other_default.is_default is True

    def test_raises_when_setting_default_for_missing_destination(self):
        destination = PaymentLinkDestinationFactory.create()

        with pytest.raises(PaymentLinkDestination.DoesNotExist):
            set_payment_link_destination_default(
                uuid4(),
                payment_link_id=destination.payment_link_id,
            )

    def test_raises_when_destination_belongs_to_another_payment_link(self):
        destination = PaymentLinkDestinationFactory.create()
        other_destination = PaymentLinkDestinationFactory.create()

        with pytest.raises(PaymentLinkDestination.DoesNotExist):
            set_payment_link_destination_default(
                destination.pk,
                payment_link_id=other_destination.payment_link_id,
            )


class TestDestinationStatusOperations:
    @pytest.mark.parametrize(
        "status",
        [
            PaymentLinkDestination.Status.ACTIVE,
            PaymentLinkDestination.Status.INACTIVE,
            PaymentLinkDestination.Status.ARCHIVED,
        ],
    )
    def test_sets_each_supported_status(self, status):
        destination = PaymentLinkDestinationFactory.create()

        result = set_payment_link_destination_status(
            destination.pk,
            payment_link_id=destination.payment_link_id,
            status=status,
        )

        destination.refresh_from_db()
        assert result.status == status
        assert destination.status == status

    def test_rejects_unsupported_status(self):
        destination = PaymentLinkDestinationFactory.create()

        with pytest.raises(ValidationError) as exc_info:
            set_payment_link_destination_status(
                destination.pk,
                payment_link_id=destination.payment_link_id,
                status="deleted",
            )

        assert "status" in exc_info.value.message_dict

    def test_activate_destination(self):
        destination = PaymentLinkDestinationFactory.inactive()

        result = activate_payment_link_destination(
            destination.pk,
            payment_link_id=destination.payment_link_id,
        )

        destination.refresh_from_db()
        assert result.status == PaymentLinkDestination.Status.ACTIVE
        assert destination.status == PaymentLinkDestination.Status.ACTIVE

    def test_deactivate_destination(self):
        destination = PaymentLinkDestinationFactory.create(
            status=PaymentLinkDestination.Status.ACTIVE,
        )

        result = deactivate_payment_link_destination(
            destination.pk,
            payment_link_id=destination.payment_link_id,
        )

        destination.refresh_from_db()
        assert result.status == PaymentLinkDestination.Status.INACTIVE
        assert destination.status == PaymentLinkDestination.Status.INACTIVE

    def test_archive_destination(self):
        destination = PaymentLinkDestinationFactory.create()

        result = archive_payment_link_destination(
            destination.pk,
            payment_link_id=destination.payment_link_id,
        )

        destination.refresh_from_db()
        assert result.status == PaymentLinkDestination.Status.ARCHIVED
        assert destination.status == PaymentLinkDestination.Status.ARCHIVED

    def test_restore_archived_destination_as_active_by_default(self):
        destination = PaymentLinkDestinationFactory.archived()

        result = restore_payment_link_destination(
            destination.pk,
            payment_link_id=destination.payment_link_id,
        )

        destination.refresh_from_db()
        assert result.status == PaymentLinkDestination.Status.ACTIVE
        assert destination.status == PaymentLinkDestination.Status.ACTIVE

    def test_restore_archived_destination_as_inactive(self):
        destination = PaymentLinkDestinationFactory.archived()

        result = restore_payment_link_destination(
            destination.pk,
            payment_link_id=destination.payment_link_id,
            activate=False,
        )

        destination.refresh_from_db()
        assert result.status == PaymentLinkDestination.Status.INACTIVE
        assert destination.status == PaymentLinkDestination.Status.INACTIVE

    def test_rejects_restoring_non_archived_destination(self):
        destination = PaymentLinkDestinationFactory.create(
            status=PaymentLinkDestination.Status.ACTIVE,
        )

        with pytest.raises(ValidationError) as exc_info:
            restore_payment_link_destination(
                destination.pk,
                payment_link_id=destination.payment_link_id,
            )

        assert "status" in exc_info.value.message_dict

    def test_status_operation_rejects_wrong_payment_link(self):
        destination = PaymentLinkDestinationFactory.create()
        other_destination = PaymentLinkDestinationFactory.create()

        with pytest.raises(PaymentLinkDestination.DoesNotExist):
            deactivate_payment_link_destination(
                destination.pk,
                payment_link_id=other_destination.payment_link_id,
            )


class TestDestinationOrderingOperations:
    def test_reorders_all_destinations(self):
        first = PaymentLinkDestinationFactory.create(display_order=2)
        second = create_destination_for_link(
            first.payment_link,
            name="Second",
            display_order=0,
        )
        third = create_destination_for_link(
            first.payment_link,
            name="Third",
            display_order=1,
        )

        result = reorder_payment_link_destinations(
            payment_link_id=first.payment_link_id,
            destination_ids=[first.pk, second.pk, third.pk],
        )

        first.refresh_from_db()
        second.refresh_from_db()
        third.refresh_from_db()

        assert [item.pk for item in result] == [
            first.pk,
            second.pk,
            third.pk,
        ]
        assert first.display_order == 0
        assert second.display_order == 1
        assert third.display_order == 2

    def test_reordering_is_idempotent(self):
        first = PaymentLinkDestinationFactory.create(display_order=0)
        second = create_destination_for_link(
            first.payment_link,
            name="Second",
            display_order=1,
        )

        result = reorder_payment_link_destinations(
            payment_link_id=first.payment_link_id,
            destination_ids=[first.pk, second.pk],
        )

        assert [item.pk for item in result] == [first.pk, second.pk]

    def test_rejects_duplicate_destination_ids(self):
        destination = PaymentLinkDestinationFactory.create()

        with pytest.raises(ValidationError) as exc_info:
            reorder_payment_link_destinations(
                payment_link_id=destination.payment_link_id,
                destination_ids=[destination.pk, destination.pk],
            )

        assert "destination_ids" in exc_info.value.message_dict

    def test_rejects_incomplete_destination_id_list(self):
        first = PaymentLinkDestinationFactory.create()
        second = create_destination_for_link(
            first.payment_link,
            name="Second",
        )

        with pytest.raises(ValidationError) as exc_info:
            reorder_payment_link_destinations(
                payment_link_id=first.payment_link_id,
                destination_ids=[first.pk],
            )

        assert "destination_ids" in exc_info.value.message_dict

        first.refresh_from_db()
        second.refresh_from_db()
        assert first.display_order == 0
        assert second.display_order == 0

    def test_rejects_destination_ids_from_another_payment_link(self):
        destination = PaymentLinkDestinationFactory.create()
        other_destination = PaymentLinkDestinationFactory.create()

        with pytest.raises(ValidationError) as exc_info:
            reorder_payment_link_destinations(
                payment_link_id=destination.payment_link_id,
                destination_ids=[other_destination.pk],
            )

        assert "destination_ids" in exc_info.value.message_dict

    def test_rejects_empty_list_when_destinations_exist(self):
        destination = PaymentLinkDestinationFactory.create()

        with pytest.raises(ValidationError):
            reorder_payment_link_destinations(
                payment_link_id=destination.payment_link_id,
                destination_ids=[],
            )

    def test_move_destination_to_earlier_position(self):
        first = PaymentLinkDestinationFactory.create(display_order=0)
        second = create_destination_for_link(
            first.payment_link,
            name="Second",
            display_order=1,
        )
        third = create_destination_for_link(
            first.payment_link,
            name="Third",
            display_order=2,
        )

        result = move_payment_link_destination(
            third.pk,
            payment_link_id=first.payment_link_id,
            display_order=0,
        )

        assert [item.pk for item in result] == [
            third.pk,
            first.pk,
            second.pk,
        ]
        assert [item.display_order for item in result] == [0, 1, 2]

    def test_move_destination_to_later_position(self):
        first = PaymentLinkDestinationFactory.create(display_order=0)
        second = create_destination_for_link(
            first.payment_link,
            name="Second",
            display_order=1,
        )
        third = create_destination_for_link(
            first.payment_link,
            name="Third",
            display_order=2,
        )

        result = move_payment_link_destination(
            first.pk,
            payment_link_id=first.payment_link_id,
            display_order=2,
        )

        assert [item.pk for item in result] == [
            second.pk,
            third.pk,
            first.pk,
        ]
        assert [item.display_order for item in result] == [0, 1, 2]

    def test_move_destination_beyond_end_places_it_last(self):
        first = PaymentLinkDestinationFactory.create(display_order=0)
        second = create_destination_for_link(
            first.payment_link,
            name="Second",
            display_order=1,
        )

        result = move_payment_link_destination(
            first.pk,
            payment_link_id=first.payment_link_id,
            display_order=100,
        )

        assert [item.pk for item in result] == [second.pk, first.pk]
        assert [item.display_order for item in result] == [0, 1]

    def test_rejects_negative_move_position(self):
        destination = PaymentLinkDestinationFactory.create()

        with pytest.raises(ValidationError) as exc_info:
            move_payment_link_destination(
                destination.pk,
                payment_link_id=destination.payment_link_id,
                display_order=-1,
            )

        assert "display_order" in exc_info.value.message_dict

    def test_move_raises_for_missing_destination(self):
        destination = PaymentLinkDestinationFactory.create()

        with pytest.raises(PaymentLinkDestination.DoesNotExist):
            move_payment_link_destination(
                uuid4(),
                payment_link_id=destination.payment_link_id,
                display_order=0,
            )

    def test_move_rejects_destination_from_another_payment_link(self):
        destination = PaymentLinkDestinationFactory.create()
        other_destination = PaymentLinkDestinationFactory.create()

        with pytest.raises(PaymentLinkDestination.DoesNotExist):
            move_payment_link_destination(
                destination.pk,
                payment_link_id=other_destination.payment_link_id,
                display_order=0,
            )


class TestDeletePaymentLinkDestination:
    def test_deletes_destination(self):
        destination = PaymentLinkDestinationFactory.create()
        destination_id = destination.pk

        result = delete_payment_link_destination(
            destination_id,
            payment_link_id=destination.payment_link_id,
        )

        assert result is None
        assert not PaymentLinkDestination.objects.filter(
            pk=destination_id
        ).exists()

    def test_delete_raises_for_missing_destination(self):
        destination = PaymentLinkDestinationFactory.create()

        with pytest.raises(PaymentLinkDestination.DoesNotExist):
            delete_payment_link_destination(
                uuid4(),
                payment_link_id=destination.payment_link_id,
            )

    def test_delete_rejects_destination_from_another_payment_link(self):
        destination = PaymentLinkDestinationFactory.create()
        other_destination = PaymentLinkDestinationFactory.create()

        with pytest.raises(PaymentLinkDestination.DoesNotExist):
            delete_payment_link_destination(
                destination.pk,
                payment_link_id=other_destination.payment_link_id,
            )

        assert PaymentLinkDestination.objects.filter(
            pk=destination.pk
        ).exists()

    def test_deletes_all_destinations_when_ids_are_omitted(self):
        first = PaymentLinkDestinationFactory.create()
        second = create_destination_for_link(
            first.payment_link,
            name="Second",
        )
        other_link_destination = PaymentLinkDestinationFactory.create()

        count = delete_payment_link_destinations(
            payment_link_id=first.payment_link_id,
        )

        assert count == 2
        assert not PaymentLinkDestination.objects.filter(
            pk__in=[first.pk, second.pk]
        ).exists()
        assert PaymentLinkDestination.objects.filter(
            pk=other_link_destination.pk
        ).exists()

    def test_deletes_only_selected_destinations(self):
        first = PaymentLinkDestinationFactory.create()
        second = create_destination_for_link(
            first.payment_link,
            name="Second",
        )
        third = create_destination_for_link(
            first.payment_link,
            name="Third",
        )

        count = delete_payment_link_destinations(
            payment_link_id=first.payment_link_id,
            destination_ids=[first.pk, third.pk],
        )

        assert count == 2
        assert not PaymentLinkDestination.objects.filter(
            pk__in=[first.pk, third.pk]
        ).exists()
        assert PaymentLinkDestination.objects.filter(
            pk=second.pk
        ).exists()

    def test_empty_id_list_deletes_nothing(self):
        destination = PaymentLinkDestinationFactory.create()

        count = delete_payment_link_destinations(
            payment_link_id=destination.payment_link_id,
            destination_ids=[],
        )

        assert count == 0
        assert PaymentLinkDestination.objects.filter(
            pk=destination.pk
        ).exists()

    def test_selected_ids_do_not_delete_destinations_from_other_links(self):
        destination = PaymentLinkDestinationFactory.create()
        other_destination = PaymentLinkDestinationFactory.create()

        count = delete_payment_link_destinations(
            payment_link_id=destination.payment_link_id,
            destination_ids=[
                destination.pk,
                other_destination.pk,
            ],
        )

        assert count == 1
        assert not PaymentLinkDestination.objects.filter(
            pk=destination.pk
        ).exists()
        assert PaymentLinkDestination.objects.filter(
            pk=other_destination.pk
        ).exists()


class TestGetPaymentLinkDestination:
    def test_retrieves_destination_by_id(self):
        destination = PaymentLinkDestinationFactory.create()

        result = get_payment_link_destination(destination.pk)

        assert result.pk == destination.pk

    def test_retrieves_destination_with_payment_link_scope(self):
        destination = PaymentLinkDestinationFactory.create()

        result = get_payment_link_destination(
            destination.pk,
            payment_link_id=destination.payment_link_id,
        )

        assert result.pk == destination.pk

    def test_returns_destination_when_scope_is_not_supplied(self):
        destination = PaymentLinkDestinationFactory.create()

        result = get_payment_link_destination(destination.pk)

        assert result.payment_link_id == destination.payment_link_id

    def test_raises_for_missing_destination(self):
        with pytest.raises(PaymentLinkDestination.DoesNotExist):
            get_payment_link_destination(uuid4())

    def test_raises_when_destination_is_outside_supplied_scope(self):
        destination = PaymentLinkDestinationFactory.create()
        other_destination = PaymentLinkDestinationFactory.create()

        with pytest.raises(PaymentLinkDestination.DoesNotExist):
            get_payment_link_destination(
                destination.pk,
                payment_link_id=other_destination.payment_link_id,
            )


class TestListPaymentLinkDestinations:
    def test_lists_destinations_for_payment_link(self):
        destination = PaymentLinkDestinationFactory.create()
        second = create_destination_for_link(
            destination.payment_link,
            name="Second destination",
        )
        other = PaymentLinkDestinationFactory.create()

        results = list(
            list_payment_link_destinations(
                payment_link_id=destination.payment_link_id,
            )
        )

        result_ids = {item.pk for item in results}
        assert result_ids == {destination.pk, second.pk}
        assert other.pk not in result_ids

    def test_passes_supported_selector_filters(self):
        destination = PaymentLinkDestinationFactory.create(
            name="Filtered destination",
            status=PaymentLinkDestination.Status.ACTIVE,
        )
        create_destination_for_link(
            destination.payment_link,
            name="Other destination",
            status=PaymentLinkDestination.Status.INACTIVE,
        )

        results = list(
            list_payment_link_destinations(
                payment_link_id=destination.payment_link_id,
                status=PaymentLinkDestination.Status.ACTIVE,
                search="Filtered",
            )
        )

        assert [item.pk for item in results] == [destination.pk]

    def test_does_not_return_destinations_from_other_payment_links(self):
        destination = PaymentLinkDestinationFactory.create()
        other = PaymentLinkDestinationFactory.create()

        results = list(
            list_payment_link_destinations(
                payment_link_id=destination.payment_link_id,
            )
        )

        assert destination.pk in {item.pk for item in results}
        assert other.pk not in {item.pk for item in results}


class TestDuplicatePaymentLinkDestination:
    def test_duplicates_destination_configuration(self):
        source = PaymentLinkDestinationFactory.create(
            name="Original destination",
            description="Original description",
            url="https://example.com/original",
            open_in_new_tab=True,
            metadata={"campaign": "summer", "priority": 2},
            is_default=True,
            status=PaymentLinkDestination.Status.ARCHIVED,
            display_order=3,
        )

        duplicate = duplicate_payment_link_destination(
            source.pk,
            payment_link_id=source.payment_link_id,
        )

        assert duplicate.pk != source.pk
        assert duplicate.payment_link_id == source.payment_link_id
        assert duplicate.name == "Original destination (Copy)"
        assert duplicate.destination_type == source.destination_type
        assert duplicate.url == source.url
        assert duplicate.resource_type == source.resource_type
        assert duplicate.resource_id == source.resource_id
        assert duplicate.description == source.description
        assert duplicate.open_in_new_tab is True
        assert duplicate.metadata == source.metadata
        assert duplicate.status == PaymentLinkDestination.Status.ACTIVE
        assert duplicate.is_default is False
        assert duplicate.display_order == 4

    def test_duplicates_internal_destination(self):
        source = PaymentLinkDestinationFactory.product(
            resource_type="product",
            resource_id="product-789",
        )

        duplicate = duplicate_payment_link_destination(
            source.pk,
            payment_link_id=source.payment_link_id,
        )

        assert duplicate.destination_type == PaymentLinkDestination.DestinationType.PRODUCT
        assert duplicate.resource_type == source.resource_type
        assert duplicate.resource_id == source.resource_id
        assert duplicate.url == ""

    def test_uses_custom_name_and_display_order(self):
        source = PaymentLinkDestinationFactory.create(
            display_order=0,
        )

        duplicate = duplicate_payment_link_destination(
            source.pk,
            payment_link_id=source.payment_link_id,
            name="Alternative destination",
            display_order=10,
        )

        assert duplicate.name == "Alternative destination"
        assert duplicate.display_order == 10

    def test_duplicate_is_not_default_even_when_source_is_default(self):
        source = PaymentLinkDestinationFactory.create(
            is_default=True,
        )

        duplicate = duplicate_payment_link_destination(
            source.pk,
            payment_link_id=source.payment_link_id,
        )

        source.refresh_from_db()

        assert source.is_default is True
        assert duplicate.is_default is False

    def test_duplicate_metadata_is_independent_of_source_metadata(self):
        source = PaymentLinkDestinationFactory.create(
            metadata={"original": True},
        )

        duplicate = duplicate_payment_link_destination(
            source.pk,
            payment_link_id=source.payment_link_id,
        )
        duplicate.metadata["changed"] = True
        duplicate.save(update_fields={"metadata"})

        source.refresh_from_db()

        assert source.metadata == {"original": True}
        assert duplicate.metadata == {
            "original": True,
            "changed": True,
        }

    def test_raises_when_source_does_not_exist(self):
        destination = PaymentLinkDestinationFactory.create()

        with pytest.raises(PaymentLinkDestination.DoesNotExist):
            duplicate_payment_link_destination(
                uuid4(),
                payment_link_id=destination.payment_link_id,
            )

    def test_rejects_source_from_another_payment_link(self):
        source = PaymentLinkDestinationFactory.create()
        other_destination = PaymentLinkDestinationFactory.create()

        with pytest.raises(PaymentLinkDestination.DoesNotExist):
            duplicate_payment_link_destination(
                source.pk,
                payment_link_id=other_destination.payment_link_id,
            )

        assert PaymentLinkDestination.objects.filter(
            pk=source.pk
        ).exists()


class TestServiceTransactionSafety:
    def test_failed_create_does_not_clear_existing_default(self):
        existing_default = PaymentLinkDestinationFactory.create(
            is_default=True,
        )

        with pytest.raises(ValidationError):
            create_payment_link_destination(
                payment_link_id=existing_default.payment_link_id,
                name="Invalid replacement",
                url="",
                is_default=True,
            )

        existing_default.refresh_from_db()
        assert existing_default.is_default is True

    def test_failed_default_selection_does_not_change_existing_default(self):
        existing_default = PaymentLinkDestinationFactory.create(
            is_default=True,
        )

        with pytest.raises(PaymentLinkDestination.DoesNotExist):
            set_payment_link_destination_default(
                uuid4(),
                payment_link_id=existing_default.payment_link_id,
            )

        existing_default.refresh_from_db()
        assert existing_default.is_default is True

    def test_failed_reorder_does_not_partially_change_display_order(self):
        first = PaymentLinkDestinationFactory.create(display_order=0)
        second = create_destination_for_link(
            first.payment_link,
            name="Second",
            display_order=1,
        )

        with pytest.raises(ValidationError):
            reorder_payment_link_destinations(
                payment_link_id=first.payment_link_id,
                destination_ids=[first.pk, uuid4()],
            )

        first.refresh_from_db()
        second.refresh_from_db()

        assert first.display_order == 0
        assert second.display_order == 1

    def test_failed_update_does_not_persist_partial_changes(self):
        destination = PaymentLinkDestinationFactory.create()
        original_name = destination.name

        with pytest.raises(ValidationError):
            update_payment_link_destination(
                destination.pk,
                payment_link_id=destination.payment_link_id,
                name="Changed name",
                url="",
            )

        destination.refresh_from_db()
        assert destination.name == original_name