import itertools

import pytest
from django.core.exceptions import ValidationError

from core.finance.payment_providers.models.core_provider.payment_provider_status import (
    PaymentProviderStatus,
)
from core.finance.payment_providers.services.core_provider.payment_provider_status_service import (
    STATUS_MUTABLE_FIELDS,
    _bulk_update_payment_provider_statuses,
    _validate_status_data,
    _validate_status_instance,
    activate_payment_provider_status,
    bulk_activate_payment_provider_statuses,
    bulk_deactivate_payment_provider_statuses,
    create_payment_provider_status,
    deactivate_payment_provider_status,
    delete_payment_provider_status,
    ensure_payment_provider_status_available,
    ensure_payment_provider_status_is_assignable,
    filter_payment_provider_statuses_for_management,
    get_active_custom_payment_provider_statuses,
    get_active_system_payment_provider_statuses,
    get_inactive_custom_payment_provider_statuses,
    get_inactive_system_payment_provider_statuses,
    get_payment_provider_status_by_choice,
    get_payment_provider_status_by_code_or_raise,
    get_payment_provider_status_by_name_or_raise,
    get_payment_provider_status_by_value_or_raise,
    get_payment_provider_status_or_raise,
    get_payment_provider_status_service_data,
    get_payment_provider_status_statistics,
    get_payment_provider_statuses,
    get_payment_provider_statuses_by_availability,
    get_payment_provider_statuses_by_lifecycle_state,
    get_payment_provider_statuses_by_values,
    get_payment_provider_statuses_for_available_providers,
    get_payment_provider_statuses_for_classification,
    get_payment_provider_statuses_for_export,
    get_payment_provider_statuses_for_management,
    get_payment_provider_statuses_for_non_terminal_lifecycle,
    get_payment_provider_statuses_for_terminal_lifecycle,
    get_payment_provider_statuses_for_unavailable_providers,
    get_payment_provider_statuses_by_choice,
    get_payment_provider_statuses_for_non_terminal_lifecycle,
    get_payment_provider_statuses_for_terminal_lifecycle,
    get_payment_provider_statuses_for_unavailable_providers,
    get_payment_provider_statuses_for_available_providers,
    get_payment_provider_statuses_for_classification,
    get_payment_provider_statuses_for_management,
    get_payment_provider_statuses_for_export,
    get_payment_provider_statuses_by_values,
    get_payment_provider_status_statistics,
    get_payment_provider_statuses,
    get_payment_provider_statuses_for_available_providers,
    get_payment_provider_statuses_for_unavailable_providers,
    get_payment_provider_statuses_for_terminal_lifecycle,
    get_payment_provider_statuses_for_non_terminal_lifecycle,
    get_payment_provider_statuses_by_lifecycle_state,
    get_payment_provider_statuses_by_availability,
    mark_payment_provider_status_as_custom,
    mark_payment_provider_status_as_system,
    mark_payment_provider_status_terminal,
    payment_provider_status_code_exists,
    payment_provider_status_name_exists,
    payment_provider_status_value_exists,
    remove_payment_provider_status_metadata,
    search_payment_provider_statuses_for_management,
    set_payment_provider_status_availability,
    update_payment_provider_status,
    update_payment_provider_status_display_order,
    update_payment_provider_status_fields,
    update_payment_provider_status_metadata,
    validate_payment_provider_status_data,
)


_status_counter = itertools.count()


def make_status(
    *,
    code=None,
    name=None,
    status=None,
    description="Test payment provider status.",
    is_active=True,
    is_system=False,
    is_available=False,
    is_terminal=False,
    display_order=0,
    metadata=None,
):
    """Create a valid status directly for service tests."""
    sequence = next(_status_counter)
    choices = list(PaymentProviderStatus.StatusChoices.values)

    return PaymentProviderStatus.objects.create(
        code=code or f"test-status-{sequence}",
        name=name or f"Test Status {sequence}",
        status=status or choices[sequence % len(choices)],
        description=description,
        is_active=is_active,
        is_system=is_system,
        is_available=is_available,
        is_terminal=is_terminal,
        display_order=display_order,
        metadata={} if metadata is None else metadata,
    )


@pytest.mark.django_db
class TestStatusValidationHelpers:
    def test_mutable_fields_contains_only_supported_status_fields(self):
        assert STATUS_MUTABLE_FIELDS == {
            "code",
            "name",
            "status",
            "description",
            "is_active",
            "is_system",
            "is_available",
            "is_terminal",
            "display_order",
            "metadata",
        }

    def test_validate_status_data_accepts_mutable_fields(self):
        data = {
            "code": "pending-review",
            "name": "Pending Review",
            "description": "Awaiting provider review.",
            "is_active": True,
            "is_system": False,
            "is_available": False,
            "is_terminal": False,
            "display_order": 10,
            "metadata": {"source": "test"},
            "status": PaymentProviderStatus.StatusChoices.PENDING,
        }

        assert _validate_status_data(data) == data

    @pytest.mark.parametrize("invalid_data", [None, [], (), "invalid"])
    def test_validate_status_data_rejects_non_dictionary(self, invalid_data):
        with pytest.raises(ValidationError):
            _validate_status_data(invalid_data)

    @pytest.mark.parametrize(
        "field_name",
        [
            "id",
            "pk",
            "created_at",
            "updated_at",
            "unknown_field",
        ],
    )
    def test_validate_status_data_rejects_immutable_or_unknown_fields(
        self,
        field_name,
    ):
        with pytest.raises(ValidationError):
            _validate_status_data({field_name: "invalid"})

    def test_validate_status_data_accepts_existing_instance(self):
        status = make_status()

        result = _validate_status_data(
            {"name": "Updated Status"},
            instance=status,
            partial=True,
        )

        assert result == {"name": "Updated Status"}

    def test_validate_status_instance_runs_model_validation(self):
        status = make_status()

        assert _validate_status_instance(status) is status

    def test_validate_status_instance_rejects_terminal_available_combination(
        self,
    ):
        status = make_status()

        status.is_terminal = True
        status.is_available = True

        with pytest.raises(ValidationError):
            _validate_status_instance(status)


@pytest.mark.django_db
class TestCreatePaymentProviderStatus:
    def test_creates_status_with_supplied_fields(self):
        status = create_payment_provider_status(
            code="provider-pending",
            name="Provider Pending",
            status=PaymentProviderStatus.StatusChoices.PENDING,
            description="Provider setup is pending.",
            is_active=True,
            is_system=False,
            is_available=False,
            is_terminal=False,
            display_order=5,
            metadata={"origin": "test"},
        )

        assert status.pk is not None
        assert status.code == "provider-pending"
        assert status.name == "Provider Pending"
        assert status.status == PaymentProviderStatus.StatusChoices.PENDING
        assert status.description == "Provider setup is pending."
        assert status.is_active is True
        assert status.is_system is False
        assert status.is_available is False
        assert status.is_terminal is False
        assert status.display_order == 5
        assert status.metadata == {"origin": "test"}
        assert PaymentProviderStatus.objects.filter(pk=status.pk).exists()

    def test_normalizes_code_and_name_through_model_save(self):
        status = create_payment_provider_status(
            code="  PROVIDER-PENDING  ",
            name="  Provider Pending  ",
            status=PaymentProviderStatus.StatusChoices.PENDING,
        )

        assert status.code == "provider-pending"
        assert status.name == "Provider Pending"

    def test_uses_model_defaults(self):
        status = create_payment_provider_status(
            code="default-status",
            name="Default Status",
            status=PaymentProviderStatus.StatusChoices.OTHER,
        )

        assert status.is_active is True
        assert status.is_system is False
        assert status.is_available is False
        assert status.is_terminal is False
        assert status.display_order == 0
        assert status.metadata == {}

    def test_rejects_invalid_status_choice(self):
        with pytest.raises(ValidationError):
            create_payment_provider_status(
                code="invalid-choice",
                name="Invalid Choice",
                status="NOT_A_VALID_STATUS",
            )

        assert not PaymentProviderStatus.objects.filter(
            code="invalid-choice"
        ).exists()

    def test_rejects_non_dictionary_metadata(self):
        with pytest.raises(ValidationError):
            create_payment_provider_status(
                code="invalid-metadata",
                name="Invalid Metadata",
                status=PaymentProviderStatus.StatusChoices.OTHER,
                metadata=["not", "a", "dictionary"],
            )

    def test_rejects_terminal_status_marked_available(self):
        with pytest.raises(ValidationError):
            create_payment_provider_status(
                code="terminal-available",
                name="Terminal Available",
                status=PaymentProviderStatus.StatusChoices.RETIRED,
                is_terminal=True,
                is_available=True,
            )

    def test_rejects_blank_code(self):
        with pytest.raises(ValidationError):
            create_payment_provider_status(
                code="   ",
                name="Blank Code",
                status=PaymentProviderStatus.StatusChoices.OTHER,
            )

    def test_rejects_blank_name(self):
        with pytest.raises(ValidationError):
            create_payment_provider_status(
                code="blank-name",
                name="   ",
                status=PaymentProviderStatus.StatusChoices.OTHER,
            )

    def test_rejects_unapproved_fields(self):
        with pytest.raises(ValidationError):
            create_payment_provider_status(
                code="with-id",
                name="With ID",
                status=PaymentProviderStatus.StatusChoices.OTHER,
                id="not-allowed",
            )

        assert not PaymentProviderStatus.objects.filter(
            code="with-id"
        ).exists()

    def test_rejects_duplicate_code(self):
        make_status(
            code="duplicate-code",
            status=PaymentProviderStatus.StatusChoices.PENDING,
        )

        with pytest.raises(ValidationError):
            create_payment_provider_status(
                code="duplicate-code",
                name="Another Name",
                status=PaymentProviderStatus.StatusChoices.ACTIVE,
            )

    def test_rejects_duplicate_name(self):
        make_status(
            name="Duplicate Name",
            status=PaymentProviderStatus.StatusChoices.PENDING,
        )

        with pytest.raises(ValidationError):
            create_payment_provider_status(
                code="another-code",
                name="Duplicate Name",
                status=PaymentProviderStatus.StatusChoices.ACTIVE,
            )

    def test_rejects_duplicate_status_value(self):
        make_status(status=PaymentProviderStatus.StatusChoices.PENDING)

        with pytest.raises(ValidationError):
            create_payment_provider_status(
                code="another-pending",
                name="Another Pending",
                status=PaymentProviderStatus.StatusChoices.PENDING,
            )


@pytest.mark.django_db
class TestUpdatePaymentProviderStatus:
    def test_updates_multiple_fields(self):
        status = make_status()

        updated = update_payment_provider_status(
            status.pk,
            code="updated-code",
            name="Updated Name",
            description="Updated description.",
            display_order=12,
            metadata={"updated": True},
        )

        status.refresh_from_db()

        assert updated.pk == status.pk
        assert status.code == "updated-code"
        assert status.name == "Updated Name"
        assert status.description == "Updated description."
        assert status.display_order == 12
        assert status.metadata == {"updated": True}

    def test_accepts_data_dictionary(self):
        status = make_status()

        updated = update_payment_provider_status(
            status.pk,
            data={
                "name": "Dictionary Updated",
                "description": "Updated through data.",
            },
        )

        assert updated.name == "Dictionary Updated"
        assert updated.description == "Updated through data."

    def test_keyword_updates_override_dictionary_values(self):
        status = make_status()

        updated = update_payment_provider_status(
            status.pk,
            data={"name": "Dictionary Name"},
            name="Keyword Name",
        )

        assert updated.name == "Keyword Name"

    def test_returns_unchanged_instance_when_no_updates_are_given(self):
        status = make_status()

        updated = update_payment_provider_status(status.pk)

        assert updated.pk == status.pk
        assert updated.name == status.name

    def test_rejects_non_dictionary_data_argument(self):
        status = make_status()

        with pytest.raises(ValidationError):
            update_payment_provider_status(
                status.pk,
                data=["invalid"],
            )

    def test_rejects_unknown_or_immutable_fields(self):
        status = make_status()

        with pytest.raises(ValidationError):
            update_payment_provider_status(
                status.pk,
                created_at=status.created_at,
            )

    def test_raises_for_missing_status(self):
        with pytest.raises(ValidationError):
            update_payment_provider_status("00000000-0000-0000-0000-000000000000", name="Missing")

    def test_rejects_invalid_update_without_persisting_it(self):
        status = make_status()
        original_name = status.name

        with pytest.raises(ValidationError):
            update_payment_provider_status(
                status.pk,
                name="Invalid Updated Name",
                status="INVALID",
            )

        status.refresh_from_db()
        assert status.name == original_name

    def test_rejects_terminal_status_becoming_available(self):
        status = make_status(
            is_terminal=True,
            is_available=False,
        )

        with pytest.raises(ValidationError):
            update_payment_provider_status(
                status.pk,
                is_available=True,
            )

        status.refresh_from_db()
        assert status.is_available is False

    def test_normalizes_updated_code_and_name(self):
        status = make_status()

        updated = update_payment_provider_status(
            status.pk,
            code="  UPDATED-CODE  ",
            name="  Updated Name  ",
        )

        assert updated.code == "updated-code"
        assert updated.name == "Updated Name"

    def test_update_fields_delegates_to_general_update(self):
        status = make_status()

        updated = update_payment_provider_status_fields(
            status.pk,
            description="Changed through field update.",
        )

        assert updated.description == "Changed through field update."


@pytest.mark.django_db
class TestDeletePaymentProviderStatus:
    def test_deletes_custom_status(self):
        status = make_status(is_system=False)

        assert delete_payment_provider_status(status.pk) is True
        assert not PaymentProviderStatus.objects.filter(pk=status.pk).exists()

    def test_returns_false_for_missing_status(self):
        assert (
            delete_payment_provider_status(
                "00000000-0000-0000-0000-000000000000"
            )
            is False
        )

    def test_prevents_deleting_system_status(self):
        status = make_status(is_system=True)

        with pytest.raises(ValidationError):
            delete_payment_provider_status(status.pk)

        assert PaymentProviderStatus.objects.filter(pk=status.pk).exists()


@pytest.mark.django_db
class TestStatusActivationAndClassification:
    def test_activates_status(self):
        status = make_status(is_active=False)

        updated = activate_payment_provider_status(status.pk)

        assert updated.is_active is True

    def test_deactivates_status(self):
        status = make_status(is_active=True)

        updated = deactivate_payment_provider_status(status.pk)

        assert updated.is_active is False

    def test_marks_status_as_system(self):
        status = make_status(is_system=False)

        updated = mark_payment_provider_status_as_system(status.pk)

        assert updated.is_system is True

    def test_marks_status_as_custom(self):
        status = make_status(is_system=True)

        updated = mark_payment_provider_status_as_custom(status.pk)

        assert updated.is_system is False

    def test_sets_availability(self):
        status = make_status(is_available=False)

        updated = set_payment_provider_status_availability(
            status.pk,
            is_available=True,
        )

        assert updated.is_available is True

    @pytest.mark.parametrize("invalid_value", [None, 1, 0, "true", "false"])
    def test_rejects_non_boolean_availability(self, invalid_value):
        status = make_status()

        with pytest.raises(ValidationError):
            set_payment_provider_status_availability(
                status.pk,
                is_available=invalid_value,
            )

    def test_cannot_set_terminal_status_as_available(self):
        status = make_status(
            is_terminal=True,
            is_available=False,
        )

        with pytest.raises(ValidationError):
            set_payment_provider_status_availability(
                status.pk,
                is_available=True,
            )

    def test_marks_status_terminal(self):
        status = make_status(is_available=False)

        updated = mark_payment_provider_status_terminal(status.pk)

        assert updated.is_terminal is True

    def test_clears_terminal_flag(self):
        status = make_status(
            is_terminal=True,
            is_available=False,
        )

        updated = mark_payment_provider_status_terminal(
            status.pk,
            is_terminal=False,
        )

        assert updated.is_terminal is False

    @pytest.mark.parametrize("invalid_value", [None, 1, 0, "true"])
    def test_rejects_non_boolean_terminal_flag(self, invalid_value):
        status = make_status()

        with pytest.raises(ValidationError):
            mark_payment_provider_status_terminal(
                status.pk,
                is_terminal=invalid_value,
            )

    def test_cannot_mark_available_status_as_terminal(self):
        status = make_status(is_available=True)

        with pytest.raises(ValidationError):
            mark_payment_provider_status_terminal(status.pk)

        status.refresh_from_db()
        assert status.is_terminal is False

    def test_updates_display_order(self):
        status = make_status(display_order=1)

        updated = update_payment_provider_status_display_order(
            status.pk,
            25,
        )

        assert updated.display_order == 25

    @pytest.mark.parametrize(
        "invalid_order",
        [-1, 1.5, "3", None, True],
    )
    def test_rejects_invalid_display_order(self, invalid_order):
        status = make_status()

        with pytest.raises(ValidationError):
            update_payment_provider_status_display_order(
                status.pk,
                invalid_order,
            )


@pytest.mark.django_db
class TestStatusMetadataOperations:
    def test_merges_metadata_by_default(self):
        status = make_status(
            metadata={
                "provider": "example",
                "region": "west",
            }
        )

        updated = update_payment_provider_status_metadata(
            status.pk,
            {
                "region": "east",
                "verified": True,
            },
        )

        assert updated.metadata == {
            "provider": "example",
            "region": "east",
            "verified": True,
        }

    def test_replaces_metadata_when_merge_is_false(self):
        status = make_status(
            metadata={
                "provider": "example",
                "region": "west",
            }
        )

        updated = update_payment_provider_status_metadata(
            status.pk,
            {"replacement": True},
            merge=False,
        )

        assert updated.metadata == {"replacement": True}

    def test_rejects_non_dictionary_metadata(self):
        status = make_status()

        with pytest.raises(ValidationError):
            update_payment_provider_status_metadata(
                status.pk,
                ["invalid"],
            )

    def test_raises_when_updating_metadata_for_missing_status(self):
        with pytest.raises(ValidationError):
            update_payment_provider_status_metadata(
                "00000000-0000-0000-0000-000000000000",
                {"key": "value"},
            )

    def test_removes_requested_metadata_keys(self):
        status = make_status(
            metadata={
                "keep": "value",
                "remove_one": 1,
                "remove_two": 2,
            }
        )

        updated = remove_payment_provider_status_metadata(
            status.pk,
            "remove_one",
            "remove_two",
        )

        assert updated.metadata == {"keep": "value"}

    def test_ignores_metadata_keys_that_do_not_exist(self):
        status = make_status(metadata={"keep": True})

        updated = remove_payment_provider_status_metadata(
            status.pk,
            "missing",
        )

        assert updated.metadata == {"keep": True}

    def test_returns_status_unchanged_when_no_keys_are_given(self):
        status = make_status(metadata={"keep": True})

        updated = remove_payment_provider_status_metadata(status.pk)

        assert updated.pk == status.pk
        assert updated.metadata == {"keep": True}

    def test_raises_when_removing_metadata_from_missing_status(self):
        with pytest.raises(ValidationError):
            remove_payment_provider_status_metadata(
                "00000000-0000-0000-0000-000000000000",
                "key",
            )


@pytest.mark.django_db
class TestBulkStatusOperations:
    def test_bulk_activates_statuses(self):
        first = make_status(is_active=False)
        second = make_status(is_active=False)

        updated_count = bulk_activate_payment_provider_statuses(
            [first.pk, second.pk]
        )

        first.refresh_from_db()
        second.refresh_from_db()

        assert updated_count == 2
        assert first.is_active is True
        assert second.is_active is True

    def test_bulk_deactivates_statuses(self):
        first = make_status(is_active=True)
        second = make_status(is_active=True)

        updated_count = bulk_deactivate_payment_provider_statuses(
            [first.pk, second.pk]
        )

        first.refresh_from_db()
        second.refresh_from_db()

        assert updated_count == 2
        assert first.is_active is False
        assert second.is_active is False

    def test_bulk_operations_return_zero_for_empty_ids(self):
        assert bulk_activate_payment_provider_statuses([]) == 0
        assert bulk_deactivate_payment_provider_statuses([]) == 0

    def test_bulk_operation_deduplicates_ids(self):
        status = make_status(is_active=False)

        updated_count = bulk_activate_payment_provider_statuses(
            [status.pk, status.pk]
        )

        status.refresh_from_db()

        assert updated_count == 1
        assert status.is_active is True

    def test_bulk_operation_rejects_missing_ids(self):
        status = make_status(is_active=False)

        with pytest.raises(ValidationError):
            bulk_activate_payment_provider_statuses(
                [
                    status.pk,
                    "00000000-0000-0000-0000-000000000000",
                ]
            )

        status.refresh_from_db()
        assert status.is_active is False

    def test_bulk_operation_is_atomic_when_validation_fails(self):
        first = make_status(is_active=False)
        second = make_status(
            is_active=False,
            is_terminal=True,
            is_available=False,
        )

        with pytest.raises(ValidationError):
            _bulk_update_payment_provider_statuses(
                [first.pk, second.pk],
                is_available=True,
            )

        first.refresh_from_db()
        second.refresh_from_db()

        assert first.is_available is False
        assert second.is_available is False

    def test_bulk_operation_rejects_non_mutable_fields(self):
        status = make_status()

        with pytest.raises(ValidationError):
            _bulk_update_payment_provider_statuses(
                [status.pk],
                created_at=status.created_at,
            )


@pytest.mark.django_db
class TestStatusSerializationAndRetrieval:
    def test_serializes_status_fields(self):
        status = make_status(
            code="serialized-status",
            name="Serialized Status",
            description="Serialization test.",
            is_active=True,
            is_system=True,
            is_available=True,
            is_terminal=False,
            display_order=8,
            metadata={"key": "value"},
        )

        result = get_payment_provider_status_service_data(status)

        assert result == {
            "id": str(status.pk),
            "code": "serialized-status",
            "name": "Serialized Status",
            "status": status.status,
            "description": "Serialization test.",
            "is_active": True,
            "is_system": True,
            "is_available": True,
            "is_terminal": False,
            "display_order": 8,
            "metadata": {"key": "value"},
            "created_at": status.created_at,
            "updated_at": status.updated_at,
        }

    def test_serialization_rejects_non_status_instance(self):
        with pytest.raises(ValidationError):
            get_payment_provider_status_service_data(
                {"code": "not-a-model"}
            )

    def test_get_status_or_raise_returns_existing_status(self):
        status = make_status()

        assert get_payment_provider_status_or_raise(status.pk) == status

    def test_get_status_or_raise_raises_for_missing_status(self):
        with pytest.raises(ValidationError):
            get_payment_provider_status_or_raise(
                "00000000-0000-0000-0000-000000000000"
            )

    def test_get_by_code_or_raise_returns_status(self):
        status = make_status(code="lookup-code")

        assert (
            get_payment_provider_status_by_code_or_raise("LOOKUP-CODE")
            == status
        )

    def test_get_by_code_or_raise_can_include_inactive_status(self):
        status = make_status(
            code="inactive-code",
            is_active=False,
        )

        assert (
            get_payment_provider_status_by_code_or_raise(
                "inactive-code",
                include_inactive=True,
            )
            == status
        )

    def test_get_by_code_or_raise_excludes_inactive_by_default(self):
        make_status(
            code="inactive-code",
            is_active=False,
        )

        with pytest.raises(ValidationError):
            get_payment_provider_status_by_code_or_raise(
                "inactive-code"
            )

    def test_get_by_name_or_raise_returns_status(self):
        status = make_status(name="Lookup Name")

        assert (
            get_payment_provider_status_by_name_or_raise("lookup name")
            == status
        )

    def test_get_by_name_or_raise_raises_for_missing_status(self):
        with pytest.raises(ValidationError):
            get_payment_provider_status_by_name_or_raise(
                "Missing Name"
            )

    def test_get_by_value_or_raise_returns_status(self):
        status = make_status(
            status=PaymentProviderStatus.StatusChoices.PENDING
        )

        assert (
            get_payment_provider_status_by_value_or_raise(
                PaymentProviderStatus.StatusChoices.PENDING
            )
            == status
        )

    def test_get_by_value_or_raise_raises_for_missing_status(self):
        with pytest.raises(ValidationError):
            get_payment_provider_status_by_value_or_raise(
                PaymentProviderStatus.StatusChoices.RETIRED
            )


@pytest.mark.django_db
class TestStatusDataValidation:
    def test_validates_new_status_without_saving(self):
        status = validate_payment_provider_status_data(
            {
                "code": "validated-status",
                "name": "Validated Status",
                "status": PaymentProviderStatus.StatusChoices.PENDING,
                "metadata": {"valid": True},
            }
        )

        assert isinstance(status, PaymentProviderStatus)
        assert status.pk is None
        assert status.code == "validated-status"
        assert status.name == "Validated Status"
        assert status.metadata == {"valid": True}
        assert not PaymentProviderStatus.objects.filter(
            code="validated-status"
        ).exists()

    def test_validates_existing_status_updates_without_saving(self):
        status = make_status()
        original_name = status.name

        validated = validate_payment_provider_status_data(
            {"name": "Validated Update"},
            instance=status,
        )

        assert validated is status
        assert status.name == "Validated Update"

        status.refresh_from_db()
        assert status.name == original_name

    def test_rejects_invalid_data(self):
        with pytest.raises(ValidationError):
            validate_payment_provider_status_data(
                {
                    "code": "invalid-validation",
                    "name": "Invalid Validation",
                    "status": "INVALID",
                }
            )

    def test_rejects_non_dictionary_data(self):
        with pytest.raises(ValidationError):
            validate_payment_provider_status_data(["invalid"])


@pytest.mark.django_db
class TestStatusQueryAndManagementServices:
    def test_get_statuses_excludes_inactive_by_default(self):
        active = make_status(is_active=True)
        make_status(is_active=False)

        results = get_payment_provider_statuses()

        assert active in results
        assert results.count() == 1

    def test_get_statuses_can_include_inactive(self):
        active = make_status(is_active=True)
        inactive = make_status(is_active=False)

        results = get_payment_provider_statuses(
            include_inactive=True
        )

        assert set(results) == {active, inactive}

    def test_get_statuses_for_management_includes_inactive_by_default(self):
        active = make_status(is_active=True)
        inactive = make_status(is_active=False)

        results = get_payment_provider_statuses_for_management()

        assert set(results) == {active, inactive}

    def test_get_statuses_for_management_can_exclude_inactive(self):
        active = make_status(is_active=True)
        make_status(is_active=False)

        results = get_payment_provider_statuses_for_management(
            include_inactive=False
        )

        assert list(results) == [active]

    def test_get_statuses_for_classification_returns_active_statuses(self):
        active = make_status(is_active=True)
        make_status(is_active=False)

        assert list(get_payment_provider_statuses_for_classification()) == [
            active
        ]

    def test_get_statuses_for_available_providers(self):
        available = make_status(
            is_available=True,
            is_terminal=False,
        )
        make_status(is_available=False)
        make_status(
            is_available=False,
            is_terminal=True,
        )

        results = get_payment_provider_statuses_for_available_providers()

        assert list(results) == [available]

    def test_get_statuses_for_unavailable_providers(self):
        unavailable = make_status(is_available=False)
        make_status(is_available=True)

        results = get_payment_provider_statuses_for_unavailable_providers()

        assert list(results) == [unavailable]

    def test_get_statuses_for_terminal_lifecycle(self):
        terminal = make_status(is_terminal=True)

        results = get_payment_provider_statuses_for_terminal_lifecycle()

        assert list(results) == [terminal]

    def test_get_statuses_for_non_terminal_lifecycle(self):
        non_terminal = make_status(is_terminal=False)
        make_status(is_terminal=True)

        results = get_payment_provider_statuses_for_non_terminal_lifecycle()

        assert list(results) == [non_terminal]

    def test_search_statuses_for_management(self):
        matching = make_status(
            code="search-provider",
            name="Search Provider",
            description="Special provider review.",
        )
        make_status(name="Unrelated Status")

        results = search_payment_provider_statuses_for_management(
            "special"
        )

        assert list(results) == [matching]

    def test_search_statuses_for_management_can_filter_classifications(self):
        matching = make_status(
            is_system=True,
            is_available=True,
        )
        make_status(
            is_system=False,
            is_available=True,
        )

        results = search_payment_provider_statuses_for_management(
            "",
            is_system=True,
            is_available=True,
        )

        assert list(results) == [matching]

    def test_filter_statuses_for_management(self):
        matching = make_status(
            code="filter-target",
            is_active=True,
            is_system=True,
            display_order=15,
        )
        make_status(
            code="filter-other",
            is_active=True,
            is_system=False,
            display_order=15,
        )

        results = filter_payment_provider_statuses_for_management(
            code="FILTER-TARGET",
            is_system=True,
            display_order=15,
        )

        assert list(results) == [matching]

    def test_statistics_include_expected_classification_counts(self):
        make_status(
            is_active=True,
            is_system=True,
            is_available=True,
            is_terminal=False,
        )
        make_status(
            is_active=True,
            is_system=False,
            is_available=False,
            is_terminal=True,
        )
        make_status(
            is_active=False,
            is_system=False,
            is_available=False,
            is_terminal=False,
        )

        statistics = get_payment_provider_status_statistics()

        assert statistics == {
            "total": 2,
            "system": 1,
            "custom": 1,
            "available": 1,
            "unavailable": 1,
            "terminal": 1,
            "non_terminal": 1,
        }

    def test_statistics_can_include_inactive_statuses(self):
        make_status(is_active=True)
        make_status(is_active=False)

        statistics = get_payment_provider_status_statistics(
            include_inactive=True
        )

        assert statistics["total"] == 2

    def test_export_returns_statuses_in_display_order(self):
        later = make_status(display_order=20, name="Later Status")
        earlier = make_status(display_order=5, name="Earlier Status")

        results = list(get_payment_provider_statuses_for_export())

        assert results == [earlier, later]

    def test_export_can_include_inactive_statuses(self):
        active = make_status(is_active=True)
        inactive = make_status(is_active=False)

        results = get_payment_provider_statuses_for_export(
            include_inactive=True
        )

        assert set(results) == {active, inactive}


@pytest.mark.django_db
class TestStatusExistenceHelpers:
    def test_code_exists_returns_true_for_existing_code(self):
        make_status(code="existing-code")

        assert payment_provider_status_code_exists("EXISTING-CODE") is True

    def test_code_exists_returns_false_for_missing_or_empty_code(self):
        assert payment_provider_status_code_exists("missing-code") is False
        assert payment_provider_status_code_exists("") is False
        assert payment_provider_status_code_exists(None) is False

    def test_name_exists_returns_true_for_existing_name(self):
        make_status(name="Existing Name")

        assert payment_provider_status_name_exists("Existing Name") is True

    def test_name_exists_returns_false_for_missing_or_empty_name(self):
        assert payment_provider_status_name_exists("Missing Name") is False
        assert payment_provider_status_name_exists("") is False
        assert payment_provider_status_name_exists(None) is False

    def test_value_exists_returns_true_for_existing_status_value(self):
        make_status(status=PaymentProviderStatus.StatusChoices.PENDING)

        assert payment_provider_status_value_exists(
            PaymentProviderStatus.StatusChoices.PENDING
        ) is True

    def test_value_exists_returns_false_for_missing_or_empty_value(self):
        assert payment_provider_status_value_exists(
            PaymentProviderStatus.StatusChoices.RETIRED
        ) is False
        assert payment_provider_status_value_exists("") is False
        assert payment_provider_status_value_exists(None) is False


@pytest.mark.django_db
class TestStatusAssignmentGuards:
    def test_ensure_available_returns_active_available_status(self):
        status = make_status(
            is_active=True,
            is_available=True,
            is_terminal=False,
        )

        assert ensure_payment_provider_status_available(status.pk) == status

    def test_ensure_available_rejects_inactive_status(self):
        status = make_status(
            is_active=False,
            is_available=True,
        )

        with pytest.raises(ValidationError):
            ensure_payment_provider_status_available(status.pk)

    def test_ensure_available_rejects_unavailable_status(self):
        status = make_status(
            is_active=True,
            is_available=False,
        )

        with pytest.raises(ValidationError):
            ensure_payment_provider_status_available(status.pk)

    def test_ensure_available_rejects_terminal_status(self):
        status = make_status(
            is_active=True,
            is_available=False,
            is_terminal=True,
        )

        with pytest.raises(ValidationError):
            ensure_payment_provider_status_available(status.pk)

    def test_ensure_available_raises_for_missing_status(self):
        with pytest.raises(ValidationError):
            ensure_payment_provider_status_available(
                "00000000-0000-0000-0000-000000000000"
            )

    def test_ensure_assignable_returns_active_status(self):
        status = make_status(is_active=True)

        assert ensure_payment_provider_status_is_assignable(status.pk) == status

    def test_ensure_assignable_allows_terminal_status(self):
        status = make_status(
            is_active=True,
            is_terminal=True,
            is_available=False,
        )

        assert ensure_payment_provider_status_is_assignable(status.pk) == status

    def test_ensure_assignable_rejects_inactive_status(self):
        status = make_status(is_active=False)

        with pytest.raises(ValidationError):
            ensure_payment_provider_status_is_assignable(status.pk)

    def test_ensure_assignable_raises_for_missing_status(self):
        with pytest.raises(ValidationError):
            ensure_payment_provider_status_is_assignable(
                "00000000-0000-0000-0000-000000000000"
            )


@pytest.mark.django_db
class TestSystemAndCustomStatusQueries:
    def test_get_active_system_statuses(self):
        active_system = make_status(
            is_system=True,
            is_active=True,
        )
        make_status(
            is_system=True,
            is_active=False,
        )
        make_status(
            is_system=False,
            is_active=True,
        )

        assert list(get_active_system_payment_provider_statuses()) == [
            active_system
        ]

    def test_get_active_custom_statuses(self):
        active_custom = make_status(
            is_system=False,
            is_active=True,
        )
        make_status(
            is_system=False,
            is_active=False,
        )
        make_status(
            is_system=True,
            is_active=True,
        )

        assert list(get_active_custom_payment_provider_statuses()) == [
            active_custom
        ]

    def test_get_inactive_system_statuses(self):
        inactive_system = make_status(
            is_system=True,
            is_active=False,
        )
        make_status(
            is_system=True,
            is_active=True,
        )
        make_status(
            is_system=False,
            is_active=False,
        )

        assert list(get_inactive_system_payment_provider_statuses()) == [
            inactive_system
        ]

    def test_get_inactive_custom_statuses(self):
        inactive_custom = make_status(
            is_system=False,
            is_active=False,
        )
        make_status(
            is_system=False,
            is_active=True,
        )
        make_status(
            is_system=True,
            is_active=False,
        )

        assert list(get_inactive_custom_payment_provider_statuses()) == [
            inactive_custom
        ]


@pytest.mark.django_db
class TestStatusChoiceAndFilterHelpers:
    def test_get_statuses_by_values(self):
        pending = make_status(
            status=PaymentProviderStatus.StatusChoices.PENDING
        )
        active = make_status(
            status=PaymentProviderStatus.StatusChoices.ACTIVE
        )
        make_status(status=PaymentProviderStatus.StatusChoices.FAILED)

        results = get_payment_provider_statuses_by_values(
            [
                PaymentProviderStatus.StatusChoices.PENDING,
                PaymentProviderStatus.StatusChoices.ACTIVE,
            ]
        )

        assert set(results) == {pending, active}

    def test_get_statuses_by_values_can_include_inactive(self):
        inactive = make_status(
            status=PaymentProviderStatus.StatusChoices.PENDING,
            is_active=False,
        )

        results = get_payment_provider_statuses_by_values(
            [PaymentProviderStatus.StatusChoices.PENDING],
            include_inactive=True,
        )

        assert list(results) == [inactive]

    def test_get_status_by_choice_returns_queryset(self):
        status = make_status(
            status=PaymentProviderStatus.StatusChoices.PENDING
        )

        results = get_payment_provider_status_by_choice(
            PaymentProviderStatus.StatusChoices.PENDING
        )

        assert list(results) == [status]

    def test_get_statuses_by_lifecycle_state(self):
        terminal = make_status(is_terminal=True)

        results = get_payment_provider_statuses_by_lifecycle_state(
            is_terminal=True
        )

        assert list(results) == [terminal]

    def test_lifecycle_state_query_can_include_inactive(self):
        inactive_terminal = make_status(
            is_active=False,
            is_terminal=True,
        )

        results = get_payment_provider_statuses_by_lifecycle_state(
            is_terminal=True,
            include_inactive=True,
        )

        assert list(results) == [inactive_terminal]

    @pytest.mark.parametrize("invalid_value", [None, 0, 1, "true"])
    def test_lifecycle_state_query_rejects_non_boolean_value(
        self,
        invalid_value,
    ):
        with pytest.raises(ValidationError):
            get_payment_provider_statuses_by_lifecycle_state(
                is_terminal=invalid_value
            )

    def test_get_statuses_by_availability(self):
        available = make_status(is_available=True)

        results = get_payment_provider_statuses_by_availability(
            is_available=True
        )

        assert list(results) == [available]

    def test_availability_query_can_include_inactive(self):
        inactive = make_status(
            is_active=False,
            is_available=False,
        )

        results = get_payment_provider_statuses_by_availability(
            is_available=False,
            include_inactive=True,
        )

        assert inactive in results

    @pytest.mark.parametrize("invalid_value", [None, 0, 1, "false"])
    def test_availability_query_rejects_non_boolean_value(
        self,
        invalid_value,
    ):
        with pytest.raises(ValidationError):
            get_payment_provider_statuses_by_availability(
                is_available=invalid_value
            )