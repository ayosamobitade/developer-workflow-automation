from uuid import UUID

import pytest
from django.core.exceptions import ValidationError

from core.finance.payment_methods.models.bank_account_methods.bank_account_details import (
    BankAccountDetails,
)
from core.finance.payment_methods.services.bank_account_methods.bank_account_details_service import (
    BankAccountDetailsService,
)
from core.finance.payment_methods.tests.factories.bank_account_details_factory import (
    BankAccountDetailsFactory,
)
from core.finance.payment_methods.tests.factories.bank_account_payment_method_factory import (
    BankAccountPaymentMethodFactory,
)


pytestmark = pytest.mark.django_db


def make_create_data(**overrides):
    data = {
        "account_holder_name": "  Ada Lovelace  ",
        "account_number_encrypted": b"encrypted-account-number",
        "account_number_fingerprint": "a" * 64,
        "account_number_last4": "1234",
        "currency_code": "ngn",
    }
    data.update(overrides)
    return data


def create_details(**overrides):
    return BankAccountDetailsFactory(**overrides)


class TestBankAccountDetailsServiceValidation:
    def test_validate_metadata_accepts_non_sensitive_metadata(self):
        metadata = {
            "bank_reference": "REF-123",
            "preferences": {
                "notifications": True,
                "labels": ["primary", "business"],
            },
        }

        BankAccountDetailsService._validate_metadata(metadata)

    @pytest.mark.parametrize(
        "metadata",
        [
            None,
            [],
            "invalid",
            123,
        ],
    )
    def test_validate_metadata_rejects_non_dictionary_values(self, metadata):
        with pytest.raises(ValidationError):
            BankAccountDetailsService._validate_metadata(metadata)

    @pytest.mark.parametrize(
        "key",
        [
            "account_number",
            "accountnumber",
            "card_number",
            "cardnumber",
            "password",
            "passwd",
            "pin",
            "cvv",
            "cvc",
            "credential",
            "private_key",
            "privatekey",
            "encryption_key",
            "encryptionkey",
            "secret",
            "token",
            "access_key",
            "accesskey",
            "refresh_key",
            "refreshkey",
        ],
    )
    def test_validate_metadata_rejects_sensitive_keys(self, key):
        with pytest.raises(ValidationError):
            BankAccountDetailsService._validate_metadata({key: "sensitive-value"})

    def test_validate_metadata_rejects_sensitive_keys_nested_in_dictionaries(self):
        metadata = {
            "bank": {
                "configuration": {
                    "access_key": "sensitive-value",
                },
            },
        }

        with pytest.raises(ValidationError):
            BankAccountDetailsService._validate_metadata(metadata)

    def test_validate_metadata_rejects_sensitive_keys_inside_lists(self):
        metadata = {
            "history": [
                {"event": "created"},
                {"private_key": "sensitive-value"},
            ],
        }

        with pytest.raises(ValidationError):
            BankAccountDetailsService._validate_metadata(metadata)

    def test_validate_metadata_normalizes_key_format_before_checking(self):
        metadata = {
            "account-number": "sensitive-value",
        }

        with pytest.raises(ValidationError):
            BankAccountDetailsService._validate_metadata(metadata)

    def test_validate_create_data_accepts_required_fields(self):
        data = {
            "bank_account_payment_method": object(),
            **make_create_data(),
        }

        BankAccountDetailsService._validate_create_data(data)

    def test_validate_create_data_rejects_non_dictionary(self):
        with pytest.raises(ValidationError):
            BankAccountDetailsService._validate_create_data([])

    def test_validate_create_data_reports_all_missing_fields(self):
        with pytest.raises(ValidationError) as exc_info:
            BankAccountDetailsService._validate_create_data({})

        error_fields = set(exc_info.value.message_dict)
        assert error_fields == BankAccountDetailsService.REQUIRED_CREATE_FIELDS

    @pytest.mark.parametrize(
        "field",
        [
            "id",
            "bank_account_payment_method_id",
            "account_number_encrypted",
            "account_number_fingerprint",
            "account_number_last4",
            "created_at",
            "updated_at",
        ],
    )
    def test_validate_create_data_rejects_protected_fields(self, field):
        data = {
            "bank_account_payment_method": object(),
            **make_create_data(),
            field: "not-permitted",
        }

        with pytest.raises(ValidationError) as exc_info:
            BankAccountDetailsService._validate_create_data(data)

        assert field in exc_info.value.message_dict

    def test_validate_create_data_allows_related_payment_method_object(self):
        data = {
            "bank_account_payment_method": object(),
            **make_create_data(),
        }

        BankAccountDetailsService._validate_create_data(data)

    def test_validate_create_data_rejects_sensitive_metadata(self):
        data = {
            "bank_account_payment_method": object(),
            **make_create_data(),
            "metadata": {"password": "secret"},
        }

        with pytest.raises(ValidationError):
            BankAccountDetailsService._validate_create_data(data)

    def test_validate_update_data_accepts_writable_fields(self):
        data = {
            "account_holder_name": "Updated Holder",
            "currency_code": "USD",
            "metadata": {"source": "user"},
        }

        BankAccountDetailsService._validate_update_data(data)

    def test_validate_update_data_rejects_non_dictionary(self):
        with pytest.raises(ValidationError):
            BankAccountDetailsService._validate_update_data([])

    def test_validate_update_data_rejects_empty_dictionary(self):
        with pytest.raises(ValidationError):
            BankAccountDetailsService._validate_update_data({})

    @pytest.mark.parametrize(
        "field",
        [
            "id",
            "bank_account_payment_method",
            "bank_account_payment_method_id",
            "account_number_encrypted",
            "account_number_fingerprint",
            "account_number_last4",
            "created_at",
            "updated_at",
        ],
    )
    def test_validate_update_data_rejects_protected_fields(self, field):
        with pytest.raises(ValidationError) as exc_info:
            BankAccountDetailsService._validate_update_data({field: "value"})

        assert field in exc_info.value.message_dict

    def test_validate_update_data_rejects_unknown_fields(self):
        with pytest.raises(ValidationError) as exc_info:
            BankAccountDetailsService._validate_update_data(
                {"unknown_field": "value"}
            )

        assert "unknown_field" in exc_info.value.message_dict

    def test_validate_update_data_rejects_sensitive_metadata(self):
        with pytest.raises(ValidationError):
            BankAccountDetailsService._validate_update_data(
                {"metadata": {"nested": {"pin": "1234"}}}
            )

    def test_validate_model_rejects_sensitive_metadata(self):
        instance = BankAccountDetailsFactory.build(
            metadata={"credentials": {"token": "sensitive"}},
        )

        with pytest.raises(ValidationError):
            BankAccountDetailsService._validate_model(instance)


class TestBankAccountDetailsServiceCreate:
    def test_create_persists_account_details(self):
        bank_account_payment_method = BankAccountPaymentMethodFactory()

        details = BankAccountDetailsService.create(
            bank_account_payment_method=bank_account_payment_method,
            **make_create_data(),
        )

        assert details.pk is not None
        assert BankAccountDetails.objects.filter(pk=details.pk).exists()
        assert details.bank_account_payment_method == bank_account_payment_method

    def test_create_normalizes_model_fields(self):
        bank_account_payment_method = BankAccountPaymentMethodFactory()

        details = BankAccountDetailsService.create(
            bank_account_payment_method=bank_account_payment_method,
            **make_create_data(),
        )

        assert details.account_holder_name == "Ada Lovelace"
        assert details.currency_code == "NGN"
        assert details.account_number_fingerprint == "a" * 64

    def test_create_accepts_optional_writable_fields(self):
        bank_account_payment_method = BankAccountPaymentMethodFactory()

        details = BankAccountDetailsService.create(
            bank_account_payment_method=bank_account_payment_method,
            **make_create_data(
                account_type=BankAccountDetails.AccountType.SAVINGS,
                branch_name=" Main Branch ",
                branch_code=" BR-001 ",
                account_holder_address="  Lagos, Nigeria  ",
                metadata={"source": "verified-form"},
            ),
        )

        assert details.account_type == BankAccountDetails.AccountType.SAVINGS
        assert details.branch_name == "Main Branch"
        assert details.branch_code == "BR-001"
        assert details.metadata == {"source": "verified-form"}

    def test_create_accepts_valid_business_account(self):
        bank_account_payment_method = BankAccountPaymentMethodFactory()

        details = BankAccountDetailsService.create(
            bank_account_payment_method=bank_account_payment_method,
            **make_create_data(
                is_business_account=True,
                business_name="  Example Technologies Ltd  ",
            ),
        )

        assert details.is_business_account is True
        assert details.business_name == "Example Technologies Ltd"

    def test_create_rejects_missing_related_primary_key(self):
        bank_account_payment_method = BankAccountPaymentMethodFactory.build()

        with pytest.raises(ValidationError) as exc_info:
            BankAccountDetailsService.create(
                bank_account_payment_method=bank_account_payment_method,
                **make_create_data(),
            )

        assert "bank_account_payment_method" in exc_info.value.message_dict

    def test_create_rejects_duplicate_account_details_for_relationship(self):
        existing = create_details()

        with pytest.raises(ValidationError) as exc_info:
            BankAccountDetailsService.create(
                bank_account_payment_method=existing.bank_account_payment_method,
                **make_create_data(
                    account_number_fingerprint="b" * 64,
                ),
            )

        assert "bank_account_payment_method" in exc_info.value.message_dict
        assert BankAccountDetails.objects.count() == 1

    def test_create_rejects_sensitive_metadata(self):
        bank_account_payment_method = BankAccountPaymentMethodFactory()

        with pytest.raises(ValidationError):
            BankAccountDetailsService.create(
                bank_account_payment_method=bank_account_payment_method,
                **make_create_data(metadata={"account_number": "123456"}),
            )

        assert not BankAccountDetails.objects.filter(
            bank_account_payment_method=bank_account_payment_method
        ).exists()

    def test_create_rejects_invalid_model_data(self):
        bank_account_payment_method = BankAccountPaymentMethodFactory()

        with pytest.raises(ValidationError):
            BankAccountDetailsService.create(
                bank_account_payment_method=bank_account_payment_method,
                **make_create_data(account_holder_name="   "),
            )

        assert not BankAccountDetails.objects.filter(
            bank_account_payment_method=bank_account_payment_method
        ).exists()

    def test_create_rejects_attempt_to_supply_protected_optional_field(self):
        bank_account_payment_method = BankAccountPaymentMethodFactory()

        with pytest.raises(ValidationError) as exc_info:
            BankAccountDetailsService.create(
                bank_account_payment_method=bank_account_payment_method,
                **make_create_data(),
                account_number_last4="9999",
            )

        assert "account_number_last4" in exc_info.value.message_dict

    def test_create_does_not_persist_plaintext_account_number(self):
        bank_account_payment_method = BankAccountPaymentMethodFactory()
        encrypted_value = b"encrypted-account-number"

        details = BankAccountDetailsService.create(
            bank_account_payment_method=bank_account_payment_method,
            **make_create_data(account_number_encrypted=encrypted_value),
        )

        assert details.account_number_encrypted == encrypted_value
        assert not hasattr(details, "account_number")

    def test_create_uses_atomic_transaction(self):
        assert hasattr(BankAccountDetailsService.create, "atomic")

    def test_create_returns_model_instance(self):
        bank_account_payment_method = BankAccountPaymentMethodFactory()

        result = BankAccountDetailsService.create(
            bank_account_payment_method=bank_account_payment_method,
            **make_create_data(),
        )

        assert isinstance(result, BankAccountDetails)


class TestBankAccountDetailsServiceGetOrCreate:
    def test_get_or_create_creates_record_when_missing(self):
        bank_account_payment_method = BankAccountPaymentMethodFactory()

        details, created = BankAccountDetailsService.get_or_create(
            bank_account_payment_method=bank_account_payment_method,
            defaults=make_create_data(),
        )

        assert created is True
        assert isinstance(details, BankAccountDetails)
        assert details.bank_account_payment_method == bank_account_payment_method
        assert BankAccountDetails.objects.filter(pk=details.pk).exists()

    def test_get_or_create_returns_existing_record(self):
        existing = create_details()

        details, created = BankAccountDetailsService.get_or_create(
            bank_account_payment_method=existing.bank_account_payment_method,
            defaults=make_create_data(
                account_number_fingerprint="c" * 64,
            ),
        )

        assert created is False
        assert details.pk == existing.pk
        assert BankAccountDetails.objects.count() == 1

    def test_get_or_create_ignores_relationship_in_defaults(self):
        bank_account_payment_method = BankAccountPaymentMethodFactory()
        other_payment_method = BankAccountPaymentMethodFactory()

        details, created = BankAccountDetailsService.get_or_create(
            bank_account_payment_method=bank_account_payment_method,
            defaults={
                **make_create_data(),
                "bank_account_payment_method": other_payment_method,
            },
        )

        assert created is True
        assert details.bank_account_payment_method == bank_account_payment_method

    def test_get_or_create_rejects_unsaved_related_object(self):
        bank_account_payment_method = BankAccountPaymentMethodFactory.build()

        with pytest.raises(ValidationError):
            BankAccountDetailsService.get_or_create(
                bank_account_payment_method=bank_account_payment_method,
                defaults=make_create_data(),
            )

    def test_get_or_create_rejects_incomplete_defaults(self):
        bank_account_payment_method = BankAccountPaymentMethodFactory()

        with pytest.raises(ValidationError):
            BankAccountDetailsService.get_or_create(
                bank_account_payment_method=bank_account_payment_method,
                defaults={"account_holder_name": "Ada Lovelace"},
            )

        assert not BankAccountDetails.objects.filter(
            bank_account_payment_method=bank_account_payment_method
        ).exists()

    def test_get_or_create_returns_existing_record_without_validating_defaults(self):
        existing = create_details()

        details, created = BankAccountDetailsService.get_or_create(
            bank_account_payment_method=existing.bank_account_payment_method,
            defaults={"metadata": {"password": "ignored"}},
        )

        assert created is False
        assert details.pk == existing.pk


class TestBankAccountDetailsServiceUpdate:
    def test_update_changes_writable_fields(self):
        details = create_details()

        updated = BankAccountDetailsService.update(
            details.pk,
            data={
                "account_holder_name": "  Updated Holder  ",
                "currency_code": " usd ",
                "branch_name": "  New Branch  ",
            },
        )

        assert updated.pk == details.pk
        assert updated.account_holder_name == "Updated Holder"
        assert updated.currency_code == "USD"
        assert updated.branch_name == "New Branch"

        details.refresh_from_db()
        assert details.account_holder_name == "Updated Holder"
        assert details.currency_code == "USD"

    def test_update_changes_account_type(self):
        details = create_details()

        updated = BankAccountDetailsService.update(
            details.pk,
            data={"account_type": BankAccountDetails.AccountType.SAVINGS},
        )

        assert updated.account_type == BankAccountDetails.AccountType.SAVINGS

    def test_update_changes_business_account_fields_together(self):
        details = create_details()

        updated = BankAccountDetailsService.update(
            details.pk,
            data={
                "is_business_account": True,
                "business_name": "Example Business Ltd",
            },
        )

        assert updated.is_business_account is True
        assert updated.business_name == "Example Business Ltd"

    def test_update_rejects_business_account_without_business_name(self):
        details = create_details()

        with pytest.raises(ValidationError):
            BankAccountDetailsService.update(
                details.pk,
                data={"is_business_account": True},
            )

        details.refresh_from_db()
        assert details.is_business_account is False

    def test_update_rejects_business_name_for_personal_account(self):
        details = create_details()

        with pytest.raises(ValidationError):
            BankAccountDetailsService.update(
                details.pk,
                data={"business_name": "Not permitted"},
            )

        details.refresh_from_db()
        assert details.business_name == ""

    def test_update_rejects_empty_data(self):
        details = create_details()

        with pytest.raises(ValidationError):
            BankAccountDetailsService.update(details.pk, data={})

    def test_update_rejects_protected_account_number_fields(self):
        details = create_details()

        protected_updates = [
            {"account_number_encrypted": b"replacement"},
            {"account_number_fingerprint": "f" * 64},
            {"account_number_last4": "9999"},
            {"bank_account_payment_method_id": details.bank_account_payment_method_id},
        ]

        for data in protected_updates:
            with pytest.raises(ValidationError):
                BankAccountDetailsService.update(details.pk, data=data)

        details.refresh_from_db()
        assert details.account_number_encrypted
        assert details.account_number_fingerprint != "f" * 64
        assert details.account_number_last4 != "9999"

    def test_update_rejects_sensitive_metadata(self):
        details = create_details()

        with pytest.raises(ValidationError):
            BankAccountDetailsService.update(
                details.pk,
                data={"metadata": {"nested": {"access_key": "secret"}}},
            )

        details.refresh_from_db()
        assert details.metadata == {}

    def test_update_rejects_unknown_fields(self):
        details = create_details()

        with pytest.raises(ValidationError) as exc_info:
            BankAccountDetailsService.update(
                details.pk,
                data={"unknown_field": "value"},
            )

        assert "unknown_field" in exc_info.value.message_dict

    def test_update_raises_does_not_exist_for_missing_record(self):
        with pytest.raises(BankAccountDetails.DoesNotExist):
            BankAccountDetailsService.update(
                UUID(int=0),
                data={"account_holder_name": "Updated Holder"},
            )

    def test_update_does_not_change_encrypted_account_material(self):
        details = create_details()
        original_encrypted = details.account_number_encrypted
        original_fingerprint = details.account_number_fingerprint
        original_last4 = details.account_number_last4

        updated = BankAccountDetailsService.update(
            details.pk,
            data={"account_holder_name": "Updated Holder"},
        )

        assert updated.account_number_encrypted == original_encrypted
        assert updated.account_number_fingerprint == original_fingerprint
        assert updated.account_number_last4 == original_last4

    def test_update_is_atomic(self):
        assert hasattr(BankAccountDetailsService.update, "atomic")


class TestBankAccountDetailsServiceUpdateByRelationship:
    def test_update_by_payment_method_updates_matching_record(self):
        details = create_details()

        updated = BankAccountDetailsService.update_by_payment_method(
            details.bank_account_payment_method.payment_method_id,
            data={"account_holder_name": "Canonical Method Holder"},
        )

        assert updated.pk == details.pk
        assert updated.account_holder_name == "Canonical Method Holder"

    def test_update_by_payment_method_raises_for_missing_record(self):
        with pytest.raises(BankAccountDetails.DoesNotExist):
            BankAccountDetailsService.update_by_payment_method(
                UUID(int=0),
                data={"account_holder_name": "Updated Holder"},
            )

    def test_update_by_bank_account_payment_method_updates_matching_record(self):
        details = create_details()

        updated = (
            BankAccountDetailsService.update_by_bank_account_payment_method(
                details.bank_account_payment_method_id,
                data={"branch_name": "Updated Branch"},
            )
        )

        assert updated.pk == details.pk
        assert updated.branch_name == "Updated Branch"

    def test_update_by_bank_account_payment_method_raises_for_missing_record(self):
        with pytest.raises(BankAccountDetails.DoesNotExist):
            BankAccountDetailsService.update_by_bank_account_payment_method(
                UUID(int=0),
                data={"branch_name": "Updated Branch"},
            )


class TestBankAccountDetailsServiceMetadata:
    def test_update_metadata_merges_by_default(self):
        details = create_details(metadata={"source": "initial", "priority": "normal"})

        updated = BankAccountDetailsService.update_metadata(
            details.pk,
            metadata={"priority": "high", "reviewed": True},
        )

        assert updated.metadata == {
            "source": "initial",
            "priority": "high",
            "reviewed": True,
        }

    def test_update_metadata_replaces_when_merge_is_false(self):
        details = create_details(metadata={"source": "initial", "priority": "normal"})

        updated = BankAccountDetailsService.update_metadata(
            details.pk,
            metadata={"source": "replacement"},
            merge=False,
        )

        assert updated.metadata == {"source": "replacement"}

    def test_update_metadata_accepts_empty_dictionary(self):
        details = create_details(metadata={"source": "initial"})

        updated = BankAccountDetailsService.update_metadata(
            details.pk,
            metadata={},
        )

        assert updated.metadata == {"source": "initial"}

    def test_update_metadata_rejects_non_dictionary(self):
        details = create_details()

        with pytest.raises(ValidationError):
            BankAccountDetailsService.update_metadata(
                details.pk,
                metadata=["invalid"],
            )

    def test_update_metadata_rejects_sensitive_nested_key(self):
        details = create_details(metadata={"source": "initial"})

        with pytest.raises(ValidationError):
            BankAccountDetailsService.update_metadata(
                details.pk,
                metadata={"bank": {"password": "secret"}},
            )

        details.refresh_from_db()
        assert details.metadata == {"source": "initial"}

    def test_update_metadata_rejects_sensitive_key_even_when_merging(self):
        details = create_details(metadata={"source": "initial"})

        with pytest.raises(ValidationError):
            BankAccountDetailsService.update_metadata(
                details.pk,
                metadata={"access_key": "secret"},
            )

    def test_update_metadata_raises_for_missing_record(self):
        with pytest.raises(BankAccountDetails.DoesNotExist):
            BankAccountDetailsService.update_metadata(
                UUID(int=0),
                metadata={"source": "updated"},
            )

    def test_update_metadata_does_not_mutate_existing_dictionary(self):
        original_metadata = {"source": "initial"}
        details = create_details(metadata=original_metadata)

        BankAccountDetailsService.update_metadata(
            details.pk,
            metadata={"reviewed": True},
        )

        assert original_metadata == {"source": "initial"}

    def test_clear_metadata_removes_all_metadata(self):
        details = create_details(metadata={"source": "initial", "reviewed": True})

        updated = BankAccountDetailsService.clear_metadata(details.pk)

        assert updated.metadata == {}
        details.refresh_from_db()
        assert details.metadata == {}

    def test_clear_metadata_raises_for_missing_record(self):
        with pytest.raises(BankAccountDetails.DoesNotExist):
            BankAccountDetailsService.clear_metadata(UUID(int=0))


class TestBankAccountDetailsServiceDelete:
    def test_delete_removes_existing_record(self):
        details = create_details()
        details_id = details.pk
        related_payment_method = details.bank_account_payment_method

        result = BankAccountDetailsService.delete(details_id)

        assert result is True
        assert not BankAccountDetails.objects.filter(pk=details_id).exists()
        assert related_payment_method.__class__.objects.filter(
            pk=related_payment_method.pk
        ).exists()

    def test_delete_returns_false_for_missing_record(self):
        assert BankAccountDetailsService.delete(UUID(int=0)) is False

    def test_delete_does_not_delete_related_bank_account_payment_method(self):
        details = create_details()
        related_id = details.bank_account_payment_method_id

        BankAccountDetailsService.delete(details.pk)

        assert BankAccountDetailsService.MODEL.objects.filter(
            bank_account_payment_method_id=related_id
        ).count() == 0
        assert (
            details.bank_account_payment_method.__class__.objects.filter(
                pk=related_id
            ).exists()
        )


class TestBankAccountDetailsServiceRetrieval:
    def test_get_by_id_returns_matching_record(self):
        details = create_details()

        result = BankAccountDetailsService.get_by_id(details.pk)

        assert result.pk == details.pk

    def test_get_by_id_returns_none_for_missing_record(self):
        assert BankAccountDetailsService.get_by_id(UUID(int=0)) is None

    def test_get_required_returns_matching_record(self):
        details = create_details()

        result = BankAccountDetailsService.get_required(details.pk)

        assert result.pk == details.pk

    def test_get_required_raises_for_missing_record(self):
        with pytest.raises(BankAccountDetails.DoesNotExist):
            BankAccountDetailsService.get_required(UUID(int=0))

    def test_get_by_fingerprint_returns_exact_match(self):
        details = create_details()

        result = BankAccountDetailsService.get_by_fingerprint(
            details.account_number_fingerprint
        )

        assert result.pk == details.pk

    def test_get_by_fingerprint_returns_none_for_missing_fingerprint(self):
        assert BankAccountDetailsService.get_by_fingerprint("f" * 64) is None

    def test_get_by_payment_method_id_returns_matching_record(self):
        details = create_details()

        result = BankAccountDetailsService.get_by_payment_method_id(
            details.bank_account_payment_method.payment_method_id
        )

        assert result.pk == details.pk

    def test_get_by_payment_method_id_returns_none_for_missing_record(self):
        assert (
            BankAccountDetailsService.get_by_payment_method_id(UUID(int=0))
            is None
        )

    def test_get_by_bank_account_payment_method_id_returns_matching_record(self):
        details = create_details()

        result = BankAccountDetailsService.get_by_bank_account_payment_method_id(
            details.bank_account_payment_method_id
        )

        assert result.pk == details.pk

    def test_get_by_bank_account_payment_method_id_returns_none_for_missing_record(
        self,
    ):
        assert (
            BankAccountDetailsService.get_by_bank_account_payment_method_id(
                UUID(int=0)
            )
            is None
        )

    def test_get_by_bank_id_returns_records_for_bank(self):
        details = create_details()

        results = BankAccountDetailsService.get_by_bank_id(
            details.bank_account_payment_method.bank_id
        )

        assert details.pk in set(results.values_list("pk", flat=True))

    def test_get_by_account_type_filters_records(self):
        savings = create_details(account_type=BankAccountDetails.AccountType.SAVINGS)
        create_details(account_type=BankAccountDetails.AccountType.CURRENT)

        results = BankAccountDetailsService.get_by_account_type(
            BankAccountDetails.AccountType.SAVINGS
        )

        assert list(results.values_list("pk", flat=True)) == [savings.pk]

    def test_get_by_currency_filters_case_insensitively(self):
        ngn_details = create_details(currency_code="NGN")
        create_details(currency_code="USD")

        results = BankAccountDetailsService.get_by_currency("ngn")

        assert list(results.values_list("pk", flat=True)) == [ngn_details.pk]

    def test_get_by_currency_returns_empty_queryset_for_invalid_code(self):
        results = BankAccountDetailsService.get_by_currency("INVALID")

        assert results.count() == 0

    def test_get_business_accounts_returns_only_business_accounts(self):
        business = create_details(
            is_business_account=True,
            business_name="Example Business",
        )
        create_details()

        results = BankAccountDetailsService.get_business_accounts()

        assert list(results.values_list("pk", flat=True)) == [business.pk]

    def test_get_personal_accounts_returns_only_personal_accounts(self):
        personal = create_details()
        create_details(
            is_business_account=True,
            business_name="Example Business",
        )

        results = BankAccountDetailsService.get_personal_accounts()

        assert list(results.values_list("pk", flat=True)) == [personal.pk]

    def test_get_available_accounts_returns_queryset(self):
        results = BankAccountDetailsService.get_available_accounts()

        assert hasattr(results, "filter")
        assert hasattr(results, "select_related")

    def test_list_applies_selector_filters(self):
        matching = create_details(
            currency_code="NGN",
            account_type=BankAccountDetails.AccountType.SAVINGS,
        )
        create_details(
            currency_code="USD",
            account_type=BankAccountDetails.AccountType.CURRENT,
        )

        results = BankAccountDetailsService.list(
            currency_code="NGN",
            account_type=BankAccountDetails.AccountType.SAVINGS,
        )

        assert list(results.values_list("pk", flat=True)) == [matching.pk]

    def test_search_matches_account_holder_name(self):
        matching = create_details(account_holder_name="Ada Lovelace")
        create_details(account_holder_name="Grace Hopper")

        results = BankAccountDetailsService.search("ada")

        assert list(results.values_list("pk", flat=True)) == [matching.pk]

    def test_search_matches_branch_code(self):
        matching = create_details(branch_code="LAG-001")
        create_details(branch_code="ABJ-002")

        results = BankAccountDetailsService.search("LAG-001")

        assert list(results.values_list("pk", flat=True)) == [matching.pk]

    def test_count_returns_matching_record_count(self):
        create_details(currency_code="NGN")
        create_details(currency_code="NGN")
        create_details(currency_code="USD")

        assert BankAccountDetailsService.count(currency_code="NGN") == 2

    def test_count_ignores_ordering_and_limit(self):
        create_details(currency_code="NGN")
        create_details(currency_code="NGN")
        create_details(currency_code="NGN")

        result = BankAccountDetailsService.count(
            currency_code="NGN",
            ordering="account_holder_name",
            limit=1,
        )

        assert result == 3

    def test_exists_by_relationship(self):
        details = create_details()

        assert BankAccountDetailsService.exists(
            bank_account_payment_method_id=details.bank_account_payment_method_id
        )

    def test_exists_by_fingerprint(self):
        details = create_details()

        assert BankAccountDetailsService.exists(
            account_number_fingerprint=details.account_number_fingerprint
        )

    def test_exists_returns_false_for_missing_values(self):
        assert BankAccountDetailsService.exists(
            bank_account_payment_method_id=UUID(int=0)
        ) is False

    def test_exists_can_exclude_a_record(self):
        details = create_details()

        assert BankAccountDetailsService.exists(
            account_number_fingerprint=details.account_number_fingerprint,
            exclude_id=details.pk,
        ) is False

    def test_exists_can_match_fingerprint_and_relationship_together(self):
        details = create_details()

        assert BankAccountDetailsService.exists(
            bank_account_payment_method_id=details.bank_account_payment_method_id,
            account_number_fingerprint=details.account_number_fingerprint,
        )

    def test_exists_uses_and_semantics_for_multiple_filters(self):
        details = create_details()

        assert BankAccountDetailsService.exists(
            bank_account_payment_method_id=details.bank_account_payment_method_id,
            account_number_fingerprint="f" * 64,
        ) is False


class TestBankAccountDetailsServiceSecurityBoundaries:
    def test_service_does_not_expose_plaintext_account_number_lookup(self):
        public_methods = {
            name
            for name in dir(BankAccountDetailsService)
            if not name.startswith("_")
        }

        assert "get_by_account_number" not in public_methods
        assert "search_by_account_number" not in public_methods

    def test_service_protects_encrypted_account_material_during_update(self):
        details = create_details()
        original_values = (
            details.account_number_encrypted,
            details.account_number_fingerprint,
            details.account_number_last4,
        )

        with pytest.raises(ValidationError):
            BankAccountDetailsService.update(
                details.pk,
                data={
                    "account_number_encrypted": b"plaintext-or-replacement",
                    "account_number_fingerprint": "b" * 64,
                    "account_number_last4": "4321",
                },
            )

        details.refresh_from_db()
        assert (
            details.account_number_encrypted,
            details.account_number_fingerprint,
            details.account_number_last4,
        ) == original_values

    def test_service_rejects_sensitive_metadata_before_persistence(self):
        details = create_details()

        with pytest.raises(ValidationError):
            BankAccountDetailsService.update_metadata(
                details.pk,
                metadata={
                    "banking": {
                        "credentials": {
                            "password": "must-not-be-stored",
                        },
                    },
                },
            )

        details.refresh_from_db()
        assert details.metadata == {}

    def test_service_accepts_encrypted_bytes_without_decrypting_them(self):
        bank_account_payment_method = BankAccountPaymentMethodFactory()
        encrypted_value = b"\x00\xff\x10encrypted-payload"

        details = BankAccountDetailsService.create(
            bank_account_payment_method=bank_account_payment_method,
            **make_create_data(account_number_encrypted=encrypted_value),
        )

        assert details.account_number_encrypted == encrypted_value