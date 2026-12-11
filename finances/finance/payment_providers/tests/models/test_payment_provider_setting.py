import uuid

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_configuration.payment_provider_setting import (
    PaymentProviderSetting,
)
from core.finance.payment_providers.tests.factories.payment_provider_environment_factory import (
    PaymentProviderEnvironmentFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_setting_factory import (
    PaymentProviderSettingFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentProviderSettingFactory:
    def test_factory_creates_valid_setting(self):
        setting = PaymentProviderSettingFactory()

        assert setting.pk is not None
        assert isinstance(setting.pk, uuid.UUID)
        assert setting.provider_id is not None
        assert setting.environment_id is not None
        assert setting.key.startswith("provider.setting.")
        assert setting.setting_type == PaymentProviderSetting.SettingType.JSON
        assert setting.value == {
            "enabled": True,
            "mode": "standard",
        }
        assert setting.is_active is True
        assert setting.is_required is False
        assert setting.is_system is False
        assert setting.metadata == {}

    @pytest.mark.parametrize(
        ("trait", "setting_type", "expected_value_type"),
        [
            ("string", PaymentProviderSetting.SettingType.STRING, str),
            ("integer", PaymentProviderSetting.SettingType.INTEGER, int),
            ("decimal", PaymentProviderSetting.SettingType.DECIMAL, float),
            ("boolean", PaymentProviderSetting.SettingType.BOOLEAN, bool),
            ("json", PaymentProviderSetting.SettingType.JSON, dict),
            ("null", PaymentProviderSetting.SettingType.NULL, type(None)),
        ],
    )
    def test_factory_supports_setting_type_traits(
        self,
        trait,
        setting_type,
        expected_value_type,
    ):
        setting = PaymentProviderSettingFactory(**{trait: True})

        assert setting.setting_type == setting_type
        assert isinstance(setting.value, expected_value_type)

    def test_factory_supports_required_trait(self):
        setting = PaymentProviderSettingFactory(required=True)

        assert setting.is_required is True

    def test_factory_supports_system_trait(self):
        setting = PaymentProviderSettingFactory(system=True)

        assert setting.is_system is True

    def test_factory_supports_inactive_trait(self):
        setting = PaymentProviderSettingFactory(inactive=True)

        assert setting.is_active is False

    def test_factory_generates_unique_keys(self):
        first = PaymentProviderSettingFactory()
        second = PaymentProviderSettingFactory(
            provider=first.provider,
            environment=first.environment,
        )

        assert first.key != second.key

    def test_factory_uses_independent_metadata_defaults(self):
        first = PaymentProviderSettingFactory()
        second = PaymentProviderSettingFactory()

        first.metadata["source"] = "test"

        assert second.metadata == {}

    def test_factory_accepts_explicit_relationships(self):
        provider = PaymentProviderFactory()
        environment = PaymentProviderEnvironmentFactory()

        setting = PaymentProviderSettingFactory(
            provider=provider,
            environment=environment,
        )

        assert setting.provider == provider
        assert setting.environment == environment


class TestPaymentProviderSettingModel:
    def test_creates_setting_with_default_values(self):
        setting = PaymentProviderSettingFactory()

        assert setting.pk is not None
        assert setting.setting_type == PaymentProviderSetting.SettingType.JSON
        assert setting.value == {
            "enabled": True,
            "mode": "standard",
        }
        assert setting.is_active is True
        assert setting.is_required is False
        assert setting.is_system is False
        assert setting.display_order >= 0
        assert setting.metadata == {}

    def test_primary_key_is_uuid(self):
        setting = PaymentProviderSettingFactory()

        assert isinstance(setting.pk, uuid.UUID)

    def test_created_at_and_updated_at_are_populated(self):
        setting = PaymentProviderSettingFactory()

        assert setting.created_at is not None
        assert setting.updated_at is not None
        assert setting.created_at <= timezone.now()
        assert setting.updated_at <= timezone.now()

    def test_string_representation(self):
        setting = PaymentProviderSettingFactory()

        assert str(setting) == (
            f"{setting.provider.name} - "
            f"{setting.environment} - "
            f"{setting.key}"
        )

    def test_key_is_normalized_on_save(self):
        setting = PaymentProviderSettingFactory.build(
            key="  Checkout.Payment_Mode  ",
        )

        setting.save()

        assert setting.key == "checkout.payment_mode"

    def test_key_is_normalized_to_lowercase(self):
        setting = PaymentProviderSettingFactory.build(
            key="PAYMENT.TIMEOUT",
        )

        setting.save()

        assert setting.key == "payment.timeout"

    def test_empty_key_is_rejected(self):
        setting = PaymentProviderSettingFactory.build(key="   ")

        with pytest.raises(ValidationError) as exc_info:
            setting.save()

        assert "key" in exc_info.value.message_dict

    def test_key_is_required(self):
        setting = PaymentProviderSettingFactory.build(key="")

        with pytest.raises(ValidationError) as exc_info:
            setting.save()

        assert "key" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        ("setting_type", "value"),
        [
            (PaymentProviderSetting.SettingType.STRING, "enabled"),
            (PaymentProviderSetting.SettingType.INTEGER, 30),
            (PaymentProviderSetting.SettingType.DECIMAL, 2.5),
            (PaymentProviderSetting.SettingType.BOOLEAN, True),
            (
                PaymentProviderSetting.SettingType.JSON,
                {"enabled": True},
            ),
            (PaymentProviderSetting.SettingType.NULL, None),
        ],
    )
    def test_accepts_valid_setting_types_and_values(
        self,
        setting_type,
        value,
    ):
        setting = PaymentProviderSettingFactory(
            setting_type=setting_type,
            value=value,
        )

        assert setting.setting_type == setting_type
        assert setting.value == value

    def test_rejects_invalid_setting_type(self):
        setting = PaymentProviderSettingFactory.build(
            setting_type="UNKNOWN",
            value={},
        )

        with pytest.raises(ValidationError) as exc_info:
            setting.save()

        assert "setting_type" in exc_info.value.message_dict

    def test_rejects_null_value_for_non_null_type(self):
        setting = PaymentProviderSettingFactory.build(
            setting_type=PaymentProviderSetting.SettingType.STRING,
            value=None,
        )

        with pytest.raises(ValidationError) as exc_info:
            setting.save()

        assert "value" in exc_info.value.message_dict

    def test_rejects_non_null_value_for_null_type(self):
        setting = PaymentProviderSettingFactory.build(
            setting_type=PaymentProviderSetting.SettingType.NULL,
            value="not-null",
        )

        with pytest.raises(ValidationError) as exc_info:
            setting.save()

        assert "value" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "value",
        [1, 1.5, True, [], {}],
    )
    def test_string_type_rejects_non_string_values(self, value):
        setting = PaymentProviderSettingFactory.build(
            setting_type=PaymentProviderSetting.SettingType.STRING,
            value=value,
        )

        with pytest.raises(ValidationError) as exc_info:
            setting.save()

        assert "value" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "value",
        [1.5, "1", True, None, [], {}],
    )
    def test_integer_type_rejects_non_integer_values(self, value):
        setting = PaymentProviderSettingFactory.build(
            setting_type=PaymentProviderSetting.SettingType.INTEGER,
            value=value,
        )

        with pytest.raises(ValidationError) as exc_info:
            setting.save()

        assert "value" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "value",
        ["1.5", True, None, [], {}],
    )
    def test_decimal_type_rejects_non_numeric_values(self, value):
        setting = PaymentProviderSettingFactory.build(
            setting_type=PaymentProviderSetting.SettingType.DECIMAL,
            value=value,
        )

        with pytest.raises(ValidationError) as exc_info:
            setting.save()

        assert "value" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "value",
        [0, 1, -1, 0.5, "true", None, [], {}],
    )
    def test_boolean_type_rejects_non_boolean_values(self, value):
        setting = PaymentProviderSettingFactory.build(
            setting_type=PaymentProviderSetting.SettingType.BOOLEAN,
            value=value,
        )

        with pytest.raises(ValidationError) as exc_info:
            setting.save()

        assert "value" in exc_info.value.message_dict

    def test_accepts_false_as_boolean_value(self):
        setting = PaymentProviderSettingFactory(
            setting_type=PaymentProviderSetting.SettingType.BOOLEAN,
            value=False,
        )

        assert setting.value is False

    def test_accepts_zero_as_integer_value(self):
        setting = PaymentProviderSettingFactory(
            setting_type=PaymentProviderSetting.SettingType.INTEGER,
            value=0,
        )

        assert setting.value == 0

    def test_accepts_negative_integer_value(self):
        setting = PaymentProviderSettingFactory(
            setting_type=PaymentProviderSetting.SettingType.INTEGER,
            value=-10,
        )

        assert setting.value == -10

    def test_accepts_integer_as_decimal_value(self):
        setting = PaymentProviderSettingFactory(
            setting_type=PaymentProviderSetting.SettingType.DECIMAL,
            value=5,
        )

        assert setting.value == 5

    def test_accepts_empty_json_object(self):
        setting = PaymentProviderSettingFactory(
            setting_type=PaymentProviderSetting.SettingType.JSON,
            value={},
        )

        assert setting.value == {}

    def test_rejects_sensitive_value_keys(self):
        setting = PaymentProviderSettingFactory.build(
            value={
                "integration": {
                    "api_key": "sensitive-value",
                },
            },
        )

        with pytest.raises(ValidationError) as exc_info:
            setting.save()

        assert "value" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "sensitive_key",
        [
            "access_token",
            "client_secret",
            "password",
            "private_key",
            "refresh_token",
            "webhook_secret",
            "card_number",
            "cvv",
            "security_code",
            "credential",
            "api-key",
            "API KEY",
        ],
    )
    def test_rejects_sensitive_keys_in_nested_values(self, sensitive_key):
        setting = PaymentProviderSettingFactory.build(
            value={
                "options": [
                    {
                        sensitive_key: "sensitive-value",
                    }
                ]
            },
        )

        with pytest.raises(ValidationError) as exc_info:
            setting.save()

        assert "value" in exc_info.value.message_dict

    def test_rejects_sensitive_keys_in_metadata(self):
        setting = PaymentProviderSettingFactory.build(
            metadata={
                "integration": {
                    "client_secret": "sensitive-value",
                },
            },
        )

        with pytest.raises(ValidationError) as exc_info:
            setting.save()

        assert "metadata" in exc_info.value.message_dict

    def test_rejects_sensitive_keys_in_nested_metadata_lists(self):
        setting = PaymentProviderSettingFactory.build(
            metadata={
                "details": [
                    {
                        "access_token": "sensitive-value",
                    }
                ]
            },
        )

        with pytest.raises(ValidationError) as exc_info:
            setting.save()

        assert "metadata" in exc_info.value.message_dict

    def test_rejects_sensitive_keys_in_nested_json_lists(self):
        setting = PaymentProviderSettingFactory.build(
            value={
                "details": [
                    {
                        "password": "sensitive-value",
                    }
                ]
            },
        )

        with pytest.raises(ValidationError) as exc_info:
            setting.save()

        assert "value" in exc_info.value.message_dict

    def test_accepts_non_sensitive_nested_values(self):
        value = {
            "checkout": {
                "retry_attempts": 3,
                "enabled": True,
                "regions": ["NG", "GH"],
            }
        }

        setting = PaymentProviderSettingFactory(
            value=value,
        )

        assert setting.value == value

    def test_accepts_non_sensitive_metadata(self):
        metadata = {
            "source": "platform",
            "category": "checkout",
            "options": {
                "visible": True,
            },
        }

        setting = PaymentProviderSettingFactory(
            metadata=metadata,
        )

        assert setting.metadata == metadata

    def test_none_metadata_is_normalized_to_empty_dictionary(self):
        setting = PaymentProviderSettingFactory.build(
            metadata=None,
        )

        setting.save()

        assert setting.metadata == {}

    def test_rejects_non_dictionary_metadata(self):
        setting = PaymentProviderSettingFactory.build(
            metadata=["invalid"],
        )

        with pytest.raises(ValidationError) as exc_info:
            setting.save()

        assert "metadata" in exc_info.value.message_dict

    def test_rejects_non_dictionary_metadata_string(self):
        setting = PaymentProviderSettingFactory.build(
            metadata="invalid",
        )

        with pytest.raises(ValidationError) as exc_info:
            setting.save()

        assert "metadata" in exc_info.value.message_dict

    def test_setting_can_be_inactive(self):
        setting = PaymentProviderSettingFactory(is_active=False)

        assert setting.is_active is False

    def test_setting_can_be_required(self):
        setting = PaymentProviderSettingFactory(is_required=True)

        assert setting.is_required is True

    def test_setting_can_be_system_defined(self):
        setting = PaymentProviderSettingFactory(is_system=True)

        assert setting.is_system is True

    def test_setting_can_have_description(self):
        setting = PaymentProviderSettingFactory(
            description="Controls the checkout request timeout.",
        )

        assert setting.description == (
            "Controls the checkout request timeout."
        )

    def test_setting_can_have_display_order(self):
        setting = PaymentProviderSettingFactory(display_order=25)

        assert setting.display_order == 25

    def test_setting_can_have_empty_description(self):
        setting = PaymentProviderSettingFactory(description="")

        assert setting.description == ""

    def test_rejects_negative_display_order(self):
        setting = PaymentProviderSettingFactory.build(
            display_order=-1,
        )

        with pytest.raises(ValidationError) as exc_info:
            setting.save()

        assert "display_order" in exc_info.value.message_dict

    def test_provider_relationship_uses_settings_related_name(self):
        setting = PaymentProviderSettingFactory()

        assert setting in setting.provider.settings.all()

    def test_environment_relationship_uses_provider_settings_related_name(self):
        setting = PaymentProviderSettingFactory()

        assert setting in setting.environment.provider_settings.all()

    def test_setting_is_associated_with_selected_provider(self):
        provider = PaymentProviderFactory()
        setting = PaymentProviderSettingFactory(provider=provider)

        assert setting.provider_id == provider.pk

    def test_setting_is_associated_with_selected_environment(self):
        environment = PaymentProviderEnvironmentFactory()
        setting = PaymentProviderSettingFactory(
            environment=environment,
        )

        assert setting.environment_id == environment.pk

    def test_same_key_is_allowed_for_different_providers(self):
        environment = PaymentProviderEnvironmentFactory()
        first_provider = PaymentProviderFactory()
        second_provider = PaymentProviderFactory()

        first = PaymentProviderSettingFactory(
            provider=first_provider,
            environment=environment,
            key="checkout.timeout",
        )
        second = PaymentProviderSettingFactory(
            provider=second_provider,
            environment=environment,
            key="checkout.timeout",
        )

        assert first.key == second.key
        assert first.provider_id != second.provider_id

    def test_same_key_is_allowed_for_different_environments(self):
        provider = PaymentProviderFactory()
        first_environment = PaymentProviderEnvironmentFactory()
        second_environment = PaymentProviderEnvironmentFactory()

        first = PaymentProviderSettingFactory(
            provider=provider,
            environment=first_environment,
            key="checkout.timeout",
        )
        second = PaymentProviderSettingFactory(
            provider=provider,
            environment=second_environment,
            key="checkout.timeout",
        )

        assert first.key == second.key
        assert first.environment_id != second.environment_id

    def test_duplicate_provider_environment_key_is_rejected(self):
        setting = PaymentProviderSettingFactory()

        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderSettingFactory(
                provider=setting.provider,
                environment=setting.environment,
                key=setting.key,
            )

        assert (
            "key" in exc_info.value.message_dict
            or "__all__" in exc_info.value.message_dict
        )

    def test_inactive_provider_rejects_active_setting(self):
        provider = PaymentProviderFactory(is_active=False)

        setting = PaymentProviderSettingFactory.build(
            provider=provider,
            is_active=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            setting.save()

        assert "is_active" in exc_info.value.message_dict

    def test_inactive_provider_allows_inactive_setting(self):
        provider = PaymentProviderFactory(is_active=False)

        setting = PaymentProviderSettingFactory(
            provider=provider,
            is_active=False,
        )

        assert setting.is_active is False

    def test_disabled_provider_rejects_active_setting(self):
        provider = PaymentProviderFactory(is_enabled=False)

        setting = PaymentProviderSettingFactory.build(
            provider=provider,
            is_active=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            setting.save()

        assert "is_active" in exc_info.value.message_dict

    def test_disabled_provider_allows_inactive_setting(self):
        provider = PaymentProviderFactory(is_enabled=False)

        setting = PaymentProviderSettingFactory(
            provider=provider,
            is_active=False,
        )

        assert setting.is_active is False

    def test_inactive_environment_rejects_active_setting(self):
        environment = PaymentProviderEnvironmentFactory(
            is_active=False,
        )

        setting = PaymentProviderSettingFactory.build(
            environment=environment,
            is_active=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            setting.save()

        assert "is_active" in exc_info.value.message_dict

    def test_inactive_environment_allows_inactive_setting(self):
        environment = PaymentProviderEnvironmentFactory(
            is_active=False,
        )

        setting = PaymentProviderSettingFactory(
            environment=environment,
            is_active=False,
        )

        assert setting.is_active is False

    def test_setting_can_be_reactivated_when_provider_and_environment_are_active(
        self,
    ):
        setting = PaymentProviderSettingFactory(is_active=False)

        setting.is_active = True
        setting.save()

        setting.refresh_from_db()

        assert setting.is_active is True

    def test_updates_setting_value(self):
        setting = PaymentProviderSettingFactory(
            value={"enabled": True},
        )

        setting.value = {"enabled": False}
        setting.save()

        setting.refresh_from_db()

        assert setting.value == {"enabled": False}

    def test_updates_setting_metadata(self):
        setting = PaymentProviderSettingFactory()

        setting.metadata = {"source": "updated"}
        setting.save()

        setting.refresh_from_db()

        assert setting.metadata == {"source": "updated"}

    def test_updates_setting_description(self):
        setting = PaymentProviderSettingFactory()

        setting.description = "Updated description."
        setting.save()

        setting.refresh_from_db()

        assert setting.description == "Updated description."

    def test_updates_setting_type_and_value_together(self):
        setting = PaymentProviderSettingFactory()

        setting.setting_type = PaymentProviderSetting.SettingType.STRING
        setting.value = "enabled"
        setting.save()

        setting.refresh_from_db()

        assert setting.setting_type == PaymentProviderSetting.SettingType.STRING
        assert setting.value == "enabled"

    def test_updates_active_state(self):
        setting = PaymentProviderSettingFactory()

        setting.is_active = False
        setting.save()

        setting.refresh_from_db()

        assert setting.is_active is False

    def test_updates_required_state(self):
        setting = PaymentProviderSettingFactory()

        setting.is_required = True
        setting.save()

        setting.refresh_from_db()

        assert setting.is_required is True

    def test_updates_system_state(self):
        setting = PaymentProviderSettingFactory()

        setting.is_system = True
        setting.save()

        setting.refresh_from_db()

        assert setting.is_system is True

    def test_updates_display_order(self):
        setting = PaymentProviderSettingFactory()

        setting.display_order = 50
        setting.save()

        setting.refresh_from_db()

        assert setting.display_order == 50

    def test_updated_at_changes_when_saved(self):
        setting = PaymentProviderSettingFactory()
        original_updated_at = setting.updated_at

        setting.description = "Changed description."
        setting.save()

        setting.refresh_from_db()

        assert setting.updated_at >= original_updated_at

    def test_save_persists_setting_to_database(self):
        setting = PaymentProviderSettingFactory()

        retrieved = PaymentProviderSetting.objects.get(pk=setting.pk)

        assert retrieved.provider_id == setting.provider_id
        assert retrieved.environment_id == setting.environment_id
        assert retrieved.key == setting.key
        assert retrieved.value == setting.value

    def test_queryset_returns_all_settings(self):
        PaymentProviderSettingFactory.create_batch(3)

        assert PaymentProviderSetting.objects.count() == 3

    def test_queryset_filters_by_provider(self):
        provider = PaymentProviderFactory()
        matching = PaymentProviderSettingFactory(provider=provider)
        PaymentProviderSettingFactory()

        results = PaymentProviderSetting.objects.filter(
            provider=provider,
        )

        assert list(results) == [matching]

    def test_queryset_filters_by_environment(self):
        environment = PaymentProviderEnvironmentFactory()
        matching = PaymentProviderSettingFactory(
            environment=environment,
        )
        PaymentProviderSettingFactory()

        results = PaymentProviderSetting.objects.filter(
            environment=environment,
        )

        assert list(results) == [matching]

    def test_queryset_filters_by_setting_type(self):
        matching = PaymentProviderSettingFactory(
            setting_type=PaymentProviderSetting.SettingType.INTEGER,
            value=10,
        )
        PaymentProviderSettingFactory()

        results = PaymentProviderSetting.objects.filter(
            setting_type=PaymentProviderSetting.SettingType.INTEGER,
        )

        assert list(results) == [matching]

    def test_queryset_filters_active_settings(self):
        matching = PaymentProviderSettingFactory(is_active=True)
        PaymentProviderSettingFactory(is_active=False)

        results = PaymentProviderSetting.objects.filter(is_active=True)

        assert list(results) == [matching]

    def test_queryset_filters_required_settings(self):
        matching = PaymentProviderSettingFactory(is_required=True)
        PaymentProviderSettingFactory(is_required=False)

        results = PaymentProviderSetting.objects.filter(is_required=True)

        assert list(results) == [matching]

    def test_queryset_filters_system_settings(self):
        matching = PaymentProviderSettingFactory(is_system=True)
        PaymentProviderSettingFactory(is_system=False)

        results = PaymentProviderSetting.objects.filter(is_system=True)

        assert list(results) == [matching]

    def test_model_uses_expected_ordering(self):
        provider = PaymentProviderFactory()
        environment = PaymentProviderEnvironmentFactory()

        later = PaymentProviderSettingFactory(
            provider=provider,
            environment=environment,
            key="z_setting",
            display_order=20,
        )
        earlier = PaymentProviderSettingFactory(
            provider=provider,
            environment=environment,
            key="a_setting",
            display_order=10,
        )

        results = list(
            PaymentProviderSetting.objects.filter(
                provider=provider,
                environment=environment,
            )
        )

        assert results.index(earlier) < results.index(later)

    def test_model_has_expected_verbose_names(self):
        assert PaymentProviderSetting._meta.verbose_name == (
            "Payment Provider Setting"
        )
        assert PaymentProviderSetting._meta.verbose_name_plural == (
            "Payment Provider Settings"
        )

    def test_model_has_expected_database_indexes(self):
        index_names = {
            index.name
            for index in PaymentProviderSetting._meta.indexes
        }

        assert "pps_provider_env_active_idx" in index_names
        assert "pps_provider_env_type_idx" in index_names
        assert "pps_active_required_idx" in index_names
        assert "pps_system_order_idx" in index_names

    def test_model_has_unique_provider_environment_key_constraint(self):
        constraints = {
            constraint.name
            for constraint in PaymentProviderSetting._meta.constraints
        }

        assert "pps_provider_env_key_uniq" in constraints

    def test_model_has_non_empty_key_constraint(self):
        constraints = {
            constraint.name
            for constraint in PaymentProviderSetting._meta.constraints
        }

        assert "pps_key_not_empty" in constraints

    def test_unique_constraint_is_enforced_by_database(self):
        setting = PaymentProviderSettingFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderSetting.objects.bulk_create([
                    PaymentProviderSetting(
                        provider=setting.provider,
                        environment=setting.environment,
                        key=setting.key,
                        value={},
                        setting_type=PaymentProviderSetting.SettingType.JSON,
                    )
                ])

    def test_non_empty_key_constraint_is_enforced_by_database(self):
        provider = PaymentProviderFactory()
        environment = PaymentProviderEnvironmentFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderSetting.objects.bulk_create([
                    PaymentProviderSetting(
                        provider=provider,
                        environment=environment,
                        key="",
                        value={},
                        setting_type=PaymentProviderSetting.SettingType.JSON,
                    )
                ])

    def test_foreign_keys_protect_related_records_from_deletion(self):
        setting = PaymentProviderSettingFactory()

        with pytest.raises(Exception):
            with transaction.atomic():
                setting.provider.delete()

        setting.refresh_from_db()

        assert setting.provider_id is not None

    def test_environment_foreign_key_protects_related_record_from_deletion(
        self,
    ):
        setting = PaymentProviderSettingFactory()

        with pytest.raises(Exception):
            with transaction.atomic():
                setting.environment.delete()

        setting.refresh_from_db()

        assert setting.environment_id is not None

    def test_sensitive_setting_keys_constant_contains_common_credentials(self):
        sensitive_keys = PaymentProviderSetting.SENSITIVE_SETTING_KEYS

        assert "api_key" in sensitive_keys
        assert "access_token" in sensitive_keys
        assert "client_secret" in sensitive_keys
        assert "password" in sensitive_keys
        assert "private_key" in sensitive_keys
        assert "card_number" in sensitive_keys

    def test_non_sensitive_validator_ignores_plain_scalar_values(self):
        PaymentProviderSetting._validate_non_sensitive_data(
            "ordinary-value",
            "value",
        )
        PaymentProviderSetting._validate_non_sensitive_data(
            123,
            "value",
        )
        PaymentProviderSetting._validate_non_sensitive_data(
            True,
            "value",
        )

    def test_non_sensitive_validator_accepts_safe_nested_structures(self):
        value = {
            "checkout": {
                "timeout": 30,
                "retry": {
                    "attempts": 3,
                },
            },
            "regions": ["NG", "GH"],
        }

        PaymentProviderSetting._validate_non_sensitive_data(
            value,
            "value",
        )

    def test_non_sensitive_validator_rejects_sensitive_key(self):
        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderSetting._validate_non_sensitive_data(
                {"api_key": "sensitive"},
                "value",
            )

        assert "value" in exc_info.value.message_dict

    def test_non_sensitive_validator_rejects_sensitive_key_with_spaces(self):
        with pytest.raises(ValidationError):
            PaymentProviderSetting._validate_non_sensitive_data(
                {"API KEY": "sensitive"},
                "value",
            )

    def test_non_sensitive_validator_rejects_sensitive_key_with_hyphens(self):
        with pytest.raises(ValidationError):
            PaymentProviderSetting._validate_non_sensitive_data(
                {"client-secret": "sensitive"},
                "value",
            )

    def test_non_sensitive_validator_rejects_sensitive_key_in_tuple(self):
        with pytest.raises(ValidationError):
            PaymentProviderSetting._validate_non_sensitive_data(
                ({"password": "sensitive"},),
                "value",
            )

    def test_inactive_setting_can_be_required(self):
        setting = PaymentProviderSettingFactory(
            is_active=False,
            is_required=True,
        )

        assert setting.is_active is False
        assert setting.is_required is True

    def test_setting_can_be_both_required_and_system_defined(self):
        setting = PaymentProviderSettingFactory(
            is_required=True,
            is_system=True,
        )

        assert setting.is_required is True
        assert setting.is_system is True

    def test_distinct_settings_can_share_provider_and_environment(self):
        provider = PaymentProviderFactory()
        environment = PaymentProviderEnvironmentFactory()

        first = PaymentProviderSettingFactory(
            provider=provider,
            environment=environment,
        )
        second = PaymentProviderSettingFactory(
            provider=provider,
            environment=environment,
        )

        assert first.provider_id == second.provider_id
        assert first.environment_id == second.environment_id
        assert first.key != second.key