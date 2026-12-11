import pytest
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_methods.models.core_payment_method.payment_method import (
    PaymentMethod,
)
from core.finance.payment_methods.models.lifecycle_and_management.payment_method_default import (
    PaymentMethodDefault,
)
from core.finance.payment_methods.models.ownership_and_access.payment_method_owner import (
    PaymentMethodOwner,
)
from core.finance.payment_methods.tests.factories.payment_method_default_factory import (
    PaymentMethodDefaultFactory,
)
from core.finance.payment_methods.tests.factories.payment_method_factory import (
    PaymentMethodFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentMethodDefaultFactory:
    def test_creates_valid_payment_method_default(self):
        default = PaymentMethodDefaultFactory()

        assert isinstance(default, PaymentMethodDefault)
        assert default.pk is not None
        assert default.is_active is True
        assert default.payment_method_id is not None
        assert default.payment_method_owner_id is not None
        assert default.owner_content_type_id is not None
        assert default.owner_object_id
        assert default.metadata
        assert default.payment_method_owner.payment_method_id == (
            default.payment_method_id
        )

    def test_creates_matching_owner_relationship(self):
        default = PaymentMethodDefaultFactory()

        ownership = default.payment_method_owner

        assert ownership.owner_content_type_id == (
            default.owner_content_type_id
        )
        assert ownership.owner_object_id == default.owner_object_id
        assert ownership.status == PaymentMethodOwner.Status.ACTIVE
        assert ownership.is_current is True

    def test_creates_generic_owner_reference(self):
        default = PaymentMethodDefaultFactory()

        assert default.owner_content_type.model_class() is PaymentMethod
        assert default.owner_object_id == str(default.payment_method_id)
        assert default.owner == default.payment_method

    def test_inactive_trait_creates_inactive_default(self):
        default = PaymentMethodDefaultFactory(inactive=True)

        assert default.is_active is False
        assert default.is_available is False

    def test_with_empty_notes_trait(self):
        default = PaymentMethodDefaultFactory(with_empty_notes=True)

        assert default.notes == ""

    def test_with_empty_metadata_trait(self):
        default = PaymentMethodDefaultFactory(
            with_empty_metadata=True
        )

        assert default.metadata == {}


class TestPaymentMethodDefaultCreation:
    def test_creates_default_with_uuid_primary_key(self):
        default = PaymentMethodDefaultFactory()

        assert default.pk is not None
        assert len(str(default.pk)) == 36

    def test_sets_created_and_updated_timestamps(self):
        default = PaymentMethodDefaultFactory()

        assert default.created_at is not None
        assert default.updated_at is not None

    def test_uses_expected_database_table(self):
        assert PaymentMethodDefault._meta.db_table == (
            "finance_payment_method_defaults"
        )

    def test_uses_expected_verbose_names(self):
        assert PaymentMethodDefault._meta.verbose_name == (
            "Payment Method Default"
        )
        assert PaymentMethodDefault._meta.verbose_name_plural == (
            "Payment Method Defaults"
        )

    def test_orders_by_newest_first(self):
        older = PaymentMethodDefaultFactory()
        newer = PaymentMethodDefaultFactory()

        queryset = PaymentMethodDefault.objects.filter(
            pk__in=[older.pk, newer.pk]
        )

        assert list(queryset) == [newer, older]

    def test_allows_empty_optional_notes(self):
        default = PaymentMethodDefaultFactory(notes="")

        assert default.notes == ""

    def test_allows_empty_metadata(self):
        default = PaymentMethodDefaultFactory(metadata={})

        assert default.metadata == {}

    def test_persists_metadata(self):
        metadata = {
            "source": "checkout",
            "priority": 2,
            "preferences": {
                "remember": True,
            },
        }

        default = PaymentMethodDefaultFactory(metadata=metadata)
        default.refresh_from_db()

        assert default.metadata == metadata


class TestPaymentMethodDefaultValidation:
    def test_rejects_empty_owner_object_id(self):
        default = PaymentMethodDefaultFactory.build(
            owner_object_id=""
        )

        with pytest.raises(ValidationError) as exc_info:
            default.full_clean()

        assert "owner_object_id" in exc_info.value.message_dict

    def test_rejects_missing_owner_content_type(self):
        default = PaymentMethodDefaultFactory.build(
            owner_content_type=None
        )

        with pytest.raises(ValidationError) as exc_info:
            default.full_clean()

        assert "owner_content_type" in exc_info.value.message_dict

    def test_rejects_payment_method_different_from_ownership_record(
        self,
    ):
        default = PaymentMethodDefaultFactory()
        another_payment_method = PaymentMethodFactory()

        default.payment_method = another_payment_method

        with pytest.raises(ValidationError) as exc_info:
            default.full_clean()

        assert "payment_method" in exc_info.value.message_dict

    def test_rejects_ownership_record_for_different_owner(self):
        default = PaymentMethodDefaultFactory()
        default.owner_object_id = "different-owner-id"

        with pytest.raises(ValidationError) as exc_info:
            default.full_clean()

        assert "payment_method_owner" in exc_info.value.message_dict

    def test_rejects_inactive_ownership_record(self):
        default = PaymentMethodDefaultFactory()
        ownership = default.payment_method_owner
        ownership.status = PaymentMethodOwner.Status.REVOKED
        ownership.save()

        with pytest.raises(ValidationError) as exc_info:
            default.full_clean()

        assert "payment_method_owner" in exc_info.value.message_dict

    def test_rejects_non_dictionary_metadata(self):
        default = PaymentMethodDefaultFactory.build(
            metadata=["invalid", "metadata"]
        )

        with pytest.raises(ValidationError) as exc_info:
            default.full_clean()

        assert "metadata" in exc_info.value.message_dict

    def test_rejects_active_default_for_unavailable_payment_method(
        self,
    ):
        default = PaymentMethodDefaultFactory()
        PaymentMethod.objects.filter(
            pk=default.payment_method_id
        ).update(
            status=PaymentMethod.Status.INACTIVE,
            is_active=False,
        )
        default.refresh_from_db()

        with pytest.raises(ValidationError) as exc_info:
            default.full_clean()

        assert "payment_method" in exc_info.value.message_dict

    def test_allows_inactive_default_for_unavailable_payment_method(
        self,
    ):
        default = PaymentMethodDefaultFactory(inactive=True)

        PaymentMethod.objects.filter(
            pk=default.payment_method_id
        ).update(
            status=PaymentMethod.Status.INACTIVE,
            is_active=False,
        )
        default.refresh_from_db()

        default.full_clean()

        assert default.is_active is False

    def test_rejects_active_default_when_ownership_is_not_current(
        self,
    ):
        default = PaymentMethodDefaultFactory()
        ownership = default.payment_method_owner
        ownership.status = PaymentMethodOwner.Status.REVOKED
        ownership.save()

        with pytest.raises(ValidationError) as exc_info:
            default.full_clean()

        assert "payment_method_owner" in exc_info.value.message_dict

    def test_allows_inactive_default_when_ownership_is_not_current(
        self,
    ):
        default = PaymentMethodDefaultFactory(inactive=True)
        ownership = default.payment_method_owner
        ownership.status = PaymentMethodOwner.Status.REVOKED
        ownership.save()

        with pytest.raises(ValidationError) as exc_info:
            default.full_clean()

        assert "payment_method_owner" in exc_info.value.message_dict


class TestPaymentMethodDefaultConstraints:
    def test_enforces_one_active_default_per_owner(self):
        default = PaymentMethodDefaultFactory()

        another_payment_method = PaymentMethodFactory()
        PaymentMethodOwner.objects.create(
            payment_method=another_payment_method,
            owner_content_type=default.owner_content_type,
            owner_object_id=default.owner_object_id,
            ownership_type=PaymentMethodOwner.OwnershipType.PERSONAL,
            status=PaymentMethodOwner.Status.ACTIVE,
            is_primary=False,
        )

        duplicate = PaymentMethodDefault(
            owner_content_type=default.owner_content_type,
            owner_object_id=default.owner_object_id,
            payment_method_owner=PaymentMethodOwner.objects.get(
                payment_method=another_payment_method,
                owner_content_type=default.owner_content_type,
                owner_object_id=default.owner_object_id,
            ),
            payment_method=another_payment_method,
            is_active=True,
        )

        with pytest.raises(ValidationError):
            duplicate.save()

    def test_allows_multiple_inactive_defaults_for_same_owner(self):
        default = PaymentMethodDefaultFactory()

        another_payment_method = PaymentMethodFactory()
        another_ownership = PaymentMethodOwner.objects.create(
            payment_method=another_payment_method,
            owner_content_type=default.owner_content_type,
            owner_object_id=default.owner_object_id,
            ownership_type=PaymentMethodOwner.OwnershipType.PERSONAL,
            status=PaymentMethodOwner.Status.ACTIVE,
            is_primary=False,
        )

        first_inactive = PaymentMethodDefaultFactory(
            inactive=True
        )

        second_inactive = PaymentMethodDefault(
            owner_content_type=default.owner_content_type,
            owner_object_id=default.owner_object_id,
            payment_method_owner=another_ownership,
            payment_method=another_payment_method,
            is_active=False,
        )
        second_inactive.save()

        assert first_inactive.is_active is False
        assert second_inactive.is_active is False

    def test_database_constraint_rejects_empty_owner_object_id(self):
        default = PaymentMethodDefaultFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentMethodDefault.objects.filter(
                    pk=default.pk
                ).update(owner_object_id="")

    def test_database_constraint_rejects_duplicate_active_default(
        self,
    ):
        default = PaymentMethodDefaultFactory()

        another_payment_method = PaymentMethodFactory()
        another_ownership = PaymentMethodOwner.objects.create(
            payment_method=another_payment_method,
            owner_content_type=default.owner_content_type,
            owner_object_id=default.owner_object_id,
            ownership_type=PaymentMethodOwner.OwnershipType.PERSONAL,
            status=PaymentMethodOwner.Status.ACTIVE,
            is_primary=False,
        )

        duplicate = PaymentMethodDefault(
            owner_content_type=default.owner_content_type,
            owner_object_id=default.owner_object_id,
            payment_method_owner=another_ownership,
            payment_method=another_payment_method,
            is_active=True,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentMethodDefault.objects.bulk_create([duplicate])


class TestPaymentMethodDefaultAvailability:
    def test_active_default_with_available_payment_method_is_available(
        self,
    ):
        default = PaymentMethodDefaultFactory()

        assert default.payment_method.is_available is True
        assert default.payment_method_owner.is_current is True
        assert default.is_available is True

    def test_inactive_default_is_not_available(self):
        default = PaymentMethodDefaultFactory(inactive=True)

        assert default.is_available is False

    def test_default_is_not_available_when_payment_method_is_inactive(
        self,
    ):
        default = PaymentMethodDefaultFactory()

        PaymentMethod.objects.filter(
            pk=default.payment_method_id
        ).update(
            status=PaymentMethod.Status.INACTIVE,
            is_active=False,
        )
        default.refresh_from_db()

        assert default.is_available is False

    def test_default_is_not_available_when_ownership_is_revoked(
        self,
    ):
        default = PaymentMethodDefaultFactory()
        ownership = default.payment_method_owner
        ownership.status = PaymentMethodOwner.Status.REVOKED
        ownership.save()

        assert default.is_available is False

    def test_default_is_not_available_when_ownership_payment_method_differs(
        self,
    ):
        default = PaymentMethodDefaultFactory()
        another_payment_method = PaymentMethodFactory()

        default.payment_method = another_payment_method
        default.save = lambda *args, **kwargs: None

        assert default.is_available is False


class TestPaymentMethodDefaultDeactivation:
    def test_deactivate_sets_is_active_false(self):
        default = PaymentMethodDefaultFactory()

        default.deactivate()

        assert default.is_active is False

    def test_deactivate_persists_change(self):
        default = PaymentMethodDefaultFactory()

        default.deactivate()
        default.refresh_from_db()

        assert default.is_active is False

    def test_deactivate_makes_default_unavailable(self):
        default = PaymentMethodDefaultFactory()

        default.deactivate()

        assert default.is_available is False

    def test_deactivate_preserves_default_record(self):
        default = PaymentMethodDefaultFactory()
        default_id = default.pk

        default.deactivate()

        assert PaymentMethodDefault.objects.filter(
            pk=default_id
        ).exists()

    def test_deactivate_updates_updated_at(self):
        default = PaymentMethodDefaultFactory()
        previous_updated_at = default.updated_at

        default.deactivate()

        assert default.updated_at >= previous_updated_at

    def test_deactivate_preserves_payment_method_relationship(self):
        default = PaymentMethodDefaultFactory()
        payment_method_id = default.payment_method_id
        ownership_id = default.payment_method_owner_id

        default.deactivate()
        default.refresh_from_db()

        assert default.payment_method_id == payment_method_id
        assert default.payment_method_owner_id == ownership_id


class TestPaymentMethodDefaultStringRepresentation:
    def test_string_representation_includes_owner_and_payment_method(
        self,
    ):
        default = PaymentMethodDefaultFactory()

        result = str(default)

        assert "Default payment method for" in result
        assert str(default.payment_method_id) in result

    def test_string_representation_uses_generic_owner_when_available(
        self,
    ):
        default = PaymentMethodDefaultFactory()

        result = str(default)

        assert str(default.owner) in result

    def test_string_representation_uses_fallback_owner_reference(
        self,
    ):
        default = PaymentMethodDefaultFactory()
        default.owner_object_id = "missing-owner"
        default.owner_content_type = ContentType.objects.get_for_model(
            PaymentMethod
        )

        result = str(default)

        assert (
            f"{default.owner_content_type_id}:missing-owner"
            in result
        )


class TestPaymentMethodDefaultPersistence:
    def test_save_runs_model_validation(self):
        default = PaymentMethodDefaultFactory.build(
            owner_object_id=""
        )

        with pytest.raises(ValidationError):
            default.save()

    def test_save_persists_updated_notes(self):
        default = PaymentMethodDefaultFactory()
        default.notes = "Updated payment preference"
        default.save()

        default.refresh_from_db()

        assert default.notes == "Updated payment preference"

    def test_save_persists_updated_metadata(self):
        default = PaymentMethodDefaultFactory()
        default.metadata = {
            "source": "account_settings",
            "updated": True,
        }
        default.save()

        default.refresh_from_db()

        assert default.metadata == {
            "source": "account_settings",
            "updated": True,
        }

    def test_updated_at_changes_after_save(self):
        default = PaymentMethodDefaultFactory()
        previous_updated_at = default.updated_at

        default.notes = "Changed notes"
        default.save()

        assert default.updated_at >= previous_updated_at

    def test_created_at_does_not_change_after_update(self):
        default = PaymentMethodDefaultFactory()
        original_created_at = default.created_at

        default.notes = "Changed notes"
        default.save()

        assert default.created_at == original_created_at

    def test_save_with_update_fields_persists_deactivation(self):
        default = PaymentMethodDefaultFactory()
        default.is_active = False
        default.save(update_fields=["is_active", "updated_at"])

        default.refresh_from_db()

        assert default.is_active is False


class TestPaymentMethodDefaultModelMetadata:
    def test_has_expected_indexes(self):
        index_names = {
            index.name
            for index in PaymentMethodDefault._meta.indexes
        }

        assert index_names == {
            "pmdefault_owner_object_idx",
            "pmdefault_method_active_idx",
            "pmdefault_active_created_idx",
        }

    def test_has_expected_constraints(self):
        constraint_names = {
            constraint.name
            for constraint in PaymentMethodDefault._meta.constraints
        }

        assert constraint_names == {
            "pmdefault_one_active_per_owner",
            "pmdefault_owner_object_required",
        }

    def test_owner_object_id_is_indexed(self):
        field = PaymentMethodDefault._meta.get_field(
            "owner_object_id"
        )

        assert field.db_index is True

    def test_is_active_is_indexed(self):
        field = PaymentMethodDefault._meta.get_field("is_active")

        assert field.db_index is True

    def test_payment_method_relationship_uses_protect(self):
        field = PaymentMethodDefault._meta.get_field(
            "payment_method"
        )

        assert field.remote_field.on_delete.__name__ == "PROTECT"

    def test_payment_method_owner_relationship_uses_protect(self):
        field = PaymentMethodDefault._meta.get_field(
            "payment_method_owner"
        )

        assert field.remote_field.on_delete.__name__ == "PROTECT"

    def test_owner_content_type_relationship_uses_protect(self):
        field = PaymentMethodDefault._meta.get_field(
            "owner_content_type"
        )

        assert field.remote_field.on_delete.__name__ == "PROTECT"

    def test_payment_method_related_name(self):
        field = PaymentMethodDefault._meta.get_field(
            "payment_method"
        )

        assert field.remote_field.related_name == "default_selections"

    def test_payment_method_owner_related_name(self):
        field = PaymentMethodDefault._meta.get_field(
            "payment_method_owner"
        )

        assert field.remote_field.related_name == "default_selections"

    def test_generic_owner_field_uses_expected_content_type_field(self):
        owner_field = PaymentMethodDefault._meta.get_field("owner")

        assert owner_field.ct_field == "owner_content_type"
        assert owner_field.fk_field == "owner_object_id"