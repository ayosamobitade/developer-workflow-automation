from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import patch

import pytest
from django.core.exceptions import ValidationError

from core.finance.payment_links.models.core.payment_link_configuration import (
    PaymentLinkConfiguration,
)
from core.finance.payment_links.services.core.payment_link_configuration_service import (
    CONFIGURATION_UPDATE_FIELDS,
    _validate_update_fields,
    activate_payment_link_configuration,
    configure_payment_link,
    count_payment_link_configurations,
    create_payment_link_configuration,
    deactivate_payment_link_configuration,
    delete_payment_link_configuration,
    get_checkout_redirect_url,
    get_configuration_for_payment_link,
    get_payment_link_configuration,
    list_configurations,
    set_payment_link_configuration_active_status,
    update_payment_link_configuration,
    update_payment_link_configuration_for_payment_link,
)
from core.finance.payment_links.tests.factories.payment_link_factory import (
    PaymentLinkFactory,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def payment_link():
    return PaymentLinkFactory()


@pytest.fixture
def configuration(payment_link):
    return create_payment_link_configuration(payment_link=payment_link)


def create_configuration(payment_link=None, **kwargs):
    if payment_link is None:
        payment_link = PaymentLinkFactory()

    return create_payment_link_configuration(
        payment_link=payment_link,
        **kwargs,
    )


class TestValidateUpdateFields:
    def test_accepts_all_supported_configuration_fields(self):
        _validate_update_fields(
            {
                field: None
                for field in CONFIGURATION_UPDATE_FIELDS
            }
        )

    @pytest.mark.parametrize(
        "invalid_field",
        [
            "id",
            "payment_link",
            "payment_link_id",
            "created_at",
            "updated_at",
            "unknown_field",
        ],
    )
    def test_rejects_fields_that_are_not_configurable(self, invalid_field):
        with pytest.raises(ValidationError) as exc_info:
            _validate_update_fields({invalid_field: None})

        assert invalid_field in exc_info.value.message_dict

    def test_reports_all_invalid_fields_in_sorted_order(self):
        with pytest.raises(ValidationError) as exc_info:
            _validate_update_fields(
                {
                    "unknown_z": None,
                    "unknown_a": None,
                }
            )

        assert list(exc_info.value.message_dict) == [
            "unknown_a",
            "unknown_z",
        ]

    def test_supports_a_custom_allowed_field_collection(self):
        _validate_update_fields(
            {"custom_field": "value"},
            allowed_fields={"custom_field"},
        )

        with pytest.raises(ValidationError):
            _validate_update_fields(
                {"is_active": True},
                allowed_fields={"custom_field"},
            )


class TestCreatePaymentLinkConfiguration:
    def test_creates_configuration_with_model_defaults(self, payment_link):
        configuration = create_payment_link_configuration(
            payment_link=payment_link
        )

        assert isinstance(configuration, PaymentLinkConfiguration)
        assert configuration.pk is not None
        assert configuration.payment_link_id == payment_link.pk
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
        assert configuration.allow_payment_retry is True
        assert configuration.max_payment_attempts is None
        assert configuration.allow_multiple_payment_methods is True
        assert configuration.metadata == {}
        assert configuration.is_active is True

    def test_persists_supplied_configuration_values(self, payment_link):
        configuration = create_payment_link_configuration(
            payment_link=payment_link,
            collect_customer_phone=True,
            require_customer_phone=True,
            allow_guest_checkout=False,
            allow_customer_to_change_amount=True,
            allow_customer_to_change_quantity=True,
            allow_payment_retry=False,
            max_payment_attempts=3,
            allow_multiple_payment_methods=False,
            metadata={"checkout": {"source": "campaign"}},
            is_active=False,
        )

        configuration.refresh_from_db()

        assert configuration.collect_customer_phone is True
        assert configuration.require_customer_phone is True
        assert configuration.allow_guest_checkout is False
        assert configuration.allow_customer_to_change_amount is True
        assert configuration.allow_customer_to_change_quantity is True
        assert configuration.allow_payment_retry is False
        assert configuration.max_payment_attempts == 3
        assert configuration.allow_multiple_payment_methods is False
        assert configuration.metadata == {
            "checkout": {"source": "campaign"}
        }
        assert configuration.is_active is False

    def test_rejects_missing_payment_link(self):
        with pytest.raises(ValidationError) as exc_info:
            create_payment_link_configuration(payment_link=None)

        assert "payment_link" in exc_info.value.message_dict

    def test_rejects_payment_link_without_primary_key(self):
        unsaved_payment_link = SimpleNamespace(pk=None)

        with pytest.raises(ValidationError) as exc_info:
            create_payment_link_configuration(
                payment_link=unsaved_payment_link
            )

        assert "payment_link" in exc_info.value.message_dict

    def test_rejects_duplicate_configuration_for_payment_link(
        self,
        payment_link,
    ):
        existing = create_payment_link_configuration(
            payment_link=payment_link
        )

        with pytest.raises(ValidationError) as exc_info:
            create_payment_link_configuration(
                payment_link=payment_link
            )

        assert "payment_link" in exc_info.value.message_dict
        assert PaymentLinkConfiguration.objects.filter(
            payment_link=payment_link
        ).count() == 1
        assert PaymentLinkConfiguration.objects.get(
            payment_link=payment_link
        ).pk == existing.pk

    def test_rejects_non_configurable_fields(self, payment_link):
        with pytest.raises(ValidationError) as exc_info:
            create_payment_link_configuration(
                payment_link=payment_link,
                created_at=None,
            )

        assert "created_at" in exc_info.value.message_dict
        assert not PaymentLinkConfiguration.objects.filter(
            payment_link=payment_link
        ).exists()

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("require_customer_name", True),
            ("require_customer_email", True),
            ("require_customer_phone", True),
            ("require_customer_address", True),
        ],
    )
    def test_rejects_required_customer_information_when_collection_is_disabled(
        self,
        payment_link,
        field,
        value,
    ):
        collection_field = field.replace("require_", "collect_")

        with pytest.raises(ValidationError) as exc_info:
            create_payment_link_configuration(
                payment_link=payment_link,
                **{
                    collection_field: False,
                    field: value,
                },
            )

        assert field in exc_info.value.message_dict
        assert not PaymentLinkConfiguration.objects.filter(
            payment_link=payment_link
        ).exists()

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
    def test_rejects_enabled_redirect_without_destination(
        self,
        payment_link,
        enabled_field,
        url_field,
    ):
        with pytest.raises(ValidationError) as exc_info:
            create_payment_link_configuration(
                payment_link=payment_link,
                **{enabled_field: True},
            )

        assert url_field in exc_info.value.message_dict

    def test_rejects_required_terms_without_content(self, payment_link):
        with pytest.raises(ValidationError) as exc_info:
            create_payment_link_configuration(
                payment_link=payment_link,
                require_terms_acceptance=True,
            )

        assert "require_terms_acceptance" in exc_info.value.message_dict

    def test_accepts_required_terms_with_url(self, payment_link):
        configuration = create_payment_link_configuration(
            payment_link=payment_link,
            require_terms_acceptance=True,
            terms_and_conditions_url="https://example.com/terms",
        )

        assert configuration.require_terms_acceptance is True

    def test_accepts_required_terms_with_text(self, payment_link):
        configuration = create_payment_link_configuration(
            payment_link=payment_link,
            require_terms_acceptance=True,
            terms_and_conditions_text="Payment terms apply.",
        )

        assert configuration.require_terms_acceptance is True

    def test_rejects_non_dictionary_metadata(self, payment_link):
        with pytest.raises(ValidationError) as exc_info:
            create_payment_link_configuration(
                payment_link=payment_link,
                metadata=["invalid"],
            )

        assert "metadata" in exc_info.value.message_dict

    def test_rejects_zero_maximum_payment_attempts(self, payment_link):
        with pytest.raises(ValidationError) as exc_info:
            create_payment_link_configuration(
                payment_link=payment_link,
                max_payment_attempts=0,
            )

        assert "max_payment_attempts" in exc_info.value.message_dict


class TestUpdatePaymentLinkConfiguration:
    def test_updates_supported_fields(self, configuration):
        updated = update_payment_link_configuration(
            configuration.pk,
            collect_customer_phone=True,
            require_customer_phone=True,
            allow_guest_checkout=False,
            max_payment_attempts=4,
            metadata={"updated": True},
        )

        updated.refresh_from_db()

        assert updated.collect_customer_phone is True
        assert updated.require_customer_phone is True
        assert updated.allow_guest_checkout is False
        assert updated.max_payment_attempts == 4
        assert updated.metadata == {"updated": True}

    def test_returns_existing_configuration_when_no_updates_are_supplied(
        self,
        configuration,
    ):
        updated = update_payment_link_configuration(configuration.pk)

        assert updated.pk == configuration.pk
        assert updated.payment_link_id == configuration.payment_link_id

    def test_does_not_change_database_when_no_updates_are_supplied(
        self,
        configuration,
    ):
        original_metadata = configuration.metadata.copy()

        update_payment_link_configuration(configuration.pk)

        configuration.refresh_from_db()

        assert configuration.metadata == original_metadata

    def test_raises_validation_error_for_missing_configuration(self):
        with pytest.raises(ValidationError) as exc_info:
            update_payment_link_configuration(
                "00000000-0000-0000-0000-000000000000",
                allow_guest_checkout=False,
            )

        assert "configuration" in exc_info.value.message_dict

    def test_rejects_non_configurable_fields(self, configuration):
        with pytest.raises(ValidationError) as exc_info:
            update_payment_link_configuration(
                configuration.pk,
                payment_link_id="not-allowed",
            )

        assert "payment_link_id" in exc_info.value.message_dict

    def test_rejects_invalid_resulting_configuration(self, configuration):
        with pytest.raises(ValidationError) as exc_info:
            update_payment_link_configuration(
                configuration.pk,
                collect_customer_phone=False,
                require_customer_phone=True,
            )

        assert "require_customer_phone" in exc_info.value.message_dict

        configuration.refresh_from_db()

        assert configuration.collect_customer_phone is False
        assert configuration.require_customer_phone is False

    def test_rejects_invalid_redirect_configuration(self, configuration):
        with pytest.raises(ValidationError) as exc_info:
            update_payment_link_configuration(
                configuration.pk,
                redirect_after_success=True,
                success_redirect_url="",
            )

        assert "success_redirect_url" in exc_info.value.message_dict

        configuration.refresh_from_db()

        assert configuration.redirect_after_success is False

    def test_rejects_invalid_terms_configuration(self, configuration):
        with pytest.raises(ValidationError) as exc_info:
            update_payment_link_configuration(
                configuration.pk,
                require_terms_acceptance=True,
                terms_and_conditions_url="",
                terms_and_conditions_text="",
            )

        assert "require_terms_acceptance" in exc_info.value.message_dict

        configuration.refresh_from_db()

        assert configuration.require_terms_acceptance is False

    def test_rejects_non_dictionary_metadata(self, configuration):
        with pytest.raises(ValidationError) as exc_info:
            update_payment_link_configuration(
                configuration.pk,
                metadata="not-a-dictionary",
            )

        assert "metadata" in exc_info.value.message_dict

        configuration.refresh_from_db()

        assert configuration.metadata == {}

    def test_updates_timestamp(self, configuration):
        original_updated_at = configuration.updated_at

        with patch(
            "django.db.models.fields.timezone.now",
            return_value=original_updated_at.replace(year=original_updated_at.year + 1),
        ):
            updated = update_payment_link_configuration(
                configuration.pk,
                success_message="Payment completed.",
            )

        assert updated.updated_at > original_updated_at

    def test_updates_only_requested_configuration_fields(
        self,
        configuration,
    ):
        original_values = {
            "allow_guest_checkout": configuration.allow_guest_checkout,
            "allow_payment_retry": configuration.allow_payment_retry,
            "is_active": configuration.is_active,
        }

        update_payment_link_configuration(
            configuration.pk,
            success_message="Thank you for your payment.",
        )

        configuration.refresh_from_db()

        assert configuration.success_message == (
            "Thank you for your payment."
        )
        assert configuration.allow_guest_checkout == original_values[
            "allow_guest_checkout"
        ]
        assert configuration.allow_payment_retry == original_values[
            "allow_payment_retry"
        ]
        assert configuration.is_active == original_values["is_active"]


class TestUpdatePaymentLinkConfigurationForPaymentLink:
    def test_updates_configuration_for_payment_link(self, configuration):
        updated = update_payment_link_configuration_for_payment_link(
            configuration.payment_link_id,
            allow_guest_checkout=False,
        )

        assert updated.pk == configuration.pk
        assert updated.allow_guest_checkout is False

    def test_raises_error_when_payment_link_has_no_configuration(
        self,
        payment_link,
    ):
        with pytest.raises(ValidationError) as exc_info:
            update_payment_link_configuration_for_payment_link(
                payment_link.pk,
                allow_guest_checkout=False,
            )

        assert "payment_link" in exc_info.value.message_dict

    def test_rejects_invalid_update_for_payment_link(self, configuration):
        with pytest.raises(ValidationError):
            update_payment_link_configuration_for_payment_link(
                configuration.payment_link_id,
                require_customer_phone=True,
                collect_customer_phone=False,
            )

        configuration.refresh_from_db()

        assert configuration.require_customer_phone is False


class TestConfigurationActivation:
    def test_activates_configuration(self, configuration):
        configuration.is_active = False
        configuration.save(update_fields=["is_active"])

        activated = activate_payment_link_configuration(configuration.pk)

        assert activated.is_active is True

        configuration.refresh_from_db()
        assert configuration.is_active is True

    def test_activation_validates_configuration(self, configuration):
        PaymentLinkConfiguration.objects.filter(pk=configuration.pk).update(
            require_customer_phone=True,
            collect_customer_phone=False,
        )

        with pytest.raises(ValidationError) as exc_info:
            activate_payment_link_configuration(configuration.pk)

        assert "require_customer_phone" in exc_info.value.message_dict

        configuration.refresh_from_db()
        assert configuration.is_active is True

    def test_raises_error_when_activating_missing_configuration(self):
        with pytest.raises(ValidationError) as exc_info:
            activate_payment_link_configuration(
                "00000000-0000-0000-0000-000000000000"
            )

        assert "configuration" in exc_info.value.message_dict

    def test_deactivates_configuration(self, configuration):
        deactivated = deactivate_payment_link_configuration(
            configuration.pk
        )

        assert deactivated.is_active is False

        configuration.refresh_from_db()
        assert configuration.is_active is False

    def test_deactivation_preserves_configuration_settings(
        self,
        configuration,
    ):
        configuration.success_message = "Payment received."
        configuration.save(update_fields=["success_message"])

        deactivate_payment_link_configuration(configuration.pk)

        configuration.refresh_from_db()

        assert configuration.is_active is False
        assert configuration.success_message == "Payment received."

    def test_raises_error_when_deactivating_missing_configuration(self):
        with pytest.raises(ValidationError) as exc_info:
            deactivate_payment_link_configuration(
                "00000000-0000-0000-0000-000000000000"
            )

        assert "configuration" in exc_info.value.message_dict

    @pytest.mark.parametrize("is_active", [True, False])
    def test_sets_active_status(self, configuration, is_active):
        updated = set_payment_link_configuration_active_status(
            configuration.pk,
            is_active=is_active,
        )

        assert updated.is_active is is_active

        configuration.refresh_from_db()
        assert configuration.is_active is is_active

    @pytest.mark.parametrize(
        "invalid_value",
        [None, 0, 1, "true", "false", [], {}],
    )
    def test_rejects_non_boolean_active_status(
        self,
        configuration,
        invalid_value,
    ):
        with pytest.raises(ValidationError) as exc_info:
            set_payment_link_configuration_active_status(
                configuration.pk,
                is_active=invalid_value,
            )

        assert "is_active" in exc_info.value.message_dict


class TestDeletePaymentLinkConfiguration:
    def test_deletes_existing_configuration(self, configuration):
        configuration_id = configuration.pk

        result = delete_payment_link_configuration(configuration_id)

        assert result is True
        assert not PaymentLinkConfiguration.objects.filter(
            pk=configuration_id
        ).exists()

    def test_returns_false_for_missing_configuration(self):
        result = delete_payment_link_configuration(
            "00000000-0000-0000-0000-000000000000"
        )

        assert result is False

    def test_does_not_delete_associated_payment_link(self, configuration):
        payment_link = configuration.payment_link

        delete_payment_link_configuration(configuration.pk)

        assert payment_link.__class__.objects.filter(
            pk=payment_link.pk
        ).exists()


class TestConfigurationRetrieval:
    def test_gets_configuration_by_id(self, configuration):
        result = get_payment_link_configuration(configuration.pk)

        assert result is not None
        assert result.pk == configuration.pk

    def test_returns_none_for_missing_configuration_id(self):
        assert get_payment_link_configuration(
            "00000000-0000-0000-0000-000000000000"
        ) is None

    def test_returns_none_for_empty_configuration_id(self):
        assert get_payment_link_configuration(None) is None
        assert get_payment_link_configuration("") is None
        assert get_payment_link_configuration(0) is None

    def test_gets_configuration_for_payment_link(self, configuration):
        result = get_configuration_for_payment_link(
            configuration.payment_link_id
        )

        assert result is not None
        assert result.pk == configuration.pk

    def test_returns_none_when_payment_link_has_no_configuration(
        self,
        payment_link,
    ):
        assert get_configuration_for_payment_link(payment_link.pk) is None

    def test_returns_active_configuration_when_active_only_is_true(
        self,
        configuration,
    ):
        result = get_configuration_for_payment_link(
            configuration.payment_link_id,
            active_only=True,
        )

        assert result is not None
        assert result.pk == configuration.pk

    def test_returns_none_for_inactive_configuration_when_active_only(
        self,
        configuration,
    ):
        deactivate_payment_link_configuration(configuration.pk)

        result = get_configuration_for_payment_link(
            configuration.payment_link_id,
            active_only=True,
        )

        assert result is None

    def test_returns_inactive_configuration_when_active_only_is_false(
        self,
        configuration,
    ):
        deactivate_payment_link_configuration(configuration.pk)

        result = get_configuration_for_payment_link(
            configuration.payment_link_id,
            active_only=False,
        )

        assert result is not None
        assert result.pk == configuration.pk


class TestListConfigurations:
    def test_returns_all_configurations(self):
        configurations = [
            create_configuration(),
            create_configuration(),
            create_configuration(),
        ]

        results = list(list_configurations())

        assert len(results) == 3
        assert {item.pk for item in results} == {
            item.pk for item in configurations
        }

    @pytest.mark.parametrize("is_active", [True, False])
    def test_filters_by_active_status(self, is_active):
        matching = create_configuration(is_active=is_active)
        create_configuration(is_active=not is_active)

        results = list(
            list_configurations(is_active=is_active)
        )

        assert [item.pk for item in results] == [matching.pk]

    def test_filters_by_payment_link_id(self):
        matching = create_configuration()
        create_configuration()

        results = list(
            list_configurations(
                payment_link_id=matching.payment_link_id
            )
        )

        assert [item.pk for item in results] == [matching.pk]

    def test_filters_by_organization_id(self):
        matching = create_configuration()
        create_configuration()

        results = list(
            list_configurations(
                organization_id=matching.payment_link.organization_id
            )
        )

        assert matching.pk in {item.pk for item in results}
        assert all(
            item.payment_link.organization_id
            == matching.payment_link.organization_id
            for item in results
        )

    def test_filters_by_context_id(self):
        matching = create_configuration()
        create_configuration()

        results = list(
            list_configurations(
                context_id=matching.payment_link.context_id
            )
        )

        assert matching.pk in {item.pk for item in results}
        assert all(
            item.payment_link.context_id
            == matching.payment_link.context_id
            for item in results
        )

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("collect_customer_name", False),
            ("collect_customer_email", False),
            ("collect_customer_phone", True),
            ("collect_customer_address", True),
            ("allow_guest_checkout", False),
            ("allow_payment_retry", False),
            ("require_terms_acceptance", True),
        ],
    )
    def test_filters_by_configuration_boolean_fields(self, field, value):
        configuration_data = {field: value}

        if field == "require_terms_acceptance":
            configuration_data["terms_and_conditions_text"] = (
                "Terms and conditions."
            )

        matching = create_configuration(**configuration_data)
        create_configuration(**{field: not value})

        results = list(
            list_configurations(**{field: value})
        )

        assert [item.pk for item in results] == [matching.pk]

    @pytest.mark.parametrize(
        ("redirect_field", "url_field"),
        [
            ("redirect_after_success", "success_redirect_url"),
            ("redirect_after_failure", "failure_redirect_url"),
            (
                "redirect_after_cancellation",
                "cancellation_redirect_url",
            ),
        ],
    )
    def test_filters_configurations_with_redirects(
        self,
        redirect_field,
        url_field,
    ):
        matching = create_configuration(
            **{
                redirect_field: True,
                url_field: "https://example.com/redirect",
            }
        )
        create_configuration()

        results = list(
            list_configurations(has_redirect_configuration=True)
        )

        assert matching.pk in {item.pk for item in results}
        assert len(results) == 1

    def test_filters_configurations_without_redirects(self):
        matching = create_configuration()
        create_configuration(
            redirect_after_success=True,
            success_redirect_url="https://example.com/success",
        )

        results = list(
            list_configurations(has_redirect_configuration=False)
        )

        assert [item.pk for item in results] == [matching.pk]

    def test_returns_distinct_results_when_multiple_redirects_are_enabled(
        self,
    ):
        matching = create_configuration(
            redirect_after_success=True,
            success_redirect_url="https://example.com/success",
            redirect_after_failure=True,
            failure_redirect_url="https://example.com/failure",
            redirect_after_cancellation=True,
            cancellation_redirect_url="https://example.com/cancel",
        )

        results = list(
            list_configurations(has_redirect_configuration=True)
        )

        assert [item.pk for item in results] == [matching.pk]

    def test_combines_multiple_filters(self):
        matching = create_configuration(
            is_active=True,
            collect_customer_phone=True,
            allow_guest_checkout=False,
        )
        create_configuration(
            is_active=True,
            collect_customer_phone=False,
            allow_guest_checkout=False,
        )
        create_configuration(
            is_active=False,
            collect_customer_phone=True,
            allow_guest_checkout=False,
        )

        results = list(
            list_configurations(
                is_active=True,
                collect_customer_phone=True,
                allow_guest_checkout=False,
            )
        )

        assert [item.pk for item in results] == [matching.pk]


class TestSpecializedConfigurationLists:
    def test_lists_active_configurations(self):
        active = create_configuration(is_active=True)
        create_configuration(is_active=False)

        results = list(list_configurations(is_active=True))

        assert [item.pk for item in results] == [active.pk]

    def test_lists_configurations_requiring_customer_information(self):
        matching = create_configuration(
            collect_customer_phone=True,
            require_customer_phone=True,
        )
        non_matching = create_configuration(
            require_customer_email=False,
            collect_customer_phone=False,
            require_customer_phone=False,
        )

        from core.finance.payment_links.selectors.core.payment_link_configuration_selector import (
            list_payment_link_configurations_requiring_customer_information,
        )

        results = list(
            list_payment_link_configurations_requiring_customer_information()
        )

        assert matching.pk in {item.pk for item in results}
        assert non_matching.pk not in {item.pk for item in results}

    def test_customer_information_list_includes_each_supported_requirement(
        self,
    ):
        configurations = [
            create_configuration(
                collect_customer_name=True,
                require_customer_name=True,
                require_customer_email=False,
            ),
            create_configuration(
                collect_customer_email=True,
                require_customer_email=True,
            ),
            create_configuration(
                collect_customer_phone=True,
                require_customer_phone=True,
            ),
            create_configuration(
                collect_customer_address=True,
                require_customer_address=True,
            ),
        ]

        from core.finance.payment_links.selectors.core.payment_link_configuration_selector import (
            list_payment_link_configurations_requiring_customer_information,
        )

        results = list(
            list_payment_link_configurations_requiring_customer_information()
        )

        result_ids = {item.pk for item in results}

        assert all(item.pk in result_ids for item in configurations)

    def test_lists_configurations_with_redirects(self):
        matching = create_configuration(
            redirect_after_failure=True,
            failure_redirect_url="https://example.com/failure",
        )
        create_configuration()

        from core.finance.payment_links.selectors.core.payment_link_configuration_selector import (
            list_payment_link_configurations_with_redirects,
        )

        results = list(
            list_payment_link_configurations_with_redirects()
        )

        assert [item.pk for item in results] == [matching.pk]

    def test_lists_configurations_allowing_guest_checkout(self):
        matching = create_configuration(allow_guest_checkout=True)
        create_configuration(allow_guest_checkout=False)

        from core.finance.payment_links.selectors.core.payment_link_configuration_selector import (
            list_payment_link_configurations_allowing_guest_checkout,
        )

        results = list(
            list_payment_link_configurations_allowing_guest_checkout()
        )

        assert [item.pk for item in results] == [matching.pk]

    def test_lists_configurations_requiring_terms_acceptance(self):
        matching = create_configuration(
            require_terms_acceptance=True,
            terms_and_conditions_text="Terms apply.",
        )
        create_configuration(require_terms_acceptance=False)

        from core.finance.payment_links.selectors.core.payment_link_configuration_selector import (
            list_payment_link_configurations_requiring_terms_acceptance,
        )

        results = list(
            list_payment_link_configurations_requiring_terms_acceptance()
        )

        assert [item.pk for item in results] == [matching.pk]

    def test_specialized_lists_apply_organization_scope(self):
        matching = create_configuration()
        other = create_configuration()

        from core.finance.payment_links.selectors.core.payment_link_configuration_selector import (
            list_payment_link_configurations_allowing_guest_checkout,
        )

        results = list(
            list_payment_link_configurations_allowing_guest_checkout(
                organization_id=matching.payment_link.organization_id
            )
        )

        assert matching.pk in {item.pk for item in results}
        assert other.pk not in {item.pk for item in results}

    def test_specialized_lists_apply_context_scope(self):
        matching = create_configuration()
        other = create_configuration()

        from core.finance.payment_links.selectors.core.payment_link_configuration_selector import (
            list_payment_link_configurations_with_redirects,
        )

        results = list(
            list_payment_link_configurations_with_redirects(
                context_id=matching.payment_link.context_id
            )
        )

        assert all(
            item.payment_link.context_id == matching.payment_link.context_id
            for item in results
        )
        assert other.pk not in {item.pk for item in results}


class TestConfigurationExistenceAndCount:
    def test_count_returns_total_number_of_configurations(self):
        create_configuration()
        create_configuration()
        create_configuration()

        assert count_payment_link_configurations() == 3

    def test_count_filters_by_active_status(self):
        create_configuration(is_active=True)
        create_configuration(is_active=True)
        create_configuration(is_active=False)

        assert count_payment_link_configurations(is_active=True) == 2
        assert count_payment_link_configurations(is_active=False) == 1

    def test_count_filters_by_organization(self):
        matching = create_configuration()
        create_configuration()

        result = count_payment_link_configurations(
            organization_id=matching.payment_link.organization_id
        )

        assert result >= 1

    def test_count_filters_by_context(self):
        matching = create_configuration()

        result = count_payment_link_configurations(
            context_id=matching.payment_link.context_id
        )

        assert result >= 1

    def test_count_returns_zero_when_no_configurations_match(self):
        assert count_payment_link_configurations(is_active=False) == 0


class TestCheckoutRedirectResolution:
    @pytest.mark.parametrize(
        ("outcome", "enabled_field", "url_field", "url"),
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
                "https://example.com/cancellation",
            ),
        ],
    )
    def test_returns_configured_redirect_url(
        self,
        configuration,
        outcome,
        enabled_field,
        url_field,
        url,
    ):
        setattr(configuration, enabled_field, True)
        setattr(configuration, url_field, url)
        configuration.save(
            update_fields=[enabled_field, url_field]
        )

        result = get_checkout_redirect_url(
            configuration.pk,
            outcome,
        )

        assert result == url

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
    def test_returns_none_when_redirect_is_disabled(
        self,
        configuration,
        outcome,
        enabled_field,
        url_field,
    ):
        setattr(configuration, enabled_field, False)
        setattr(
            configuration,
            url_field,
            "https://example.com/redirect",
        )
        configuration.save(
            update_fields=[enabled_field, url_field]
        )

        assert get_checkout_redirect_url(
            configuration.pk,
            outcome,
        ) is None

    def test_returns_none_when_configuration_does_not_exist(self):
        assert get_checkout_redirect_url(
            "00000000-0000-0000-0000-000000000000",
            "success",
        ) is None

    @pytest.mark.parametrize(
        "outcome",
        ["unknown", "", "SUCCESS", "cancelled"],
    )
    def test_rejects_unsupported_outcome(self, configuration, outcome):
        with pytest.raises(ValueError):
            get_checkout_redirect_url(
                configuration.pk,
                outcome,
            )


class TestConfigurePaymentLink:
    def test_creates_configuration_when_one_does_not_exist(
        self,
        payment_link,
    ):
        configuration = configure_payment_link(
            payment_link=payment_link,
            configuration_data={
                "allow_guest_checkout": False,
                "success_message": "Payment successful.",
            },
        )

        assert configuration.pk is not None
        assert configuration.payment_link_id == payment_link.pk
        assert configuration.allow_guest_checkout is False
        assert configuration.success_message == "Payment successful."
        assert PaymentLinkConfiguration.objects.filter(
            payment_link=payment_link
        ).count() == 1

    def test_updates_existing_configuration_instead_of_creating_another(
        self,
        configuration,
    ):
        updated = configure_payment_link(
            payment_link=configuration.payment_link,
            configuration_data={
                "allow_guest_checkout": False,
                "success_message": "Thank you.",
            },
        )

        assert updated.pk == configuration.pk
        assert updated.allow_guest_checkout is False
        assert updated.success_message == "Thank you."
        assert PaymentLinkConfiguration.objects.filter(
            payment_link=configuration.payment_link
        ).count() == 1

    def test_is_idempotent_when_called_repeatedly(self, payment_link):
        first = configure_payment_link(
            payment_link=payment_link,
            configuration_data={"success_message": "First message."},
        )
        second = configure_payment_link(
            payment_link=payment_link,
            configuration_data={"success_message": "First message."},
        )

        assert first.pk == second.pk
        assert PaymentLinkConfiguration.objects.filter(
            payment_link=payment_link
        ).count() == 1

    def test_rejects_missing_payment_link(self):
        with pytest.raises(ValidationError) as exc_info:
            configure_payment_link(
                payment_link=None,
                configuration_data={},
            )

        assert "payment_link" in exc_info.value.message_dict

    def test_rejects_payment_link_without_primary_key(self):
        with pytest.raises(ValidationError) as exc_info:
            configure_payment_link(
                payment_link=SimpleNamespace(pk=None),
                configuration_data={},
            )

        assert "payment_link" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "invalid_data",
        [None, [], (), "invalid", 123],
    )
    def test_rejects_non_dictionary_configuration_data(
        self,
        payment_link,
        invalid_data,
    ):
        with pytest.raises(ValidationError) as exc_info:
            configure_payment_link(
                payment_link=payment_link,
                configuration_data=invalid_data,
            )

        assert "configuration_data" in exc_info.value.message_dict

    def test_rejects_non_configurable_fields(self, payment_link):
        with pytest.raises(ValidationError) as exc_info:
            configure_payment_link(
                payment_link=payment_link,
                configuration_data={"payment_link_id": "invalid"},
            )

        assert "payment_link_id" in exc_info.value.message_dict

    def test_rejects_invalid_configuration_when_creating(self, payment_link):
        with pytest.raises(ValidationError):
            configure_payment_link(
                payment_link=payment_link,
                configuration_data={
                    "require_customer_phone": True,
                    "collect_customer_phone": False,
                },
            )

        assert not PaymentLinkConfiguration.objects.filter(
            payment_link=payment_link
        ).exists()

    def test_rejects_invalid_configuration_when_updating(
        self,
        configuration,
    ):
        with pytest.raises(ValidationError):
            configure_payment_link(
                payment_link=configuration.payment_link,
                configuration_data={
                    "require_customer_phone": True,
                    "collect_customer_phone": False,
                },
            )

        configuration.refresh_from_db()

        assert configuration.require_customer_phone is False
        assert configuration.collect_customer_phone is False

    def test_empty_configuration_data_returns_existing_configuration(
        self,
        configuration,
    ):
        result = configure_payment_link(
            payment_link=configuration.payment_link,
            configuration_data={},
        )

        assert result.pk == configuration.pk

    def test_empty_configuration_data_creates_default_configuration(
        self,
        payment_link,
    ):
        result = configure_payment_link(
            payment_link=payment_link,
            configuration_data={},
        )

        assert result.pk is not None
        assert result.allow_guest_checkout is True
        assert result.is_active is True