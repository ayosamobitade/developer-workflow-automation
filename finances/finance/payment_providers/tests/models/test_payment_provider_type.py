import uuid

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_providers.models.core_provider.payment_provider_type import (
    PaymentProviderType,
)
from core.finance.payment_providers.tests.factories.payment_provider_type_factory import (
    PaymentProviderTypeFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentProviderTypeCreation:
    def test_factory_creates_payment_provider_type(self):
        provider_type = PaymentProviderTypeFactory()

        assert isinstance(provider_type, PaymentProviderType)
        assert isinstance(provider_type.pk, uuid.UUID)
        assert provider_type.pk is not None
        assert provider_type.code
        assert provider_type.name
        assert provider_type.type in PaymentProviderType.TypeChoices.values

    def test_factory_generates_unique_codes_names_and_type_values(self):
        first = PaymentProviderTypeFactory()
        second = PaymentProviderTypeFactory()

        assert first.code != second.code
        assert first.name != second.name
        assert first.type != second.type

    def test_default_field_values(self):
        provider_type = PaymentProviderTypeFactory()

        assert provider_type.description
        assert provider_type.is_active is True
        assert provider_type.is_system is False
        assert provider_type.display_order >= 0
        assert provider_type.metadata == {}

    def test_factory_supports_inactive_trait(self):
        provider_type = PaymentProviderTypeFactory(inactive=True)

        assert provider_type.is_active is False

    def test_factory_supports_system_trait(self):
        provider_type = PaymentProviderTypeFactory(system=True)

        assert provider_type.is_system is True
        assert provider_type.is_active is True

    def test_factory_supports_inactive_system_trait(self):
        provider_type = PaymentProviderTypeFactory(inactive_system=True)

        assert provider_type.is_active is False
        assert provider_type.is_system is True

    def test_factory_supports_metadata_trait(self):
        provider_type = PaymentProviderTypeFactory(with_metadata=True)

        assert provider_type.metadata == {
            "source": "factory",
            "configuration": {"enabled": True},
        }

    def test_explicit_values_are_preserved_except_normalized_fields(self):
        provider_type = PaymentProviderTypeFactory(
            code="  custom_provider  ",
            name="  Custom Provider  ",
            description="A custom payment provider classification.",
            type=PaymentProviderType.TypeChoices.OTHER,
            is_active=False,
            is_system=True,
            display_order=15,
            metadata={"region": "NG"},
        )

        assert provider_type.code == "CUSTOM_PROVIDER"
        assert provider_type.name == "Custom Provider"
        assert provider_type.description == (
            "A custom payment provider classification."
        )
        assert provider_type.type == PaymentProviderType.TypeChoices.OTHER
        assert provider_type.is_active is False
        assert provider_type.is_system is True
        assert provider_type.display_order == 15
        assert provider_type.metadata == {"region": "NG"}


class TestPaymentProviderTypeFields:
    def test_id_is_a_non_editable_uuid_primary_key(self):
        field = PaymentProviderType._meta.get_field("id")

        assert isinstance(field, PaymentProviderType._meta.pk.__class__)
        assert field.primary_key is True
        assert field.editable is False
        assert field.get_internal_type() == "UUIDField"

    def test_code_field_configuration(self):
        field = PaymentProviderType._meta.get_field("code")

        assert field.max_length == 50
        assert field.unique is True
        assert field.db_index is True

    def test_name_field_configuration(self):
        field = PaymentProviderType._meta.get_field("name")

        assert field.max_length == 100
        assert field.unique is True

    def test_type_field_configuration(self):
        field = PaymentProviderType._meta.get_field("type")

        assert field.max_length == 50
        assert field.unique is True
        assert field.db_index is True
        assert field.choices == PaymentProviderType.TypeChoices.choices

    def test_description_is_optional(self):
        field = PaymentProviderType._meta.get_field("description")

        assert field.blank is True

    def test_active_and_system_flags_have_expected_defaults(self):
        assert PaymentProviderType._meta.get_field("is_active").default is True
        assert PaymentProviderType._meta.get_field("is_system").default is False

    def test_display_order_is_non_negative_integer_field(self):
        field = PaymentProviderType._meta.get_field("display_order")

        assert field.get_internal_type() == "PositiveIntegerField"
        assert field.default == 0

    def test_metadata_is_json_with_dictionary_default(self):
        field = PaymentProviderType._meta.get_field("metadata")

        assert field.get_internal_type() == "JSONField"
        assert field.default is dict
        assert field.blank is True

    def test_created_at_is_automatically_added_and_indexed(self):
        field = PaymentProviderType._meta.get_field("created_at")

        assert field.auto_now_add is True
        assert field.db_index is True

    def test_updated_at_is_automatically_updated(self):
        field = PaymentProviderType._meta.get_field("updated_at")

        assert field.auto_now is True


class TestPaymentProviderTypeChoices:
    @pytest.mark.parametrize(
        "choice_value",
        [
            PaymentProviderType.TypeChoices.PAYMENT_GATEWAY,
            PaymentProviderType.TypeChoices.PAYMENT_PROCESSOR,
            PaymentProviderType.TypeChoices.ACQUIRER,
            PaymentProviderType.TypeChoices.BANK,
            PaymentProviderType.TypeChoices.MOBILE_MONEY_OPERATOR,
            PaymentProviderType.TypeChoices.DIGITAL_WALLET,
            PaymentProviderType.TypeChoices.PAYMENT_FACILITATOR,
            PaymentProviderType.TypeChoices.PAYMENT_ORCHESTRATOR,
            PaymentProviderType.TypeChoices.BUY_NOW_PAY_LATER,
            PaymentProviderType.TypeChoices.CRYPTOCURRENCY_PROCESSOR,
            PaymentProviderType.TypeChoices.ALTERNATIVE_PAYMENT_PROVIDER,
            PaymentProviderType.TypeChoices.OTHER,
        ],
    )
    def test_each_supported_type_choice_can_be_persisted(self, choice_value):
        provider_type = PaymentProviderTypeFactory(type=choice_value)

        provider_type.refresh_from_db()

        assert provider_type.type == choice_value

    def test_type_choices_contains_expected_values(self):
        expected_values = {
            "PAYMENT_GATEWAY",
            "PAYMENT_PROCESSOR",
            "ACQUIRER",
            "BANK",
            "MOBILE_MONEY_OPERATOR",
            "DIGITAL_WALLET",
            "PAYMENT_FACILITATOR",
            "PAYMENT_ORCHESTRATOR",
            "BUY_NOW_PAY_LATER",
            "CRYPTOCURRENCY_PROCESSOR",
            "ALTERNATIVE_PAYMENT_PROVIDER",
            "OTHER",
        }

        assert set(PaymentProviderType.TypeChoices.values) == expected_values

    def test_invalid_type_fails_full_clean(self):
        provider_type = PaymentProviderType(
            code="INVALID_TYPE",
            name="Invalid Type",
            type="NOT_A_SUPPORTED_TYPE",
        )

        with pytest.raises(ValidationError) as exc_info:
            provider_type.full_clean()

        assert "type" in exc_info.value.message_dict

    def test_type_is_required(self):
        provider_type = PaymentProviderType(
            code="MISSING_TYPE",
            name="Missing Type",
            type="",
        )

        with pytest.raises(ValidationError) as exc_info:
            provider_type.full_clean()

        assert "type" in exc_info.value.message_dict


class TestPaymentProviderTypeNormalization:
    def test_save_converts_code_to_uppercase(self):
        provider_type = PaymentProviderTypeFactory(code="lowercase_code")

        assert provider_type.code == "LOWERCASE_CODE"

    def test_save_strips_code_whitespace(self):
        provider_type = PaymentProviderTypeFactory(code="  CUSTOM_CODE  ")

        assert provider_type.code == "CUSTOM_CODE"

    def test_save_strips_name_whitespace(self):
        provider_type = PaymentProviderTypeFactory(name="  Custom Name  ")

        assert provider_type.name == "Custom Name"

    def test_save_normalizes_code_and_name_together(self):
        provider_type = PaymentProviderTypeFactory(
            code="  mixed_case_code  ",
            name="  Mixed Case Name  ",
        )

        assert provider_type.code == "MIXED_CASE_CODE"
        assert provider_type.name == "Mixed Case Name"

    def test_update_normalizes_code_and_name(self):
        provider_type = PaymentProviderTypeFactory()
        provider_type.code = "  updated_code  "
        provider_type.name = "  Updated Name  "
        provider_type.save()

        provider_type.refresh_from_db()

        assert provider_type.code == "UPDATED_CODE"
        assert provider_type.name == "Updated Name"


class TestPaymentProviderTypePersistence:
    def test_created_record_can_be_retrieved_from_database(self):
        provider_type = PaymentProviderTypeFactory()

        retrieved = PaymentProviderType.objects.get(pk=provider_type.pk)

        assert retrieved.code == provider_type.code
        assert retrieved.name == provider_type.name
        assert retrieved.type == provider_type.type

    def test_string_representation_returns_name(self):
        provider_type = PaymentProviderTypeFactory(name="Banking Provider")

        assert str(provider_type) == "Banking Provider"

    def test_metadata_is_persisted(self):
        metadata = {
            "region": "NG",
            "supported_currencies": ["NGN", "USD"],
            "settings": {"settlement_enabled": True},
        }
        provider_type = PaymentProviderTypeFactory(metadata=metadata)

        provider_type.refresh_from_db()

        assert provider_type.metadata == metadata

    def test_empty_metadata_dictionary_is_persisted(self):
        provider_type = PaymentProviderTypeFactory(metadata={})

        provider_type.refresh_from_db()

        assert provider_type.metadata == {}

    def test_metadata_default_is_not_shared_between_instances(self):
        first = PaymentProviderTypeFactory()
        second = PaymentProviderTypeFactory()

        first.metadata["custom"] = "value"
        first.save()

        second.refresh_from_db()

        assert second.metadata == {}

    def test_timestamps_are_populated_on_creation(self):
        before_creation = timezone.now()
        provider_type = PaymentProviderTypeFactory()
        after_creation = timezone.now()

        assert before_creation <= provider_type.created_at <= after_creation
        assert before_creation <= provider_type.updated_at <= after_creation

    def test_updated_at_changes_when_record_is_saved(self):
        provider_type = PaymentProviderTypeFactory()
        original_updated_at = provider_type.updated_at

        provider_type.description = "Updated description."
        provider_type.save()

        provider_type.refresh_from_db()

        assert provider_type.updated_at >= original_updated_at
        assert provider_type.description == "Updated description."

    def test_save_with_update_fields_still_normalizes_values(self):
        provider_type = PaymentProviderTypeFactory()
        provider_type.code = "  changed_code  "
        provider_type.name = "  Changed Name  "
        provider_type.save(update_fields=["code", "name"])

        provider_type.refresh_from_db()

        assert provider_type.code == "CHANGED_CODE"
        assert provider_type.name == "Changed Name"


class TestPaymentProviderTypeUniqueness:
    def test_code_must_be_unique(self):
        existing = PaymentProviderTypeFactory()
        duplicate = PaymentProviderType(
            code=existing.code.lower(),
            name="Another Provider Type",
            type=PaymentProviderType.TypeChoices.OTHER,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                duplicate.save()

    def test_name_must_be_unique(self):
        existing = PaymentProviderTypeFactory()
        duplicate = PaymentProviderType(
            code="ANOTHER_PROVIDER_TYPE",
            name=existing.name,
            type=PaymentProviderType.TypeChoices.OTHER,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                duplicate.save()

    def test_type_must_be_unique(self):
        existing = PaymentProviderTypeFactory()
        duplicate = PaymentProviderType(
            code="ANOTHER_PROVIDER_TYPE",
            name="Another Provider Type",
            type=existing.type,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                duplicate.save()

    def test_code_uniqueness_is_case_insensitive_after_normalization(self):
        existing = PaymentProviderTypeFactory(code="gateway")
        duplicate = PaymentProviderType(
            code="GATEWAY",
            name="Another Gateway",
            type=PaymentProviderType.TypeChoices.OTHER,
        )

        assert existing.code == "GATEWAY"

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                duplicate.save()

    def test_name_uniqueness_is_checked_after_whitespace_normalization(self):
        existing = PaymentProviderTypeFactory(name="Payment Gateway")
        duplicate = PaymentProviderType(
            code="ANOTHER_GATEWAY",
            name="  Payment Gateway  ",
            type=PaymentProviderType.TypeChoices.OTHER,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                duplicate.save()


class TestPaymentProviderTypeDatabaseConstraints:
    def test_empty_code_is_rejected_by_database_constraint(self):
        provider_type = PaymentProviderType(
            code="",
            name="Empty Code Type",
            type=PaymentProviderType.TypeChoices.PAYMENT_GATEWAY,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                provider_type.save()

    def test_whitespace_code_is_rejected_after_save_normalization(self):
        provider_type = PaymentProviderType(
            code="   ",
            name="Whitespace Code Type",
            type=PaymentProviderType.TypeChoices.PAYMENT_GATEWAY,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                provider_type.save()

    def test_empty_name_is_rejected_by_database_constraint(self):
        provider_type = PaymentProviderType(
            code="EMPTY_NAME",
            name="",
            type=PaymentProviderType.TypeChoices.PAYMENT_GATEWAY,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                provider_type.save()

    def test_whitespace_name_is_rejected_after_save_normalization(self):
        provider_type = PaymentProviderType(
            code="WHITESPACE_NAME",
            name="   ",
            type=PaymentProviderType.TypeChoices.PAYMENT_GATEWAY,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                provider_type.save()

    def test_full_clean_rejects_empty_code(self):
        provider_type = PaymentProviderType(
            code="",
            name="Valid Name",
            type=PaymentProviderType.TypeChoices.PAYMENT_GATEWAY,
        )

        with pytest.raises(ValidationError) as exc_info:
            provider_type.full_clean()

        assert "code" in exc_info.value.message_dict

    def test_full_clean_rejects_empty_name(self):
        provider_type = PaymentProviderType(
            code="VALID_CODE",
            name="",
            type=PaymentProviderType.TypeChoices.PAYMENT_GATEWAY,
        )

        with pytest.raises(ValidationError) as exc_info:
            provider_type.full_clean()

        assert "name" in exc_info.value.message_dict


class TestPaymentProviderTypeOrderingAndMetadata:
    def test_default_ordering_uses_display_order_then_name(self):
        later = PaymentProviderTypeFactory(
            display_order=10,
            name="Later Type",
        )
        alphabetically_second = PaymentProviderTypeFactory(
            display_order=5,
            name="Zulu Type",
        )
        alphabetically_first = PaymentProviderTypeFactory(
            display_order=5,
            name="Alpha Type",
        )

        results = list(PaymentProviderType.objects.all())

        assert results.index(alphabetically_first) < results.index(
            alphabetically_second
        )
        assert results.index(alphabetically_second) < results.index(later)

    def test_meta_ordering_is_configured(self):
        assert PaymentProviderType._meta.ordering == ("display_order", "name")

    def test_verbose_names_are_configured(self):
        assert PaymentProviderType._meta.verbose_name == "Payment Provider Type"
        assert (
            PaymentProviderType._meta.verbose_name_plural
            == "Payment Provider Types"
        )

    def test_active_display_order_index_is_configured(self):
        index_names = {
            index.name for index in PaymentProviderType._meta.indexes
        }

        assert "pp_type_active_order_idx" in index_names

    def test_expected_database_constraints_are_configured(self):
        constraint_names = {
            constraint.name
            for constraint in PaymentProviderType._meta.constraints
        }

        assert constraint_names == {
            "pp_type_code_not_empty",
            "pp_type_name_not_empty",
        }

    def test_display_order_rejects_negative_values_during_validation(self):
        provider_type = PaymentProviderType(
            code="NEGATIVE_ORDER",
            name="Negative Order",
            type=PaymentProviderType.TypeChoices.PAYMENT_GATEWAY,
            display_order=-1,
        )

        with pytest.raises(ValidationError) as exc_info:
            provider_type.full_clean()

        assert "display_order" in exc_info.value.message_dict

    def test_metadata_accepts_nested_json_compatible_values(self):
        metadata = {
            "country": "NG",
            "currencies": ["NGN", "USD"],
            "features": {
                "settlement": True,
                "recurring": False,
            },
            "priority": 3,
        }
        provider_type = PaymentProviderTypeFactory(metadata=metadata)

        provider_type.refresh_from_db()

        assert provider_type.metadata == metadata


class TestPaymentProviderTypeQueryBehavior:
    def test_all_records_are_returned_by_default_queryset(self):
        first = PaymentProviderTypeFactory()
        second = PaymentProviderTypeFactory()

        results = PaymentProviderType.objects.all()

        assert results.count() == 2
        assert first in results
        assert second in results

    def test_inactive_records_are_persisted_and_queryable(self):
        provider_type = PaymentProviderTypeFactory(is_active=False)

        retrieved = PaymentProviderType.objects.get(pk=provider_type.pk)

        assert retrieved.is_active is False

    def test_system_records_are_persisted_and_queryable(self):
        provider_type = PaymentProviderTypeFactory(is_system=True)

        retrieved = PaymentProviderType.objects.get(pk=provider_type.pk)

        assert retrieved.is_system is True

    def test_deleting_record_removes_it_from_database(self):
        provider_type = PaymentProviderTypeFactory()
        provider_type_id = provider_type.pk

        provider_type.delete()

        assert not PaymentProviderType.objects.filter(
            pk=provider_type_id
        ).exists()

    def test_display_order_can_be_updated_independently(self):
        provider_type = PaymentProviderTypeFactory(display_order=1)

        provider_type.display_order = 25
        provider_type.save(update_fields=["display_order"])

        provider_type.refresh_from_db()

        assert provider_type.display_order == 25