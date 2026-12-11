from datetime import date

import pytest
from django.core.exceptions import ValidationError
from django.db.models import QuerySet

from core.finance.payment_methods.models.card_payment_methods.card_payment_method import (
    CardPaymentMethod,
)
from core.finance.payment_methods.services.card_payment_methods.card_payment_method_service import (
    CardPaymentMethodService,
)
from core.finance.payment_methods.tests.factories.card_payment_method_factory import (
    CardPaymentMethodFactory,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def card_payment_method():
    return CardPaymentMethodFactory()


@pytest.fixture
def second_card_payment_method():
    return CardPaymentMethodFactory()


@pytest.fixture
def service():
    return CardPaymentMethodService


class TestCardPaymentMethodCreation:
    def test_create_card_payment_method_creates_record(
        self,
        card_payment_method,
        service,
    ):
        payment_method = CardPaymentMethodFactory.build().payment_method
        card_network = card_payment_method.card_network

        result = service.create_card_payment_method(
            payment_method=payment_method,
            card_network=card_network,
            cardholder_name="Test Cardholder",
            last_four="1234",
        )

        assert isinstance(result, CardPaymentMethod)
        assert result.payment_method == payment_method
        assert result.card_network == card_network
        assert result.cardholder_name == "Test Cardholder"
        assert result.last_four == "1234"

    @pytest.mark.parametrize(
        ("payment_method", "card_network", "expected_field"),
        [
            (None, "network", "payment_method"),
            ("payment_method", None, "card_network"),
        ],
    )
    def test_create_requires_payment_method_and_network(
        self,
        payment_method,
        card_network,
        expected_field,
        service,
        card_payment_method,
    ):
        if payment_method == "payment_method":
            payment_method = card_payment_method.payment_method
        if card_network == "network":
            card_network = card_payment_method.card_network

        with pytest.raises(ValidationError) as exc_info:
            service.create_card_payment_method(
                payment_method=payment_method,
                card_network=card_network,
            )

        assert expected_field in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "reserved_field",
        [
            "id",
            "pk",
            "payment_method",
            "payment_method_id",
            "card_network",
            "card_network_id",
        ],
    )
    def test_create_rejects_reserved_fields(
        self,
        reserved_field,
        card_payment_method,
        service,
    ):
        value = card_payment_method.pk

        with pytest.raises(ValidationError) as exc_info:
            service.create_card_payment_method(
                payment_method=card_payment_method.payment_method,
                card_network=card_payment_method.card_network,
                **{reserved_field: value},
            )

        assert reserved_field in exc_info.value.message_dict

    def test_create_rejects_duplicate_payment_method(
        self,
        card_payment_method,
        service,
    ):
        with pytest.raises(ValidationError) as exc_info:
            service.create_card_payment_method(
                payment_method=card_payment_method.payment_method,
                card_network=card_payment_method.card_network,
            )

        assert "payment_method" in exc_info.value.message_dict

    def test_create_runs_model_validation(
        self,
        card_payment_method,
        service,
    ):
        payment_method = CardPaymentMethodFactory.build().payment_method

        with pytest.raises(ValidationError) as exc_info:
            service.create_card_payment_method(
                payment_method=payment_method,
                card_network=card_payment_method.card_network,
                last_four="12",
            )

        assert "last_four" in exc_info.value.message_dict


class TestCardPaymentMethodUpdates:
    def test_update_changes_supplied_fields(
        self,
        card_payment_method,
        service,
    ):
        result = service.update_card_payment_method(
            card_payment_method.pk,
            cardholder_name="Updated Cardholder",
            last_four="9876",
            issuing_country_code="ng",
        )

        card_payment_method.refresh_from_db()

        assert result.pk == card_payment_method.pk
        assert card_payment_method.cardholder_name == "Updated Cardholder"
        assert card_payment_method.last_four == "9876"
        assert card_payment_method.issuing_country_code == "NG"

    def test_update_returns_existing_record_when_no_updates_are_supplied(
        self,
        card_payment_method,
        service,
    ):
        result = service.update_card_payment_method(card_payment_method.pk)

        assert result.pk == card_payment_method.pk

    def test_update_rejects_unknown_record(self, service):
        with pytest.raises(ValidationError) as exc_info:
            service.update_card_payment_method(
                "00000000-0000-0000-0000-000000000000",
                cardholder_name="Unknown",
            )

        assert "card_payment_method_id" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "forbidden_field",
        [
            "id",
            "pk",
            "payment_method",
            "payment_method_id",
            "created_at",
            "updated_at",
        ],
    )
    def test_update_rejects_forbidden_fields(
        self,
        card_payment_method,
        forbidden_field,
        service,
    ):
        with pytest.raises(ValidationError) as exc_info:
            service.update_card_payment_method(
                card_payment_method.pk,
                **{forbidden_field: "invalid"},
            )

        assert forbidden_field in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "invalid_field",
        [
            "unknown_attribute",
            "_state",
            "_private_attribute",
        ],
    )
    def test_update_rejects_invalid_fields(
        self,
        card_payment_method,
        invalid_field,
        service,
    ):
        with pytest.raises(ValidationError) as exc_info:
            service.update_card_payment_method(
                card_payment_method.pk,
                **{invalid_field: "invalid"},
            )

        assert invalid_field in exc_info.value.message_dict

    def test_update_rejects_invalid_model_data(
        self,
        card_payment_method,
        service,
    ):
        with pytest.raises(ValidationError) as exc_info:
            service.update_card_payment_method(
                card_payment_method.pk,
                last_four="invalid",
            )

        assert "last_four" in exc_info.value.message_dict

        card_payment_method.refresh_from_db()
        assert card_payment_method.last_four != "invalid"

    def test_update_can_change_card_network(
        self,
        card_payment_method,
        second_card_payment_method,
        service,
    ):
        result = service.update_card_payment_method(
            card_payment_method.pk,
            card_network=second_card_payment_method.card_network,
        )

        card_payment_method.refresh_from_db()

        assert result.card_network_id == (
            second_card_payment_method.card_network_id
        )
        assert card_payment_method.card_network_id == (
            second_card_payment_method.card_network_id
        )

    def test_update_fields_accepts_dictionary(
        self,
        card_payment_method,
        service,
    ):
        result = service.update_card_payment_method_fields(
            card_payment_method.pk,
            {
                "cardholder_name": "Dictionary Update",
                "last_four": "4567",
            },
        )

        card_payment_method.refresh_from_db()

        assert result.pk == card_payment_method.pk
        assert card_payment_method.cardholder_name == "Dictionary Update"
        assert card_payment_method.last_four == "4567"

    @pytest.mark.parametrize(
        "updates",
        [
            None,
            [],
            (),
            "invalid",
        ],
    )
    def test_update_fields_requires_dictionary(
        self,
        card_payment_method,
        updates,
        service,
    ):
        with pytest.raises(ValidationError) as exc_info:
            service.update_card_payment_method_fields(
                card_payment_method.pk,
                updates,
            )

        assert "updates" in exc_info.value.message_dict

    def test_update_fields_rejects_invalid_update(
        self,
        card_payment_method,
        service,
    ):
        with pytest.raises(ValidationError):
            service.update_card_payment_method_fields(
                card_payment_method.pk,
                {"unknown_attribute": "value"},
            )


class TestCardPaymentMethodGetOrCreate:
    def test_get_or_create_creates_record(
        self,
        card_payment_method,
        service,
    ):
        payment_method = CardPaymentMethodFactory.build().payment_method

        result, created = service.get_or_create_card_payment_method(
            payment_method=payment_method,
            card_network=card_payment_method.card_network,
            defaults={
                "cardholder_name": "New Cardholder",
                "last_four": "1111",
            },
        )

        assert created is True
        assert result.payment_method == payment_method
        assert result.card_network == card_payment_method.card_network
        assert result.cardholder_name == "New Cardholder"
        assert result.last_four == "1111"

    def test_get_or_create_returns_existing_record(
        self,
        card_payment_method,
        service,
    ):
        result, created = service.get_or_create_card_payment_method(
            payment_method=card_payment_method.payment_method,
            card_network=card_payment_method.card_network,
            defaults={"cardholder_name": "Ignored"},
        )

        assert created is False
        assert result.pk == card_payment_method.pk
        assert result.cardholder_name == card_payment_method.cardholder_name

    def test_get_or_create_requires_payment_method(
        self,
        card_payment_method,
        service,
    ):
        with pytest.raises(ValidationError) as exc_info:
            service.get_or_create_card_payment_method(
                payment_method=None,
                card_network=card_payment_method.card_network,
            )

        assert "payment_method" in exc_info.value.message_dict

    def test_get_or_create_requires_network(
        self,
        card_payment_method,
        service,
    ):
        payment_method = CardPaymentMethodFactory.build().payment_method

        with pytest.raises(ValidationError) as exc_info:
            service.get_or_create_card_payment_method(
                payment_method=payment_method,
                card_network=None,
            )

        assert "card_network" in exc_info.value.message_dict

    @pytest.mark.parametrize("defaults", [None, [], (), "invalid"])
    def test_get_or_create_validates_defaults_type(
        self,
        card_payment_method,
        defaults,
        service,
    ):
        if defaults is None:
            return

        payment_method = CardPaymentMethodFactory.build().payment_method

        with pytest.raises(ValidationError) as exc_info:
            service.get_or_create_card_payment_method(
                payment_method=payment_method,
                card_network=card_payment_method.card_network,
                defaults=defaults,
            )

        assert "defaults" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "reserved_field",
        [
            "id",
            "pk",
            "payment_method",
            "payment_method_id",
            "card_network",
            "card_network_id",
        ],
    )
    def test_get_or_create_rejects_reserved_defaults(
        self,
        card_payment_method,
        reserved_field,
        service,
    ):
        payment_method = CardPaymentMethodFactory.build().payment_method

        with pytest.raises(ValidationError) as exc_info:
            service.get_or_create_card_payment_method(
                payment_method=payment_method,
                card_network=card_payment_method.card_network,
                defaults={reserved_field: card_payment_method.pk},
            )

        assert reserved_field in exc_info.value.message_dict


class TestCardPaymentMethodUpdateOrCreate:
    def test_update_or_create_creates_record(
        self,
        card_payment_method,
        service,
    ):
        payment_method = CardPaymentMethodFactory.build().payment_method

        result, created = service.update_or_create_card_payment_method(
            payment_method=payment_method,
            card_network=card_payment_method.card_network,
            defaults={
                "cardholder_name": "Created Through Update Or Create",
                "last_four": "2222",
            },
        )

        assert created is True
        assert result.payment_method == payment_method
        assert result.card_network == card_payment_method.card_network
        assert result.cardholder_name == "Created Through Update Or Create"
        assert result.last_four == "2222"

    def test_update_or_create_updates_existing_record(
        self,
        card_payment_method,
        second_card_payment_method,
        service,
    ):
        result, created = service.update_or_create_card_payment_method(
            payment_method=card_payment_method.payment_method,
            card_network=second_card_payment_method.card_network,
            defaults={
                "cardholder_name": "Updated Through Update Or Create",
                "last_four": "3333",
            },
        )

        card_payment_method.refresh_from_db()

        assert created is False
        assert result.pk == card_payment_method.pk
        assert card_payment_method.card_network_id == (
            second_card_payment_method.card_network_id
        )
        assert card_payment_method.cardholder_name == (
            "Updated Through Update Or Create"
        )
        assert card_payment_method.last_four == "3333"

    def test_update_or_create_requires_payment_method(
        self,
        card_payment_method,
        service,
    ):
        with pytest.raises(ValidationError) as exc_info:
            service.update_or_create_card_payment_method(
                payment_method=None,
                card_network=card_payment_method.card_network,
            )

        assert "payment_method" in exc_info.value.message_dict

    def test_update_or_create_requires_network(
        self,
        card_payment_method,
        service,
    ):
        payment_method = CardPaymentMethodFactory.build().payment_method

        with pytest.raises(ValidationError) as exc_info:
            service.update_or_create_card_payment_method(
                payment_method=payment_method,
                card_network=None,
            )

        assert "card_network" in exc_info.value.message_dict

    def test_update_or_create_validates_defaults_type(
        self,
        card_payment_method,
        service,
    ):
        payment_method = CardPaymentMethodFactory.build().payment_method

        with pytest.raises(ValidationError) as exc_info:
            service.update_or_create_card_payment_method(
                payment_method=payment_method,
                card_network=card_payment_method.card_network,
                defaults="invalid",
            )

        assert "defaults" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "reserved_field",
        [
            "id",
            "pk",
            "payment_method",
            "payment_method_id",
            "card_network",
            "card_network_id",
        ],
    )
    def test_update_or_create_rejects_reserved_defaults(
        self,
        card_payment_method,
        reserved_field,
        service,
    ):
        payment_method = CardPaymentMethodFactory.build().payment_method

        with pytest.raises(ValidationError) as exc_info:
            service.update_or_create_card_payment_method(
                payment_method=payment_method,
                card_network=card_payment_method.card_network,
                defaults={reserved_field: card_payment_method.pk},
            )

        assert reserved_field in exc_info.value.message_dict


class TestCardPaymentMethodDeletion:
    def test_delete_removes_existing_record(
        self,
        card_payment_method,
        service,
    ):
        payment_method = card_payment_method.payment_method
        card_payment_method_id = card_payment_method.pk

        result = service.delete_card_payment_method(card_payment_method_id)

        assert result is True
        assert not CardPaymentMethod.objects.filter(
            pk=card_payment_method_id
        ).exists()
        assert payment_method.__class__.objects.filter(
            pk=payment_method.pk
        ).exists()

    def test_delete_returns_false_for_missing_record(self, service):
        result = service.delete_card_payment_method(
            "00000000-0000-0000-0000-000000000000"
        )

        assert result is False

    def test_delete_for_payment_method_removes_card_record(
        self,
        card_payment_method,
        service,
    ):
        payment_method_id = card_payment_method.payment_method_id

        result = service.delete_card_payment_method_for_payment_method(
            payment_method_id
        )

        assert result is True
        assert not CardPaymentMethod.objects.filter(
            payment_method_id=payment_method_id
        ).exists()

    def test_delete_for_payment_method_returns_false_when_missing(
        self,
        service,
        card_payment_method,
    ):
        payment_method = CardPaymentMethodFactory.build().payment_method

        result = service.delete_card_payment_method_for_payment_method(
            payment_method.pk
        )

        assert result is False


class TestCardPaymentMethodRetrieval:
    def test_get_queryset_returns_optimized_queryset(self, service):
        queryset = service.get_card_payment_method_queryset()

        assert isinstance(queryset, QuerySet)
        assert queryset.model is CardPaymentMethod

    def test_get_card_payment_method_returns_matching_record(
        self,
        card_payment_method,
        service,
    ):
        result = service.get_card_payment_method(card_payment_method.pk)

        assert result.pk == card_payment_method.pk

    def test_get_card_payment_method_returns_none_for_missing_record(
        self,
        service,
    ):
        result = service.get_card_payment_method(
            "00000000-0000-0000-0000-000000000000"
        )

        assert result is None

    def test_get_by_payment_method_id_returns_matching_record(
        self,
        card_payment_method,
        service,
    ):
        result = service.get_card_payment_method_by_payment_method_id(
            card_payment_method.payment_method_id
        )

        assert result.pk == card_payment_method.pk

    def test_get_by_payment_method_id_returns_none_for_missing_record(
        self,
        service,
    ):
        result = service.get_card_payment_method_by_payment_method_id(
            "00000000-0000-0000-0000-000000000000"
        )

        assert result is None

    def test_get_by_card_token_returns_matching_record(
        self,
        card_payment_method,
        service,
    ):
        card_payment_method.card_token = "provider-token-123"
        card_payment_method.is_tokenized = True
        card_payment_method.save()

        result = service.get_card_payment_method_by_card_token(
            "provider-token-123"
        )

        assert result.pk == card_payment_method.pk

    def test_get_by_card_token_returns_none_for_unknown_token(self, service):
        assert (
            service.get_card_payment_method_by_card_token("unknown-token")
            is None
        )

    @pytest.mark.parametrize("card_token", [None, 123, [], {}])
    def test_get_by_card_token_requires_string(self, card_token, service):
        with pytest.raises(ValidationError) as exc_info:
            service.get_card_payment_method_by_card_token(card_token)

        assert "card_token" in exc_info.value.message_dict

    def test_get_by_provider_reference_returns_matching_record(
        self,
        card_payment_method,
        service,
    ):
        card_payment_method.provider_payment_method_reference = (
            "provider-method-123"
        )
        card_payment_method.save()

        result = service.get_card_payment_method_by_provider_reference(
            "provider-method-123"
        )

        assert result.pk == card_payment_method.pk

    def test_get_by_provider_reference_returns_none_for_unknown_reference(
        self,
        service,
    ):
        assert (
            service.get_card_payment_method_by_provider_reference(
                "unknown-reference"
            )
            is None
        )

    @pytest.mark.parametrize(
        "reference",
        [None, 123, [], {}],
    )
    def test_get_by_provider_reference_requires_string(
        self,
        reference,
        service,
    ):
        with pytest.raises(ValidationError) as exc_info:
            service.get_card_payment_method_by_provider_reference(reference)

        assert (
            "provider_payment_method_reference"
            in exc_info.value.message_dict
        )

    def test_get_by_payment_method_ids_returns_matching_records(
        self,
        card_payment_method,
        second_card_payment_method,
        service,
    ):
        results = service.get_card_payment_methods_by_payment_method_ids(
            [
                card_payment_method.payment_method_id,
                second_card_payment_method.payment_method_id,
            ]
        )

        assert set(results.values_list("pk", flat=True)) == {
            card_payment_method.pk,
            second_card_payment_method.pk,
        }

    def test_get_by_payment_method_ids_returns_empty_queryset(self, service):
        results = service.get_card_payment_methods_by_payment_method_ids([])

        assert isinstance(results, QuerySet)
        assert not results.exists()

    def test_get_by_network_returns_matching_records(
        self,
        card_payment_method,
        service,
    ):
        results = service.get_card_payment_methods_by_network(
            card_payment_method.card_network_id
        )

        assert card_payment_method.pk in results.values_list(
            "pk",
            flat=True,
        )

    def test_get_by_issuer_returns_empty_for_none(self, service):
        results = service.get_card_payment_methods_by_issuer(None)

        assert not results.exists()

    def test_get_by_card_type_returns_matching_records(
        self,
        card_payment_method,
        service,
    ):
        card_payment_method.card_type = CardPaymentMethod.CardType.CREDIT
        card_payment_method.save()

        results = service.get_card_payment_methods_by_card_type(
            CardPaymentMethod.CardType.CREDIT
        )

        assert card_payment_method.pk in results.values_list(
            "pk",
            flat=True,
        )

    def test_get_by_funding_type_returns_matching_records(
        self,
        card_payment_method,
        service,
    ):
        card_payment_method.funding_type = (
            CardPaymentMethod.FundingType.DEBIT
        )
        card_payment_method.save()

        results = service.get_card_payment_methods_by_funding_type(
            CardPaymentMethod.FundingType.DEBIT
        )

        assert card_payment_method.pk in results.values_list(
            "pk",
            flat=True,
        )

    def test_get_by_country_normalizes_country_code(
        self,
        card_payment_method,
        service,
    ):
        card_payment_method.issuing_country_code = "NG"
        card_payment_method.save()

        results = service.get_card_payment_methods_by_country(" ng ")

        assert card_payment_method.pk in results.values_list(
            "pk",
            flat=True,
        )

    @pytest.mark.parametrize("country_code", [None, 123, [], {}])
    def test_get_by_country_requires_string(
        self,
        country_code,
        service,
    ):
        with pytest.raises(ValidationError) as exc_info:
            service.get_card_payment_methods_by_country(country_code)

        assert "country_code" in exc_info.value.message_dict


class TestCardPaymentMethodCharacteristics:
    @pytest.mark.parametrize(
        ("field", "value", "service_method"),
        [
            ("is_tokenized", True, "get_tokenized_card_payment_methods"),
            (
                "is_tokenized",
                False,
                "get_non_tokenized_card_payment_methods",
            ),
            ("is_virtual", True, "get_virtual_card_payment_methods"),
            ("is_virtual", False, "get_physical_card_payment_methods"),
            ("is_commercial", True, "get_commercial_card_payment_methods"),
            ("is_contactless", True, "get_contactless_card_payment_methods"),
            (
                "is_network_tokenized",
                True,
                "get_network_tokenized_card_payment_methods",
            ),
        ],
    )
    def test_characteristic_selectors(
        self,
        card_payment_method,
        field,
        value,
        service_method,
        service,
    ):
        if field == "is_tokenized":
            card_payment_method.card_token = (
                "provider-token-characteristic-test"
                if value
                else ""
            )

        setattr(card_payment_method, field, value)
        card_payment_method.save()

        results = getattr(service, service_method)()

        assert card_payment_method.pk in results.values_list(
            "pk",
            flat=True,
        )

    def test_tokenized_selector_excludes_non_tokenized_records(
        self,
        card_payment_method,
        service,
    ):
        results = service.get_tokenized_card_payment_methods()

        assert card_payment_method.pk not in results.values_list(
            "pk",
            flat=True,
        )

    def test_physical_selector_excludes_virtual_records(
        self,
        card_payment_method,
        service,
    ):
        card_payment_method.is_virtual = True
        card_payment_method.save()

        results = service.get_physical_card_payment_methods()

        assert card_payment_method.pk not in results.values_list(
            "pk",
            flat=True,
        )


class TestCardPaymentMethodExpiration:
    def test_known_expiry_selector(
        self,
        card_payment_method,
        service,
    ):
        card_payment_method.expiry_month = 8
        card_payment_method.expiry_year = 2035
        card_payment_method.save()

        results = service.get_card_payment_methods_with_known_expiry()

        assert card_payment_method.pk in results.values_list(
            "pk",
            flat=True,
        )

    def test_unknown_expiry_selector(
        self,
        card_payment_method,
        service,
    ):
        card_payment_method.expiry_month = None
        card_payment_method.expiry_year = None
        card_payment_method.save()

        results = service.get_card_payment_methods_with_unknown_expiry()

        assert card_payment_method.pk in results.values_list(
            "pk",
            flat=True,
        )

    def test_expired_selector_uses_supplied_date(
        self,
        card_payment_method,
        service,
    ):
        card_payment_method.expiry_month = 5
        card_payment_method.expiry_year = 2030
        card_payment_method.save()

        results = service.get_expired_card_payment_methods(
            as_of=date(2030, 6, 1)
        )

        assert card_payment_method.pk in results.values_list(
            "pk",
            flat=True,
        )

    def test_expiration_month_remains_valid_through_month_end(
        self,
        card_payment_method,
        service,
    ):
        card_payment_method.expiry_month = 6
        card_payment_method.expiry_year = 2030
        card_payment_method.save()

        results = service.get_expired_card_payment_methods(
            as_of=date(2030, 6, 30)
        )

        assert card_payment_method.pk not in results.values_list(
            "pk",
            flat=True,
        )

    def test_unexpired_selector_includes_unknown_expiry(
        self,
        card_payment_method,
        service,
    ):
        card_payment_method.expiry_month = None
        card_payment_method.expiry_year = None
        card_payment_method.save()

        results = service.get_unexpired_card_payment_methods(
            as_of=date(2030, 6, 15)
        )

        assert card_payment_method.pk in results.values_list(
            "pk",
            flat=True,
        )

    def test_unexpired_selector_includes_current_expiry_month(
        self,
        card_payment_method,
        service,
    ):
        card_payment_method.expiry_month = 6
        card_payment_method.expiry_year = 2030
        card_payment_method.save()

        results = service.get_unexpired_card_payment_methods(
            as_of=date(2030, 6, 15)
        )

        assert card_payment_method.pk in results.values_list(
            "pk",
            flat=True,
        )

    def test_get_expiring_in_month_returns_matching_records(
        self,
        card_payment_method,
        service,
    ):
        card_payment_method.expiry_month = 9
        card_payment_method.expiry_year = 2032
        card_payment_method.save()

        results = service.get_card_payment_methods_expiring_in_month(
            9,
            2032,
        )

        assert card_payment_method.pk in results.values_list(
            "pk",
            flat=True,
        )

    @pytest.mark.parametrize(
        ("month", "year"),
        [
            ("9", 2032),
            (9, "2032"),
            (True, 2032),
            (9, False),
        ],
    )
    def test_get_expiring_in_month_requires_integer_arguments(
        self,
        month,
        year,
        service,
    ):
        with pytest.raises(ValidationError) as exc_info:
            service.get_card_payment_methods_expiring_in_month(
                month,
                year,
            )

        assert "expiry_date" in exc_info.value.message_dict


class TestCardPaymentMethodSearchAndFiltering:
    def test_search_finds_cardholder_name(
        self,
        card_payment_method,
        service,
    ):
        card_payment_method.cardholder_name = "Unique Search Person"
        card_payment_method.save()

        results = service.search_card_payment_methods("Unique Search")

        assert card_payment_method.pk in results.values_list(
            "pk",
            flat=True,
        )

    def test_search_finds_last_four(
        self,
        card_payment_method,
        service,
    ):
        card_payment_method.last_four = "6789"
        card_payment_method.save()

        results = service.search_card_payment_methods("6789")

        assert card_payment_method.pk in results.values_list(
            "pk",
            flat=True,
        )

    def test_search_returns_empty_for_blank_term(self, service):
        assert not service.search_card_payment_methods(" ").exists()

    @pytest.mark.parametrize("search_term", [None, 123, [], {}])
    def test_search_requires_string(self, search_term, service):
        with pytest.raises(ValidationError) as exc_info:
            service.search_card_payment_methods(search_term)

        assert "search_term" in exc_info.value.message_dict

    def test_filter_applies_multiple_field_filters(
        self,
        card_payment_method,
        service,
    ):
        card_payment_method.card_type = CardPaymentMethod.CardType.DEBIT
        card_payment_method.funding_type = (
            CardPaymentMethod.FundingType.DEBIT
        )
        card_payment_method.entry_mode = (
            CardPaymentMethod.EntryMode.CHIP
        )
        card_payment_method.issuing_country_code = "NG"
        card_payment_method.last_four = "4321"
        card_payment_method.first_six = "123456"
        card_payment_method.save()

        results = service.filter_card_payment_methods(
            card_type=CardPaymentMethod.CardType.DEBIT,
            funding_type=CardPaymentMethod.FundingType.DEBIT,
            entry_mode=CardPaymentMethod.EntryMode.CHIP,
            issuing_country_code=" ng ",
            last_four=" 4321 ",
            first_six=" 123456 ",
        )

        assert list(results) == [card_payment_method]

    def test_filter_preserves_false_boolean_filters(
        self,
        card_payment_method,
        service,
    ):
        card_payment_method.is_virtual = False
        card_payment_method.is_commercial = False
        card_payment_method.save()

        results = service.filter_card_payment_methods(
            is_virtual=False,
            is_commercial=False,
        )

        assert card_payment_method.pk in results.values_list(
            "pk",
            flat=True,
        )

    def test_filter_accepts_existing_queryset(
        self,
        card_payment_method,
        second_card_payment_method,
        service,
    ):
        queryset = CardPaymentMethod.objects.filter(
            pk=card_payment_method.pk
        )

        results = service.filter_card_payment_methods(
            queryset,
            card_network_id=card_payment_method.card_network_id,
        )

        assert list(results) == [card_payment_method]
        assert second_card_payment_method.pk not in results.values_list(
            "pk",
            flat=True,
        )

    def test_filter_can_filter_related_payment_method_status(
        self,
        card_payment_method,
        service,
    ):
        results = service.filter_card_payment_methods(
            payment_method_status=card_payment_method.payment_method.status,
        )

        assert card_payment_method.pk in results.values_list(
            "pk",
            flat=True,
        )

    def test_filter_can_filter_related_payment_method_active_flag(
        self,
        card_payment_method,
        service,
    ):
        results = service.filter_card_payment_methods(
            payment_method_is_active=card_payment_method.payment_method.is_active,
        )

        assert card_payment_method.pk in results.values_list(
            "pk",
            flat=True,
        )


class TestCardPaymentMethodPaymentStatus:
    def test_available_selector_returns_active_payment_methods(
        self,
        card_payment_method,
        service,
    ):
        payment_method_model = card_payment_method.payment_method.__class__
        payment_method_model.objects.filter(
            pk=card_payment_method.payment_method_id
        ).update(
            status="ACTIVE",
            is_active=True,
        )

        results = service.get_available_card_payment_methods()

        assert card_payment_method.pk in results.values_list(
            "pk",
            flat=True,
        )

    def test_unavailable_selector_returns_non_active_payment_methods(
        self,
        card_payment_method,
        service,
    ):
        payment_method_model = card_payment_method.payment_method.__class__
        payment_method_model.objects.filter(
            pk=card_payment_method.payment_method_id
        ).update(
            status="PENDING",
            is_active=False,
        )

        results = service.get_unavailable_card_payment_methods()

        assert card_payment_method.pk in results.values_list(
            "pk",
            flat=True,
        )

    def test_verified_selector_excludes_unverified_payment_methods(
        self,
        card_payment_method,
        service,
    ):
        results = service.get_verified_card_payment_methods()

        assert card_payment_method.pk not in results.values_list(
            "pk",
            flat=True,
        )

    def test_unverified_selector_returns_unverified_payment_methods(
        self,
        card_payment_method,
        service,
    ):
        payment_method_model = card_payment_method.payment_method.__class__
        payment_method_model.objects.filter(
            pk=card_payment_method.payment_method_id
        ).update(is_verified=False)

        results = service.get_unverified_card_payment_methods()

        assert card_payment_method.pk in results.values_list(
            "pk",
            flat=True,
        )

    def test_filter_by_payment_method_status(
        self,
        card_payment_method,
        service,
    ):
        status = card_payment_method.payment_method.status

        results = service.get_card_payment_methods_by_payment_method_status(
            status
        )

        assert card_payment_method.pk in results.values_list(
            "pk",
            flat=True,
        )

    def test_filter_by_verification_status(
        self,
        card_payment_method,
        service,
    ):
        verification_status = (
            card_payment_method.payment_method.verification_status
        )

        results = (
            service.get_card_payment_methods_by_verification_status(
                verification_status
            )
        )

        assert card_payment_method.pk in results.values_list(
            "pk",
            flat=True,
        )


class TestCardPaymentMethodCountsAndExistence:
    def test_count_returns_total_records(
        self,
        card_payment_method,
        second_card_payment_method,
        service,
    ):
        assert service.get_card_payment_method_count() >= 2

    def test_count_uses_supplied_queryset(
        self,
        card_payment_method,
        second_card_payment_method,
        service,
    ):
        queryset = CardPaymentMethod.objects.filter(
            pk=card_payment_method.pk
        )

        assert service.get_card_payment_method_count(queryset) == 1

    def test_exists_by_card_payment_method_id(
        self,
        card_payment_method,
        service,
    ):
        assert service.card_payment_method_exists(
            card_payment_method_id=card_payment_method.pk
        ) is True

    def test_exists_by_payment_method_id(
        self,
        card_payment_method,
        service,
    ):
        assert service.card_payment_method_exists(
            payment_method_id=card_payment_method.payment_method_id
        ) is True

    def test_exists_by_card_token(
        self,
        card_payment_method,
        service,
    ):
        card_payment_method.card_token = "exists-token"
        card_payment_method.is_tokenized = True
        card_payment_method.save()

        assert service.card_payment_method_exists(
            card_token=" exists-token "
        ) is True

    def test_exists_by_provider_reference(
        self,
        card_payment_method,
        service,
    ):
        card_payment_method.provider_payment_method_reference = (
            "exists-provider-reference"
        )
        card_payment_method.save()

        assert service.card_payment_method_exists(
            provider_payment_method_reference=(
                " exists-provider-reference "
            )
        ) is True

    def test_exists_returns_false_for_unknown_identifier(self, service):
        assert service.card_payment_method_exists(
            card_token="unknown-token"
        ) is False

    def test_exists_returns_false_without_usable_identifiers(self, service):
        assert service.card_payment_method_exists() is False
        assert service.card_payment_method_exists(
            card_token=" ",
            provider_payment_method_reference=" ",
        ) is False


class TestCardPaymentMethodOrdering:
    def test_latest_returns_limited_queryset(
        self,
        card_payment_method,
        second_card_payment_method,
        service,
    ):
        results = service.get_latest_card_payment_methods(limit=1)

        assert isinstance(results, QuerySet)
        assert results.count() == 1

    def test_latest_returns_empty_queryset_for_zero_limit(self, service):
        results = service.get_latest_card_payment_methods(limit=0)

        assert isinstance(results, QuerySet)
        assert not results.exists()

    def test_latest_returns_empty_queryset_for_negative_limit(self, service):
        results = service.get_latest_card_payment_methods(limit=-5)

        assert isinstance(results, QuerySet)
        assert not results.exists()

    @pytest.mark.parametrize("limit", ["10", 1.5, True, None])
    def test_latest_requires_integer_limit(self, limit, service):
        with pytest.raises(ValidationError) as exc_info:
            service.get_latest_card_payment_methods(limit=limit)

        assert "limit" in exc_info.value.message_dict

    def test_ordered_returns_queryset_with_requested_order(
        self,
        card_payment_method,
        second_card_payment_method,
        service,
    ):
        results = service.get_ordered_card_payment_methods(
            ordering=("cardholder_name",)
        )

        assert isinstance(results, QuerySet)
        assert results.query.order_by == ("cardholder_name",)

    def test_ordered_accepts_single_string(
        self,
        card_payment_method,
        service,
    ):
        results = service.get_ordered_card_payment_methods(
            ordering="cardholder_name"
        )

        assert results.query.order_by == ("cardholder_name",)

    def test_ordered_accepts_list(
        self,
        card_payment_method,
        service,
    ):
        results = service.get_ordered_card_payment_methods(
            ordering=["cardholder_name", "id"]
        )

        assert results.query.order_by == ("cardholder_name", "id")

    @pytest.mark.parametrize(
        "ordering",
        [
            None,
            123,
            [],
            (),
            [""],
            ["cardholder_name", None],
        ],
    )
    def test_ordered_rejects_invalid_ordering(self, ordering, service):
        with pytest.raises(ValidationError) as exc_info:
            service.get_ordered_card_payment_methods(ordering=ordering)

        assert "ordering" in exc_info.value.message_dict


class TestCardPaymentMethodQuerysetComposition:
    def test_queryset_for_payment_method_returns_matching_records(
        self,
        card_payment_method,
        second_card_payment_method,
        service,
    ):
        payment_method_model = card_payment_method.payment_method.__class__
        payment_method_queryset = payment_method_model.objects.filter(
            pk=card_payment_method.payment_method_id
        )

        results = (
            service.get_card_payment_methods_queryset_for_payment_method(
                payment_method_queryset
            )
        )

        assert list(results) == [card_payment_method]
        assert second_card_payment_method.pk not in results.values_list(
            "pk",
            flat=True,
        )

    def test_queryset_for_payment_method_rejects_none(self, service):
        with pytest.raises(ValidationError) as exc_info:
            service.get_card_payment_methods_queryset_for_payment_method(
                None
            )

        assert "payment_method_queryset" in exc_info.value.message_dict