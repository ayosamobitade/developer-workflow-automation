from __future__ import annotations

from uuid import uuid4

import pytest
from django.core.exceptions import ValidationError

from core.finance.payment_links.models.destinations.payment_link_reference import (
    PaymentLinkReference,
)
from core.finance.payment_links.services.destinations.payment_link_reference_service import (
    REFERENCE_STATUS_VALUES,
    REFERENCE_UPDATE_FIELDS,
    _change_reference_status,
    _save_reference,
    _set_primary_reference,
    _validate_reference_data,
    activate_payment_link_reference,
    archive_payment_link_reference,
    clear_primary_payment_link_reference,
    create_payment_link_reference,
    deactivate_payment_link_reference,
    delete_payment_link_reference,
    get_payment_link_primary_reference,
    get_payment_link_reference,
    get_payment_link_reference_target,
    list_payment_link_references,
    merge_payment_link_reference_metadata,
    payment_link_reference_exists,
    reorder_payment_link_references,
    replace_payment_link_reference_metadata,
    set_primary_payment_link_reference,
    update_payment_link_reference,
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
def reference(payment_link):
    return PaymentLinkReferenceFactory(payment_link=payment_link)


@pytest.fixture
def primary_reference(payment_link):
    return PaymentLinkReferenceFactory(
        payment_link=payment_link,
        is_primary=True,
    )


class TestServiceConstants:
    def test_update_fields_contains_supported_mutable_fields(self):
        assert REFERENCE_UPDATE_FIELDS == {
            "name",
            "reference_type",
            "reference_code",
            "resource_type",
            "resource_id",
            "external_reference",
            "description",
            "status",
            "display_order",
            "metadata",
        }

    def test_status_values_contains_all_model_statuses(self):
        assert REFERENCE_STATUS_VALUES == {
            PaymentLinkReference.Status.ACTIVE,
            PaymentLinkReference.Status.INACTIVE,
            PaymentLinkReference.Status.ARCHIVED,
        }


class TestCreatePaymentLinkReference:
    def test_creates_reference_with_supplied_values(self, payment_link):
        reference = create_payment_link_reference(
            payment_link=payment_link,
            name="Product reference",
            reference_code="PRODUCT-001",
            reference_type=PaymentLinkReference.ReferenceType.PRODUCT,
            resource_type="product",
            resource_id="product-123",
            description="Reference for a product",
            display_order=3,
            metadata={"source": "checkout"},
        )

        assert reference.pk is not None
        assert reference.payment_link_id == payment_link.pk
        assert reference.name == "Product reference"
        assert reference.reference_code == "PRODUCT-001"
        assert reference.reference_type == PaymentLinkReference.ReferenceType.PRODUCT
        assert reference.resource_type == "product"
        assert reference.resource_id == "product-123"
        assert reference.description == "Reference for a product"
        assert reference.status == PaymentLinkReference.Status.ACTIVE
        assert reference.is_primary is False
        assert reference.display_order == 3
        assert reference.metadata == {"source": "checkout"}

    def test_creates_general_reference_with_defaults(self, payment_link):
        reference = create_payment_link_reference(
            payment_link=payment_link,
            name="General reference",
            reference_code="GENERAL-001",
        )

        assert reference.reference_type == PaymentLinkReference.ReferenceType.GENERAL
        assert reference.status == PaymentLinkReference.Status.ACTIVE
        assert reference.is_primary is False
        assert reference.display_order == 0
        assert reference.metadata == {}

    def test_none_metadata_is_normalized_to_empty_dictionary(self, payment_link):
        reference = create_payment_link_reference(
            payment_link=payment_link,
            name="Metadata reference",
            reference_code="META-001",
            metadata=None,
        )

        assert reference.metadata == {}

    def test_creates_external_reference(self, payment_link):
        reference = create_payment_link_reference(
            payment_link=payment_link,
            name="External reference",
            reference_code="EXT-CODE-001",
            reference_type=PaymentLinkReference.ReferenceType.EXTERNAL,
            external_reference="external-system-123",
        )

        assert reference.external_reference == "external-system-123"
        assert reference.has_valid_target is True

    def test_creates_primary_reference(self, payment_link):
        reference = create_payment_link_reference(
            payment_link=payment_link,
            name="Primary reference",
            reference_code="PRIMARY-001",
            is_primary=True,
        )

        assert reference.is_primary is True
        assert get_payment_link_primary_reference(payment_link.pk) == reference

    def test_new_primary_reference_demotes_existing_primary(self, payment_link):
        old_primary = PaymentLinkReferenceFactory(
            payment_link=payment_link,
            is_primary=True,
        )

        new_primary = create_payment_link_reference(
            payment_link=payment_link,
            name="New primary",
            reference_code="NEW-PRIMARY",
            is_primary=True,
        )

        old_primary.refresh_from_db()
        new_primary.refresh_from_db()

        assert old_primary.is_primary is False
        assert new_primary.is_primary is True
        assert get_payment_link_primary_reference(payment_link.pk) == new_primary

    def test_rejects_missing_payment_link(self):
        with pytest.raises(ValidationError) as exc_info:
            create_payment_link_reference(
                payment_link=None,
                name="Invalid reference",
                reference_code="INVALID-001",
            )

        assert "payment_link" in exc_info.value.message_dict

    def test_rejects_unsaved_payment_link(self):
        from core.finance.payment_links.models.core.payment_link import (
            PaymentLink,
        )

        unsaved_payment_link = PaymentLink()

        with pytest.raises(ValidationError) as exc_info:
            create_payment_link_reference(
                payment_link=unsaved_payment_link,
                name="Invalid reference",
                reference_code="INVALID-002",
            )

        assert "payment_link" in exc_info.value.message_dict

    def test_rejects_empty_reference_code(self, payment_link):
        with pytest.raises(ValidationError) as exc_info:
            create_payment_link_reference(
                payment_link=payment_link,
                name="Missing code",
                reference_code="",
            )

        assert "reference_code" in exc_info.value.message_dict

    def test_rejects_resource_type_without_resource_id(self, payment_link):
        with pytest.raises(ValidationError) as exc_info:
            create_payment_link_reference(
                payment_link=payment_link,
                name="Incomplete resource",
                reference_code="RESOURCE-001",
                resource_type="product",
            )

        assert "resource_id" in exc_info.value.message_dict

    def test_rejects_resource_id_without_resource_type(self, payment_link):
        with pytest.raises(ValidationError) as exc_info:
            create_payment_link_reference(
                payment_link=payment_link,
                name="Incomplete resource",
                reference_code="RESOURCE-002",
                resource_id="product-123",
            )

        assert "resource_type" in exc_info.value.message_dict

    def test_rejects_resource_reference_without_resource_id(self, payment_link):
        with pytest.raises(ValidationError) as exc_info:
            create_payment_link_reference(
                payment_link=payment_link,
                name="Product reference",
                reference_code="PRODUCT-INVALID",
                reference_type=PaymentLinkReference.ReferenceType.PRODUCT,
            )

        assert "resource_id" in exc_info.value.message_dict

    def test_rejects_external_reference_without_external_identifier(
        self,
        payment_link,
    ):
        with pytest.raises(ValidationError) as exc_info:
            create_payment_link_reference(
                payment_link=payment_link,
                name="External reference",
                reference_code="EXTERNAL-INVALID",
                reference_type=PaymentLinkReference.ReferenceType.EXTERNAL,
            )

        assert "external_reference" in exc_info.value.message_dict

    def test_rejects_non_dictionary_metadata(self, payment_link):
        with pytest.raises(ValidationError) as exc_info:
            create_payment_link_reference(
                payment_link=payment_link,
                name="Invalid metadata",
                reference_code="META-INVALID",
                metadata=["not", "a", "dictionary"],
            )

        assert "metadata" in exc_info.value.message_dict

    def test_rejects_duplicate_reference_code_for_same_payment_link(
        self,
        payment_link,
    ):
        PaymentLinkReferenceFactory(
            payment_link=payment_link,
            reference_code="DUPLICATE-CODE",
        )

        with pytest.raises(ValidationError):
            create_payment_link_reference(
                payment_link=payment_link,
                name="Duplicate reference",
                reference_code="DUPLICATE-CODE",
            )

    def test_allows_same_reference_code_for_different_payment_links(
        self,
        payment_link,
    ):
        other_payment_link = PaymentLinkFactory()

        first = create_payment_link_reference(
            payment_link=payment_link,
            name="First reference",
            reference_code="SHARED-CODE",
        )
        second = create_payment_link_reference(
            payment_link=other_payment_link,
            name="Second reference",
            reference_code="SHARED-CODE",
        )

        assert first.reference_code == second.reference_code
        assert first.payment_link_id != second.payment_link_id


class TestUpdatePaymentLinkReference:
    def test_updates_multiple_supported_fields(self, reference):
        updated = update_payment_link_reference(
            reference.pk,
            name="Updated name",
            description="Updated description",
            display_order=5,
            metadata={"updated": True},
        )

        reference.refresh_from_db()

        assert updated.pk == reference.pk
        assert reference.name == "Updated name"
        assert reference.description == "Updated description"
        assert reference.display_order == 5
        assert reference.metadata == {"updated": True}

    def test_accepts_changes_dictionary(self, reference):
        updated = update_payment_link_reference(
            reference.pk,
            changes={
                "name": "Dictionary update",
                "description": "Updated through changes",
            },
        )

        assert updated.name == "Dictionary update"
        assert updated.description == "Updated through changes"

    def test_keyword_changes_override_changes_dictionary(self, reference):
        updated = update_payment_link_reference(
            reference.pk,
            changes={"name": "Original update"},
            name="Keyword update",
        )

        assert updated.name == "Keyword update"

    def test_returns_unchanged_reference_when_no_fields_are_supplied(
        self,
        reference,
    ):
        updated = update_payment_link_reference(reference.pk)

        assert updated.pk == reference.pk
        assert updated.name == reference.name

    @pytest.mark.parametrize(
        "unsupported_field,value",
        [
            ("payment_link", None),
            ("payment_link_id", uuid4()),
            ("id", uuid4()),
            ("pk", uuid4()),
            ("is_primary", True),
            ("created_at", None),
            ("updated_at", None),
            ("unknown_field", "value"),
        ],
    )
    def test_rejects_unsupported_fields(self, reference, unsupported_field, value):
        with pytest.raises(ValidationError) as exc_info:
            update_payment_link_reference(
                reference.pk,
                **{unsupported_field: value},
            )

        assert "fields" in exc_info.value.message_dict

    def test_rejects_missing_reference(self):
        with pytest.raises(ValidationError) as exc_info:
            update_payment_link_reference(uuid4(), name="Missing")

        assert "reference" in exc_info.value.message_dict

    def test_validates_updated_reference_data(self, reference):
        with pytest.raises(ValidationError) as exc_info:
            update_payment_link_reference(
                reference.pk,
                resource_type="product",
                resource_id="",
            )

        assert "resource_id" in exc_info.value.message_dict

        reference.refresh_from_db()
        assert reference.resource_type == ""

    def test_rejects_duplicate_reference_code(self, payment_link):
        first = PaymentLinkReferenceFactory(
            payment_link=payment_link,
            reference_code="EXISTING-CODE",
        )
        second = PaymentLinkReferenceFactory(
            payment_link=payment_link,
            reference_code="ANOTHER-CODE",
        )

        with pytest.raises(ValidationError):
            update_payment_link_reference(
                second.pk,
                reference_code=first.reference_code,
            )

        second.refresh_from_db()
        assert second.reference_code == "ANOTHER-CODE"

    def test_updates_reference_type_and_valid_resource_fields(self, reference):
        updated = update_payment_link_reference(
            reference.pk,
            reference_type=PaymentLinkReference.ReferenceType.COURSE,
            resource_type="course",
            resource_id="course-123",
        )

        assert updated.reference_type == PaymentLinkReference.ReferenceType.COURSE
        assert updated.resource_type == "course"
        assert updated.resource_id == "course-123"

    def test_updates_status(self, reference):
        updated = update_payment_link_reference(
            reference.pk,
            status=PaymentLinkReference.Status.INACTIVE,
        )

        assert updated.status == PaymentLinkReference.Status.INACTIVE


class TestPrimaryReferenceOperations:
    def test_sets_reference_as_primary(self, payment_link):
        reference = PaymentLinkReferenceFactory(payment_link=payment_link)

        updated = set_primary_payment_link_reference(reference.pk)

        reference.refresh_from_db()
        assert updated.is_primary is True
        assert reference.is_primary is True

    def test_demotes_previous_primary_reference(self, payment_link):
        previous = PaymentLinkReferenceFactory(
            payment_link=payment_link,
            is_primary=True,
        )
        replacement = PaymentLinkReferenceFactory(payment_link=payment_link)

        result = set_primary_payment_link_reference(replacement.pk)

        previous.refresh_from_db()
        replacement.refresh_from_db()

        assert result.pk == replacement.pk
        assert previous.is_primary is False
        assert replacement.is_primary is True

    def test_setting_existing_primary_is_idempotent(self, primary_reference):
        updated = set_primary_payment_link_reference(primary_reference.pk)

        primary_reference.refresh_from_db()

        assert updated.pk == primary_reference.pk
        assert primary_reference.is_primary is True

    def test_rejects_missing_reference(self):
        with pytest.raises(ValidationError) as exc_info:
            set_primary_payment_link_reference(uuid4())

        assert "reference" in exc_info.value.message_dict

    def test_clears_primary_reference(self, primary_reference):
        result = clear_primary_payment_link_reference(
            primary_reference.payment_link_id,
        )

        primary_reference.refresh_from_db()

        assert result.pk == primary_reference.pk
        assert primary_reference.is_primary is False

    def test_returns_none_when_no_primary_reference_exists(self, payment_link):
        assert clear_primary_payment_link_reference(payment_link.pk) is None

    def test_primary_lookup_returns_none_when_missing(self, payment_link):
        assert get_payment_link_primary_reference(payment_link.pk) is None

    def test_primary_lookup_returns_existing_primary(self, primary_reference):
        result = get_payment_link_primary_reference(
            primary_reference.payment_link_id,
        )

        assert result.pk == primary_reference.pk

    def test_internal_primary_helper_rejects_missing_payment_link(self):
        reference = PaymentLinkReference()

        with pytest.raises(ValidationError) as exc_info:
            _set_primary_reference(reference)

        assert "payment_link" in exc_info.value.message_dict


class TestReferenceStatusOperations:
    def test_activates_inactive_reference(self):
        reference = PaymentLinkReferenceFactory(
            status=PaymentLinkReference.Status.INACTIVE,
        )

        updated = activate_payment_link_reference(reference.pk)

        reference.refresh_from_db()
        assert updated.status == PaymentLinkReference.Status.ACTIVE
        assert reference.status == PaymentLinkReference.Status.ACTIVE

    def test_activation_is_idempotent(self, reference):
        updated = activate_payment_link_reference(reference.pk)

        assert updated.status == PaymentLinkReference.Status.ACTIVE

    def test_deactivates_active_reference(self, reference):
        updated = deactivate_payment_link_reference(reference.pk)

        reference.refresh_from_db()
        assert updated.status == PaymentLinkReference.Status.INACTIVE
        assert reference.status == PaymentLinkReference.Status.INACTIVE

    def test_deactivation_clears_primary_designation(self, primary_reference):
        updated = deactivate_payment_link_reference(primary_reference.pk)

        primary_reference.refresh_from_db()

        assert updated.status == PaymentLinkReference.Status.INACTIVE
        assert primary_reference.is_primary is False

    def test_archives_reference(self, reference):
        updated = archive_payment_link_reference(reference.pk)

        reference.refresh_from_db()
        assert updated.status == PaymentLinkReference.Status.ARCHIVED
        assert reference.status == PaymentLinkReference.Status.ARCHIVED

    def test_archiving_clears_primary_designation(self, primary_reference):
        updated = archive_payment_link_reference(primary_reference.pk)

        primary_reference.refresh_from_db()

        assert updated.status == PaymentLinkReference.Status.ARCHIVED
        assert primary_reference.is_primary is False

    def test_deactivating_already_inactive_reference_is_idempotent(self):
        reference = PaymentLinkReferenceFactory(
            status=PaymentLinkReference.Status.INACTIVE,
        )

        updated = deactivate_payment_link_reference(reference.pk)

        assert updated.status == PaymentLinkReference.Status.INACTIVE

    def test_archiving_already_archived_reference_is_idempotent(self):
        reference = PaymentLinkReferenceFactory(
            status=PaymentLinkReference.Status.ARCHIVED,
        )

        updated = archive_payment_link_reference(reference.pk)

        assert updated.status == PaymentLinkReference.Status.ARCHIVED

    def test_rejects_missing_reference_for_activation(self):
        with pytest.raises(ValidationError):
            activate_payment_link_reference(uuid4())

    def test_rejects_missing_reference_for_deactivation(self):
        with pytest.raises(ValidationError):
            deactivate_payment_link_reference(uuid4())

    def test_rejects_missing_reference_for_archiving(self):
        with pytest.raises(ValidationError):
            archive_payment_link_reference(uuid4())

    @pytest.mark.parametrize(
        "status",
        ["unknown", "", None],
    )
    def test_internal_status_change_rejects_invalid_status(
        self,
        reference,
        status,
    ):
        with pytest.raises(ValidationError) as exc_info:
            _change_reference_status(reference.pk, status)

        assert "status" in exc_info.value.message_dict

    def test_internal_status_change_returns_unchanged_reference(
        self,
        reference,
    ):
        updated = _change_reference_status(
            reference.pk,
            PaymentLinkReference.Status.ACTIVE,
        )

        assert updated.pk == reference.pk
        assert updated.status == PaymentLinkReference.Status.ACTIVE


class TestDeletePaymentLinkReference:
    def test_deletes_existing_reference(self, reference):
        reference_id = reference.pk

        result = delete_payment_link_reference(reference_id)

        assert result is True
        assert not PaymentLinkReference.objects.filter(pk=reference_id).exists()

    def test_returns_false_for_missing_reference(self):
        assert delete_payment_link_reference(uuid4()) is False

    def test_deleting_reference_does_not_delete_payment_link(self, reference):
        payment_link = reference.payment_link

        delete_payment_link_reference(reference.pk)

        assert payment_link.__class__.objects.filter(
            pk=payment_link.pk,
        ).exists()


class TestReferenceRetrieval:
    def test_gets_reference_by_id(self, reference):
        result = get_payment_link_reference(reference.pk)

        assert result.pk == reference.pk

    def test_returns_none_for_missing_reference(self):
        assert get_payment_link_reference(uuid4()) is None

    def test_accepts_custom_queryset(self, reference):
        result = get_payment_link_reference(
            reference.pk,
            queryset=PaymentLinkReference.objects.filter(
                status=PaymentLinkReference.Status.ACTIVE,
            ),
        )

        assert result.pk == reference.pk

    def test_lists_references_using_selector_filters(self, payment_link):
        matching = PaymentLinkReferenceFactory(
            payment_link=payment_link,
            status=PaymentLinkReference.Status.ACTIVE,
        )
        PaymentLinkReferenceFactory(
            payment_link=payment_link,
            status=PaymentLinkReference.Status.INACTIVE,
        )

        results = list_payment_link_references(
            payment_link_id=payment_link.pk,
            status=PaymentLinkReference.Status.ACTIVE,
        )

        assert list(results) == [matching]

    def test_list_returns_queryset(self, reference):
        results = list_payment_link_references(
            payment_link_id=reference.payment_link_id,
        )

        assert isinstance(results, QuerySet)
        assert reference in results

    def test_gets_internal_resource_target(self):
        reference = PaymentLinkReferenceFactory(
            reference_type=PaymentLinkReference.ReferenceType.PRODUCT,
            resource_type="product",
            resource_id="product-123",
            external_reference="external-123",
        )

        assert get_payment_link_reference_target(reference.pk) == "product-123"

    def test_gets_external_target(self):
        reference = PaymentLinkReferenceFactory(
            reference_type=PaymentLinkReference.ReferenceType.EXTERNAL,
            external_reference="external-123",
        )

        assert get_payment_link_reference_target(reference.pk) == "external-123"

    def test_uses_reference_code_as_target_fallback(self, reference):
        assert get_payment_link_reference_target(reference.pk) == reference.reference_code

    def test_target_lookup_returns_none_for_missing_reference(self):
        assert get_payment_link_reference_target(uuid4()) is None

    def test_exists_returns_true_for_existing_reference(self, reference):
        assert payment_link_reference_exists(reference.pk) is True

    def test_exists_returns_false_for_missing_reference(self):
        assert payment_link_reference_exists(uuid4()) is False


class TestReorderPaymentLinkReferences:
    def test_reorders_references_consecutively(self, payment_link):
        first = PaymentLinkReferenceFactory(
            payment_link=payment_link,
            display_order=10,
        )
        second = PaymentLinkReferenceFactory(
            payment_link=payment_link,
            display_order=20,
        )
        third = PaymentLinkReferenceFactory(
            payment_link=payment_link,
            display_order=30,
        )

        result = reorder_payment_link_references(
            payment_link.pk,
            [third.pk, first.pk, second.pk],
        )

        first.refresh_from_db()
        second.refresh_from_db()
        third.refresh_from_db()

        assert [item.pk for item in result] == [
            third.pk,
            first.pk,
            second.pk,
        ]
        assert third.display_order == 0
        assert first.display_order == 1
        assert second.display_order == 2

    def test_returns_empty_list_for_empty_input(self, payment_link):
        assert reorder_payment_link_references(payment_link.pk, []) == []

    def test_removes_duplicate_ids_from_input(self, payment_link):
        first = PaymentLinkReferenceFactory(payment_link=payment_link)
        second = PaymentLinkReferenceFactory(payment_link=payment_link)

        result = reorder_payment_link_references(
            payment_link.pk,
            [first.pk, first.pk, second.pk],
        )

        assert [item.pk for item in result] == [first.pk, second.pk]
        first.refresh_from_db()
        second.refresh_from_db()
        assert first.display_order == 0
        assert second.display_order == 1

    def test_rejects_reference_from_another_payment_link(self, payment_link):
        reference = PaymentLinkReferenceFactory(
            payment_link=PaymentLinkFactory(),
        )

        with pytest.raises(ValidationError) as exc_info:
            reorder_payment_link_references(
                payment_link.pk,
                [reference.pk],
            )

        assert "reference_ids" in exc_info.value.message_dict

    def test_rejects_nonexistent_reference_id(self, payment_link):
        with pytest.raises(ValidationError) as exc_info:
            reorder_payment_link_references(
                payment_link.pk,
                [uuid4()],
            )

        assert "reference_ids" in exc_info.value.message_dict

    def test_does_not_change_positions_when_validation_fails(self, payment_link):
        reference = PaymentLinkReferenceFactory(
            payment_link=payment_link,
            display_order=8,
        )

        with pytest.raises(ValidationError):
            reorder_payment_link_references(
                payment_link.pk,
                [reference.pk, uuid4()],
            )

        reference.refresh_from_db()
        assert reference.display_order == 8

    def test_references_not_in_input_keep_their_positions(self, payment_link):
        first = PaymentLinkReferenceFactory(
            payment_link=payment_link,
            display_order=4,
        )
        omitted = PaymentLinkReferenceFactory(
            payment_link=payment_link,
            display_order=9,
        )
        second = PaymentLinkReferenceFactory(
            payment_link=payment_link,
            display_order=12,
        )

        reorder_payment_link_references(
            payment_link.pk,
            [second.pk, first.pk],
        )

        omitted.refresh_from_db()
        assert omitted.display_order == 9


class TestReferenceMetadataOperations:
    def test_replaces_metadata(self, reference):
        reference.metadata = {
            "old": True,
            "shared": "old",
        }
        reference.save(update_fields=["metadata"])

        updated = replace_payment_link_reference_metadata(
            reference.pk,
            {
                "new": True,
                "shared": "new",
            },
        )

        reference.refresh_from_db()

        assert updated.metadata == {
            "new": True,
            "shared": "new",
        }
        assert reference.metadata == {
            "new": True,
            "shared": "new",
        }

    def test_rejects_non_dictionary_metadata_for_replacement(self, reference):
        with pytest.raises(ValidationError) as exc_info:
            replace_payment_link_reference_metadata(
                reference.pk,
                ["invalid"],
            )

        assert "metadata" in exc_info.value.message_dict

    def test_merges_metadata(self, reference):
        reference.metadata = {
            "existing": "preserved",
            "shared": "old",
        }
        reference.save(update_fields=["metadata"])

        updated = merge_payment_link_reference_metadata(
            reference.pk,
            {
                "added": True,
                "shared": "new",
            },
        )

        reference.refresh_from_db()

        assert updated.metadata == {
            "existing": "preserved",
            "shared": "new",
            "added": True,
        }
        assert reference.metadata == updated.metadata

    def test_merge_overwrites_existing_keys(self, reference):
        reference.metadata = {"key": "old"}
        reference.save(update_fields=["metadata"])

        updated = merge_payment_link_reference_metadata(
            reference.pk,
            {"key": "new"},
        )

        assert updated.metadata == {"key": "new"}

    def test_merge_with_empty_dictionary_preserves_existing_metadata(
        self,
        reference,
    ):
        reference.metadata = {"existing": True}
        reference.save(update_fields=["metadata"])

        updated = merge_payment_link_reference_metadata(
            reference.pk,
            {},
        )

        assert updated.metadata == {"existing": True}

    def test_rejects_non_dictionary_metadata_for_merge(self, reference):
        with pytest.raises(ValidationError) as exc_info:
            merge_payment_link_reference_metadata(
                reference.pk,
                "invalid",
            )

        assert "metadata" in exc_info.value.message_dict

    def test_rejects_missing_reference_for_replacement(self):
        with pytest.raises(ValidationError) as exc_info:
            replace_payment_link_reference_metadata(
                uuid4(),
                {"key": "value"},
            )

        assert "reference" in exc_info.value.message_dict

    def test_rejects_missing_reference_for_merge(self):
        with pytest.raises(ValidationError) as exc_info:
            merge_payment_link_reference_metadata(
                uuid4(),
                {"key": "value"},
            )

        assert "reference" in exc_info.value.message_dict


class TestInternalValidationAndPersistenceHelpers:
    def test_validate_reference_data_accepts_valid_reference(self, reference):
        _validate_reference_data(reference)

    def test_validate_reference_data_supports_excluded_fields(self, reference):
        reference.name = ""

        _validate_reference_data(
            reference,
            exclude=["name"],
        )

    def test_save_reference_returns_saved_instance(self, reference):
        reference.name = "Saved through helper"

        result = _save_reference(
            reference,
            update_fields=["name"],
        )

        assert result.pk == reference.pk
        reference.refresh_from_db()
        assert reference.name == "Saved through helper"

    def test_save_reference_without_update_fields(self, reference):
        reference.name = "Full save"

        result = _save_reference(reference)

        reference.refresh_from_db()
        assert result.pk == reference.pk
        assert reference.name == "Full save"


class TestReferenceIsolation:
    def test_updates_do_not_affect_another_payment_link(self):
        first_link = PaymentLinkFactory()
        second_link = PaymentLinkFactory()

        first_reference = PaymentLinkReferenceFactory(
            payment_link=first_link,
            name="First reference",
        )
        second_reference = PaymentLinkReferenceFactory(
            payment_link=second_link,
            name="Second reference",
        )

        update_payment_link_reference(
            first_reference.pk,
            name="Updated first reference",
        )

        first_reference.refresh_from_db()
        second_reference.refresh_from_db()

        assert first_reference.name == "Updated first reference"
        assert second_reference.name == "Second reference"

    def test_primary_references_are_independent_per_payment_link(self):
        first_link = PaymentLinkFactory()
        second_link = PaymentLinkFactory()

        first_primary = PaymentLinkReferenceFactory(
            payment_link=first_link,
            is_primary=True,
        )
        second_primary = PaymentLinkReferenceFactory(
            payment_link=second_link,
            is_primary=True,
        )

        replacement = PaymentLinkReferenceFactory(payment_link=first_link)

        set_primary_payment_link_reference(replacement.pk)

        first_primary.refresh_from_db()
        second_primary.refresh_from_db()

        assert first_primary.is_primary is False
        assert replacement.is_primary is True
        assert second_primary.is_primary is True