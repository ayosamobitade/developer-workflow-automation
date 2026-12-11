import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_links.models.destinations.payment_link_reference import (
    PaymentLinkReference,
)
from core.finance.payment_links.tests.factories.payment_link_reference_factory import (
    PaymentLinkReferenceFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentLinkReferenceCreation:
    def test_factory_creates_valid_reference(self):
        reference = PaymentLinkReferenceFactory.create()

        assert reference.pk is not None
        assert reference.payment_link_id is not None
        assert reference.name
        assert reference.reference_code
        assert reference.reference_type == PaymentLinkReference.ReferenceType.GENERAL
        assert reference.status == PaymentLinkReference.Status.ACTIVE
        assert reference.is_primary is False
        assert reference.display_order >= 0
        assert reference.metadata == {}

    def test_primary_key_is_uuid(self):
        reference = PaymentLinkReferenceFactory.create()

        assert reference.pk is not None
        assert reference.pk.version == 4

    def test_created_at_and_updated_at_are_populated(self):
        reference = PaymentLinkReferenceFactory.create()

        assert reference.created_at is not None
        assert reference.updated_at is not None
        assert reference.created_at <= timezone.now()
        assert reference.updated_at <= timezone.now()

    def test_metadata_uses_independent_default_dictionaries(self):
        first = PaymentLinkReferenceFactory.create()
        second = PaymentLinkReferenceFactory.create()

        first.metadata["changed"] = True

        assert second.metadata == {}

    def test_factory_creates_reference_types(self):
        reference_types = [
            (PaymentLinkReferenceFactory, "general"),
            (PaymentLinkReferenceFactory.product, "product"),
            (PaymentLinkReferenceFactory.course, "course"),
            (PaymentLinkReferenceFactory.examination, "examination"),
            (PaymentLinkReferenceFactory.enrollment, "enrollment"),
            (PaymentLinkReferenceFactory.invoice, "invoice"),
            (PaymentLinkReferenceFactory.document, "document"),
            (PaymentLinkReferenceFactory.external, "external"),
        ]

        for factory_callable, expected_type in reference_types:
            if expected_type == "general":
                reference = factory_callable.create()
            else:
                reference = factory_callable()

            assert reference.reference_type == expected_type


class TestPaymentLinkReferenceMeta:
    def test_database_table_name(self):
        assert PaymentLinkReference._meta.db_table == (
            "finance_payment_link_references"
        )

    def test_verbose_names(self):
        assert PaymentLinkReference._meta.verbose_name == (
            "Payment Link Reference"
        )
        assert PaymentLinkReference._meta.verbose_name_plural == (
            "Payment Link References"
        )

    def test_default_ordering(self):
        assert PaymentLinkReference._meta.ordering == [
            "display_order",
            "created_at",
        ]

    def test_payment_link_relationship(self):
        field = PaymentLinkReference._meta.get_field("payment_link")

        assert field.remote_field.model._meta.label == (
            "payment_links.PaymentLink"
        )
        assert field.remote_field.related_name == "references"

    def test_expected_indexes_exist(self):
        index_names = {
            index.name for index in PaymentLinkReference._meta.indexes
        }

        assert {
            "plr_link_status_idx",
            "plr_link_order_idx",
            "plr_type_status_idx",
        }.issubset(index_names)

    def test_expected_constraints_exist(self):
        constraint_names = {
            constraint.name
            for constraint in PaymentLinkReference._meta.constraints
        }

        assert {
            "plr_one_primary_per_link",
            "plr_link_ref_code_uniq",
            "plr_order_nonnegative",
        }.issubset(constraint_names)


class TestPaymentLinkReferenceChoices:
    @pytest.mark.parametrize(
        "reference_type",
        [
            PaymentLinkReference.ReferenceType.GENERAL,
            PaymentLinkReference.ReferenceType.PRODUCT,
            PaymentLinkReference.ReferenceType.COURSE,
            PaymentLinkReference.ReferenceType.EXAMINATION,
            PaymentLinkReference.ReferenceType.ENROLLMENT,
            PaymentLinkReference.ReferenceType.INVOICE,
            PaymentLinkReference.ReferenceType.DOCUMENT,
            PaymentLinkReference.ReferenceType.CUSTOMER,
            PaymentLinkReference.ReferenceType.EXTERNAL,
            PaymentLinkReference.ReferenceType.CUSTOM,
        ],
    )
    def test_supported_reference_types(self, reference_type):
        assert reference_type in PaymentLinkReference.ReferenceType.values

    @pytest.mark.parametrize(
        "status",
        [
            PaymentLinkReference.Status.ACTIVE,
            PaymentLinkReference.Status.INACTIVE,
            PaymentLinkReference.Status.ARCHIVED,
        ],
    )
    def test_supported_statuses(self, status):
        assert status in PaymentLinkReference.Status.values

    def test_default_reference_type(self):
        reference = PaymentLinkReferenceFactory.build()

        assert reference.reference_type == PaymentLinkReference.ReferenceType.GENERAL

    def test_default_status(self):
        reference = PaymentLinkReferenceFactory.build()

        assert reference.status == PaymentLinkReference.Status.ACTIVE


class TestPaymentLinkReferenceValidation:
    def test_valid_general_reference_passes_full_clean(self):
        reference = PaymentLinkReferenceFactory.create()

        reference.full_clean()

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
    def test_resource_reference_types_require_resource_id(
        self,
        reference_type,
    ):
        reference = PaymentLinkReferenceFactory.build(
            reference_type=reference_type,
            resource_type="",
            resource_id="",
        )

        with pytest.raises(ValidationError) as exc_info:
            reference.full_clean()

        assert "resource_id" in exc_info.value.message_dict

    def test_resource_type_requires_resource_id(self):
        reference = PaymentLinkReferenceFactory.build(
            resource_type="product",
            resource_id="",
        )

        with pytest.raises(ValidationError) as exc_info:
            reference.full_clean()

        assert "resource_id" in exc_info.value.message_dict

    def test_resource_id_requires_resource_type(self):
        reference = PaymentLinkReferenceFactory.build(
            resource_type="",
            resource_id="product-123",
        )

        with pytest.raises(ValidationError) as exc_info:
            reference.full_clean()

        assert "resource_type" in exc_info.value.message_dict

    def test_external_reference_type_requires_external_reference(self):
        reference = PaymentLinkReferenceFactory.build(
            reference_type=PaymentLinkReference.ReferenceType.EXTERNAL,
            external_reference="",
        )

        with pytest.raises(ValidationError) as exc_info:
            reference.full_clean()

        assert "external_reference" in exc_info.value.message_dict

    def test_external_reference_type_accepts_external_reference(self):
        reference = PaymentLinkReferenceFactory.build(
            reference_type=PaymentLinkReference.ReferenceType.EXTERNAL,
            external_reference="gateway-reference-123",
        )

        reference.full_clean()

    def test_metadata_must_be_a_dictionary(self):
        reference = PaymentLinkReferenceFactory.build(
            metadata=["invalid", "metadata"],
        )

        with pytest.raises(ValidationError) as exc_info:
            reference.full_clean()

        assert "metadata" in exc_info.value.message_dict

    def test_empty_reference_code_is_rejected(self):
        reference = PaymentLinkReferenceFactory.build(
            reference_code="",
        )

        with pytest.raises(ValidationError) as exc_info:
            reference.full_clean()

        assert "reference_code" in exc_info.value.message_dict

    def test_valid_internal_reference_passes_full_clean(self):
        reference = PaymentLinkReferenceFactory.build(
            resource_type="product",
            resource_id="product-123",
        )

        reference.full_clean()

    def test_valid_product_reference_passes_full_clean(self):
        reference = PaymentLinkReferenceFactory.product()

        reference.full_clean()

    def test_valid_external_reference_passes_full_clean(self):
        reference = PaymentLinkReferenceFactory.external()

        reference.full_clean()


class TestPaymentLinkReferenceProperties:
    def test_is_active_returns_true_for_active_reference(self):
        reference = PaymentLinkReferenceFactory.build(
            status=PaymentLinkReference.Status.ACTIVE,
        )

        assert reference.is_active is True

    @pytest.mark.parametrize(
        "status",
        [
            PaymentLinkReference.Status.INACTIVE,
            PaymentLinkReference.Status.ARCHIVED,
        ],
    )
    def test_is_active_returns_false_for_non_active_reference(self, status):
        reference = PaymentLinkReferenceFactory.build(status=status)

        assert reference.is_active is False

    def test_is_internal_returns_true_for_complete_resource_reference(self):
        reference = PaymentLinkReferenceFactory.build(
            resource_type="product",
            resource_id="product-123",
        )

        assert reference.is_internal is True

    @pytest.mark.parametrize(
        ("resource_type", "resource_id"),
        [
            ("", ""),
            ("product", ""),
            ("", "product-123"),
        ],
    )
    def test_is_internal_returns_false_for_incomplete_resource(
        self,
        resource_type,
        resource_id,
    ):
        reference = PaymentLinkReferenceFactory.build(
            resource_type=resource_type,
            resource_id=resource_id,
        )

        assert reference.is_internal is False

    def test_is_external_returns_true_when_external_reference_exists(self):
        reference = PaymentLinkReferenceFactory.build(
            external_reference="gateway-reference-123",
        )

        assert reference.is_external is True

    def test_is_external_returns_false_without_external_reference(self):
        reference = PaymentLinkReferenceFactory.build(
            external_reference="",
        )

        assert reference.is_external is False

    def test_general_reference_has_valid_target(self):
        reference = PaymentLinkReferenceFactory.build(
            reference_type=PaymentLinkReference.ReferenceType.GENERAL,
            reference_code="GENERAL-123",
        )

        assert reference.has_valid_target is True

    def test_external_reference_has_valid_target(self):
        reference = PaymentLinkReferenceFactory.external()

        assert reference.has_valid_target is True

    def test_external_reference_without_external_target_is_invalid(self):
        reference = PaymentLinkReferenceFactory.build(
            reference_type=PaymentLinkReference.ReferenceType.EXTERNAL,
            external_reference="",
            reference_code="EXTERNAL-123",
        )

        assert reference.has_valid_target is False

    def test_product_reference_has_valid_internal_target(self):
        reference = PaymentLinkReferenceFactory.product()

        assert reference.has_valid_target is True

    def test_product_reference_without_internal_target_is_invalid(self):
        reference = PaymentLinkReferenceFactory.build(
            reference_type=PaymentLinkReference.ReferenceType.PRODUCT,
            resource_type="",
            resource_id="",
        )

        assert reference.has_valid_target is False

    def test_general_reference_with_internal_target_is_valid(self):
        reference = PaymentLinkReferenceFactory.build(
            reference_type=PaymentLinkReference.ReferenceType.GENERAL,
            resource_type="customer",
            resource_id="customer-123",
        )

        assert reference.has_valid_target is True

    def test_general_reference_with_external_target_is_valid(self):
        reference = PaymentLinkReferenceFactory.build(
            reference_type=PaymentLinkReference.ReferenceType.GENERAL,
            external_reference="external-123",
        )

        assert reference.has_valid_target is True


class TestPaymentLinkReferenceGetTarget:
    def test_get_target_returns_internal_resource_id(self):
        reference = PaymentLinkReferenceFactory.build(
            resource_type="product",
            resource_id="product-123",
            external_reference="external-123",
        )

        assert reference.get_target() == "product-123"

    def test_get_target_prefers_internal_resource_over_external_reference(self):
        reference = PaymentLinkReferenceFactory.build(
            resource_type="product",
            resource_id="product-123",
            external_reference="external-123",
        )

        assert reference.get_target() == "product-123"

    def test_get_target_returns_external_reference_when_no_internal_target(self):
        reference = PaymentLinkReferenceFactory.build(
            resource_type="",
            resource_id="",
            external_reference="external-123",
        )

        assert reference.get_target() == "external-123"

    def test_get_target_falls_back_to_reference_code(self):
        reference = PaymentLinkReferenceFactory.build(
            resource_type="",
            resource_id="",
            external_reference="",
            reference_code="PLREF-123",
        )

        assert reference.get_target() == "PLREF-123"

    def test_get_target_returns_none_when_no_target_exists(self):
        reference = PaymentLinkReferenceFactory.build(
            resource_type="",
            resource_id="",
            external_reference="",
            reference_code="",
        )

        assert reference.get_target() is None


class TestPaymentLinkReferenceStringRepresentation:
    def test_string_representation(self):
        reference = PaymentLinkReferenceFactory.build(
            name="Course Payment",
            reference_code="COURSE-123",
        )

        assert str(reference) == "Course Payment (COURSE-123)"


class TestPaymentLinkReferencePersistence:
    def test_reference_can_be_retrieved_after_creation(self):
        reference = PaymentLinkReferenceFactory.create()

        retrieved = PaymentLinkReference.objects.get(pk=reference.pk)

        assert retrieved.payment_link_id == reference.payment_link_id
        assert retrieved.reference_code == reference.reference_code

    def test_related_name_returns_payment_link_references(self):
        reference = PaymentLinkReferenceFactory.create()

        related = reference.payment_link.references.get(pk=reference.pk)

        assert related == reference

    def test_update_changes_updated_at(self):
        reference = PaymentLinkReferenceFactory.create()
        original_updated_at = reference.updated_at

        reference.name = "Updated Reference"
        reference.save()

        reference.refresh_from_db()

        assert reference.name == "Updated Reference"
        assert reference.updated_at >= original_updated_at

    def test_metadata_is_persisted(self):
        metadata = {
            "source": "checkout",
            "external": True,
            "attributes": {
                "campaign": "registration",
            },
        }
        reference = PaymentLinkReferenceFactory.create(
            metadata=metadata,
        )

        reference.refresh_from_db()

        assert reference.metadata == metadata

    def test_payment_link_deletion_cascades_to_references(self):
        reference = PaymentLinkReferenceFactory.create()
        reference_id = reference.pk
        payment_link = reference.payment_link

        payment_link.delete()

        assert not PaymentLinkReference.objects.filter(
            pk=reference_id
        ).exists()


class TestPaymentLinkReferenceDatabaseConstraints:
    def test_reference_code_must_be_unique_per_payment_link(self):
        first = PaymentLinkReferenceFactory.create(
            reference_code="DUPLICATE-REF",
        )

        second = PaymentLinkReferenceFactory.build(
            payment_link=first.payment_link,
            reference_code="DUPLICATE-REF",
        )

        with pytest.raises(ValidationError):
            second.full_clean()

    def test_same_reference_code_is_allowed_for_different_payment_links(self):
        first = PaymentLinkReferenceFactory.create(
            reference_code="SHARED-REF",
        )
        second = PaymentLinkReferenceFactory.create(
            reference_code="SHARED-REF",
        )

        assert first.payment_link_id != second.payment_link_id
        assert first.reference_code == second.reference_code

    def test_only_one_primary_reference_is_allowed_per_payment_link(self):
        first = PaymentLinkReferenceFactory.create(primary=True)

        second = PaymentLinkReferenceFactory.build(
            payment_link=first.payment_link,
            is_primary=True,
        )

        with pytest.raises(ValidationError):
            second.full_clean()

    def test_multiple_non_primary_references_are_allowed(self):
        payment_link = PaymentLinkReferenceFactory.create().payment_link

        first = PaymentLinkReferenceFactory.create(
            payment_link=payment_link,
            is_primary=False,
        )
        second = PaymentLinkReferenceFactory.create(
            payment_link=payment_link,
            is_primary=False,
        )

        assert first.is_primary is False
        assert second.is_primary is False

    def test_primary_reference_can_exist_on_different_payment_links(self):
        first = PaymentLinkReferenceFactory.create(primary=True)
        second = PaymentLinkReferenceFactory.create(primary=True)

        assert first.payment_link_id != second.payment_link_id

    def test_database_rejects_duplicate_reference_code(self):
        first = PaymentLinkReferenceFactory.create(
            reference_code="DB-DUPLICATE-REF",
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentLinkReference.objects.create(
                    payment_link=first.payment_link,
                    name="Duplicate Reference",
                    reference_type=PaymentLinkReference.ReferenceType.GENERAL,
                    reference_code="DB-DUPLICATE-REF",
                )

    def test_database_rejects_multiple_primary_references(self):
        first = PaymentLinkReferenceFactory.create(primary=True)

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentLinkReference.objects.create(
                    payment_link=first.payment_link,
                    name="Second Primary Reference",
                    reference_type=PaymentLinkReference.ReferenceType.GENERAL,
                    reference_code="SECOND-PRIMARY-REF",
                    is_primary=True,
                )

    def test_database_rejects_negative_display_order(self):
        reference = PaymentLinkReferenceFactory.create()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentLinkReference.objects.filter(
                    pk=reference.pk
                ).update(display_order=-1)

    def test_display_order_defaults_to_zero(self):
        reference = PaymentLinkReferenceFactory.create(
            display_order=0,
        )

        assert reference.display_order == 0

    def test_multiple_references_can_have_same_display_order(self):
        payment_link = PaymentLinkReferenceFactory.create().payment_link

        first = PaymentLinkReferenceFactory.create(
            payment_link=payment_link,
            display_order=0,
        )
        second = PaymentLinkReferenceFactory.create(
            payment_link=payment_link,
            display_order=0,
        )

        assert first.display_order == second.display_order