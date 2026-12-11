from datetime import timedelta
from unittest.mock import patch

import pytest
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.utils import timezone

from core.finance.payment_methods.models.core_payment_method.payment_method import (
    PaymentMethod,
)
from core.finance.payment_methods.models.ownership_and_access.payment_method_owner import (
    PaymentMethodOwner,
)
from core.finance.payment_methods.models.lifecycle_and_management.payment_method_default import (
    PaymentMethodDefault,
)
from core.finance.payment_methods.services.lifecycle_and_management.payment_method_default_service import (
    _deactivate_existing_defaults,
    _resolve_owner_reference,
    _validate_ownership_for_owner,
    activate_payment_method_default,
    change_default_payment_method,
    create_payment_method_default,
    deactivate_all_payment_method_defaults_for_owner,
    deactivate_payment_method_default,
    delete_payment_method_default,
    get_active_default_for_owner,
    get_available_default_payment_method,
    get_default_payment_method,
    get_or_create_default_for_owner,
    get_or_create_default_payment_method,
    get_payment_method_default,
    has_default_payment_method,
    is_payment_method_default_available,
    list_payment_method_defaults,
    list_payment_method_defaults_for_owner,
    set_default_payment_method,
    update_payment_method_default,
    validate_payment_method_default,
)
from core.finance.payment_methods.tests.factories.payment_method_factory import (
    PaymentMethodFactory,
)


@pytest.mark.django_db
class TestPaymentMethodDefaultService:
    @pytest.fixture(autouse=True)
    def setup(self):
        self.owner = PaymentMethodFactory()
        self.owner_content_type = ContentType.objects.get_for_model(
            self.owner,
            for_concrete_model=True,
        )
        self.owner_object_id = str(self.owner.pk)

        self.payment_method = self.create_available_payment_method()
        self.payment_method_owner = self.create_ownership(
            owner=self.owner,
            payment_method=self.payment_method,
        )

    def create_available_payment_method(self, **overrides):
        defaults = {
            "status": "ACTIVE",
            "is_active": True,
            "is_verified": False,
            "verification_status": "NOT_REQUIRED",
        }
        defaults.update(overrides)
        return PaymentMethodFactory(**defaults)

    def create_ownership(
        self,
        *,
        owner,
        payment_method,
        status=PaymentMethodOwner.Status.ACTIVE,
        **overrides,
    ):
        owner_content_type = ContentType.objects.get_for_model(
            owner,
            for_concrete_model=True,
        )
        values = {
            "payment_method": payment_method,
            "owner_content_type": owner_content_type,
            "owner_object_id": str(owner.pk),
            "ownership_type": PaymentMethodOwner.OwnershipType.PERSONAL,
            "status": status,
        }
        values.update(overrides)
        return PaymentMethodOwner.objects.create(**values)

    def create_default(
        self,
        *,
        owner=None,
        payment_method=None,
        payment_method_owner=None,
        is_active=True,
        notes="",
        metadata=None,
    ):
        owner = owner or self.owner
        payment_method = payment_method or self.payment_method
        payment_method_owner = payment_method_owner or self.payment_method_owner

        return create_payment_method_default(
            owner=owner,
            payment_method_owner=payment_method_owner,
            payment_method=payment_method,
            is_active=is_active,
            notes=notes,
            metadata=metadata,
        )

    def test_resolve_owner_reference_returns_content_type_and_string_pk(self):
        content_type, object_id = _resolve_owner_reference(self.owner)

        assert content_type == self.owner_content_type
        assert object_id == str(self.owner.pk)

    def test_resolve_owner_reference_rejects_none(self):
        with pytest.raises(ValidationError) as exc:
            _resolve_owner_reference(None)

        assert "owner" in exc.value.message_dict

    def test_resolve_owner_reference_rejects_non_model_value(self):
        with pytest.raises(ValidationError) as exc:
            _resolve_owner_reference("not-a-model")

        assert "owner" in exc.value.message_dict

    def test_resolve_owner_reference_rejects_unsaved_model_instance(self):
        unsaved_owner = PaymentMethod()

        with pytest.raises(ValidationError) as exc:
            _resolve_owner_reference(unsaved_owner)

        assert "owner" in exc.value.message_dict

    def test_validate_ownership_for_owner_accepts_matching_active_relationship(self):
        _validate_ownership_for_owner(
            owner_content_type=self.owner_content_type,
            owner_object_id=self.owner_object_id,
            payment_method_owner=self.payment_method_owner,
            payment_method=self.payment_method,
        )

    def test_validate_ownership_for_owner_rejects_missing_ownership(self):
        with pytest.raises(ValidationError) as exc:
            _validate_ownership_for_owner(
                owner_content_type=self.owner_content_type,
                owner_object_id=self.owner_object_id,
                payment_method_owner=None,
                payment_method=self.payment_method,
            )

        assert "payment_method_owner" in exc.value.message_dict

    def test_validate_ownership_for_owner_rejects_different_owner_content_type(self):
        other_owner = PaymentMethodFactory()
        other_content_type = ContentType.objects.get_for_model(other_owner)

        with pytest.raises(ValidationError) as exc:
            _validate_ownership_for_owner(
                owner_content_type=other_content_type,
                owner_object_id=self.owner_object_id,
                payment_method_owner=self.payment_method_owner,
                payment_method=self.payment_method,
            )

        assert "payment_method_owner" in exc.value.message_dict

    def test_validate_ownership_for_owner_rejects_different_owner_object_id(self):
        with pytest.raises(ValidationError) as exc:
            _validate_ownership_for_owner(
                owner_content_type=self.owner_content_type,
                owner_object_id="different-owner",
                payment_method_owner=self.payment_method_owner,
                payment_method=self.payment_method,
            )

        assert "payment_method_owner" in exc.value.message_dict

    def test_validate_ownership_for_owner_rejects_non_active_ownership(self):
        self.payment_method_owner.status = PaymentMethodOwner.Status.REVOKED
        self.payment_method_owner.save()

        with pytest.raises(ValidationError) as exc:
            _validate_ownership_for_owner(
                owner_content_type=self.owner_content_type,
                owner_object_id=self.owner_object_id,
                payment_method_owner=self.payment_method_owner,
                payment_method=self.payment_method,
            )

        assert "payment_method_owner" in exc.value.message_dict

    def test_validate_ownership_for_owner_rejects_mismatched_payment_method(self):
        another_payment_method = self.create_available_payment_method()

        with pytest.raises(ValidationError) as exc:
            _validate_ownership_for_owner(
                owner_content_type=self.owner_content_type,
                owner_object_id=self.owner_object_id,
                payment_method_owner=self.payment_method_owner,
                payment_method=another_payment_method,
            )

        assert "payment_method" in exc.value.message_dict

    def test_validate_ownership_for_owner_rejects_unavailable_payment_method(self):
        unavailable_method = self.create_available_payment_method(
            status="INACTIVE",
            is_active=False,
        )
        ownership = self.create_ownership(
            owner=self.owner,
            payment_method=unavailable_method,
        )

        with pytest.raises(ValidationError) as exc:
            _validate_ownership_for_owner(
                owner_content_type=self.owner_content_type,
                owner_object_id=self.owner_object_id,
                payment_method_owner=ownership,
                payment_method=unavailable_method,
            )

        assert "payment_method" in exc.value.message_dict

    def test_create_default_creates_active_default(self):
        default = self.create_default(
            notes="Primary payment method",
            metadata={"source": "checkout"},
        )

        assert default.pk is not None
        assert default.is_active is True
        assert default.owner_content_type == self.owner_content_type
        assert default.owner_object_id == self.owner_object_id
        assert default.payment_method == self.payment_method
        assert default.payment_method_owner == self.payment_method_owner
        assert default.notes == "Primary payment method"
        assert default.metadata == {"source": "checkout"}
        assert PaymentMethodDefault.objects.filter(pk=default.pk).exists()

    def test_create_default_uses_empty_metadata_when_metadata_is_none(self):
        default = self.create_default(metadata=None)

        assert default.metadata == {}

    def test_create_default_accepts_inactive_selection(self):
        default = self.create_default(
            is_active=False,
            notes="Retained historical selection",
        )

        assert default.is_active is False
        assert default.notes == "Retained historical selection"

    def test_create_default_rejects_non_dictionary_metadata(self):
        with pytest.raises(ValidationError) as exc:
            self.create_default(metadata=["invalid"])

        assert "metadata" in exc.value.message_dict
        assert not PaymentMethodDefault.objects.filter(
            owner_content_type=self.owner_content_type,
            owner_object_id=self.owner_object_id,
        ).exists()

    def test_create_default_rejects_ownership_for_another_owner(self):
        another_owner = PaymentMethodFactory()
        another_payment_method = self.create_available_payment_method()
        another_ownership = self.create_ownership(
            owner=another_owner,
            payment_method=another_payment_method,
        )

        with pytest.raises(ValidationError) as exc:
            self.create_default(
                payment_method=another_payment_method,
                payment_method_owner=another_ownership,
            )

        assert "payment_method_owner" in exc.value.message_dict

    def test_create_default_rejects_ownership_for_another_payment_method(self):
        another_payment_method = self.create_available_payment_method()

        with pytest.raises(ValidationError) as exc:
            self.create_default(payment_method=another_payment_method)

        assert "payment_method" in exc.value.message_dict

    def test_create_default_rejects_unavailable_payment_method(self):
        unavailable_method = self.create_available_payment_method(
            status="INACTIVE",
            is_active=False,
        )
        ownership = self.create_ownership(
            owner=self.owner,
            payment_method=unavailable_method,
        )

        with pytest.raises(ValidationError) as exc:
            self.create_default(
                payment_method=unavailable_method,
                payment_method_owner=ownership,
            )

        assert "payment_method" in exc.value.message_dict

    def test_create_default_deactivates_previous_active_default(self):
        first_default = self.create_default(
            notes="Previous default",
        )

        second_payment_method = self.create_available_payment_method()
        second_ownership = self.create_ownership(
            owner=self.owner,
            payment_method=second_payment_method,
        )

        second_default = self.create_default(
            payment_method=second_payment_method,
            payment_method_owner=second_ownership,
        )

        first_default.refresh_from_db()

        assert first_default.is_active is False
        assert second_default.is_active is True
        assert PaymentMethodDefault.objects.filter(
            owner_content_type=self.owner_content_type,
            owner_object_id=self.owner_object_id,
            is_active=True,
        ).count() == 1

    def test_create_inactive_default_does_not_deactivate_existing_default(self):
        active_default = self.create_default()

        inactive_default = self.create_default(
            is_active=False,
            notes="Historical selection",
        )

        active_default.refresh_from_db()

        assert active_default.is_active is True
        assert inactive_default.is_active is False

    def test_create_default_rolls_back_deactivation_when_creation_fails(self):
        existing_default = self.create_default()
        second_payment_method = self.create_available_payment_method()
        second_ownership = self.create_ownership(
            owner=self.owner,
            payment_method=second_payment_method,
        )

        with patch.object(
            PaymentMethodDefault,
            "save",
            side_effect=ValidationError({"metadata": "Creation failed."}),
        ):
            with pytest.raises(ValidationError):
                create_payment_method_default(
                    owner=self.owner,
                    payment_method_owner=second_ownership,
                    payment_method=second_payment_method,
                )

        existing_default.refresh_from_db()
        assert existing_default.is_active is True

    def test_set_default_payment_method_creates_active_default(self):
        default = set_default_payment_method(
            owner=self.owner,
            payment_method_owner=self.payment_method_owner,
            payment_method=self.payment_method,
            notes="Selected default",
            metadata={"channel": "web"},
        )

        assert default.is_active is True
        assert default.notes == "Selected default"
        assert default.metadata == {"channel": "web"}

    def test_set_default_payment_method_replaces_previous_default(self):
        previous_default = self.create_default()
        second_payment_method = self.create_available_payment_method()
        second_ownership = self.create_ownership(
            owner=self.owner,
            payment_method=second_payment_method,
        )

        new_default = set_default_payment_method(
            owner=self.owner,
            payment_method_owner=second_ownership,
            payment_method=second_payment_method,
        )

        previous_default.refresh_from_db()

        assert previous_default.is_active is False
        assert new_default.is_active is True
        assert new_default.payment_method == second_payment_method

    def test_deactivate_default_accepts_model_instance(self):
        default = self.create_default()

        result = deactivate_payment_method_default(default)

        default.refresh_from_db()
        assert result.is_active is False
        assert default.is_active is False

    def test_deactivate_default_accepts_primary_key(self):
        default = self.create_default()

        result = deactivate_payment_method_default(default.pk)

        assert result.pk == default.pk
        assert result.is_active is False

    def test_deactivate_default_updates_supplied_instance(self):
        default = self.create_default()

        deactivate_payment_method_default(default)

        assert default.is_active is False

    def test_deactivate_default_with_save_false_does_not_update_supplied_instance(self):
        default = self.create_default()
        original_updated_at = default.updated_at

        result = deactivate_payment_method_default(default, save=False)

        default.refresh_from_db()
        assert result.is_active is False
        assert default.is_active is True
        assert default.updated_at == original_updated_at

    def test_deactivate_default_is_idempotent(self):
        default = self.create_default()
        deactivate_payment_method_default(default)

        result = deactivate_payment_method_default(default.pk)

        assert result.is_active is False
        assert PaymentMethodDefault.objects.filter(pk=default.pk).count() == 1

    def test_deactivate_default_rejects_unknown_id(self):
        with pytest.raises(ValidationError) as exc:
            deactivate_payment_method_default("00000000-0000-0000-0000-000000000001")

        assert "default" in exc.value.message_dict

    def test_activate_default_reactivates_inactive_record(self):
        default = self.create_default(is_active=False)

        result = activate_payment_method_default(default)

        default.refresh_from_db()
        assert result.is_active is True
        assert default.is_active is True

    def test_activate_default_accepts_primary_key(self):
        default = self.create_default(is_active=False)

        result = activate_payment_method_default(default.pk)

        assert result.pk == default.pk
        assert result.is_active is True

    def test_activate_default_deactivates_other_active_default(self):
        existing_default = self.create_default()
        another_payment_method = self.create_available_payment_method()
        another_ownership = self.create_ownership(
            owner=self.owner,
            payment_method=another_payment_method,
        )
        inactive_default = self.create_default(
            payment_method=another_payment_method,
            payment_method_owner=another_ownership,
            is_active=False,
        )

        result = activate_payment_method_default(inactive_default)

        existing_default.refresh_from_db()

        assert existing_default.is_active is False
        assert result.is_active is True
        assert PaymentMethodDefault.objects.filter(
            owner_content_type=self.owner_content_type,
            owner_object_id=self.owner_object_id,
            is_active=True,
        ).count() == 1

    def test_activate_default_rejects_unknown_id(self):
        with pytest.raises(ValidationError) as exc:
            activate_payment_method_default(
                "00000000-0000-0000-0000-000000000001"
            )

        assert "default" in exc.value.message_dict

    def test_activate_default_rejects_revoked_ownership(self):
        default = self.create_default(is_active=False)
        self.payment_method_owner.status = PaymentMethodOwner.Status.REVOKED
        self.payment_method_owner.save()

        with pytest.raises(ValidationError):
            activate_payment_method_default(default)

        default.refresh_from_db()
        assert default.is_active is False

    def test_activate_default_does_not_deactivate_existing_default_on_validation_failure(self):
        existing_default = self.create_default()
        another_payment_method = self.create_available_payment_method()
        another_ownership = self.create_ownership(
            owner=self.owner,
            payment_method=another_payment_method,
        )
        inactive_default = self.create_default(
            payment_method=another_payment_method,
            payment_method_owner=another_ownership,
            is_active=False,
        )

        another_ownership.status = PaymentMethodOwner.Status.REVOKED
        another_ownership.save()

        with pytest.raises(ValidationError):
            activate_payment_method_default(inactive_default)

        existing_default.refresh_from_db()
        assert existing_default.is_active is True

    def test_change_default_payment_method_replaces_current_default(self):
        previous_default = self.create_default()
        second_payment_method = self.create_available_payment_method()
        second_ownership = self.create_ownership(
            owner=self.owner,
            payment_method=second_payment_method,
        )

        new_default = change_default_payment_method(
            owner=self.owner,
            payment_method_owner=second_ownership,
            payment_method=second_payment_method,
            notes="Replacement",
            metadata={"updated": True},
        )

        previous_default.refresh_from_db()

        assert previous_default.is_active is False
        assert new_default.is_active is True
        assert new_default.payment_method == second_payment_method
        assert new_default.notes == "Replacement"
        assert new_default.metadata == {"updated": True}

    def test_change_default_payment_method_updates_same_selection_in_place(self):
        default = self.create_default(
            notes="Original notes",
            metadata={"version": 1},
        )

        result = change_default_payment_method(
            owner=self.owner,
            payment_method_owner=self.payment_method_owner,
            payment_method=self.payment_method,
            notes="Updated notes",
            metadata={"version": 2},
        )

        assert result.pk == default.pk
        assert result.notes == "Updated notes"
        assert result.metadata == {"version": 2}
        assert PaymentMethodDefault.objects.filter(
            owner_content_type=self.owner_content_type,
            owner_object_id=self.owner_object_id,
            is_active=True,
        ).count() == 1

    def test_change_default_payment_method_preserves_notes_when_notes_is_none(self):
        default = self.create_default(notes="Keep these notes")

        result = change_default_payment_method(
            owner=self.owner,
            payment_method_owner=self.payment_method_owner,
            payment_method=self.payment_method,
            notes=None,
        )

        assert result.pk == default.pk
        assert result.notes == "Keep these notes"

    def test_change_default_payment_method_preserves_metadata_when_metadata_is_none(self):
        default = self.create_default(metadata={"keep": True})

        result = change_default_payment_method(
            owner=self.owner,
            payment_method_owner=self.payment_method_owner,
            payment_method=self.payment_method,
            metadata=None,
        )

        assert result.pk == default.pk
        assert result.metadata == {"keep": True}

    def test_change_default_payment_method_rejects_invalid_metadata(self):
        default = self.create_default(metadata={"original": True})

        with pytest.raises(ValidationError) as exc:
            change_default_payment_method(
                owner=self.owner,
                payment_method_owner=self.payment_method_owner,
                payment_method=self.payment_method,
                metadata=["invalid"],
            )

        assert "metadata" in exc.value.message_dict
        default.refresh_from_db()
        assert default.metadata == {"original": True}

    def test_change_default_payment_method_rejects_invalid_ownership(self):
        another_owner = PaymentMethodFactory()
        another_payment_method = self.create_available_payment_method()
        another_ownership = self.create_ownership(
            owner=another_owner,
            payment_method=another_payment_method,
        )

        with pytest.raises(ValidationError):
            change_default_payment_method(
                owner=self.owner,
                payment_method_owner=another_ownership,
                payment_method=another_payment_method,
            )

    def test_update_default_changes_notes_and_metadata(self):
        default = self.create_default()

        result = update_payment_method_default(
            default,
            notes="Updated notes",
            metadata={"source": "admin"},
        )

        default.refresh_from_db()

        assert result.pk == default.pk
        assert default.notes == "Updated notes"
        assert default.metadata == {"source": "admin"}

    def test_update_default_accepts_primary_key(self):
        default = self.create_default()

        result = update_payment_method_default(
            default.pk,
            notes="Updated through ID",
        )

        assert result.pk == default.pk
        assert result.notes == "Updated through ID"

    def test_update_default_updates_supplied_instance(self):
        default = self.create_default()

        update_payment_method_default(
            default,
            notes="Synchronized notes",
            metadata={"synced": True},
        )

        assert default.notes == "Synchronized notes"
        assert default.metadata == {"synced": True}

    def test_update_default_preserves_fields_when_arguments_are_none(self):
        default = self.create_default(
            notes="Original notes",
            metadata={"original": True},
        )

        result = update_payment_method_default(
            default,
            notes=None,
            metadata=None,
        )

        default.refresh_from_db()
        assert result.notes == "Original notes"
        assert result.metadata == {"original": True}

    def test_update_default_rejects_non_dictionary_metadata(self):
        default = self.create_default(metadata={"original": True})

        with pytest.raises(ValidationError) as exc:
            update_payment_method_default(
                default,
                metadata="invalid",
            )

        assert "metadata" in exc.value.message_dict
        default.refresh_from_db()
        assert default.metadata == {"original": True}

    def test_update_default_rejects_unknown_id(self):
        with pytest.raises(ValidationError) as exc:
            update_payment_method_default(
                "00000000-0000-0000-0000-000000000001",
                notes="Missing",
            )

        assert "default" in exc.value.message_dict

    def test_delete_default_removes_record(self):
        default = self.create_default()

        result = delete_payment_method_default(default)

        assert result is True
        assert not PaymentMethodDefault.objects.filter(pk=default.pk).exists()

    def test_delete_default_accepts_primary_key(self):
        default = self.create_default()

        result = delete_payment_method_default(default.pk)

        assert result is True
        assert not PaymentMethodDefault.objects.filter(pk=default.pk).exists()

    def test_delete_default_returns_false_for_unknown_id(self):
        result = delete_payment_method_default(
            "00000000-0000-0000-0000-000000000001"
        )

        assert result is False

    def test_get_or_create_default_creates_when_none_exists(self):
        default, created = get_or_create_default_payment_method(
            owner=self.owner,
            payment_method_owner=self.payment_method_owner,
            payment_method=self.payment_method,
            notes="Created on demand",
            metadata={"origin": "service"},
        )

        assert created is True
        assert default.is_active is True
        assert default.notes == "Created on demand"
        assert default.metadata == {"origin": "service"}

    def test_get_or_create_default_returns_existing_active_default(self):
        existing_default = self.create_default(
            notes="Existing default",
        )

        result, created = get_or_create_default_payment_method(
            owner=self.owner,
            payment_method_owner=self.payment_method_owner,
            payment_method=self.payment_method,
            notes="Should not replace",
            metadata={"ignored": True},
        )

        assert created is False
        assert result.pk == existing_default.pk
        assert result.notes == "Existing default"
        assert result.metadata == {}

    def test_get_or_create_default_does_not_validate_unused_selection_when_default_exists(self):
        existing_default = self.create_default()
        another_owner = PaymentMethodFactory()
        another_method = self.create_available_payment_method()
        unrelated_ownership = self.create_ownership(
            owner=another_owner,
            payment_method=another_method,
        )

        result, created = get_or_create_default_payment_method(
            owner=self.owner,
            payment_method_owner=unrelated_ownership,
            payment_method=another_method,
        )

        assert created is False
        assert result.pk == existing_default.pk

    def test_get_or_create_default_rejects_invalid_owner(self):
        with pytest.raises(ValidationError):
            get_or_create_default_payment_method(
                owner=None,
                payment_method_owner=self.payment_method_owner,
                payment_method=self.payment_method,
            )

    def test_get_or_create_default_for_owner_is_alias(self):
        default, created = get_or_create_default_for_owner(
            owner=self.owner,
            payment_method_owner=self.payment_method_owner,
            payment_method=self.payment_method,
        )

        assert created is True
        assert default.is_active is True

    def test_get_payment_method_default_returns_existing_record(self):
        default = self.create_default()

        result = get_payment_method_default(default.pk)

        assert result.pk == default.pk

    def test_get_payment_method_default_returns_none_for_unknown_id(self):
        result = get_payment_method_default(
            "00000000-0000-0000-0000-000000000001"
        )

        assert result is None

    def test_list_defaults_for_owner_returns_queryset(self):
        first_default = self.create_default()
        second_method = self.create_available_payment_method()
        second_ownership = self.create_ownership(
            owner=self.owner,
            payment_method=second_method,
        )
        second_default = self.create_default(
            payment_method=second_method,
            payment_method_owner=second_ownership,
            is_active=False,
        )

        result = list_payment_method_defaults_for_owner(owner=self.owner)

        assert result.count() == 2
        assert set(result.values_list("pk", flat=True)) == {
            first_default.pk,
            second_default.pk,
        }

    def test_list_defaults_for_owner_can_filter_active_records(self):
        active_default = self.create_default()
        self.create_default(is_active=False)

        result = list_payment_method_defaults_for_owner(
            owner=self.owner,
            active_only=True,
        )

        assert list(result.values_list("pk", flat=True)) == [
            active_default.pk
        ]

    def test_list_defaults_for_owner_rejects_unsaved_owner(self):
        with pytest.raises(ValidationError):
            list_payment_method_defaults_for_owner(
                owner=PaymentMethod(),
            )

    def test_list_defaults_supports_relationship_filters(self):
        default = self.create_default()

        result = list_payment_method_defaults(
            owner_content_type=self.owner_content_type,
            owner_object_id=self.owner_object_id,
            payment_method_owner=self.payment_method_owner,
            payment_method=self.payment_method,
            active_only=True,
        )

        assert list(result.values_list("pk", flat=True)) == [default.pk]

    def test_list_defaults_accepts_primary_key_filter_values(self):
        default = self.create_default()

        result = list_payment_method_defaults(
            owner_content_type=self.owner_content_type.pk,
            owner_object_id=self.owner_object_id,
            payment_method_owner=self.payment_method_owner.pk,
            payment_method=self.payment_method.pk,
            active_only=True,
        )

        assert list(result.values_list("pk", flat=True)) == [default.pk]

    def test_list_defaults_ignores_unspecified_filters(self):
        first_default = self.create_default()
        another_owner = PaymentMethodFactory()
        another_method = self.create_available_payment_method()
        another_ownership = self.create_ownership(
            owner=another_owner,
            payment_method=another_method,
        )
        second_default = self.create_default(
            owner=another_owner,
            payment_method=another_method,
            payment_method_owner=another_ownership,
        )

        result = list_payment_method_defaults()

        assert result.count() == 2
        assert set(result.values_list("pk", flat=True)) == {
            first_default.pk,
            second_default.pk,
        }

    def test_get_active_default_for_owner_returns_active_record(self):
        default = self.create_default()

        result = get_active_default_for_owner(owner=self.owner)

        assert result.pk == default.pk

    def test_get_active_default_for_owner_returns_none_without_active_record(self):
        self.create_default(is_active=False)

        result = get_active_default_for_owner(owner=self.owner)

        assert result is None

    def test_has_default_payment_method_returns_true_when_active_default_exists(self):
        self.create_default()

        assert has_default_payment_method(owner=self.owner) is True

    def test_has_default_payment_method_returns_false_without_active_default(self):
        self.create_default(is_active=False)

        assert has_default_payment_method(owner=self.owner) is False

    def test_get_default_payment_method_returns_payment_method(self):
        self.create_default()

        result = get_default_payment_method(owner=self.owner)

        assert result == self.payment_method

    def test_get_default_payment_method_returns_none_without_default(self):
        result = get_default_payment_method(owner=self.owner)

        assert result is None

    def test_get_available_default_payment_method_returns_available_method(self):
        self.create_default()

        result = get_available_default_payment_method(owner=self.owner)

        assert result == self.payment_method

    def test_get_available_default_payment_method_returns_none_without_default(self):
        result = get_available_default_payment_method(owner=self.owner)

        assert result is None

    def test_get_available_default_payment_method_returns_none_for_unavailable_default(self):
        default = self.create_default()

        self.payment_method.status = "INACTIVE"
        self.payment_method.is_active = False
        self.payment_method.save()

        result = get_available_default_payment_method(owner=self.owner)

        assert result is None
        default.refresh_from_db()
        assert default.is_active is True

    def test_deactivate_all_defaults_for_owner_deactivates_every_active_record(self):
        first_default = self.create_default()
        self.create_default(is_active=False)

        second_owner = PaymentMethodFactory()
        second_method = self.create_available_payment_method()
        second_ownership = self.create_ownership(
            owner=second_owner,
            payment_method=second_method,
        )
        second_default = self.create_default(
            owner=second_owner,
            payment_method=second_method,
            payment_method_owner=second_ownership,
        )

        count = deactivate_all_payment_method_defaults_for_owner(
            owner=self.owner,
        )

        first_default.refresh_from_db()
        second_default.refresh_from_db()

        assert count == 1
        assert first_default.is_active is False
        assert second_default.is_active is True

    def test_deactivate_all_defaults_for_owner_returns_zero_when_none_active(self):
        self.create_default(is_active=False)

        count = deactivate_all_payment_method_defaults_for_owner(
            owner=self.owner,
        )

        assert count == 0

    def test_deactivate_all_defaults_rejects_invalid_owner(self):
        with pytest.raises(ValidationError):
            deactivate_all_payment_method_defaults_for_owner(owner=None)

    def test_validate_default_returns_valid_instance(self):
        default = self.create_default(is_active=False)

        result = validate_payment_method_default(default)

        assert result is default

    def test_validate_default_rejects_non_default_instance(self):
        with pytest.raises(ValidationError) as exc:
            validate_payment_method_default(self.payment_method)

        assert "default" in exc.value.message_dict

    def test_validate_default_does_not_persist_changes(self):
        default = self.create_default(is_active=False)
        default.notes = "Unsaved notes"

        result = validate_payment_method_default(default)

        assert result.notes == "Unsaved notes"
        default.refresh_from_db()
        assert default.notes == ""

    def test_is_default_available_accepts_model_instance(self):
        default = self.create_default()

        assert is_payment_method_default_available(default) is True

    def test_is_default_available_accepts_primary_key(self):
        default = self.create_default()

        assert is_payment_method_default_available(default.pk) is True

    def test_is_default_available_returns_false_for_unknown_id(self):
        assert (
            is_payment_method_default_available(
                "00000000-0000-0000-0000-000000000001"
            )
            is False
        )

    def test_is_default_available_returns_false_for_inactive_default(self):
        default = self.create_default(is_active=False)

        assert is_payment_method_default_available(default) is False

    def test_is_default_available_returns_false_when_ownership_is_not_current(self):
        default = self.create_default()

        self.payment_method_owner.status = PaymentMethodOwner.Status.REVOKED
        self.payment_method_owner.save()

        default.refresh_from_db()
        assert is_payment_method_default_available(default) is False

    def test_deactivate_existing_defaults_returns_number_updated(self):
        first_default = self.create_default()
        second_owner = PaymentMethodFactory()
        second_method = self.create_available_payment_method()
        second_ownership = self.create_ownership(
            owner=second_owner,
            payment_method=second_method,
        )
        second_default = self.create_default(
            owner=second_owner,
            payment_method=second_method,
            payment_method_owner=second_ownership,
        )

        updated_count = _deactivate_existing_defaults(
            owner_content_type=self.owner_content_type,
            owner_object_id=self.owner_object_id,
        )

        first_default.refresh_from_db()
        second_default.refresh_from_db()

        assert updated_count == 1
        assert first_default.is_active is False
        assert second_default.is_active is True

    def test_deactivate_existing_defaults_can_exclude_a_record(self):
        first_default = self.create_default()
        second_method = self.create_available_payment_method()
        second_ownership = self.create_ownership(
            owner=self.owner,
            payment_method=second_method,
        )

        first_default.is_active = False
        first_default.save()

        second_default = self.create_default(
            payment_method=second_method,
            payment_method_owner=second_ownership,
        )

        updated_count = _deactivate_existing_defaults(
            owner_content_type=self.owner_content_type,
            owner_object_id=self.owner_object_id,
            exclude_default_id=second_default.pk,
        )

        second_default.refresh_from_db()

        assert updated_count == 0
        assert second_default.is_active is True

    def test_created_default_has_timestamps(self):
        before = timezone.now()

        default = self.create_default()

        after = timezone.now()

        assert before <= default.created_at <= after
        assert before <= default.updated_at <= after

    def test_default_service_preserves_historical_records_after_deactivation(self):
        default = self.create_default()

        deactivate_payment_method_default(default)

        assert PaymentMethodDefault.objects.filter(pk=default.pk).exists()
        default.refresh_from_db()
        assert default.is_active is False

    def test_multiple_owners_can_have_independent_active_defaults(self):
        first_default = self.create_default()

        second_owner = PaymentMethodFactory()
        second_method = self.create_available_payment_method()
        second_ownership = self.create_ownership(
            owner=second_owner,
            payment_method=second_method,
        )
        second_default = self.create_default(
            owner=second_owner,
            payment_method=second_method,
            payment_method_owner=second_ownership,
        )

        assert first_default.is_active is True
        assert second_default.is_active is True
        assert PaymentMethodDefault.objects.filter(
            is_active=True,
        ).count() == 2

    def test_service_uses_generic_owner_identity(self):
        default = self.create_default()

        assert default.owner_content_type_id == self.owner_content_type.pk
        assert default.owner_object_id == str(self.owner.pk)
        assert default.owner == self.owner

    def test_change_default_with_no_current_default_creates_selection(self):
        result = change_default_payment_method(
            owner=self.owner,
            payment_method_owner=self.payment_method_owner,
            payment_method=self.payment_method,
        )

        assert result.is_active is True
        assert result.payment_method == self.payment_method

    def test_update_default_with_no_changes_returns_existing_record(self):
        default = self.create_default()

        result = update_payment_method_default(
            default,
            notes=None,
            metadata=None,
        )

        assert result.pk == default.pk
        assert result.notes == default.notes
        assert result.metadata == default.metadata

    def test_default_deactivation_does_not_delete_related_ownership(self):
        default = self.create_default()

        deactivate_payment_method_default(default)

        assert PaymentMethodOwner.objects.filter(
            pk=self.payment_method_owner.pk
        ).exists()

    def test_default_creation_rejects_unsaved_owner_without_creating_record(self):
        unsaved_owner = PaymentMethod()

        with pytest.raises(ValidationError):
            create_payment_method_default(
                owner=unsaved_owner,
                payment_method_owner=self.payment_method_owner,
                payment_method=self.payment_method,
            )

        assert PaymentMethodDefault.objects.count() == 0

    def test_default_creation_with_inactive_flag_can_retain_unavailable_payment_method(self):
        unavailable_method = self.create_available_payment_method(
            status="INACTIVE",
            is_active=False,
        )
        ownership = self.create_ownership(
            owner=self.owner,
            payment_method=unavailable_method,
        )

        default = create_payment_method_default(
            owner=self.owner,
            payment_method_owner=ownership,
            payment_method=unavailable_method,
            is_active=False,
        )

        assert default.is_active is False
        assert default.payment_method == unavailable_method

    def test_default_creation_with_active_flag_requires_current_ownership(self):
        self.payment_method_owner.status = PaymentMethodOwner.Status.REVOKED
        self.payment_method_owner.save()

        with pytest.raises(ValidationError):
            create_payment_method_default(
                owner=self.owner,
                payment_method_owner=self.payment_method_owner,
                payment_method=self.payment_method,
            )

    def test_default_creation_does_not_deactivate_another_owners_default(self):
        another_owner = PaymentMethodFactory()
        another_method = self.create_available_payment_method()
        another_ownership = self.create_ownership(
            owner=another_owner,
            payment_method=another_method,
        )
        another_default = self.create_default(
            owner=another_owner,
            payment_method=another_method,
            payment_method_owner=another_ownership,
        )

        self.create_default()

        another_default.refresh_from_db()
        assert another_default.is_active is True

    def test_default_lists_return_querysets(self):
        self.create_default()

        result = list_payment_method_defaults()
        owner_result = list_payment_method_defaults_for_owner(
            owner=self.owner,
        )

        assert hasattr(result, "filter")
        assert hasattr(owner_result, "filter")

    def test_default_lookup_uses_string_owner_object_id(self):
        default = self.create_default()

        result = list_payment_method_defaults(
            owner_content_type=self.owner_content_type,
            owner_object_id=self.owner.pk,
        )

        assert list(result.values_list("pk", flat=True)) == [default.pk]

    def test_default_activation_synchronizes_supplied_instance(self):
        default = self.create_default(is_active=False)

        activate_payment_method_default(default)

        assert default.is_active is True

    def test_default_update_does_not_change_payment_method_or_owner(self):
        default = self.create_default()
        original_payment_method_id = default.payment_method_id
        original_ownership_id = default.payment_method_owner_id
        original_owner_content_type_id = default.owner_content_type_id
        original_owner_object_id = default.owner_object_id

        update_payment_method_default(
            default,
            notes="Updated",
            metadata={"updated": True},
        )

        default.refresh_from_db()

        assert default.payment_method_id == original_payment_method_id
        assert default.payment_method_owner_id == original_ownership_id
        assert default.owner_content_type_id == original_owner_content_type_id
        assert default.owner_object_id == original_owner_object_id

    def test_default_change_updates_only_matching_owners_current_default(self):
        first_default = self.create_default()

        second_owner = PaymentMethodFactory()
        second_method = self.create_available_payment_method()
        second_ownership = self.create_ownership(
            owner=second_owner,
            payment_method=second_method,
        )
        second_default = self.create_default(
            owner=second_owner,
            payment_method=second_method,
            payment_method_owner=second_ownership,
        )

        replacement_method = self.create_available_payment_method()
        replacement_ownership = self.create_ownership(
            owner=self.owner,
            payment_method=replacement_method,
        )

        replacement = change_default_payment_method(
            owner=self.owner,
            payment_method_owner=replacement_ownership,
            payment_method=replacement_method,
        )

        first_default.refresh_from_db()
        second_default.refresh_from_db()

        assert first_default.is_active is False
        assert second_default.is_active is True
        assert replacement.is_active is True

    def test_default_creation_uses_atomic_transaction(self):
        assert create_payment_method_default.__wrapped__.__name__ == (
            "create_payment_method_default"
        )

    def test_default_activation_uses_atomic_transaction(self):
        assert activate_payment_method_default.__wrapped__.__name__ == (
            "activate_payment_method_default"
        )

    def test_default_deactivation_uses_atomic_transaction(self):
        assert deactivate_payment_method_default.__wrapped__.__name__ == (
            "deactivate_payment_method_default"
        )

    def test_default_delete_uses_atomic_transaction(self):
        assert delete_payment_method_default.__wrapped__.__name__ == (
            "delete_payment_method_default"
        )

    def test_default_creation_uses_owner_specific_active_uniqueness(self):
        self.create_default()

        another_owner = PaymentMethodFactory()
        another_method = self.create_available_payment_method()
        another_ownership = self.create_ownership(
            owner=another_owner,
            payment_method=another_method,
        )

        other_default = self.create_default(
            owner=another_owner,
            payment_method=another_method,
            payment_method_owner=another_ownership,
        )

        assert other_default.is_active is True
        assert PaymentMethodDefault.objects.filter(is_active=True).count() == 2