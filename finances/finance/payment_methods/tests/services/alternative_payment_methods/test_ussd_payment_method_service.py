import pytest
from django.core.exceptions import ValidationError

from core.finance.payment_methods.models.alternative_payment_methods.ussd_payment_method import (
    USSDPaymentMethod,
)
from core.finance.payment_methods.services.alternative_payment_methods.ussd_payment_method_service import (
    USSDPaymentMethodService,
)
from core.finance.payment_methods.tests.factories.alternative_payment_method_details_factory import (
    PaymentMethodFactory,
)


pytestmark = pytest.mark.django_db


def create_ussd_payment_method(**overrides):
    """Create a valid USSD record with its own central payment method."""
    attributes = {
        "payment_method": PaymentMethodFactory(),
        "provider_type": USSDPaymentMethod.USSDProviderType.BANK,
        "provider_name": "Access Bank",
        "channel_type": USSDPaymentMethod.USSDChannelType.BANKING,
        "channel_name": "Access Bank USSD",
        "ussd_code": "*901#",
        "country_code": "NG",
        "currency": "NGN",
        "instructions": "Dial the code and follow the prompts.",
        "metadata": {},
    }
    attributes.update(overrides)
    return USSDPaymentMethod.objects.create(**attributes)


class TestUSSDPaymentMethodServiceRetrieval:
    def test_get_by_id_returns_matching_record(self):
        instance = create_ussd_payment_method()

        result = USSDPaymentMethodService.get_by_id(instance.pk)

        assert result == instance

    def test_get_by_id_returns_none_for_unknown_id(self):
        assert USSDPaymentMethodService.get_by_id(
            "00000000-0000-0000-0000-000000000001"
        ) is None

    def test_get_by_payment_method_id_returns_matching_record(self):
        instance = create_ussd_payment_method()

        result = USSDPaymentMethodService.get_by_payment_method_id(
            instance.payment_method_id
        )

        assert result == instance

    def test_get_by_payment_method_id_returns_none_when_missing(self):
        payment_method = PaymentMethodFactory()

        assert USSDPaymentMethodService.get_by_payment_method_id(
            payment_method.pk
        ) is None

    def test_get_available_for_payment_method_returns_available_record(self):
        instance = create_ussd_payment_method(is_available=True)

        result = USSDPaymentMethodService.get_available_for_payment_method(
            instance.payment_method_id
        )

        assert result == instance

    def test_get_available_for_payment_method_excludes_unavailable_record(self):
        instance = create_ussd_payment_method(is_available=False)

        result = USSDPaymentMethodService.get_available_for_payment_method(
            instance.payment_method_id
        )

        assert result is None

    def test_get_available_for_payment_method_returns_none_for_empty_id(self):
        assert (
            USSDPaymentMethodService.get_available_for_payment_method(None)
            is None
        )

    def test_get_all_returns_all_records(self):
        first = create_ussd_payment_method()
        second = create_ussd_payment_method(ussd_code="*737#")

        result = USSDPaymentMethodService.get_all()

        assert set(result.values_list("pk", flat=True)) == {
            first.pk,
            second.pk,
        }

    def test_get_available_returns_only_available_records(self):
        available = create_ussd_payment_method(is_available=True)
        create_ussd_payment_method(
            is_available=False,
            ussd_code="*737#",
        )

        result = USSDPaymentMethodService.get_available()

        assert list(result) == [available]

    def test_get_unavailable_returns_only_unavailable_records(self):
        unavailable = create_ussd_payment_method(is_available=False)
        create_ussd_payment_method(
            is_available=True,
            ussd_code="*737#",
        )

        result = USSDPaymentMethodService.get_unavailable()

        assert list(result) == [unavailable]

    def test_get_queryset_for_display_returns_available_records(self):
        available = create_ussd_payment_method(is_available=True)
        create_ussd_payment_method(
            is_available=False,
            ussd_code="*737#",
        )

        result = USSDPaymentMethodService.get_queryset_for_display()

        assert list(result) == [available]


class TestUSSDPaymentMethodServiceCreation:
    def test_create_with_payment_method_instance(self):
        payment_method = PaymentMethodFactory()

        instance = USSDPaymentMethodService.create(
            payment_method=payment_method,
            provider_type=USSDPaymentMethod.USSDProviderType.BANK,
            provider_name="Access Bank",
            channel_type=USSDPaymentMethod.USSDChannelType.BANKING,
            channel_name="Access Bank USSD",
            ussd_code="*901#",
        )

        assert instance.pk is not None
        assert instance.payment_method_id == payment_method.pk
        assert instance.provider_name == "Access Bank"

    def test_create_with_payment_method_id(self):
        payment_method = PaymentMethodFactory()

        instance = USSDPaymentMethodService.create(
            payment_method_id=payment_method.pk,
            provider_type=USSDPaymentMethod.USSDProviderType.BANK,
            provider_name="Access Bank",
            channel_type=USSDPaymentMethod.USSDChannelType.BANKING,
            channel_name="Access Bank USSD",
            ussd_code="*901#",
        )

        assert instance.payment_method_id == payment_method.pk
        assert USSDPaymentMethod.objects.filter(pk=instance.pk).exists()

    def test_create_requires_a_payment_method(self):
        with pytest.raises(ValidationError) as exc_info:
            USSDPaymentMethodService.create(
                provider_type=USSDPaymentMethod.USSDProviderType.BANK,
                provider_name="Access Bank",
                channel_type=USSDPaymentMethod.USSDChannelType.BANKING,
                channel_name="Access Bank USSD",
                ussd_code="*901#",
            )

        assert "payment_method" in exc_info.value.message_dict

    def test_create_rejects_both_payment_method_arguments(self):
        payment_method = PaymentMethodFactory()

        with pytest.raises(ValidationError) as exc_info:
            USSDPaymentMethodService.create(
                payment_method=payment_method,
                payment_method_id=payment_method.pk,
                provider_type=USSDPaymentMethod.USSDProviderType.BANK,
                provider_name="Access Bank",
                channel_type=USSDPaymentMethod.USSDChannelType.BANKING,
                channel_name="Access Bank USSD",
                ussd_code="*901#",
            )

        assert "payment_method" in exc_info.value.message_dict

    def test_create_rejects_unsaved_payment_method_instance(self):
        payment_method = PaymentMethodFactory.build()

        with pytest.raises(ValidationError) as exc_info:
            USSDPaymentMethodService.create(
                payment_method=payment_method,
                provider_type=USSDPaymentMethod.USSDProviderType.BANK,
                provider_name="Access Bank",
                channel_type=USSDPaymentMethod.USSDChannelType.BANKING,
                channel_name="Access Bank USSD",
                ussd_code="*901#",
            )

        assert "payment_method" in exc_info.value.message_dict

    def test_create_rejects_duplicate_payment_method_details(self):
        existing = create_ussd_payment_method()

        with pytest.raises(ValidationError) as exc_info:
            USSDPaymentMethodService.create(
                payment_method_id=existing.payment_method_id,
                provider_type=USSDPaymentMethod.USSDProviderType.BANK,
                provider_name="Another Bank",
                channel_type=USSDPaymentMethod.USSDChannelType.BANKING,
                channel_name="Another USSD Channel",
                ussd_code="*737#",
            )

        assert "payment_method" in exc_info.value.message_dict
        assert USSDPaymentMethod.objects.count() == 1

    def test_create_rejects_non_dictionary_metadata(self):
        payment_method = PaymentMethodFactory()

        with pytest.raises(ValidationError) as exc_info:
            USSDPaymentMethodService.create(
                payment_method_id=payment_method.pk,
                provider_type=USSDPaymentMethod.USSDProviderType.BANK,
                provider_name="Access Bank",
                channel_type=USSDPaymentMethod.USSDChannelType.BANKING,
                channel_name="Access Bank USSD",
                ussd_code="*901#",
                metadata=["invalid"],
            )

        assert "metadata" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "metadata",
        [
            {"pin": "1234"},
            {"transaction_pin": "1234"},
            {"otp": "123456"},
            {"password": "secret"},
            {"access_token": "token-value"},
            {"credentials": {"username": "user"}},
            {"provider": {"authentication": {"secret": "value"}}},
            {"items": [{"session_token": "token-value"}]},
        ],
    )
    def test_create_rejects_sensitive_metadata(self, metadata):
        payment_method = PaymentMethodFactory()

        with pytest.raises(ValidationError) as exc_info:
            USSDPaymentMethodService.create(
                payment_method_id=payment_method.pk,
                provider_type=USSDPaymentMethod.USSDProviderType.BANK,
                provider_name="Access Bank",
                channel_type=USSDPaymentMethod.USSDChannelType.BANKING,
                channel_name="Access Bank USSD",
                ussd_code="*901#",
                metadata=metadata,
            )

        assert "metadata" in exc_info.value.message_dict


class TestUSSDPaymentMethodServiceUpdates:
    def test_update_accepts_keyword_changes(self):
        instance = create_ussd_payment_method()

        result = USSDPaymentMethodService.update(
            instance.pk,
            provider_name="Updated Bank",
            channel_name="Updated USSD",
        )

        instance.refresh_from_db()

        assert result.pk == instance.pk
        assert instance.provider_name == "Updated Bank"
        assert instance.channel_name == "Updated USSD"

    def test_update_accepts_mapping_of_changes(self):
        instance = create_ussd_payment_method()

        result = USSDPaymentMethodService.update(
            instance.pk,
            {
                "provider_name": "Updated Bank",
                "ussd_code": "*737#",
            },
        )

        instance.refresh_from_db()

        assert result.pk == instance.pk
        assert instance.provider_name == "Updated Bank"
        assert instance.ussd_code == "*737#"

    def test_update_accepts_mapping_and_non_overlapping_keywords(self):
        instance = create_ussd_payment_method()

        result = USSDPaymentMethodService.update(
            instance.pk,
            {"provider_name": "Updated Bank"},
            channel_name="Updated Channel",
        )

        assert result.provider_name == "Updated Bank"
        assert result.channel_name == "Updated Channel"

    def test_update_returns_none_for_unknown_record(self):
        result = USSDPaymentMethodService.update(
            "00000000-0000-0000-0000-000000000001",
            provider_name="Updated Bank",
        )

        assert result is None

    def test_update_rejects_non_mapping_attributes(self):
        instance = create_ussd_payment_method()

        with pytest.raises(ValidationError) as exc_info:
            USSDPaymentMethodService.update(
                instance.pk,
                ["provider_name", "Updated Bank"],
            )

        assert "attributes" in exc_info.value.message_dict

    def test_update_rejects_duplicate_field_arguments(self):
        instance = create_ussd_payment_method()

        with pytest.raises(ValidationError) as exc_info:
            USSDPaymentMethodService.update(
                instance.pk,
                {"provider_name": "First Bank"},
                provider_name="Second Bank",
            )

        assert "provider_name" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "protected_field",
        [
            "id",
            "pk",
            "payment_method",
            "payment_method_id",
            "created_at",
            "updated_at",
            "unknown_field",
        ],
    )
    def test_update_rejects_protected_or_unknown_fields(self, protected_field):
        instance = create_ussd_payment_method()

        with pytest.raises(ValidationError) as exc_info:
            USSDPaymentMethodService.update(
                instance.pk,
                **{protected_field: "invalid"},
            )

        assert protected_field in exc_info.value.message_dict

    def test_update_rejects_sensitive_metadata(self):
        instance = create_ussd_payment_method()

        with pytest.raises(ValidationError) as exc_info:
            USSDPaymentMethodService.update(
                instance.pk,
                metadata={"banking_pin": "1234"},
            )

        assert "metadata" in exc_info.value.message_dict

    def test_update_persists_model_normalization(self):
        instance = create_ussd_payment_method()

        result = USSDPaymentMethodService.update(
            instance.pk,
            provider_name="  Updated Bank  ",
            channel_name="  Updated Channel  ",
            ussd_code="  *737#  ",
            country_code=" ng ",
            currency=" ngn ",
            instructions="  Follow the prompts.  ",
        )

        assert result.provider_name == "Updated Bank"
        assert result.channel_name == "Updated Channel"
        assert result.ussd_code == "*737#"
        assert result.country_code == "NG"
        assert result.currency == "NGN"
        assert result.instructions == "Follow the prompts."

    def test_update_by_payment_method_id_updates_record(self):
        instance = create_ussd_payment_method()

        result = USSDPaymentMethodService.update_by_payment_method_id(
            instance.payment_method_id,
            provider_name="Updated Bank",
        )

        instance.refresh_from_db()

        assert result.pk == instance.pk
        assert instance.provider_name == "Updated Bank"

    def test_update_by_payment_method_id_returns_none_when_missing(self):
        payment_method = PaymentMethodFactory()

        result = USSDPaymentMethodService.update_by_payment_method_id(
            payment_method.pk,
            provider_name="Updated Bank",
        )

        assert result is None

    def test_set_availability_updates_record(self):
        instance = create_ussd_payment_method(is_available=True)

        result = USSDPaymentMethodService.set_availability(
            instance.pk,
            False,
        )

        instance.refresh_from_db()

        assert result.pk == instance.pk
        assert instance.is_available is False

    @pytest.mark.parametrize("value", [True, False])
    def test_set_availability_accepts_boolean_values(self, value):
        instance = create_ussd_payment_method()

        result = USSDPaymentMethodService.set_availability(
            instance.pk,
            value,
        )

        assert result.is_available is value

    @pytest.mark.parametrize("value", ["true", 1, None, "false"])
    def test_set_availability_rejects_non_boolean_values(self, value):
        instance = create_ussd_payment_method()

        with pytest.raises(ValidationError) as exc_info:
            USSDPaymentMethodService.set_availability(
                instance.pk,
                value,
            )

        assert "is_available" in exc_info.value.message_dict

    def test_make_available_marks_record_available(self):
        instance = create_ussd_payment_method(is_available=False)

        result = USSDPaymentMethodService.make_available(instance.pk)

        assert result.is_available is True

    def test_make_unavailable_marks_record_unavailable(self):
        instance = create_ussd_payment_method(is_available=True)

        result = USSDPaymentMethodService.make_unavailable(instance.pk)

        assert result.is_available is False

    def test_set_availability_returns_none_for_unknown_record(self):
        result = USSDPaymentMethodService.set_availability(
            "00000000-0000-0000-0000-000000000001",
            True,
        )

        assert result is None

    def test_set_availability_by_payment_method_id_updates_record(self):
        instance = create_ussd_payment_method(is_available=True)

        result = (
            USSDPaymentMethodService.set_availability_by_payment_method_id(
                instance.payment_method_id,
                False,
            )
        )

        instance.refresh_from_db()

        assert result.pk == instance.pk
        assert instance.is_available is False

    def test_set_availability_by_payment_method_id_returns_none_when_missing(
        self,
    ):
        payment_method = PaymentMethodFactory()

        result = (
            USSDPaymentMethodService.set_availability_by_payment_method_id(
                payment_method.pk,
                True,
            )
        )

        assert result is None

    def test_update_instructions_persists_text(self):
        instance = create_ussd_payment_method()

        result = USSDPaymentMethodService.update_instructions(
            instance.pk,
            "  Dial the code and follow the instructions.  ",
        )

        assert result.instructions == (
            "Dial the code and follow the instructions."
        )

    def test_update_instructions_rejects_non_string_value(self):
        instance = create_ussd_payment_method()

        with pytest.raises(ValidationError) as exc_info:
            USSDPaymentMethodService.update_instructions(
                instance.pk,
                123,
            )

        assert "instructions" in exc_info.value.message_dict

    def test_update_instructions_returns_none_for_unknown_record(self):
        result = USSDPaymentMethodService.update_instructions(
            "00000000-0000-0000-0000-000000000001",
            "Dial the code.",
        )

        assert result is None

    def test_update_metadata_replaces_existing_metadata(self):
        instance = create_ussd_payment_method(
            metadata={"region": "west", "legacy": True},
        )

        result = USSDPaymentMethodService.update_metadata(
            instance.pk,
            {"region": "east"},
        )

        instance.refresh_from_db()

        assert result.metadata == {"region": "east"}
        assert instance.metadata == {"region": "east"}

    def test_update_metadata_merges_existing_metadata(self):
        instance = create_ussd_payment_method(
            metadata={"region": "west", "provider_code": "AB"},
        )

        result = USSDPaymentMethodService.update_metadata(
            instance.pk,
            {"currency_support": ["NGN", "GHS"]},
            merge=True,
        )

        assert result.metadata == {
            "region": "west",
            "provider_code": "AB",
            "currency_support": ["NGN", "GHS"],
        }

    def test_update_metadata_rejects_non_dictionary(self):
        instance = create_ussd_payment_method()

        with pytest.raises(ValidationError) as exc_info:
            USSDPaymentMethodService.update_metadata(
                instance.pk,
                ["invalid"],
            )

        assert "metadata" in exc_info.value.message_dict

    def test_update_metadata_rejects_nested_sensitive_values(self):
        instance = create_ussd_payment_method()

        with pytest.raises(ValidationError) as exc_info:
            USSDPaymentMethodService.update_metadata(
                instance.pk,
                {
                    "configuration": {
                        "credentials": {
                            "api_key": "secret-value",
                        }
                    }
                },
            )

        assert "metadata" in exc_info.value.message_dict

    def test_update_metadata_returns_none_for_unknown_record(self):
        result = USSDPaymentMethodService.update_metadata(
            "00000000-0000-0000-0000-000000000001",
            {"region": "west"},
        )

        assert result is None

    def test_update_device_support_updates_both_device_flags(self):
        instance = create_ussd_payment_method()

        result = USSDPaymentMethodService.update_device_support(
            instance.pk,
            supports_smartphone=False,
            supports_feature_phone=True,
        )

        assert result.supports_smartphone is False
        assert result.supports_feature_phone is True

    def test_update_device_support_updates_only_supplied_flag(self):
        instance = create_ussd_payment_method(
            supports_smartphone=True,
            supports_feature_phone=False,
        )

        result = USSDPaymentMethodService.update_device_support(
            instance.pk,
            supports_smartphone=False,
        )

        assert result.supports_smartphone is False
        assert result.supports_feature_phone is False

    def test_update_device_support_requires_at_least_one_value(self):
        instance = create_ussd_payment_method()

        with pytest.raises(ValidationError) as exc_info:
            USSDPaymentMethodService.update_device_support(instance.pk)

        assert "device_support" in exc_info.value.message_dict

    def test_update_device_support_rejects_non_boolean_values(self):
        instance = create_ussd_payment_method()

        with pytest.raises(ValidationError) as exc_info:
            USSDPaymentMethodService.update_device_support(
                instance.pk,
                supports_smartphone="yes",
            )

        assert "supports_smartphone" in exc_info.value.message_dict

    def test_update_mobile_number_requirement_updates_record(self):
        instance = create_ussd_payment_method(
            requires_mobile_number=True,
        )

        result = USSDPaymentMethodService.update_mobile_number_requirement(
            instance.pk,
            False,
        )

        assert result.requires_mobile_number is False

    def test_update_mobile_number_requirement_rejects_non_boolean(self):
        instance = create_ussd_payment_method()

        with pytest.raises(ValidationError) as exc_info:
            USSDPaymentMethodService.update_mobile_number_requirement(
                instance.pk,
                "no",
            )

        assert "requires_mobile_number" in exc_info.value.message_dict

    def test_configure_channel_updates_supplied_fields(self):
        instance = create_ussd_payment_method()

        result = USSDPaymentMethodService.configure_channel(
            instance.pk,
            provider_name="New Bank",
            channel_name="New Banking Channel",
            ussd_code="*737#",
            country_code="gh",
            currency="ghs",
            instructions="Use the new access code.",
        )

        assert result.provider_name == "New Bank"
        assert result.channel_name == "New Banking Channel"
        assert result.ussd_code == "*737#"
        assert result.country_code == "GH"
        assert result.currency == "GHS"
        assert result.instructions == "Use the new access code."

    def test_configure_channel_leaves_omitted_fields_unchanged(self):
        instance = create_ussd_payment_method()

        result = USSDPaymentMethodService.configure_channel(
            instance.pk,
            provider_name="New Bank",
        )

        assert result.provider_name == "New Bank"
        assert result.channel_name == "Access Bank USSD"
        assert result.ussd_code == "*901#"

    def test_configure_channel_rejects_empty_configuration(self):
        instance = create_ussd_payment_method()

        with pytest.raises(ValidationError) as exc_info:
            USSDPaymentMethodService.configure_channel(instance.pk)

        assert "configuration" in exc_info.value.message_dict

    def test_configure_channel_allows_explicit_empty_optional_values(self):
        instance = create_ussd_payment_method()

        result = USSDPaymentMethodService.configure_channel(
            instance.pk,
            instructions="",
        )

        assert result.instructions == ""


class TestUSSDPaymentMethodServiceGetOrCreate:
    def test_get_or_create_creates_record_when_missing(self):
        payment_method = PaymentMethodFactory()

        instance, created = (
            USSDPaymentMethodService.get_or_create_for_payment_method(
                payment_method,
                defaults={
                    "provider_type": USSDPaymentMethod.USSDProviderType.BANK,
                    "provider_name": "Access Bank",
                    "channel_type": USSDPaymentMethod.USSDChannelType.BANKING,
                    "channel_name": "Access Bank USSD",
                    "ussd_code": "*901#",
                },
            )
        )

        assert created is True
        assert instance.payment_method_id == payment_method.pk
        assert instance.ussd_code == "*901#"

    def test_get_or_create_returns_existing_record_without_overwriting(self):
        instance = create_ussd_payment_method()
        original_name = instance.provider_name

        result, created = (
            USSDPaymentMethodService.get_or_create_for_payment_method(
                instance.payment_method,
                defaults={
                    "provider_type": USSDPaymentMethod.USSDProviderType.BANK,
                    "provider_name": "Replacement Bank",
                    "channel_type": USSDPaymentMethod.USSDChannelType.BANKING,
                    "channel_name": "Replacement Channel",
                    "ussd_code": "*737#",
                },
            )
        )

        instance.refresh_from_db()

        assert created is False
        assert result.pk == instance.pk
        assert instance.provider_name == original_name
        assert instance.ussd_code == "*901#"

    def test_get_or_create_uses_empty_defaults_when_omitted(self):
        payment_method = PaymentMethodFactory()

        with pytest.raises(ValidationError):
            USSDPaymentMethodService.get_or_create_for_payment_method(
                payment_method,
            )

        assert not USSDPaymentMethod.objects.filter(
            payment_method=payment_method,
        ).exists()

    def test_get_or_create_rejects_unsaved_payment_method(self):
        payment_method = PaymentMethodFactory.build()

        with pytest.raises(ValidationError) as exc_info:
            USSDPaymentMethodService.get_or_create_for_payment_method(
                payment_method,
                defaults={
                    "provider_type": USSDPaymentMethod.USSDProviderType.BANK,
                    "provider_name": "Access Bank",
                    "channel_type": USSDPaymentMethod.USSDChannelType.BANKING,
                    "channel_name": "Access Bank USSD",
                    "ussd_code": "*901#",
                },
            )

        assert "payment_method" in exc_info.value.message_dict

    def test_get_or_create_rejects_protected_default_fields(self):
        payment_method = PaymentMethodFactory()

        with pytest.raises(ValidationError) as exc_info:
            USSDPaymentMethodService.get_or_create_for_payment_method(
                payment_method,
                defaults={
                    "payment_method_id": payment_method.pk,
                },
            )

        assert "payment_method_id" in exc_info.value.message_dict

    def test_get_or_create_rejects_sensitive_metadata_defaults(self):
        payment_method = PaymentMethodFactory()

        with pytest.raises(ValidationError) as exc_info:
            USSDPaymentMethodService.get_or_create_for_payment_method(
                payment_method,
                defaults={
                    "metadata": {"pin": "1234"},
                },
            )

        assert "metadata" in exc_info.value.message_dict


class TestUSSDPaymentMethodServiceBulkOperations:
    def test_bulk_set_availability_updates_multiple_records(self):
        first = create_ussd_payment_method(
            is_available=True,
        )
        second = create_ussd_payment_method(
            is_available=True,
            ussd_code="*737#",
        )
        third = create_ussd_payment_method(
            is_available=False,
            ussd_code="*123#",
        )

        updated_count = USSDPaymentMethodService.bulk_set_availability(
            [first.pk, second.pk, third.pk],
            False,
        )

        first.refresh_from_db()
        second.refresh_from_db()
        third.refresh_from_db()

        assert updated_count == 2
        assert first.is_available is False
        assert second.is_available is False
        assert third.is_available is False

    def test_bulk_set_availability_counts_only_changed_records(self):
        first = create_ussd_payment_method(is_available=False)
        second = create_ussd_payment_method(
            is_available=True,
            ussd_code="*737#",
        )

        updated_count = USSDPaymentMethodService.bulk_set_availability(
            [first.pk, second.pk],
            False,
        )

        assert updated_count == 1

    def test_bulk_set_availability_returns_zero_for_empty_ids(self):
        assert USSDPaymentMethodService.bulk_set_availability(
            [],
            True,
        ) == 0

    def test_bulk_set_availability_rejects_non_boolean(self):
        instance = create_ussd_payment_method()

        with pytest.raises(ValidationError) as exc_info:
            USSDPaymentMethodService.bulk_set_availability(
                [instance.pk],
                "yes",
            )

        assert "is_available" in exc_info.value.message_dict

    def test_bulk_set_availability_ignores_unknown_ids(self):
        instance = create_ussd_payment_method()

        updated_count = USSDPaymentMethodService.bulk_set_availability(
            [
                instance.pk,
                "00000000-0000-0000-0000-000000000001",
            ],
            False,
        )

        assert updated_count == 1

    def test_bulk_update_device_support_updates_multiple_records(self):
        first = create_ussd_payment_method(
            supports_smartphone=True,
            supports_feature_phone=True,
        )
        second = create_ussd_payment_method(
            supports_smartphone=True,
            supports_feature_phone=False,
            ussd_code="*737#",
        )

        updated_count = USSDPaymentMethodService.bulk_update_device_support(
            [first.pk, second.pk],
            supports_smartphone=False,
            supports_feature_phone=True,
        )

        first.refresh_from_db()
        second.refresh_from_db()

        assert updated_count == 2
        assert first.supports_smartphone is False
        assert second.supports_smartphone is False
        assert first.supports_feature_phone is True
        assert second.supports_feature_phone is True

    def test_bulk_update_device_support_counts_only_changed_records(self):
        first = create_ussd_payment_method(
            supports_smartphone=False,
            supports_feature_phone=True,
        )
        second = create_ussd_payment_method(
            supports_smartphone=True,
            supports_feature_phone=True,
            ussd_code="*737#",
        )

        updated_count = USSDPaymentMethodService.bulk_update_device_support(
            [first.pk, second.pk],
            supports_smartphone=False,
        )

        assert updated_count == 1

    def test_bulk_update_device_support_accepts_single_flag(self):
        instance = create_ussd_payment_method(
            supports_smartphone=True,
            supports_feature_phone=True,
        )

        updated_count = USSDPaymentMethodService.bulk_update_device_support(
            [instance.pk],
            supports_feature_phone=False,
        )

        instance.refresh_from_db()

        assert updated_count == 1
        assert instance.supports_smartphone is True
        assert instance.supports_feature_phone is False

    def test_bulk_update_device_support_requires_at_least_one_flag(self):
        instance = create_ussd_payment_method()

        with pytest.raises(ValidationError) as exc_info:
            USSDPaymentMethodService.bulk_update_device_support(
                [instance.pk],
            )

        assert "device_support" in exc_info.value.message_dict

    def test_bulk_update_device_support_rejects_non_boolean_flag(self):
        instance = create_ussd_payment_method()

        with pytest.raises(ValidationError) as exc_info:
            USSDPaymentMethodService.bulk_update_device_support(
                [instance.pk],
                supports_smartphone="yes",
            )

        assert "supports_smartphone" in exc_info.value.message_dict

    def test_bulk_update_device_support_returns_zero_for_empty_ids(self):
        assert USSDPaymentMethodService.bulk_update_device_support(
            [],
            supports_smartphone=False,
        ) == 0


class TestUSSDPaymentMethodServiceDeletion:
    def test_delete_removes_ussd_details(self):
        instance = create_ussd_payment_method()

        result = USSDPaymentMethodService.delete(instance.pk)

        assert result is True
        assert not USSDPaymentMethod.objects.filter(pk=instance.pk).exists()

    def test_delete_does_not_delete_central_payment_method(self):
        instance = create_ussd_payment_method()
        payment_method = instance.payment_method

        USSDPaymentMethodService.delete(instance.pk)

        assert payment_method.__class__.objects.filter(
            pk=payment_method.pk,
        ).exists()

    def test_delete_returns_false_for_unknown_record(self):
        result = USSDPaymentMethodService.delete(
            "00000000-0000-0000-0000-000000000001",
        )

        assert result is False

    def test_delete_by_payment_method_id_removes_details(self):
        instance = create_ussd_payment_method()

        result = USSDPaymentMethodService.delete_by_payment_method_id(
            instance.payment_method_id,
        )

        assert result is True
        assert not USSDPaymentMethod.objects.filter(pk=instance.pk).exists()

    def test_delete_by_payment_method_id_returns_false_when_missing(self):
        payment_method = PaymentMethodFactory()

        result = USSDPaymentMethodService.delete_by_payment_method_id(
            payment_method.pk,
        )

        assert result is False


class TestUSSDPaymentMethodServiceValidationHelpers:
    def test_validate_update_fields_accepts_all_supported_fields(self):
        updates = {
            "provider_type": USSDPaymentMethod.USSDProviderType.BANK,
            "provider_name": "Access Bank",
            "channel_type": USSDPaymentMethod.USSDChannelType.BANKING,
            "channel_name": "Access Bank USSD",
            "ussd_code": "*901#",
            "country_code": "NG",
            "currency": "NGN",
            "instructions": "Dial the code.",
            "is_available": True,
            "requires_mobile_number": True,
            "supports_smartphone": True,
            "supports_feature_phone": True,
            "metadata": {"region": "west"},
        }

        USSDPaymentMethodService._validate_update_fields(updates)

    def test_validate_update_fields_rejects_multiple_invalid_fields(self):
        with pytest.raises(ValidationError) as exc_info:
            USSDPaymentMethodService._validate_update_fields(
                {
                    "id": "protected",
                    "payment_method_id": "protected",
                }
            )

        assert set(exc_info.value.message_dict) == {
            "id",
            "payment_method_id",
        }

    def test_validate_boolean_accepts_boolean_values(self):
        USSDPaymentMethodService._validate_boolean("is_available", True)
        USSDPaymentMethodService._validate_boolean("is_available", False)

    @pytest.mark.parametrize(
        "value",
        ["true", "false", 0, 1, None, [], {}],
    )
    def test_validate_boolean_rejects_non_boolean_values(self, value):
        with pytest.raises(ValidationError) as exc_info:
            USSDPaymentMethodService._validate_boolean(
                "is_available",
                value,
            )

        assert "is_available" in exc_info.value.message_dict

    def test_validate_metadata_accepts_non_sensitive_data(self):
        metadata = {
            "region": "west",
            "supported_services": ["transfers", "bill_payments"],
            "configuration": {
                "minimum_version": 2,
                "enabled": True,
            },
        }

        USSDPaymentMethodService._validate_metadata(metadata)

    @pytest.mark.parametrize(
        "metadata",
        [
            None,
            "",
            [],
            ("region", "west"),
            "not-a-dictionary",
        ],
    )
    def test_validate_metadata_rejects_non_dictionary_values(self, metadata):
        with pytest.raises(ValidationError) as exc_info:
            USSDPaymentMethodService._validate_metadata(metadata)

        assert "metadata" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "key",
        [
            "auth",
            "authentication",
            "authorization",
            "credential",
            "credentials",
            "password",
            "passwd",
            "pin",
            "otp",
            "secret",
            "session",
            "session_token",
            "token",
            "access_token",
            "refresh_token",
            "private_key",
            "api_key",
            "security_code",
        ],
    )
    def test_find_sensitive_metadata_keys_detects_sensitive_keys(self, key):
        result = USSDPaymentMethodService._find_sensitive_metadata_keys(
            {key: "sensitive-value"},
        )

        assert result == [key]

    def test_find_sensitive_metadata_keys_is_case_insensitive(self):
        result = USSDPaymentMethodService._find_sensitive_metadata_keys(
            {
                "API_KEY": "secret",
                "Transaction_PIN": "secret",
            },
        )

        assert set(result) == {"API_KEY", "Transaction_PIN"}

    def test_find_sensitive_metadata_keys_detects_nested_dictionary_keys(self):
        result = USSDPaymentMethodService._find_sensitive_metadata_keys(
            {
                "provider": {
                    "configuration": {
                        "password": "secret",
                    }
                }
            },
        )

        assert result == ["provider.configuration.password"]

    def test_find_sensitive_metadata_keys_detects_keys_inside_lists(self):
        result = USSDPaymentMethodService._find_sensitive_metadata_keys(
            {
                "providers": [
                    {"name": "Bank"},
                    {"credentials": "secret"},
                ]
            },
        )

        assert result == ["providers[1].credentials"]

    def test_find_sensitive_metadata_keys_uses_supplied_prefix(self):
        result = USSDPaymentMethodService._find_sensitive_metadata_keys(
            {"pin": "secret"},
            prefix="configuration",
        )

        assert result == ["configuration.pin"]

    def test_merge_attributes_returns_combined_mapping(self):
        result = USSDPaymentMethodService._merge_attributes(
            {"provider_name": "Access Bank"},
            {"channel_name": "Access USSD"},
        )

        assert result == {
            "provider_name": "Access Bank",
            "channel_name": "Access USSD",
        }

    def test_merge_attributes_accepts_none_mapping(self):
        result = USSDPaymentMethodService._merge_attributes(
            None,
            {"provider_name": "Access Bank"},
        )

        assert result == {"provider_name": "Access Bank"}

    def test_merge_attributes_rejects_overlapping_fields(self):
        with pytest.raises(ValidationError) as exc_info:
            USSDPaymentMethodService._merge_attributes(
                {"provider_name": "First Bank"},
                {"provider_name": "Second Bank"},
            )

        assert "provider_name" in exc_info.value.message_dict

    def test_merge_attributes_rejects_non_mapping(self):
        with pytest.raises(ValidationError) as exc_info:
            USSDPaymentMethodService._merge_attributes(
                ["invalid"],
                {},
            )

        assert "attributes" in exc_info.value.message_dict