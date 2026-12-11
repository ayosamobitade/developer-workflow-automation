from __future__ import annotations

from datetime import timedelta
from unittest.mock import patch

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_links.models.core.payment_link_configuration import (
    PaymentLinkConfiguration,
)
from core.finance.payment_links.tests.factories.payment_link_configuration_factory import (
    PaymentLinkConfigurationFactory,
)
from core.finance.payment_links.tests.factories.payment_link_factory import (
    PaymentLinkFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentLinkConfigurationCreation:
    def test_factory_creates_configuration(self):
        configuration = PaymentLinkConfigurationFactory()

        assert isinstance(configuration, PaymentLinkConfiguration)
        assert configuration.pk is not None
        assert configuration.payment_link_id is not None
        assert configuration.is_active is True

    def test_factory_creates_related_payment_link(self):
        configuration = PaymentLinkConfigurationFactory()

        assert configuration.payment_link.pk == configuration.payment_link_id

    def test_configuration_has_uuid_primary_key(self):
        configuration = PaymentLinkConfigurationFactory()

        assert configuration.pk is not None
        assert configuration.pk.version == 4

    def test_configuration_has_expected_database_table(self):
        assert PaymentLinkConfiguration._meta.db_table == (
            "finance_payment_link_configurations"
        )

    def test_configuration_has_expected_verbose_names(self):
        assert PaymentLinkConfiguration._meta.verbose_name == (
            "Payment Link Configuration"
        )
        assert PaymentLinkConfiguration._meta.verbose_name_plural == (
            "Payment Link Configurations"
        )

    def test_configuration_uses_created_at_descending_ordering(self):
        assert PaymentLinkConfiguration._meta.ordering == ["-created_at"]

    def test_configuration_timestamps_are_populated(self):
        configuration = PaymentLinkConfigurationFactory()

        assert configuration.created_at is not None
        assert configuration.updated_at is not None

    def test_configuration_string_representation(self):
        configuration = PaymentLinkConfigurationFactory()

        assert str(configuration) == (
            f"Configuration for payment link {configuration.payment_link_id}"
        )

    def test_default_configuration_values(self):
        configuration = PaymentLinkConfigurationFactory()

        assert configuration.collect_customer_name is True
        assert configuration.require_customer_name is False
        assert configuration.collect_customer_email is True
        assert configuration.require_customer_email is True
        assert configuration.collect_customer_phone is False
        assert configuration.require_customer_phone is False
        assert configuration.collect_customer_address is False
        assert configuration.require_customer_address is False

        assert configuration.allow_guest_checkout is True
        assert configuration.allow_customer_to_change_amount is False
        assert configuration.allow_customer_to_change_quantity is False

        assert configuration.require_terms_acceptance is False
        assert configuration.terms_and_conditions_url == ""
        assert configuration.terms_and_conditions_text == ""

        assert configuration.redirect_after_success is False
        assert configuration.success_redirect_url == ""
        assert configuration.redirect_after_failure is False
        assert configuration.failure_redirect_url == ""
        assert configuration.redirect_after_cancellation is False
        assert configuration.cancellation_redirect_url == ""

        assert configuration.success_message == ""
        assert configuration.failure_message == ""

        assert configuration.allow_payment_retry is True
        assert configuration.max_payment_attempts is None
        assert configuration.allow_multiple_payment_methods is True

        assert configuration.metadata == {}
        assert configuration.is_active is True

    def test_metadata_default_is_independent_between_instances(self):
        first = PaymentLinkConfigurationFactory()
        second = PaymentLinkConfigurationFactory()

        first.metadata["source"] = "first"
        first.save(update_fields=["metadata"])

        first.refresh_from_db()
        second.refresh_from_db()

        assert first.metadata == {"source": "first"}
        assert second.metadata == {}


class TestPaymentLinkConfigurationRelationship:
    def test_payment_link_has_configuration_reverse_relation(self):
        configuration = PaymentLinkConfigurationFactory()

        assert configuration.payment_link.configuration.pk == configuration.pk

    def test_configuration_requires_payment_link(self):
        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentLinkConfiguration.objects.create()

    def test_only_one_configuration_can_exist_per_payment_link(self):
        configuration = PaymentLinkConfigurationFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentLinkConfiguration.objects.create(
                    payment_link=configuration.payment_link,
                )

    def test_configuration_can_be_created_for_different_payment_links(self):
        first = PaymentLinkConfigurationFactory()
        second = PaymentLinkConfigurationFactory()

        assert first.payment_link_id != second.payment_link_id
        assert PaymentLinkConfiguration.objects.count() == 2

    def test_deleting_payment_link_deletes_its_configuration(self):
        configuration = PaymentLinkConfigurationFactory()
        payment_link = configuration.payment_link
        configuration_id = configuration.pk

        payment_link.delete()

        assert not PaymentLinkConfiguration.objects.filter(
            pk=configuration_id
        ).exists()


class TestPaymentLinkConfigurationValidation:
    @pytest.mark.parametrize(
        ("required_field", "collection_field"),
        [
            ("require_customer_name", "collect_customer_name"),
            ("require_customer_email", "collect_customer_email"),
            ("require_customer_phone", "collect_customer_phone"),
            ("require_customer_address", "collect_customer_address"),
        ],
    )
    def test_required_customer_information_must_be_collected(
        self,
        required_field,
        collection_field,
    ):
        configuration = PaymentLinkConfigurationFactory()
        setattr(configuration, collection_field, False)
        setattr(configuration, required_field, True)

        with pytest.raises(ValidationError) as exc_info:
            configuration.full_clean()

        assert required_field in exc_info.value.message_dict

    @pytest.mark.parametrize(
        ("required_field", "collection_field"),
        [
            ("require_customer_name", "collect_customer_name"),
            ("require_customer_email", "collect_customer_email"),
            ("require_customer_phone", "collect_customer_phone"),
            ("require_customer_address", "collect_customer_address"),
        ],
    )
    def test_customer_information_can_be_optional(
        self,
        required_field,
        collection_field,
    ):
        configuration = PaymentLinkConfigurationFactory()
        setattr(configuration, collection_field, False)
        setattr(configuration, required_field, False)

        configuration.full_clean()

    @pytest.mark.parametrize(
        ("enabled_field", "url_field"),
        [
            ("redirect_after_success", "success_redirect_url"),
            ("redirect_after_failure", "failure_redirect_url"),
            (
                "redirect_after_cancellation",
                "cancellation_redirect_url",
            ),
        ],
    )
    def test_enabled_redirect_requires_url(
        self,
        enabled_field,
        url_field,
    ):
        configuration = PaymentLinkConfigurationFactory()
        setattr(configuration, enabled_field, True)
        setattr(configuration, url_field, "")

        with pytest.raises(ValidationError) as exc_info:
            configuration.full_clean()

        assert url_field in exc_info.value.message_dict

    @pytest.mark.parametrize(
        ("enabled_field", "url_field"),
        [
            ("redirect_after_success", "success_redirect_url"),
            ("redirect_after_failure", "failure_redirect_url"),
            (
                "redirect_after_cancellation",
                "cancellation_redirect_url",
            ),
        ],
    )
    def test_enabled_redirect_accepts_valid_url(
        self,
        enabled_field,
        url_field,
    ):
        configuration = PaymentLinkConfigurationFactory()
        setattr(configuration, enabled_field, True)
        setattr(configuration, url_field, "https://example.com/redirect")

        configuration.full_clean()

    def test_disabled_redirect_does_not_require_url(self):
        configuration = PaymentLinkConfigurationFactory(
            redirect_after_success=False,
            success_redirect_url="",
            redirect_after_failure=False,
            failure_redirect_url="",
            redirect_after_cancellation=False,
            cancellation_redirect_url="",
        )

        configuration.full_clean()

    def test_terms_acceptance_requires_terms_content_or_url(self):
        configuration = PaymentLinkConfigurationFactory(
            require_terms_acceptance=True,
            terms_and_conditions_text="",
            terms_and_conditions_url="",
        )

        with pytest.raises(ValidationError) as exc_info:
            configuration.full_clean()

        assert "require_terms_acceptance" in exc_info.value.message_dict

    def test_terms_acceptance_accepts_terms_text(self):
        configuration = PaymentLinkConfigurationFactory(
            require_terms_acceptance=True,
            terms_and_conditions_text="Please accept these terms.",
            terms_and_conditions_url="",
        )

        configuration.full_clean()

    def test_terms_acceptance_accepts_terms_url(self):
        configuration = PaymentLinkConfigurationFactory(
            require_terms_acceptance=True,
            terms_and_conditions_text="",
            terms_and_conditions_url="https://example.com/terms",
        )

        configuration.full_clean()

    def test_terms_acceptance_rejects_whitespace_only_text_without_url(self):
        configuration = PaymentLinkConfigurationFactory(
            require_terms_acceptance=True,
            terms_and_conditions_text="   \n\t ",
            terms_and_conditions_url="",
        )

        with pytest.raises(ValidationError) as exc_info:
            configuration.full_clean()

        assert "require_terms_acceptance" in exc_info.value.message_dict

    def test_terms_text_maximum_length_validator(self):
        configuration = PaymentLinkConfigurationFactory(
            terms_and_conditions_text="x" * 10001,
        )

        with pytest.raises(ValidationError) as exc_info:
            configuration.full_clean()

        assert "terms_and_conditions_text" in exc_info.value.message_dict

    def test_terms_text_at_maximum_length_is_valid(self):
        configuration = PaymentLinkConfigurationFactory(
            terms_and_conditions_text="x" * 10000,
        )

        configuration.full_clean()

    def test_metadata_must_be_dictionary(self):
        configuration = PaymentLinkConfigurationFactory(
            metadata=["not", "a", "dictionary"],
        )

        with pytest.raises(ValidationError) as exc_info:
            configuration.full_clean()

        assert "metadata" in exc_info.value.message_dict

    def test_metadata_accepts_dictionary(self):
        configuration = PaymentLinkConfigurationFactory(
            metadata={
                "checkout": {
                    "version": 1,
                    "source": "web",
                }
            },
        )

        configuration.full_clean()

    def test_valid_comprehensive_configuration_passes_validation(self):
        configuration = PaymentLinkConfigurationFactory(
            collect_customer_name=True,
            require_customer_name=True,
            collect_customer_email=True,
            require_customer_email=True,
            collect_customer_phone=True,
            require_customer_phone=True,
            collect_customer_address=True,
            require_customer_address=True,
            allow_guest_checkout=False,
            allow_customer_to_change_amount=True,
            allow_customer_to_change_quantity=True,
            require_terms_acceptance=True,
            terms_and_conditions_text="Please accept these terms.",
            redirect_after_success=True,
            success_redirect_url="https://example.com/success",
            redirect_after_failure=True,
            failure_redirect_url="https://example.com/failure",
            redirect_after_cancellation=True,
            cancellation_redirect_url="https://example.com/cancelled",
            max_payment_attempts=3,
            metadata={"source": "test"},
        )

        configuration.full_clean()


class TestPaymentLinkConfigurationDatabaseConstraints:
    def test_max_payment_attempts_must_be_at_least_one(self):
        payment_link = PaymentLinkFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentLinkConfiguration.objects.create(
                    payment_link=payment_link,
                    max_payment_attempts=0,
                )

    def test_null_max_payment_attempts_is_allowed(self):
        configuration = PaymentLinkConfigurationFactory(
            max_payment_attempts=None,
        )

        assert configuration.max_payment_attempts is None

    @pytest.mark.parametrize("attempts", [1, 2, 5, 10, 100])
    def test_positive_max_payment_attempts_are_allowed(self, attempts):
        configuration = PaymentLinkConfigurationFactory(
            max_payment_attempts=attempts,
        )

        assert configuration.max_payment_attempts == attempts

    def test_active_configuration_can_be_deactivated(self):
        configuration = PaymentLinkConfigurationFactory(is_active=False)

        assert configuration.is_active is False

    def test_configuration_can_be_reactivated(self):
        configuration = PaymentLinkConfigurationFactory(is_active=False)

        configuration.is_active = True
        configuration.save(update_fields=["is_active", "updated_at"])

        configuration.refresh_from_db()

        assert configuration.is_active is True


class TestPaymentLinkConfigurationProperties:
    @pytest.mark.parametrize(
        "required_field",
        [
            "require_customer_name",
            "require_customer_email",
            "require_customer_phone",
            "require_customer_address",
        ],
    )
    def test_customer_information_requirements_are_detected(
        self,
        required_field,
    ):
        configuration = PaymentLinkConfigurationFactory(
            **{required_field: True},
        )

        assert configuration.has_customer_information_requirements is True

    def test_customer_information_requirements_are_false_when_none_required(self):
        configuration = PaymentLinkConfigurationFactory(
            require_customer_name=False,
            require_customer_email=False,
            require_customer_phone=False,
            require_customer_address=False,
        )

        assert configuration.has_customer_information_requirements is False

    @pytest.mark.parametrize(
        "redirect_fields",
        [
            {
                "redirect_after_success": True,
                "success_redirect_url": "https://example.com/success",
            },
            {
                "redirect_after_failure": True,
                "failure_redirect_url": "https://example.com/failure",
            },
            {
                "redirect_after_cancellation": True,
                "cancellation_redirect_url": "https://example.com/cancelled",
            },
        ],
    )
    def test_has_redirect_configuration_when_any_redirect_is_enabled(
        self,
        redirect_fields,
    ):
        configuration = PaymentLinkConfigurationFactory(
            **redirect_fields,
        )

        assert configuration.has_redirect_configuration is True

    def test_has_redirect_configuration_is_false_when_all_redirects_are_disabled(
        self,
    ):
        configuration = PaymentLinkConfigurationFactory(
            redirect_after_success=False,
            redirect_after_failure=False,
            redirect_after_cancellation=False,
        )

        assert configuration.has_redirect_configuration is False

    def test_requires_terms_acceptance_reflects_configuration(self):
        required = PaymentLinkConfigurationFactory(
            require_terms_acceptance=True,
            terms_and_conditions_text="Terms apply.",
        )
        optional = PaymentLinkConfigurationFactory(
            require_terms_acceptance=False,
        )

        assert required.requires_terms_acceptance is True
        assert optional.requires_terms_acceptance is False

    def test_permits_guest_checkout_reflects_configuration(self):
        guest = PaymentLinkConfigurationFactory(
            allow_guest_checkout=True,
        )
        authenticated = PaymentLinkConfigurationFactory(
            allow_guest_checkout=False,
        )

        assert guest.permits_guest_checkout is True
        assert authenticated.permits_guest_checkout is False


class TestPaymentLinkConfigurationRedirects:
    @pytest.mark.parametrize(
        ("outcome", "enabled_field", "url_field", "expected_url"),
        [
            (
                "success",
                "redirect_after_success",
                "success_redirect_url",
                "https://example.com/success",
            ),
            (
                "failure",
                "redirect_after_failure",
                "failure_redirect_url",
                "https://example.com/failure",
            ),
            (
                "cancellation",
                "redirect_after_cancellation",
                "cancellation_redirect_url",
                "https://example.com/cancelled",
            ),
        ],
    )
    def test_get_redirect_url_returns_configured_url(
        self,
        outcome,
        enabled_field,
        url_field,
        expected_url,
    ):
        configuration = PaymentLinkConfigurationFactory()
        setattr(configuration, enabled_field, True)
        setattr(configuration, url_field, expected_url)

        assert configuration.get_redirect_url(outcome) == expected_url

    @pytest.mark.parametrize(
        ("outcome", "enabled_field", "url_field"),
        [
            (
                "success",
                "redirect_after_success",
                "success_redirect_url",
            ),
            (
                "failure",
                "redirect_after_failure",
                "failure_redirect_url",
            ),
            (
                "cancellation",
                "redirect_after_cancellation",
                "cancellation_redirect_url",
            ),
        ],
    )
    def test_get_redirect_url_returns_none_when_redirect_is_disabled(
        self,
        outcome,
        enabled_field,
        url_field,
    ):
        configuration = PaymentLinkConfigurationFactory()
        setattr(configuration, enabled_field, False)
        setattr(configuration, url_field, "https://example.com/redirect")

        assert configuration.get_redirect_url(outcome) is None

    @pytest.mark.parametrize(
        ("outcome", "enabled_field", "url_field"),
        [
            (
                "success",
                "redirect_after_success",
                "success_redirect_url",
            ),
            (
                "failure",
                "redirect_after_failure",
                "failure_redirect_url",
            ),
            (
                "cancellation",
                "redirect_after_cancellation",
                "cancellation_redirect_url",
            ),
        ],
    )
    def test_get_redirect_url_returns_none_when_url_is_empty(
        self,
        outcome,
        enabled_field,
        url_field,
    ):
        configuration = PaymentLinkConfigurationFactory()
        setattr(configuration, enabled_field, True)
        setattr(configuration, url_field, "")

        assert configuration.get_redirect_url(outcome) is None

    @pytest.mark.parametrize(
        "outcome",
        ["unknown", "successfully", "cancel", "", None],
    )
    def test_get_redirect_url_rejects_unsupported_outcome(self, outcome):
        configuration = PaymentLinkConfigurationFactory()

        with pytest.raises(ValueError, match="Unsupported checkout outcome"):
            configuration.get_redirect_url(outcome)


class TestPaymentLinkConfigurationPersistence:
    def test_configuration_fields_persist(self):
        configuration = PaymentLinkConfigurationFactory(
            collect_customer_name=True,
            require_customer_name=True,
            collect_customer_phone=True,
            require_customer_phone=True,
            allow_guest_checkout=False,
            allow_customer_to_change_amount=True,
            allow_customer_to_change_quantity=True,
            require_terms_acceptance=True,
            terms_and_conditions_text="Accepted terms.",
            redirect_after_success=True,
            success_redirect_url="https://example.com/success",
            success_message="Payment received.",
            allow_payment_retry=False,
            max_payment_attempts=2,
            allow_multiple_payment_methods=False,
            metadata={"source": "checkout"},
            is_active=False,
        )

        configuration.refresh_from_db()

        assert configuration.collect_customer_name is True
        assert configuration.require_customer_name is True
        assert configuration.collect_customer_phone is True
        assert configuration.require_customer_phone is True
        assert configuration.allow_guest_checkout is False
        assert configuration.allow_customer_to_change_amount is True
        assert configuration.allow_customer_to_change_quantity is True
        assert configuration.require_terms_acceptance is True
        assert configuration.terms_and_conditions_text == "Accepted terms."
        assert configuration.redirect_after_success is True
        assert configuration.success_redirect_url == (
            "https://example.com/success"
        )
        assert configuration.success_message == "Payment received."
        assert configuration.allow_payment_retry is False
        assert configuration.max_payment_attempts == 2
        assert configuration.allow_multiple_payment_methods is False
        assert configuration.metadata == {"source": "checkout"}
        assert configuration.is_active is False

    def test_updated_at_changes_when_configuration_is_saved(self):
        configuration = PaymentLinkConfigurationFactory()
        original_updated_at = configuration.updated_at
        expected_updated_at = original_updated_at + timedelta(seconds=1)

        with patch(
            "django.db.models.fields.timezone.now",
            return_value=expected_updated_at,
        ):
            configuration.success_message = "Updated confirmation."
            configuration.save()

        configuration.refresh_from_db()

        assert configuration.success_message == "Updated confirmation."
        assert configuration.updated_at == expected_updated_at

    def test_configuration_can_be_retrieved_by_payment_link(self):
        configuration = PaymentLinkConfigurationFactory()

        retrieved = PaymentLinkConfiguration.objects.get(
            payment_link=configuration.payment_link,
        )

        assert retrieved.pk == configuration.pk

    def test_inactive_configuration_remains_retrievable(self):
        configuration = PaymentLinkConfigurationFactory(is_active=False)

        retrieved = PaymentLinkConfiguration.objects.get(
            pk=configuration.pk,
        )

        assert retrieved.is_active is False

    def test_configuration_timestamps_are_not_in_the_future(self):
        configuration = PaymentLinkConfigurationFactory()
        now = timezone.now()

        assert configuration.created_at <= now
        assert configuration.updated_at <= now