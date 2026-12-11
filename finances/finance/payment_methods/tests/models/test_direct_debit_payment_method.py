import uuid

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_methods.models.alternative_payment_methods.direct_debit_payment_method import (
    DirectDebitPaymentMethod,
)
from core.finance.payment_methods.tests.factories.alternative_payment_method_details_factory import (
    PaymentMethodFactory,
)
from core.finance.payment_methods.tests.factories.direct_debit_payment_method_factory import (
    DirectDebitPaymentMethodFactory,
)


pytestmark = pytest.mark.django_db


Model = DirectDebitPaymentMethod
DebitScheme = Model.DebitScheme
AccountType = Model.AccountType
AccountHolderType = Model.AccountHolderType


class TestDirectDebitPaymentMethodFactory:
    def test_factory_creates_valid_model_instance(self):
        direct_debit = DirectDebitPaymentMethodFactory()

        assert isinstance(direct_debit, Model)
        assert direct_debit.pk is not None
        assert direct_debit.payment_method_id is not None

    def test_factory_creates_persisted_instance(self):
        direct_debit = DirectDebitPaymentMethodFactory()

        assert Model.objects.filter(pk=direct_debit.pk).exists()

    def test_factory_uses_valid_default_values(self):
        direct_debit = DirectDebitPaymentMethodFactory()

        assert direct_debit.debit_scheme == DebitScheme.SEPA_CORE
        assert direct_debit.debit_scheme_name == ""
        assert direct_debit.account_type == AccountType.CHECKING
        assert direct_debit.account_holder_type == AccountHolderType.INDIVIDUAL
        assert direct_debit.is_recurring_allowed is True
        assert direct_debit.metadata == {}

    @pytest.mark.parametrize(
        ("trait", "expected_scheme"),
        [
            ("sepa_core", DebitScheme.SEPA_CORE),
            ("sepa_b2b", DebitScheme.SEPA_B2B),
            ("ach", DebitScheme.ACH),
            ("bacs", DebitScheme.BACS),
            ("becs", DebitScheme.BECS),
            ("pad", DebitScheme.PAD),
            ("other_scheme", DebitScheme.OTHER),
        ],
    )
    def test_factory_supports_debit_scheme_traits(
        self,
        trait,
        expected_scheme,
    ):
        direct_debit = DirectDebitPaymentMethodFactory(**{trait: True})

        assert direct_debit.debit_scheme == expected_scheme

    @pytest.mark.parametrize(
        ("trait", "expected_type"),
        [
            ("checking_account", AccountType.CHECKING),
            ("savings_account", AccountType.SAVINGS),
            ("current_account", AccountType.CURRENT),
            ("business_account", AccountType.BUSINESS),
            ("other_account_type", AccountType.OTHER),
        ],
    )
    def test_factory_supports_account_type_traits(
        self,
        trait,
        expected_type,
    ):
        direct_debit = DirectDebitPaymentMethodFactory(**{trait: True})

        assert direct_debit.account_type == expected_type

    def test_factory_supports_business_account_trait(self):
        direct_debit = DirectDebitPaymentMethodFactory(
            business_account=True,
        )

        assert direct_debit.account_type == AccountType.BUSINESS
        assert direct_debit.account_holder_type == AccountHolderType.BUSINESS

    def test_factory_supports_other_scheme_trait(self):
        direct_debit = DirectDebitPaymentMethodFactory(
            other_scheme=True,
        )

        assert direct_debit.debit_scheme == DebitScheme.OTHER
        assert direct_debit.debit_scheme_name == "Custom Direct Debit Scheme"

    def test_factory_supports_recurring_disallowed_trait(self):
        direct_debit = DirectDebitPaymentMethodFactory(
            recurring_disallowed=True,
        )

        assert direct_debit.is_recurring_allowed is False

    def test_factory_generates_distinct_payment_methods(self):
        first = DirectDebitPaymentMethodFactory()
        second = DirectDebitPaymentMethodFactory()

        assert first.payment_method_id != second.payment_method_id

    def test_factory_generates_distinct_masked_identifiers(self):
        first = DirectDebitPaymentMethodFactory()
        second = DirectDebitPaymentMethodFactory()

        assert (
            first.masked_account_identifier
            != second.masked_account_identifier
        )


class TestDirectDebitPaymentMethodCreation:
    def test_create_direct_debit_payment_method(self):
        direct_debit = DirectDebitPaymentMethodFactory()

        assert direct_debit.pk is not None
        assert direct_debit.payment_method_id is not None
        assert direct_debit.debit_scheme == DebitScheme.SEPA_CORE

    def test_primary_key_is_uuid(self):
        direct_debit = DirectDebitPaymentMethodFactory()

        assert isinstance(direct_debit.pk, uuid.UUID)

    def test_payment_method_relationship(self):
        direct_debit = DirectDebitPaymentMethodFactory()

        assert direct_debit.payment_method is not None
        assert direct_debit.payment_method.direct_debit_details == direct_debit

    def test_payment_method_relationship_is_one_to_one(self):
        direct_debit = DirectDebitPaymentMethodFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                Model.objects.create(
                    payment_method=direct_debit.payment_method,
                    debit_scheme=DebitScheme.ACH,
                    account_type=AccountType.CHECKING,
                    account_holder_type=AccountHolderType.INDIVIDUAL,
                    account_holder_name="Another Account Holder",
                )

    def test_payment_method_can_be_supplied_to_factory(self):
        payment_method = PaymentMethodFactory()

        direct_debit = DirectDebitPaymentMethodFactory(
            payment_method=payment_method,
        )

        assert direct_debit.payment_method == payment_method

    def test_model_default_values(self):
        direct_debit = DirectDebitPaymentMethodFactory()

        assert direct_debit.debit_scheme_name == ""
        assert direct_debit.bank_name
        assert direct_debit.bank_country == "NG"
        assert direct_debit.currency == "NGN"
        assert direct_debit.masked_account_identifier
        assert direct_debit.branch_name
        assert direct_debit.is_recurring_allowed is True
        assert direct_debit.metadata == {}

    def test_timestamps_are_populated(self):
        direct_debit = DirectDebitPaymentMethodFactory()

        assert direct_debit.created_at is not None
        assert direct_debit.updated_at is not None
        assert direct_debit.created_at <= timezone.now()
        assert direct_debit.updated_at <= timezone.now()

    def test_metadata_is_independent_between_instances(self):
        first = DirectDebitPaymentMethodFactory()
        second = DirectDebitPaymentMethodFactory()

        first.metadata["region"] = "NG"
        first.save()

        second.refresh_from_db()

        assert second.metadata == {}


class TestDirectDebitPaymentMethodChoices:
    @pytest.mark.parametrize(
        "scheme",
        [choice for choice, _label in DebitScheme.choices],
    )
    def test_all_debit_schemes_are_valid(self, scheme):
        direct_debit = DirectDebitPaymentMethodFactory(
            debit_scheme=scheme,
            debit_scheme_name=(
                "Custom Scheme" if scheme == DebitScheme.OTHER else ""
            ),
        )

        assert direct_debit.debit_scheme == scheme

    @pytest.mark.parametrize(
        "account_type",
        [choice for choice, _label in AccountType.choices],
    )
    def test_all_account_types_are_valid(self, account_type):
        direct_debit = DirectDebitPaymentMethodFactory(
            account_type=account_type,
        )

        assert direct_debit.account_type == account_type

    @pytest.mark.parametrize(
        "holder_type",
        [choice for choice, _label in AccountHolderType.choices],
    )
    def test_all_account_holder_types_are_valid(self, holder_type):
        direct_debit = DirectDebitPaymentMethodFactory(
            account_holder_type=holder_type,
        )

        assert direct_debit.account_holder_type == holder_type

    def test_invalid_debit_scheme_is_rejected(self):
        with pytest.raises(ValidationError) as exc_info:
            DirectDebitPaymentMethodFactory.build(
                debit_scheme="INVALID_SCHEME",
            ).save()

        assert "debit_scheme" in exc_info.value.message_dict

    def test_invalid_account_type_is_rejected(self):
        with pytest.raises(ValidationError) as exc_info:
            DirectDebitPaymentMethodFactory.build(
                account_type="INVALID_ACCOUNT",
            ).save()

        assert "account_type" in exc_info.value.message_dict

    def test_invalid_account_holder_type_is_rejected(self):
        with pytest.raises(ValidationError) as exc_info:
            DirectDebitPaymentMethodFactory.build(
                account_holder_type="INVALID_HOLDER",
            ).save()

        assert "account_holder_type" in exc_info.value.message_dict


class TestDirectDebitPaymentMethodValidation:
    def test_other_scheme_requires_scheme_name(self):
        direct_debit = DirectDebitPaymentMethodFactory.build(
            debit_scheme=DebitScheme.OTHER,
            debit_scheme_name="",
        )

        with pytest.raises(ValidationError) as exc_info:
            direct_debit.full_clean()

        assert "debit_scheme_name" in exc_info.value.message_dict

    def test_other_scheme_rejects_whitespace_scheme_name(self):
        direct_debit = DirectDebitPaymentMethodFactory.build(
            debit_scheme=DebitScheme.OTHER,
            debit_scheme_name="   ",
        )

        with pytest.raises(ValidationError) as exc_info:
            direct_debit.full_clean()

        assert "debit_scheme_name" in exc_info.value.message_dict

    def test_other_scheme_accepts_custom_scheme_name(self):
        direct_debit = DirectDebitPaymentMethodFactory(
            other_scheme=True,
            debit_scheme_name="  Regional Debit Network  ",
        )

        assert direct_debit.debit_scheme_name == "Regional Debit Network"

    def test_predefined_scheme_does_not_require_scheme_name(self):
        direct_debit = DirectDebitPaymentMethodFactory(
            debit_scheme=DebitScheme.ACH,
            debit_scheme_name="",
        )

        assert direct_debit.debit_scheme == DebitScheme.ACH

    def test_account_holder_name_is_required(self):
        direct_debit = DirectDebitPaymentMethodFactory.build(
            account_holder_name="",
        )

        with pytest.raises(ValidationError) as exc_info:
            direct_debit.full_clean()

        assert "account_holder_name" in exc_info.value.message_dict

    def test_account_holder_name_rejects_whitespace(self):
        direct_debit = DirectDebitPaymentMethodFactory.build(
            account_holder_name="   ",
        )

        with pytest.raises(ValidationError) as exc_info:
            direct_debit.full_clean()

        assert "account_holder_name" in exc_info.value.message_dict

    def test_account_holder_name_is_stripped(self):
        direct_debit = DirectDebitPaymentMethodFactory(
            account_holder_name="  Ada Lovelace  ",
        )

        assert direct_debit.account_holder_name == "Ada Lovelace"

    @pytest.mark.parametrize(
        "country",
        [
            "NG",
            "US",
            "GB",
            "DE",
            "CA",
            "AU",
        ],
    )
    def test_valid_bank_country_codes(self, country):
        direct_debit = DirectDebitPaymentMethodFactory(
            bank_country=country,
        )

        assert direct_debit.bank_country == country

    @pytest.mark.parametrize(
        "country",
        [
            "N",
            "NGA",
            "123",
            "U1",
            "US1",
            "U-S",
        ],
    )
    def test_invalid_bank_country_codes_are_rejected(self, country):
        direct_debit = DirectDebitPaymentMethodFactory.build(
            bank_country=country,
        )

        with pytest.raises(ValidationError) as exc_info:
            direct_debit.full_clean()

        assert "bank_country" in exc_info.value.message_dict

    def test_bank_country_is_normalized_to_uppercase(self):
        direct_debit = DirectDebitPaymentMethodFactory(
            bank_country="ng",
        )

        assert direct_debit.bank_country == "NG"

    def test_bank_country_whitespace_is_removed(self):
        direct_debit = DirectDebitPaymentMethodFactory(
            bank_country=" ng ",
        )

        assert direct_debit.bank_country == "NG"

    @pytest.mark.parametrize(
        "currency",
        [
            "NGN",
            "USD",
            "EUR",
            "GBP",
            "CAD",
            "AUD",
        ],
    )
    def test_valid_currency_codes(self, currency):
        direct_debit = DirectDebitPaymentMethodFactory(
            currency=currency,
        )

        assert direct_debit.currency == currency

    @pytest.mark.parametrize(
        "currency",
        [
            "N",
            "NG",
            "NGNA",
            "12A",
            "US1",
            "U-D",
        ],
    )
    def test_invalid_currency_codes_are_rejected(self, currency):
        direct_debit = DirectDebitPaymentMethodFactory.build(
            currency=currency,
        )

        with pytest.raises(ValidationError) as exc_info:
            direct_debit.full_clean()

        assert "currency" in exc_info.value.message_dict

    def test_currency_is_normalized_to_uppercase(self):
        direct_debit = DirectDebitPaymentMethodFactory(
            currency="ngn",
        )

        assert direct_debit.currency == "NGN"

    def test_currency_whitespace_is_removed(self):
        direct_debit = DirectDebitPaymentMethodFactory(
            currency=" ngn ",
        )

        assert direct_debit.currency == "NGN"

    def test_optional_bank_country_can_be_blank(self):
        direct_debit = DirectDebitPaymentMethodFactory(
            bank_country="",
        )

        assert direct_debit.bank_country == ""

    def test_optional_currency_can_be_blank(self):
        direct_debit = DirectDebitPaymentMethodFactory(
            currency="",
        )

        assert direct_debit.currency == ""

    def test_scheme_name_length_limit(self):
        direct_debit = DirectDebitPaymentMethodFactory.build(
            debit_scheme=DebitScheme.OTHER,
            debit_scheme_name="A" * 121,
        )

        with pytest.raises(ValidationError) as exc_info:
            direct_debit.full_clean()

        assert "debit_scheme_name" in exc_info.value.message_dict

    def test_scheme_name_accepts_maximum_length(self):
        scheme_name = "A" * 120

        direct_debit = DirectDebitPaymentMethodFactory(
            debit_scheme=DebitScheme.OTHER,
            debit_scheme_name=scheme_name,
        )

        assert direct_debit.debit_scheme_name == scheme_name

    def test_bank_name_is_stripped(self):
        direct_debit = DirectDebitPaymentMethodFactory(
            bank_name="  Example Bank  ",
        )

        assert direct_debit.bank_name == "Example Bank"

    def test_branch_name_is_stripped(self):
        direct_debit = DirectDebitPaymentMethodFactory(
            branch_name="  Central Branch  ",
        )

        assert direct_debit.branch_name == "Central Branch"

    def test_masked_account_identifier_is_stripped(self):
        direct_debit = DirectDebitPaymentMethodFactory(
            masked_account_identifier="  ****1234  ",
        )

        assert direct_debit.masked_account_identifier == "****1234"

    def test_empty_optional_display_fields_are_valid(self):
        direct_debit = DirectDebitPaymentMethodFactory(
            bank_name="",
            branch_name="",
            masked_account_identifier="",
        )

        assert direct_debit.bank_name == ""
        assert direct_debit.branch_name == ""
        assert direct_debit.masked_account_identifier == ""

    def test_save_runs_full_clean(self):
        direct_debit = DirectDebitPaymentMethodFactory.build(
            debit_scheme=DebitScheme.OTHER,
            debit_scheme_name="",
        )

        with pytest.raises(ValidationError):
            direct_debit.save()

        assert direct_debit.pk is not None
        assert not Model.objects.filter(pk=direct_debit.pk).exists()


class TestDirectDebitPaymentMethodProperties:
    @pytest.mark.parametrize(
        ("scheme", "expected_label"),
        DebitScheme.choices,
    )
    def test_scheme_display_name_for_predefined_schemes(
        self,
        scheme,
        expected_label,
    ):
        if scheme == DebitScheme.OTHER:
            direct_debit = DirectDebitPaymentMethodFactory(
                debit_scheme=scheme,
                debit_scheme_name="Custom Scheme",
            )
            assert direct_debit.scheme_display_name == "Custom Scheme"
        else:
            direct_debit = DirectDebitPaymentMethodFactory(
                debit_scheme=scheme,
            )
            assert direct_debit.scheme_display_name == expected_label

    def test_scheme_display_name_returns_custom_name_for_other(self):
        direct_debit = DirectDebitPaymentMethodFactory(
            other_scheme=True,
            debit_scheme_name="Regional Debit",
        )

        assert direct_debit.scheme_display_name == "Regional Debit"

    def test_has_masked_account_identifier_when_present(self):
        direct_debit = DirectDebitPaymentMethodFactory(
            masked_account_identifier="****5678",
        )

        assert direct_debit.has_masked_account_identifier is True

    def test_has_masked_account_identifier_when_blank(self):
        direct_debit = DirectDebitPaymentMethodFactory(
            without_masked_identifier=True,
        )

        assert direct_debit.has_masked_account_identifier is False

    def test_is_business_account_for_business_holder(self):
        direct_debit = DirectDebitPaymentMethodFactory(
            account_holder_type=AccountHolderType.BUSINESS,
        )

        assert direct_debit.is_business_account is True

    @pytest.mark.parametrize(
        "holder_type",
        [
            AccountHolderType.INDIVIDUAL,
            AccountHolderType.OTHER,
        ],
    )
    def test_is_business_account_for_non_business_holder(self, holder_type):
        direct_debit = DirectDebitPaymentMethodFactory(
            account_holder_type=holder_type,
        )

        assert direct_debit.is_business_account is False


class TestDirectDebitPaymentMethodStringRepresentation:
    def test_string_representation_uses_predefined_scheme_label(self):
        direct_debit = DirectDebitPaymentMethodFactory(
            debit_scheme=DebitScheme.SEPA_CORE,
        )

        assert str(direct_debit) == (
            "SEPA Core Direct Debit direct debit "
            f"for payment method {direct_debit.payment_method_id}"
        )

    def test_string_representation_uses_custom_scheme_name(self):
        direct_debit = DirectDebitPaymentMethodFactory(
            other_scheme=True,
            debit_scheme_name="Regional Network",
        )

        assert str(direct_debit) == (
            "Regional Network direct debit "
            f"for payment method {direct_debit.payment_method_id}"
        )


class TestDirectDebitPaymentMethodPersistence:
    def test_updates_are_persisted(self):
        direct_debit = DirectDebitPaymentMethodFactory()

        direct_debit.bank_name = "Updated Bank"
        direct_debit.currency = "USD"
        direct_debit.save()

        direct_debit.refresh_from_db()

        assert direct_debit.bank_name == "Updated Bank"
        assert direct_debit.currency == "USD"

    def test_updated_at_changes_after_save(self):
        direct_debit = DirectDebitPaymentMethodFactory()
        original_updated_at = direct_debit.updated_at

        direct_debit.bank_name = "Timestamp Update Bank"
        direct_debit.save()

        direct_debit.refresh_from_db()

        assert direct_debit.updated_at >= original_updated_at

    def test_created_at_remains_unchanged_after_update(self):
        direct_debit = DirectDebitPaymentMethodFactory()
        original_created_at = direct_debit.created_at

        direct_debit.bank_name = "Created Timestamp Test Bank"
        direct_debit.save()

        direct_debit.refresh_from_db()

        assert direct_debit.created_at == original_created_at

    def test_metadata_is_persisted(self):
        metadata = {
            "country_region": "West Africa",
            "supports_refunds": True,
            "supported_channels": ["web", "mobile"],
        }
        direct_debit = DirectDebitPaymentMethodFactory(
            metadata=metadata,
        )

        direct_debit.refresh_from_db()

        assert direct_debit.metadata == metadata

    def test_metadata_can_be_updated(self):
        direct_debit = DirectDebitPaymentMethodFactory(
            metadata={"region": "NG"},
        )

        direct_debit.metadata["collection_frequency"] = "monthly"
        direct_debit.save()
        direct_debit.refresh_from_db()

        assert direct_debit.metadata == {
            "region": "NG",
            "collection_frequency": "monthly",
        }

    def test_recurring_permission_can_be_disabled(self):
        direct_debit = DirectDebitPaymentMethodFactory(
            is_recurring_allowed=False,
        )

        direct_debit.refresh_from_db()

        assert direct_debit.is_recurring_allowed is False

    def test_payment_method_deletion_cascades_to_direct_debit_details(self):
        direct_debit = DirectDebitPaymentMethodFactory()
        direct_debit_id = direct_debit.pk
        payment_method = direct_debit.payment_method

        payment_method.delete()

        assert not Model.objects.filter(pk=direct_debit_id).exists()

    def test_deleting_direct_debit_does_not_delete_payment_method(self):
        direct_debit = DirectDebitPaymentMethodFactory()
        payment_method = direct_debit.payment_method
        payment_method_id = payment_method.pk

        direct_debit.delete()

        assert payment_method.__class__.objects.filter(
            pk=payment_method_id
        ).exists()


class TestDirectDebitPaymentMethodOrderingAndMetadata:
    def test_default_ordering_is_newest_first(self):
        first = DirectDebitPaymentMethodFactory()
        second = DirectDebitPaymentMethodFactory()
        third = DirectDebitPaymentMethodFactory()

        Model.objects.filter(pk=first.pk).update(
            created_at=timezone.now() - timezone.timedelta(days=3)
        )
        Model.objects.filter(pk=second.pk).update(
            created_at=timezone.now() - timezone.timedelta(days=2)
        )
        Model.objects.filter(pk=third.pk).update(
            created_at=timezone.now() - timezone.timedelta(days=1)
        )

        results = list(Model.objects.all())

        assert [item.pk for item in results] == [
            third.pk,
            second.pk,
            first.pk,
        ]

    def test_metadata_default_is_empty_dictionary(self):
        direct_debit = DirectDebitPaymentMethodFactory()

        assert direct_debit.metadata == {}

    def test_metadata_supports_nested_non_sensitive_values(self):
        metadata = {
            "collection": {
                "frequency": "monthly",
                "days": [1, 15],
            },
            "enabled_features": ["refunds", "notifications"],
        }

        direct_debit = DirectDebitPaymentMethodFactory(
            metadata=metadata,
        )

        assert direct_debit.metadata == metadata

    def test_model_does_not_define_raw_account_credential_fields(self):
        field_names = {
            field.name
            for field in Model._meta.get_fields()
        }

        prohibited_fields = {
            "account_number",
            "raw_account_number",
            "routing_number",
            "password",
            "pin",
            "security_code",
            "access_token",
        }

        assert field_names.isdisjoint(prohibited_fields)


class TestDirectDebitPaymentMethodModelMetadata:
    def test_database_table_name(self):
        assert Model._meta.db_table == "finance_direct_debit_payment_methods"

    def test_verbose_name(self):
        assert str(Model._meta.verbose_name) == "Direct Debit Payment Method"

    def test_verbose_name_plural(self):
        assert (
            str(Model._meta.verbose_name_plural)
            == "Direct Debit Payment Methods"
        )

    def test_expected_ordering(self):
        assert Model._meta.ordering == ("-created_at",)

    def test_expected_indexes_exist(self):
        index_names = {
            index.name
            for index in Model._meta.indexes
        }

        assert index_names == {
            "fdd_scheme_account_idx",
            "fdd_country_currency_idx",
            "fdd_holder_recurring_idx",
        }

    def test_expected_check_constraints_exist(self):
        constraint_names = {
            constraint.name
            for constraint in Model._meta.constraints
        }

        assert constraint_names == {
            "fdd_valid_debit_scheme",
            "fdd_valid_account_type",
            "fdd_valid_holder_type",
        }

    def test_payment_method_related_name(self):
        field = Model._meta.get_field("payment_method")

        assert field.remote_field.related_name == "direct_debit_details"

    def test_payment_method_uses_cascade_deletion(self):
        field = Model._meta.get_field("payment_method")

        assert field.remote_field.on_delete.__name__ == "CASCADE"

    def test_payment_method_relationship_is_one_to_one(self):
        field = Model._meta.get_field("payment_method")

        assert field.one_to_one is True

    def test_uuid_primary_key_is_not_editable(self):
        field = Model._meta.pk

        assert field.get_internal_type() == "UUIDField"
        assert field.editable is False

    def test_sensitive_credentials_are_not_model_fields(self):
        field_names = {
            field.name
            for field in Model._meta.concrete_fields
        }

        assert "password" not in field_names
        assert "pin" not in field_names
        assert "raw_account_number" not in field_names
        assert "routing_credentials" not in field_names