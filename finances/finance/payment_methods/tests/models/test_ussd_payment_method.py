Pythonfrom django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from core.finance.payment_methods.models.alternative_payment_methods.ussd_payment_method import (
    USSDPaymentMethod,
)
from core.finance.payment_methods.tests.factories.ussd_payment_method_factory import (
    USSDPaymentMethodFactory,
)


class USSDPaymentMethodFactoryTests(TestCase):
    def test_factory_creates_valid_ussd_payment_method(self):
        instance = USSDPaymentMethodFactory()

        self.assertIsInstance(instance, USSDPaymentMethod)
        self.assertIsNotNone(instance.pk)
        self.assertIsNotNone(instance.payment_method_id)
        self.assertEqual(
            instance.provider_type,
            USSDPaymentMethod.USSDProviderType.BANK,
        )
        self.assertEqual(
            instance.channel_type,
            USSDPaymentMethod.USSDChannelType.BANKING,
        )
        self.assertTrue(instance.ussd_code.startswith("*"))
        self.assertTrue(instance.ussd_code.endswith("#"))

    def test_factory_creates_distinct_payment_methods(self):
        first = USSDPaymentMethodFactory()
        second = USSDPaymentMethodFactory()

        self.assertNotEqual(first.pk, second.pk)
        self.assertNotEqual(
            first.payment_method_id,
            second.payment_method_id,
        )

    def test_factory_supports_other_provider_trait(self):
        instance = USSDPaymentMethodFactory(other_provider=True)

        self.assertEqual(
            instance.provider_type,
            USSDPaymentMethod.USSDProviderType.OTHER,
        )
        self.assertTrue(instance.provider_name)

    def test_factory_supports_other_channel_trait(self):
        instance = USSDPaymentMethodFactory(other_channel=True)

        self.assertEqual(
            instance.channel_type,
            USSDPaymentMethod.USSDChannelType.OTHER,
        )
        self.assertTrue(instance.channel_name)


class USSDPaymentMethodModelTests(TestCase):
    def test_creates_valid_ussd_payment_method(self):
        instance = USSDPaymentMethodFactory()

        self.assertTrue(
            USSDPaymentMethod.objects.filter(pk=instance.pk).exists()
        )

    def test_uses_uuid_primary_key(self):
        instance = USSDPaymentMethodFactory()

        self.assertIsInstance(instance.pk, type(instance.id))

    def test_payment_method_relationship_is_one_to_one(self):
        instance = USSDPaymentMethodFactory()

        self.assertEqual(
            instance.payment_method.ussd_details,
            instance,
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                USSDPaymentMethodFactory(
                    payment_method=instance.payment_method,
                )

    def test_deleting_payment_method_cascades_to_ussd_details(self):
        instance = USSDPaymentMethodFactory()
        payment_method = instance.payment_method
        instance_id = instance.pk

        payment_method.delete()

        self.assertFalse(
            USSDPaymentMethod.objects.filter(pk=instance_id).exists()
        )

    def test_default_values_are_applied(self):
        instance = USSDPaymentMethodFactory()

        self.assertTrue(instance.is_available)
        self.assertTrue(instance.requires_mobile_number)
        self.assertTrue(instance.supports_smartphone)
        self.assertTrue(instance.supports_feature_phone)
        self.assertEqual(instance.metadata, {})

    def test_metadata_default_is_independent_between_instances(self):
        first = USSDPaymentMethodFactory()
        second = USSDPaymentMethodFactory()

        first.metadata["channel"] = "mobile"
        first.save()

        second.refresh_from_db()

        self.assertEqual(second.metadata, {})

    def test_model_table_name(self):
        self.assertEqual(
            USSDPaymentMethod._meta.db_table,
            "finance_ussd_payment_methods",
        )

    def test_model_ordering_is_newest_first(self):
        self.assertEqual(
            USSDPaymentMethod._meta.ordering,
            ("-created_at",),
        )

    def test_created_and_updated_timestamps_are_populated(self):
        instance = USSDPaymentMethodFactory()

        self.assertIsNotNone(instance.created_at)
        self.assertIsNotNone(instance.updated_at)

    def test_save_updates_updated_at(self):
        instance = USSDPaymentMethodFactory()
        original_updated_at = instance.updated_at

        instance.instructions = "Updated customer instructions."
        instance.save()

        instance.refresh_from_db()

        self.assertGreaterEqual(
            instance.updated_at,
            original_updated_at,
        )

    def test_str_representation_contains_provider_code_and_payment_method(self):
        instance = USSDPaymentMethodFactory(
            provider_name="Example Bank",
            ussd_code="*737#",
        )

        self.assertEqual(
            str(instance),
            (
                "Example Bank USSD payment (*737#) for payment method "
                f"{instance.payment_method_id}"
            ),
        )

    def test_provider_display_name_uses_provider_name(self):
        instance = USSDPaymentMethodFactory(
            provider_name="Example Bank",
        )

        self.assertEqual(instance.provider_display_name, "Example Bank")

    def test_provider_display_name_falls_back_to_provider_type_label(self):
        instance = USSDPaymentMethodFactory(
            provider_type=USSDPaymentMethod.USSDProviderType.BANK,
            provider_name="",
        )

        self.assertEqual(
            instance.provider_display_name,
            instance.get_provider_type_display(),
        )

    def test_channel_display_name_uses_channel_name(self):
        instance = USSDPaymentMethodFactory(
            channel_name="Quick Banking",
        )

        self.assertEqual(instance.channel_display_name, "Quick Banking")

    def test_channel_display_name_falls_back_to_channel_type_label(self):
        instance = USSDPaymentMethodFactory(
            channel_type=USSDPaymentMethod.USSDChannelType.BANKING,
            channel_name="",
        )

        self.assertEqual(
            instance.channel_display_name,
            instance.get_channel_type_display(),
        )

    def test_has_instructions_returns_true_when_instructions_exist(self):
        instance = USSDPaymentMethodFactory(
            instructions="Dial the code to access banking services.",
        )

        self.assertTrue(instance.has_instructions)

    def test_has_instructions_returns_false_when_instructions_are_empty(self):
        instance = USSDPaymentMethodFactory(instructions="")

        self.assertFalse(instance.has_instructions)

    def test_supports_mobile_devices_when_smartphone_is_supported(self):
        instance = USSDPaymentMethodFactory(
            supports_smartphone=True,
            supports_feature_phone=False,
        )

        self.assertTrue(instance.supports_mobile_devices)

    def test_supports_mobile_devices_when_feature_phone_is_supported(self):
        instance = USSDPaymentMethodFactory(
            supports_smartphone=False,
            supports_feature_phone=True,
        )

        self.assertTrue(instance.supports_mobile_devices)

    def test_supports_mobile_devices_when_both_phone_types_are_supported(self):
        instance = USSDPaymentMethodFactory(
            supports_smartphone=True,
            supports_feature_phone=True,
        )

        self.assertTrue(instance.supports_mobile_devices)

    def test_supports_mobile_devices_when_no_phone_type_is_supported(self):
        instance = USSDPaymentMethodFactory(
            supports_smartphone=False,
            supports_feature_phone=False,
        )

        self.assertFalse(instance.supports_mobile_devices)


class USSDPaymentMethodValidationTests(TestCase):
    def test_valid_ussd_code_is_accepted(self):
        instance = USSDPaymentMethodFactory(ussd_code="*737#")

        instance.full_clean()

    def test_ussd_code_with_multiple_digits_is_accepted(self):
        instance = USSDPaymentMethodFactory(ussd_code="*123*456#")

        instance.full_clean()

    def test_ussd_code_must_begin_with_asterisk(self):
        instance = USSDPaymentMethodFactory.build(
            ussd_code="737#",
        )

        with self.assertRaises(ValidationError) as context:
            instance.full_clean()

        self.assertIn("ussd_code", context.exception.message_dict)

    def test_ussd_code_must_end_with_hash(self):
        instance = USSDPaymentMethodFactory.build(
            ussd_code="*737",
        )

        with self.assertRaises(ValidationError) as context:
            instance.full_clean()

        self.assertIn("ussd_code", context.exception.message_dict)

    def test_ussd_code_rejects_letters(self):
        instance = USSDPaymentMethodFactory.build(
            ussd_code="*ABC#",
        )

        with self.assertRaises(ValidationError) as context:
            instance.full_clean()

        self.assertIn("ussd_code", context.exception.message_dict)

    def test_ussd_code_rejects_whitespace(self):
        instance = USSDPaymentMethodFactory.build(
            ussd_code="*73 7#",
        )

        with self.assertRaises(ValidationError) as context:
            instance.full_clean()

        self.assertIn("ussd_code", context.exception.message_dict)

    def test_ussd_code_rejects_missing_inner_value(self):
        instance = USSDPaymentMethodFactory.build(
            ussd_code="*#",
        )

        with self.assertRaises(ValidationError) as context:
            instance.full_clean()

        self.assertIn("ussd_code", context.exception.message_dict)

    def test_ussd_code_rejects_value_longer_than_allowed_pattern(self):
        instance = USSDPaymentMethodFactory.build(
            ussd_code=f"*{'1' * 78}#",
        )

        with self.assertRaises(ValidationError) as context:
            instance.full_clean()

        self.assertIn("ussd_code", context.exception.message_dict)

    def test_ussd_code_is_trimmed_before_validation(self):
        instance = USSDPaymentMethodFactory.build(
            ussd_code="  *737#  ",
        )

        instance.full_clean()

        self.assertEqual(instance.ussd_code, "*737#")

    def test_country_code_is_normalized_to_uppercase(self):
        instance = USSDPaymentMethodFactory.build(
            country_code="ng",
        )

        instance.full_clean()

        self.assertEqual(instance.country_code, "NG")

    def test_country_code_rejects_invalid_length(self):
        instance = USSDPaymentMethodFactory.build(
            country_code="NGA",
        )

        with self.assertRaises(ValidationError) as context:
            instance.full_clean()

        self.assertIn("country_code", context.exception.message_dict)

    def test_country_code_rejects_non_alphabetic_characters(self):
        instance = USSDPaymentMethodFactory.build(
            country_code="N1",
        )

        with self.assertRaises(ValidationError) as context:
            instance.full_clean()

        self.assertIn("country_code", context.exception.message_dict)

    def test_currency_is_normalized_to_uppercase(self):
        instance = USSDPaymentMethodFactory.build(
            currency="ngn",
        )

        instance.full_clean()

        self.assertEqual(instance.currency, "NGN")

    def test_currency_rejects_invalid_length(self):
        instance = USSDPaymentMethodFactory.build(
            currency="NG",
        )

        with self.assertRaises(ValidationError) as context:
            instance.full_clean()

        self.assertIn("currency", context.exception.message_dict)

    def test_currency_rejects_non_alphabetic_characters(self):
        instance = USSDPaymentMethodFactory.build(
            currency="N1N",
        )

        with self.assertRaises(ValidationError) as context:
            instance.full_clean()

        self.assertIn("currency", context.exception.message_dict)

    def test_other_provider_requires_provider_name(self):
        instance = USSDPaymentMethodFactory.build(
            provider_type=USSDPaymentMethod.USSDProviderType.OTHER,
            provider_name="",
        )

        with self.assertRaises(ValidationError) as context:
            instance.full_clean()

        self.assertIn("provider_name", context.exception.message_dict)

    def test_other_channel_requires_channel_name(self):
        instance = USSDPaymentMethodFactory.build(
            channel_type=USSDPaymentMethod.USSDChannelType.OTHER,
            channel_name="",
        )

        with self.assertRaises(ValidationError) as context:
            instance.full_clean()

        self.assertIn("channel_name", context.exception.message_dict)

    def test_provider_name_is_trimmed(self):
        instance = USSDPaymentMethodFactory.build(
            provider_name="  Example Bank  ",
        )

        instance.full_clean()

        self.assertEqual(instance.provider_name, "Example Bank")

    def test_channel_name_is_trimmed(self):
        instance = USSDPaymentMethodFactory.build(
            channel_name="  Mobile Banking  ",
        )

        instance.full_clean()

        self.assertEqual(instance.channel_name, "Mobile Banking")

    def test_instructions_are_trimmed(self):
        instance = USSDPaymentMethodFactory.build(
            instructions="  Dial *737# to continue.  ",
        )

        instance.full_clean()

        self.assertEqual(
            instance.instructions,
            "Dial *737# to continue.",
        )

    def test_empty_optional_country_and_currency_are_valid(self):
        instance = USSDPaymentMethodFactory.build(
            country_code="",
            currency="",
        )

        instance.full_clean()

        self.assertEqual(instance.country_code, "")
        self.assertEqual(instance.currency, "")

    def test_invalid_provider_choice_is_rejected(self):
        instance = USSDPaymentMethodFactory.build(
            provider_type="INVALID_PROVIDER",
        )

        with self.assertRaises(ValidationError) as context:
            instance.full_clean()

        self.assertIn("provider_type", context.exception.message_dict)

    def test_invalid_channel_choice_is_rejected(self):
        instance = USSDPaymentMethodFactory.build(
            channel_type="INVALID_CHANNEL",
        )

        with self.assertRaises(ValidationError) as context:
            instance.full_clean()

        self.assertIn("channel_type", context.exception.message_dict)

    def test_save_runs_model_validation(self):
        instance = USSDPaymentMethodFactory.build(
            ussd_code="INVALID",
        )

        with self.assertRaises(ValidationError):
            instance.save()

        self.assertFalse(
            USSDPaymentMethod.objects.filter(
                payment_method=instance.payment_method,
            ).exists()
        )


class USSDPaymentMethodChoiceTests(TestCase):
    def test_provider_type_choices_are_defined(self):
        expected_values = {
            "BANK",
            "MOBILE_NETWORK",
            "PAYMENT_PROVIDER",
            "FINANCIAL_INSTITUTION",
            "OTHER",
        }

        actual_values = {
            value
            for value, _label in USSDPaymentMethod.USSDProviderType.choices
        }

        self.assertEqual(actual_values, expected_values)

    def test_channel_type_choices_are_defined(self):
        expected_values = {
            "BANKING",
            "MOBILE_MONEY",
            "BILL_PAYMENT",
            "MERCHANT_PAYMENT",
            "ACCOUNT_SERVICES",
            "OTHER",
        }

        actual_values = {
            value
            for value, _label in USSDPaymentMethod.USSDChannelType.choices
        }

        self.assertEqual(actual_values, expected_values)

    def test_provider_and_channel_fields_have_expected_max_lengths(self):
        self.assertEqual(
            USSDPaymentMethod._meta.get_field("provider_type").max_length,
            30,
        )
        self.assertEqual(
            USSDPaymentMethod._meta.get_field("channel_type").max_length,
            30,
        )
        self.assertEqual(
            USSDPaymentMethod._meta.get_field("ussd_code").max_length,
            80,
        )

    def test_availability_field_is_indexed(self):
        self.assertTrue(
            USSDPaymentMethod._meta.get_field("is_available").db_index
        )

    def test_provider_channel_country_and_currency_fields_are_indexed(self):
        for field_name in (
            "provider_type",
            "channel_type",
            "country_code",
            "currency",
        ):
            with self.subTest(field=field_name):
                self.assertTrue(
                    USSDPaymentMethod._meta.get_field(field_name).db_index
                )

    def test_model_has_expected_database_constraints(self):
        constraint_names = {
            constraint.name
            for constraint in USSDPaymentMethod._meta.constraints
        }

        self.assertIn("fup_valid_provider_type", constraint_names)
        self.assertIn("fup_valid_channel_type", constraint_names)

    def test_model_has_expected_database_indexes(self):
        index_names = {
            index.name
            for index in USSDPaymentMethod._meta.indexes
        }

        self.assertIn("fup_provider_channel_idx", index_names)
        self.assertIn("fup_country_currency_idx", index_names)
        self.assertIn("fup_available_provider_idx", index_names)