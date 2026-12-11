from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from core.finance.payment_providers.models.core_provider.payment_provider import (
    PaymentProvider,
)
from core.finance.payment_providers.models.core_provider.payment_provider_type import (
    PaymentProviderType,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_type_factory import (
    PaymentProviderTypeFactory,
)


class PaymentProviderModelTests(TestCase):
    """Tests for PaymentProvider model behavior and constraints."""

    def test_factory_creates_valid_provider(self):
        provider = PaymentProviderFactory()

        self.assertIsInstance(provider, PaymentProvider)
        self.assertIsNotNone(provider.pk)
        self.assertTrue(provider.code)
        self.assertTrue(provider.name)
        self.assertIsNotNone(provider.provider_type)
        self.assertEqual(
            provider.integration_mode,
            PaymentProvider.IntegrationMode.API,
        )

    def test_primary_key_is_a_uuid(self):
        provider = PaymentProviderFactory()

        self.assertIsInstance(provider.pk, __import__("uuid").UUID)

    def test_string_representation_returns_provider_name(self):
        provider = PaymentProviderFactory(name="Example Payments")

        self.assertEqual(str(provider), "Example Payments")

    def test_default_field_values(self):
        provider = PaymentProviderFactory()

        self.assertTrue(provider.is_active)
        self.assertFalse(provider.is_enabled)
        self.assertTrue(provider.is_test_mode_supported)
        self.assertTrue(provider.is_live_mode_supported)
        self.assertFalse(provider.is_system)
        self.assertEqual(
            provider.integration_mode,
            PaymentProvider.IntegrationMode.API,
        )
        self.assertEqual(provider.display_order, 0)
        self.assertIsInstance(provider.metadata, dict)

    def test_factory_generates_unique_codes(self):
        first = PaymentProviderFactory()
        second = PaymentProviderFactory()

        self.assertNotEqual(first.code, second.code)

    def test_factory_generates_unique_names(self):
        first = PaymentProviderFactory()
        second = PaymentProviderFactory()

        self.assertNotEqual(first.name, second.name)

    def test_code_is_normalized_to_lowercase_on_save(self):
        provider = PaymentProviderFactory.build(
            code="  EXAMPLE-PAYMENTS  ",
        )

        provider.save()

        self.assertEqual(provider.code, "example-payments")

    def test_name_is_stripped_on_save(self):
        provider = PaymentProviderFactory.build(
            name="  Example Payments  ",
        )

        provider.save()

        self.assertEqual(provider.name, "Example Payments")

    def test_legal_name_is_stripped_on_save(self):
        provider = PaymentProviderFactory.build(
            legal_name="  Example Payments Limited  ",
        )

        provider.save()

        self.assertEqual(
            provider.legal_name,
            "Example Payments Limited",
        )

    def test_blank_legal_name_is_supported(self):
        provider = PaymentProviderFactory(legal_name="")

        self.assertEqual(provider.legal_name, "")

    def test_blank_optional_text_and_contact_fields_are_supported(self):
        provider = PaymentProviderFactory(
            legal_name="",
            description="",
            website_url="",
            documentation_url="",
            support_email="",
            support_phone="",
            logo_url="",
        )

        self.assertEqual(provider.legal_name, "")
        self.assertEqual(provider.description, "")
        self.assertEqual(provider.website_url, "")
        self.assertEqual(provider.documentation_url, "")
        self.assertEqual(provider.support_email, "")
        self.assertEqual(provider.support_phone, "")
        self.assertEqual(provider.logo_url, "")

    def test_provider_type_relationship(self):
        provider_type = PaymentProviderTypeFactory()
        provider = PaymentProviderFactory(provider_type=provider_type)

        self.assertEqual(provider.provider_type, provider_type)
        self.assertEqual(
            provider_type.providers.get(pk=provider.pk),
            provider,
        )

    def test_provider_type_is_required(self):
        provider = PaymentProviderFactory.build(provider_type=None)

        with self.assertRaises(ValidationError):
            provider.full_clean()

    def test_provider_type_deletion_is_protected(self):
        provider_type = PaymentProviderTypeFactory()
        PaymentProviderFactory(provider_type=provider_type)

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                provider_type.delete()

        self.assertTrue(
            PaymentProviderType.objects.filter(pk=provider_type.pk).exists()
        )

    def test_inactive_provider_type_is_rejected_by_clean(self):
        provider_type = PaymentProviderTypeFactory(inactive=True)
        provider = PaymentProviderFactory.build(
            provider_type=provider_type,
        )

        with self.assertRaises(ValidationError) as context:
            provider.clean()

        self.assertIn("provider_type", context.exception.message_dict)

    def test_active_provider_type_is_accepted_by_clean(self):
        provider_type = PaymentProviderTypeFactory(is_active=True)
        provider = PaymentProviderFactory.build(
            provider_type=provider_type,
        )

        provider.clean()

    def test_enabled_provider_must_be_active(self):
        provider = PaymentProviderFactory.build(
            is_active=False,
            is_enabled=True,
        )

        with self.assertRaises(ValidationError) as context:
            provider.clean()

        self.assertIn("is_enabled", context.exception.message_dict)

    def test_active_enabled_provider_passes_clean(self):
        provider = PaymentProviderFactory.build(
            is_active=True,
            is_enabled=True,
        )

        provider.clean()

    def test_inactive_disabled_provider_passes_clean(self):
        provider = PaymentProviderFactory.build(
            is_active=False,
            is_enabled=False,
        )

        provider.clean()

    def test_provider_supports_at_least_one_processing_mode(self):
        provider = PaymentProviderFactory.build(
            is_test_mode_supported=False,
            is_live_mode_supported=False,
        )

        with self.assertRaises(ValidationError) as context:
            provider.full_clean()

        self.assertIn(
            "__all__",
            context.exception.message_dict,
        )

    def test_test_mode_only_provider_is_valid(self):
        provider = PaymentProviderFactory.build(
            is_test_mode_supported=True,
            is_live_mode_supported=False,
        )

        provider.full_clean()

    def test_live_mode_only_provider_is_valid(self):
        provider = PaymentProviderFactory.build(
            is_test_mode_supported=False,
            is_live_mode_supported=True,
        )

        provider.full_clean()

    def test_provider_supporting_both_modes_is_valid(self):
        provider = PaymentProviderFactory.build(
            is_test_mode_supported=True,
            is_live_mode_supported=True,
        )

        provider.full_clean()

    def test_database_rejects_provider_without_processing_mode(self):
        provider = PaymentProviderFactory.build(
            is_test_mode_supported=False,
            is_live_mode_supported=False,
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                provider.save()

    def test_database_rejects_empty_code(self):
        provider = PaymentProviderFactory.build(code="")

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                provider.save()

    def test_database_rejects_empty_name(self):
        provider = PaymentProviderFactory.build(name="")

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                provider.save()

    def test_code_must_be_unique(self):
        existing = PaymentProviderFactory()
        duplicate = PaymentProviderFactory.build(
            code=existing.code,
        )

        with self.assertRaises(ValidationError):
            duplicate.full_clean()

    def test_name_is_not_declared_unique(self):
        existing = PaymentProviderFactory()
        duplicate = PaymentProviderFactory.build(
            name=existing.name,
        )

        duplicate.full_clean()
        duplicate.save()

        self.assertEqual(
            PaymentProvider.objects.filter(name=existing.name).count(),
            2,
        )

    def test_code_is_a_slug_field(self):
        field = PaymentProvider._meta.get_field("code")

        self.assertEqual(field.max_length, 100)
        self.assertTrue(field.unique)
        self.assertTrue(field.db_index)

    def test_name_field_configuration(self):
        field = PaymentProvider._meta.get_field("name")

        self.assertEqual(field.max_length, 150)
        self.assertTrue(field.db_index)
        self.assertFalse(field.unique)

    def test_legal_name_field_configuration(self):
        field = PaymentProvider._meta.get_field("legal_name")

        self.assertEqual(field.max_length, 200)
        self.assertTrue(field.blank)

    def test_integration_mode_choices_cover_all_supported_modes(self):
        expected_values = {
            "API",
            "HOSTED_CHECKOUT",
            "REDIRECT",
            "EMBEDDED",
            "WEBHOOK",
            "MANUAL",
        }

        self.assertEqual(
            set(PaymentProvider.IntegrationMode.values),
            expected_values,
        )

    def test_each_integration_mode_can_be_persisted(self):
        for index, integration_mode in enumerate(
            PaymentProvider.IntegrationMode.values
        ):
            with self.subTest(integration_mode=integration_mode):
                provider = PaymentProviderFactory(
                    integration_mode=integration_mode,
                    code=f"integration-mode-{index}",
                    name=f"Integration Mode Provider {index}",
                )

                provider.refresh_from_db()

                self.assertEqual(
                    provider.integration_mode,
                    integration_mode,
                )

    def test_metadata_accepts_nested_json_data(self):
        metadata = {
            "category": "gateway",
            "capabilities": {
                "refunds": True,
                "recurring": False,
            },
            "regions": ["NG", "GH"],
        }
        provider = PaymentProviderFactory(metadata=metadata)

        provider.refresh_from_db()

        self.assertEqual(provider.metadata, metadata)

    def test_metadata_defaults_to_empty_dictionary(self):
        provider = PaymentProviderFactory(metadata={})

        self.assertEqual(provider.metadata, {})

    def test_is_active_can_be_changed_and_persisted(self):
        provider = PaymentProviderFactory()

        provider.is_active = False
        provider.save(update_fields=["is_active"])
        provider.refresh_from_db()

        self.assertFalse(provider.is_active)

    def test_is_enabled_can_be_changed_and_persisted(self):
        provider = PaymentProviderFactory()

        provider.is_enabled = True
        provider.save(update_fields=["is_enabled"])
        provider.refresh_from_db()

        self.assertTrue(provider.is_enabled)

    def test_is_system_can_be_changed_and_persisted(self):
        provider = PaymentProviderFactory()

        provider.is_system = True
        provider.save(update_fields=["is_system"])
        provider.refresh_from_db()

        self.assertTrue(provider.is_system)

    def test_display_order_can_be_changed_and_persisted(self):
        provider = PaymentProviderFactory()

        provider.display_order = 25
        provider.save(update_fields=["display_order"])
        provider.refresh_from_db()

        self.assertEqual(provider.display_order, 25)

    def test_timestamps_are_populated_on_creation(self):
        provider = PaymentProviderFactory()

        self.assertIsNotNone(provider.created_at)
        self.assertIsNotNone(provider.updated_at)

    def test_model_ordering_uses_display_order_then_name(self):
        later = PaymentProviderFactory(
            display_order=10,
            name="Later Provider",
        )
        second = PaymentProviderFactory(
            display_order=5,
            name="Beta Provider",
        )
        first = PaymentProviderFactory(
            display_order=5,
            name="Alpha Provider",
        )

        providers = list(PaymentProvider.objects.all())

        self.assertEqual(
            providers,
            [first, second, later],
        )

    def test_model_verbose_names(self):
        self.assertEqual(
            PaymentProvider._meta.verbose_name,
            "Payment Provider",
        )
        self.assertEqual(
            PaymentProvider._meta.verbose_name_plural,
            "Payment Providers",
        )

    def test_provider_type_related_name(self):
        field = PaymentProvider._meta.get_field("provider_type")

        self.assertEqual(field.remote_field.related_name, "providers")
        self.assertEqual(field.remote_field.on_delete, __import__(
            "django.db.models",
            fromlist=["PROTECT"],
        ).PROTECT)

    def test_provider_type_foreign_key_uses_protect(self):
        field = PaymentProvider._meta.get_field("provider_type")

        self.assertEqual(
            field.remote_field.on_delete.__name__,
            "PROTECT",
        )

    def test_factory_traits_create_expected_states(self):
        inactive = PaymentProviderFactory(inactive=True)
        enabled = PaymentProviderFactory(enabled=True)
        system = PaymentProviderFactory(system=True)
        test_only = PaymentProviderFactory(test_only=True)
        live_only = PaymentProviderFactory(live_only=True)

        self.assertFalse(inactive.is_active)
        self.assertFalse(inactive.is_enabled)

        self.assertTrue(enabled.is_active)
        self.assertTrue(enabled.is_enabled)

        self.assertTrue(system.is_system)

        self.assertTrue(test_only.is_test_mode_supported)
        self.assertFalse(test_only.is_live_mode_supported)

        self.assertFalse(live_only.is_test_mode_supported)
        self.assertTrue(live_only.is_live_mode_supported)

    def test_factory_can_create_provider_with_each_integration_trait(self):
        hosted = PaymentProviderFactory(hosted_checkout=True)
        redirect = PaymentProviderFactory(redirect=True)
        embedded = PaymentProviderFactory(embedded=True)
        webhook = PaymentProviderFactory(webhook=True)
        manual = PaymentProviderFactory(manual=True)

        self.assertEqual(
            hosted.integration_mode,
            PaymentProvider.IntegrationMode.HOSTED_CHECKOUT,
        )
        self.assertEqual(
            redirect.integration_mode,
            PaymentProvider.IntegrationMode.REDIRECT,
        )
        self.assertEqual(
            embedded.integration_mode,
            PaymentProvider.IntegrationMode.EMBEDDED,
        )
        self.assertEqual(
            webhook.integration_mode,
            PaymentProvider.IntegrationMode.WEBHOOK,
        )
        self.assertEqual(
            manual.integration_mode,
            PaymentProvider.IntegrationMode.MANUAL,
        )

    def test_factory_with_metadata_trait(self):
        provider = PaymentProviderFactory(with_metadata=True)

        self.assertEqual(provider.metadata["source"], "factory")
        self.assertTrue(
            provider.metadata["configuration"]["enabled"]
        )