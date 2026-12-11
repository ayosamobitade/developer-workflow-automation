from copy import deepcopy

from django.core.exceptions import ValidationError
from django.test import TestCase

from core.finance.payment_methods.models.alternative_payment_methods.direct_debit_payment_method import (
    DirectDebitPaymentMethod,
)
from core.finance.payment_methods.services.alternative_payment_methods.direct_debit_payment_method_service import (
    DirectDebitPaymentMethodService,
)
from core.finance.payment_methods.tests.factories.alternative_payment_method_details_factory import (
    PaymentMethodFactory,
)


class DirectDebitPaymentMethodServiceTestCase(TestCase):
    """Test direct debit payment method service operations."""

    def setUp(self):
        self.payment_method = PaymentMethodFactory()
        self.second_payment_method = PaymentMethodFactory()

        self.direct_debit = DirectDebitPaymentMethod.objects.create(
            payment_method=self.payment_method,
            debit_scheme=DirectDebitPaymentMethod.DebitScheme.SEPA_CORE,
            account_type=DirectDebitPaymentMethod.AccountType.CHECKING,
            account_holder_type=(
                DirectDebitPaymentMethod.AccountHolderType.INDIVIDUAL
            ),
            account_holder_name="Jane Doe",
            bank_name="Example Bank",
            bank_country="DE",
            currency="EUR",
            masked_account_identifier="****1234",
            branch_name="Central Branch",
            is_recurring_allowed=True,
            metadata={"source": "test", "settings": {"priority": "normal"}},
        )

    def create_direct_debit(self, **overrides):
        """Create a direct debit record with valid default values."""
        data = {
            "payment_method": PaymentMethodFactory(),
            "debit_scheme": DirectDebitPaymentMethod.DebitScheme.SEPA_CORE,
            "account_type": DirectDebitPaymentMethod.AccountType.CHECKING,
            "account_holder_type": (
                DirectDebitPaymentMethod.AccountHolderType.INDIVIDUAL
            ),
            "account_holder_name": "John Smith",
            "bank_name": "Sample Bank",
            "bank_country": "GB",
            "currency": "GBP",
            "masked_account_identifier": "****9876",
            "branch_name": "Main Branch",
            "is_recurring_allowed": True,
            "metadata": {},
        }
        data.update(overrides)
        return DirectDebitPaymentMethod.objects.create(**data)

    def assert_validation_error(self, callable_, *args, **kwargs):
        with self.assertRaises(ValidationError):
            callable_(*args, **kwargs)

    # ------------------------------------------------------------------
    # Creation
    # ------------------------------------------------------------------

    def test_create_with_payment_method_instance(self):
        payment_method = PaymentMethodFactory()

        result = DirectDebitPaymentMethodService.create(
            payment_method=payment_method,
            debit_scheme=DirectDebitPaymentMethod.DebitScheme.ACH,
            account_type=DirectDebitPaymentMethod.AccountType.CHECKING,
            account_holder_type=(
                DirectDebitPaymentMethod.AccountHolderType.INDIVIDUAL
            ),
            account_holder_name="Alice Example",
            bank_country="US",
            currency="USD",
        )

        self.assertIsInstance(result, DirectDebitPaymentMethod)
        self.assertEqual(result.payment_method, payment_method)
        self.assertEqual(result.debit_scheme, "ACH")
        self.assertEqual(result.account_holder_name, "Alice Example")
        self.assertTrue(
            DirectDebitPaymentMethod.objects.filter(pk=result.pk).exists()
        )

    def test_create_with_payment_method_id(self):
        payment_method = PaymentMethodFactory()

        result = DirectDebitPaymentMethodService.create(
            payment_method_id=payment_method.pk,
            debit_scheme=DirectDebitPaymentMethod.DebitScheme.BACS,
            account_holder_name="Account Holder",
        )

        self.assertEqual(result.payment_method_id, payment_method.pk)
        self.assertTrue(
            DirectDebitPaymentMethod.objects.filter(pk=result.pk).exists()
        )

    def test_create_normalizes_model_fields(self):
        result = DirectDebitPaymentMethodService.create(
            payment_method=PaymentMethodFactory(),
            debit_scheme=DirectDebitPaymentMethod.DebitScheme.SEPA_CORE,
            account_holder_name="  Alice Example  ",
            bank_name="  Example Bank  ",
            bank_country=" de ",
            currency=" eur ",
            branch_name="  City Branch  ",
            masked_account_identifier="  ****4567  ",
        )

        self.assertEqual(result.account_holder_name, "Alice Example")
        self.assertEqual(result.bank_name, "Example Bank")
        self.assertEqual(result.bank_country, "DE")
        self.assertEqual(result.currency, "EUR")
        self.assertEqual(result.branch_name, "City Branch")
        self.assertEqual(result.masked_account_identifier, "****4567")

    def test_create_with_other_scheme_requires_custom_scheme_name(self):
        self.assert_validation_error(
            DirectDebitPaymentMethodService.create,
            payment_method=PaymentMethodFactory(),
            debit_scheme=DirectDebitPaymentMethod.DebitScheme.OTHER,
            account_holder_name="Account Holder",
        )

    def test_create_with_other_scheme_and_custom_name(self):
        result = DirectDebitPaymentMethodService.create(
            payment_method=PaymentMethodFactory(),
            debit_scheme=DirectDebitPaymentMethod.DebitScheme.OTHER,
            debit_scheme_name="  Regional Debit Network  ",
            account_holder_name="Account Holder",
        )

        self.assertEqual(
            result.debit_scheme_name,
            "Regional Debit Network",
        )
        self.assertEqual(
            result.scheme_display_name,
            "Regional Debit Network",
        )

    def test_create_requires_data(self):
        self.assert_validation_error(
            DirectDebitPaymentMethodService.create,
        )

    def test_create_requires_central_payment_method(self):
        self.assert_validation_error(
            DirectDebitPaymentMethodService.create,
            debit_scheme=DirectDebitPaymentMethod.DebitScheme.SEPA_CORE,
            account_holder_name="Account Holder",
        )

    def test_create_rejects_null_payment_method(self):
        self.assert_validation_error(
            DirectDebitPaymentMethodService.create,
            payment_method=None,
            debit_scheme=DirectDebitPaymentMethod.DebitScheme.SEPA_CORE,
            account_holder_name="Account Holder",
        )

    def test_create_rejects_protected_fields(self):
        for field, value in (
            ("id", "custom-id"),
            ("pk", "custom-pk"),
            ("created_at", self.direct_debit.created_at),
            ("updated_at", self.direct_debit.updated_at),
        ):
            with self.subTest(field=field):
                self.assert_validation_error(
                    DirectDebitPaymentMethodService.create,
                    payment_method=PaymentMethodFactory(),
                    account_holder_name="Account Holder",
                    **{field: value},
                )

    def test_create_rejects_unsupported_fields(self):
        self.assert_validation_error(
            DirectDebitPaymentMethodService.create,
            payment_method=PaymentMethodFactory(),
            account_holder_name="Account Holder",
            unsupported_field="value",
        )

    def test_create_rejects_raw_account_number_field(self):
        self.assert_validation_error(
            DirectDebitPaymentMethodService.create,
            payment_method=PaymentMethodFactory(),
            account_holder_name="Account Holder",
            account_number="123456789",
        )

    def test_create_rejects_routing_credentials_field(self):
        self.assert_validation_error(
            DirectDebitPaymentMethodService.create,
            payment_method=PaymentMethodFactory(),
            account_holder_name="Account Holder",
            routing_number="123456789",
        )

    def test_create_rejects_authentication_secret_field(self):
        self.assert_validation_error(
            DirectDebitPaymentMethodService.create,
            payment_method=PaymentMethodFactory(),
            account_holder_name="Account Holder",
            banking_password="not-allowed",
        )

    def test_create_rejects_invalid_country_code(self):
        self.assert_validation_error(
            DirectDebitPaymentMethodService.create,
            payment_method=PaymentMethodFactory(),
            debit_scheme=DirectDebitPaymentMethod.DebitScheme.SEPA_CORE,
            account_holder_name="Account Holder",
            bank_country="USA",
        )

    def test_create_rejects_invalid_currency_code(self):
        self.assert_validation_error(
            DirectDebitPaymentMethodService.create,
            payment_method=PaymentMethodFactory(),
            debit_scheme=DirectDebitPaymentMethod.DebitScheme.SEPA_CORE,
            account_holder_name="Account Holder",
            currency="EURO",
        )

    def test_create_rejects_whitespace_only_account_holder_name(self):
        self.assert_validation_error(
            DirectDebitPaymentMethodService.create,
            payment_method=PaymentMethodFactory(),
            debit_scheme=DirectDebitPaymentMethod.DebitScheme.SEPA_CORE,
            account_holder_name="   ",
        )

    def test_create_rejects_duplicate_payment_method(self):
        self.assert_validation_error(
            DirectDebitPaymentMethodService.create,
            payment_method=self.payment_method,
            debit_scheme=DirectDebitPaymentMethod.DebitScheme.SEPA_CORE,
            account_holder_name="Another Account Holder",
        )

    # ------------------------------------------------------------------
    # Update
    # ------------------------------------------------------------------

    def test_update_changes_multiple_fields(self):
        result = DirectDebitPaymentMethodService.update(
            self.direct_debit.pk,
            account_holder_name="Updated Holder",
            bank_name="Updated Bank",
            bank_country="FR",
            currency="EUR",
            branch_name="Updated Branch",
        )

        self.assertEqual(result.pk, self.direct_debit.pk)
        self.assertEqual(result.account_holder_name, "Updated Holder")
        self.assertEqual(result.bank_name, "Updated Bank")
        self.assertEqual(result.bank_country, "FR")
        self.assertEqual(result.currency, "EUR")
        self.assertEqual(result.branch_name, "Updated Branch")

        self.direct_debit.refresh_from_db()
        self.assertEqual(self.direct_debit.bank_country, "FR")

    def test_update_can_change_payment_method(self):
        result = DirectDebitPaymentMethodService.update(
            self.direct_debit.pk,
            payment_method=self.second_payment_method,
        )

        self.assertEqual(
            result.payment_method_id,
            self.second_payment_method.pk,
        )

    def test_update_can_change_payment_method_id(self):
        result = DirectDebitPaymentMethodService.update(
            self.direct_debit.pk,
            payment_method_id=self.second_payment_method.pk,
        )

        self.assertEqual(
            result.payment_method_id,
            self.second_payment_method.pk,
        )

    def test_update_rejects_empty_data(self):
        self.assert_validation_error(
            DirectDebitPaymentMethodService.update,
            self.direct_debit.pk,
        )

    def test_update_rejects_none_id(self):
        self.assert_validation_error(
            DirectDebitPaymentMethodService.update,
            None,
            account_holder_name="Updated Holder",
        )

    def test_update_rejects_protected_fields(self):
        self.assert_validation_error(
            DirectDebitPaymentMethodService.update,
            self.direct_debit.pk,
            id="another-id",
        )

    def test_update_rejects_unsupported_fields(self):
        self.assert_validation_error(
            DirectDebitPaymentMethodService.update,
            self.direct_debit.pk,
            unsupported_field="value",
        )

    def test_update_rejects_sensitive_field_names(self):
        sensitive_fields = (
            "account_number",
            "routing_code",
            "iban",
            "swift",
            "password",
            "pin",
            "cvv",
            "security_code",
            "access_token",
        )

        for field in sensitive_fields:
            with self.subTest(field=field):
                self.assert_validation_error(
                    DirectDebitPaymentMethodService.update,
                    self.direct_debit.pk,
                    **{field: "sensitive-value"},
                )

    def test_update_rejects_invalid_country_code(self):
        self.assert_validation_error(
            DirectDebitPaymentMethodService.update,
            self.direct_debit.pk,
            bank_country="Germany",
        )

    def test_update_rejects_invalid_currency_code(self):
        self.assert_validation_error(
            DirectDebitPaymentMethodService.update,
            self.direct_debit.pk,
            currency="EURO",
        )

    def test_update_rejects_whitespace_only_account_holder_name(self):
        self.assert_validation_error(
            DirectDebitPaymentMethodService.update,
            self.direct_debit.pk,
            account_holder_name="   ",
        )

    def test_update_rejects_other_scheme_without_custom_name(self):
        self.assert_validation_error(
            DirectDebitPaymentMethodService.update,
            self.direct_debit.pk,
            debit_scheme=DirectDebitPaymentMethod.DebitScheme.OTHER,
        )

    def test_update_accepts_other_scheme_with_custom_name(self):
        result = DirectDebitPaymentMethodService.update(
            self.direct_debit.pk,
            debit_scheme=DirectDebitPaymentMethod.DebitScheme.OTHER,
            debit_scheme_name="Custom Clearing Network",
        )

        self.assertEqual(result.debit_scheme, "OTHER")
        self.assertEqual(
            result.debit_scheme_name,
            "Custom Clearing Network",
        )

    def test_update_rejects_duplicate_payment_method_assignment(self):
        other_record = self.create_direct_debit(
            payment_method=self.second_payment_method,
        )

        self.assert_validation_error(
            DirectDebitPaymentMethodService.update,
            self.direct_debit.pk,
            payment_method=other_record.payment_method,
        )

    def test_update_missing_record_raises_does_not_exist(self):
        with self.assertRaises(DirectDebitPaymentMethod.DoesNotExist):
            DirectDebitPaymentMethodService.update(
                "00000000-0000-0000-0000-000000000000",
                account_holder_name="Updated Holder",
            )

    # ------------------------------------------------------------------
    # Delete
    # ------------------------------------------------------------------

    def test_delete_removes_direct_debit_details(self):
        direct_debit_id = self.direct_debit.pk
        payment_method_id = self.direct_debit.payment_method_id

        result = DirectDebitPaymentMethodService.delete(direct_debit_id)

        self.assertTrue(result)
        self.assertFalse(
            DirectDebitPaymentMethod.objects.filter(
                pk=direct_debit_id
            ).exists()
        )
        self.assertTrue(
            self.payment_method.__class__.objects.filter(
                pk=payment_method_id
            ).exists()
        )

    def test_delete_missing_record_raises_does_not_exist(self):
        with self.assertRaises(DirectDebitPaymentMethod.DoesNotExist):
            DirectDebitPaymentMethodService.delete(
                "00000000-0000-0000-0000-000000000000"
            )

    def test_delete_none_id_raises_validation_error(self):
        self.assert_validation_error(
            DirectDebitPaymentMethodService.delete,
            None,
        )

    # ------------------------------------------------------------------
    # Recurring collection permission
    # ------------------------------------------------------------------

    def test_set_recurring_allowed_true(self):
        result = DirectDebitPaymentMethodService.set_recurring_allowed(
            self.direct_debit.pk,
            True,
        )

        self.assertTrue(result.is_recurring_allowed)

        self.direct_debit.refresh_from_db()
        self.assertTrue(self.direct_debit.is_recurring_allowed)

    def test_set_recurring_allowed_false(self):
        result = DirectDebitPaymentMethodService.set_recurring_allowed(
            self.direct_debit.pk,
            False,
        )

        self.assertFalse(result.is_recurring_allowed)

        self.direct_debit.refresh_from_db()
        self.assertFalse(self.direct_debit.is_recurring_allowed)

    def test_set_recurring_allowed_rejects_non_boolean(self):
        invalid_values = ("true", 1, 0, None, [], {})

        for value in invalid_values:
            with self.subTest(value=value):
                self.assert_validation_error(
                    DirectDebitPaymentMethodService.set_recurring_allowed,
                    self.direct_debit.pk,
                    value,
                )

    def test_set_recurring_allowed_missing_record_raises(self):
        with self.assertRaises(DirectDebitPaymentMethod.DoesNotExist):
            DirectDebitPaymentMethodService.set_recurring_allowed(
                "00000000-0000-0000-0000-000000000000",
                False,
            )

    # ------------------------------------------------------------------
    # Metadata
    # ------------------------------------------------------------------

    def test_update_metadata_merges_by_default(self):
        result = DirectDebitPaymentMethodService.update_metadata(
            self.direct_debit.pk,
            {"new_key": "new-value"},
        )

        self.assertEqual(result.metadata["source"], "test")
        self.assertEqual(result.metadata["new_key"], "new-value")
        self.assertEqual(
            result.metadata["settings"],
            {"priority": "normal"},
        )

    def test_update_metadata_replaces_when_merge_is_false(self):
        result = DirectDebitPaymentMethodService.update_metadata(
            self.direct_debit.pk,
            {"replacement": True},
            merge=False,
        )

        self.assertEqual(result.metadata, {"replacement": True})

    def test_update_metadata_rejects_non_dictionary(self):
        invalid_values = (None, [], (), "metadata", 123)

        for value in invalid_values:
            with self.subTest(value=value):
                self.assert_validation_error(
                    DirectDebitPaymentMethodService.update_metadata,
                    self.direct_debit.pk,
                    value,
                )

    def test_update_metadata_rejects_invalid_merge_argument(self):
        self.assert_validation_error(
            DirectDebitPaymentMethodService.update_metadata,
            self.direct_debit.pk,
            {"new_key": "value"},
            merge="yes",
        )

    def test_update_metadata_rejects_non_string_keys(self):
        self.assert_validation_error(
            DirectDebitPaymentMethodService.update_metadata,
            self.direct_debit.pk,
            {123: "invalid-key"},
        )

    def test_update_metadata_rejects_sensitive_top_level_keys(self):
        sensitive_keys = (
            "account_number",
            "routing_number",
            "iban",
            "swift",
            "password",
            "pin",
            "cvv",
            "security_code",
            "access_token",
        )

        for key in sensitive_keys:
            with self.subTest(key=key):
                self.assert_validation_error(
                    DirectDebitPaymentMethodService.update_metadata,
                    self.direct_debit.pk,
                    {key: "sensitive-value"},
                )

    def test_update_metadata_rejects_sensitive_nested_keys(self):
        self.assert_validation_error(
            DirectDebitPaymentMethodService.update_metadata,
            self.direct_debit.pk,
            {
                "configuration": {
                    "banking": {
                        "account_number": "123456789",
                    }
                }
            },
        )

    def test_update_metadata_does_not_mutate_input_dictionary(self):
        metadata = {
            "configuration": {
                "region": "EU",
                "options": ["one", "two"],
            }
        }
        original_metadata = deepcopy(metadata)

        DirectDebitPaymentMethodService.update_metadata(
            self.direct_debit.pk,
            metadata,
        )

        self.assertEqual(metadata, original_metadata)

    def test_update_metadata_does_not_share_nested_input_references(self):
        metadata = {
            "configuration": {
                "region": "EU",
                "options": ["one", "two"],
            }
        }

        result = DirectDebitPaymentMethodService.update_metadata(
            self.direct_debit.pk,
            metadata,
            merge=False,
        )

        metadata["configuration"]["options"].append("three")

        self.assertEqual(
            result.metadata["configuration"]["options"],
            ["one", "two"],
        )

    def test_update_metadata_preserves_existing_metadata_on_validation_error(
        self,
    ):
        original_metadata = deepcopy(self.direct_debit.metadata)

        self.assert_validation_error(
            DirectDebitPaymentMethodService.update_metadata,
            self.direct_debit.pk,
            {"account_number": "123456789"},
        )

        self.direct_debit.refresh_from_db()
        self.assertEqual(self.direct_debit.metadata, original_metadata)

    def test_clear_metadata_removes_all_metadata(self):
        result = DirectDebitPaymentMethodService.clear_metadata(
            self.direct_debit.pk
        )

        self.assertEqual(result.metadata, {})

        self.direct_debit.refresh_from_db()
        self.assertEqual(self.direct_debit.metadata, {})

    def test_clear_metadata_missing_record_raises(self):
        with self.assertRaises(DirectDebitPaymentMethod.DoesNotExist):
            DirectDebitPaymentMethodService.clear_metadata(
                "00000000-0000-0000-0000-000000000000"
            )

    # ------------------------------------------------------------------
    # Bank display details
    # ------------------------------------------------------------------

    def test_update_bank_details_updates_all_supported_fields(self):
        result = DirectDebitPaymentMethodService.update_bank_details(
            self.direct_debit.pk,
            bank_name="  New Bank  ",
            bank_country=" us ",
            branch_name="  New Branch  ",
            currency=" usd ",
            masked_account_identifier="  ****5678  ",
        )

        self.assertEqual(result.bank_name, "New Bank")
        self.assertEqual(result.bank_country, "US")
        self.assertEqual(result.branch_name, "New Branch")
        self.assertEqual(result.currency, "USD")
        self.assertEqual(
            result.masked_account_identifier,
            "****5678",
        )

    def test_update_bank_details_updates_only_supplied_fields(self):
        original_branch = self.direct_debit.branch_name
        original_currency = self.direct_debit.currency

        result = DirectDebitPaymentMethodService.update_bank_details(
            self.direct_debit.pk,
            bank_name="Replacement Bank",
        )

        self.assertEqual(result.bank_name, "Replacement Bank")
        self.assertEqual(result.branch_name, original_branch)
        self.assertEqual(result.currency, original_currency)

    def test_update_bank_details_rejects_empty_arguments(self):
        self.assert_validation_error(
            DirectDebitPaymentMethodService.update_bank_details,
            self.direct_debit.pk,
        )

    def test_update_bank_details_rejects_invalid_country(self):
        self.assert_validation_error(
            DirectDebitPaymentMethodService.update_bank_details,
            self.direct_debit.pk,
            bank_country="Germany",
        )

    def test_update_bank_details_rejects_invalid_currency(self):
        self.assert_validation_error(
            DirectDebitPaymentMethodService.update_bank_details,
            self.direct_debit.pk,
            currency="EURO",
        )

    def test_update_bank_details_rejects_raw_account_number_argument(self):
        self.assert_validation_error(
            DirectDebitPaymentMethodService.update_bank_details,
            self.direct_debit.pk,
            account_number="123456789",
        )

    def test_update_bank_details_missing_record_raises(self):
        with self.assertRaises(DirectDebitPaymentMethod.DoesNotExist):
            DirectDebitPaymentMethodService.update_bank_details(
                "00000000-0000-0000-0000-000000000000",
                bank_name="Replacement Bank",
            )

    # ------------------------------------------------------------------
    # Account holder details
    # ------------------------------------------------------------------

    def test_update_account_holder_updates_all_supported_fields(self):
        result = DirectDebitPaymentMethodService.update_account_holder(
            self.direct_debit.pk,
            account_holder_name="  Business Account  ",
            account_holder_type=(
                DirectDebitPaymentMethod.AccountHolderType.BUSINESS
            ),
            account_type=DirectDebitPaymentMethod.AccountType.BUSINESS,
        )

        self.assertEqual(result.account_holder_name, "Business Account")
        self.assertEqual(result.account_holder_type, "BUSINESS")
        self.assertEqual(result.account_type, "BUSINESS")

    def test_update_account_holder_updates_only_supplied_fields(self):
        original_type = self.direct_debit.account_holder_type
        original_account_type = self.direct_debit.account_type

        result = DirectDebitPaymentMethodService.update_account_holder(
            self.direct_debit.pk,
            account_holder_name="Updated Individual",
        )

        self.assertEqual(
            result.account_holder_name,
            "Updated Individual",
        )
        self.assertEqual(result.account_holder_type, original_type)
        self.assertEqual(result.account_type, original_account_type)

    def test_update_account_holder_rejects_empty_arguments(self):
        self.assert_validation_error(
            DirectDebitPaymentMethodService.update_account_holder,
            self.direct_debit.pk,
        )

    def test_update_account_holder_rejects_whitespace_name(self):
        self.assert_validation_error(
            DirectDebitPaymentMethodService.update_account_holder,
            self.direct_debit.pk,
            account_holder_name="   ",
        )

    def test_update_account_holder_missing_record_raises(self):
        with self.assertRaises(DirectDebitPaymentMethod.DoesNotExist):
            DirectDebitPaymentMethodService.update_account_holder(
                "00000000-0000-0000-0000-000000000000",
                account_holder_name="Updated Holder",
            )

    # ------------------------------------------------------------------
    # Debit scheme
    # ------------------------------------------------------------------

    def test_update_debit_scheme_to_predefined_scheme(self):
        result = DirectDebitPaymentMethodService.update_debit_scheme(
            self.direct_debit.pk,
            debit_scheme=DirectDebitPaymentMethod.DebitScheme.ACH,
        )

        self.assertEqual(result.debit_scheme, "ACH")

    def test_update_debit_scheme_to_other_requires_custom_name(self):
        self.assert_validation_error(
            DirectDebitPaymentMethodService.update_debit_scheme,
            self.direct_debit.pk,
            debit_scheme=DirectDebitPaymentMethod.DebitScheme.OTHER,
        )

    def test_update_debit_scheme_to_other_with_custom_name(self):
        result = DirectDebitPaymentMethodService.update_debit_scheme(
            self.direct_debit.pk,
            debit_scheme=DirectDebitPaymentMethod.DebitScheme.OTHER,
            debit_scheme_name="Custom Network",
        )

        self.assertEqual(result.debit_scheme, "OTHER")
        self.assertEqual(result.debit_scheme_name, "Custom Network")

    def test_update_debit_scheme_rejects_invalid_scheme(self):
        self.assert_validation_error(
            DirectDebitPaymentMethodService.update_debit_scheme,
            self.direct_debit.pk,
            debit_scheme="INVALID_SCHEME",
        )

    def test_update_debit_scheme_missing_record_raises(self):
        with self.assertRaises(DirectDebitPaymentMethod.DoesNotExist):
            DirectDebitPaymentMethodService.update_debit_scheme(
                "00000000-0000-0000-0000-000000000000",
                debit_scheme=DirectDebitPaymentMethod.DebitScheme.ACH,
            )

    # ------------------------------------------------------------------
    # Read operations
    # ------------------------------------------------------------------

    def test_get_by_id_returns_record(self):
        result = DirectDebitPaymentMethodService.get_by_id(
            self.direct_debit.pk
        )

        self.assertEqual(result, self.direct_debit)

    def test_get_by_id_returns_none_for_missing_record(self):
        result = DirectDebitPaymentMethodService.get_by_id(
            "00000000-0000-0000-0000-000000000000"
        )

        self.assertIsNone(result)

    def test_get_by_payment_method_returns_record(self):
        result = DirectDebitPaymentMethodService.get_by_payment_method(
            self.payment_method
        )

        self.assertEqual(result, self.direct_debit)

    def test_get_by_payment_method_returns_none_when_not_found(self):
        payment_method = PaymentMethodFactory()

        result = DirectDebitPaymentMethodService.get_by_payment_method(
            payment_method
        )

        self.assertIsNone(result)

    def test_get_by_payment_method_id_returns_record(self):
        result = DirectDebitPaymentMethodService.get_by_payment_method_id(
            self.payment_method.pk
        )

        self.assertEqual(result, self.direct_debit)

    def test_get_by_payment_method_id_returns_none_when_not_found(self):
        payment_method = PaymentMethodFactory()

        result = DirectDebitPaymentMethodService.get_by_payment_method_id(
            payment_method.pk
        )

        self.assertIsNone(result)

    def test_get_by_payment_method_accepts_none(self):
        result = DirectDebitPaymentMethodService.get_by_payment_method(None)

        self.assertIsNone(result)

    # ------------------------------------------------------------------
    # Internal validation helpers
    # ------------------------------------------------------------------

    def test_validate_fields_accepts_all_writable_fields(self):
        values = {
            "payment_method": self.payment_method,
            "payment_method_id": self.payment_method.pk,
            "debit_scheme": "SEPA_CORE",
            "debit_scheme_name": "",
            "account_type": "CHECKING",
            "account_holder_type": "INDIVIDUAL",
            "account_holder_name": "Account Holder",
            "bank_name": "Example Bank",
            "bank_country": "DE",
            "currency": "EUR",
            "masked_account_identifier": "****1234",
            "branch_name": "Main Branch",
            "is_recurring_allowed": True,
            "metadata": {},
        }

        result = DirectDebitPaymentMethodService._validate_fields(values)

        self.assertIsNone(result)

    def test_validate_fields_rejects_non_dictionary(self):
        for value in (None, [], (), "invalid"):
            with self.subTest(value=value):
                self.assert_validation_error(
                    DirectDebitPaymentMethodService._validate_fields,
                    value,
                )

    def test_validate_fields_rejects_non_string_field_names(self):
        self.assert_validation_error(
            DirectDebitPaymentMethodService._validate_fields,
            {123: "value"},
        )

    def test_validate_fields_rejects_protected_fields(self):
        for field in DirectDebitPaymentMethodService.PROTECTED_FIELDS:
            with self.subTest(field=field):
                self.assert_validation_error(
                    DirectDebitPaymentMethodService._validate_fields,
                    {field: "value"},
                )

    def test_validate_fields_rejects_unsupported_fields(self):
        self.assert_validation_error(
            DirectDebitPaymentMethodService._validate_fields,
            {"unknown_field": "value"},
        )

    def test_validate_metadata_accepts_nested_non_sensitive_data(self):
        metadata = {
            "integration": {
                "region": "EU",
                "features": ["core", "recurring"],
            },
            "source": "customer_portal",
        }

        result = DirectDebitPaymentMethodService._validate_metadata(
            metadata
        )

        self.assertIsNone(result)

    def test_validate_metadata_rejects_non_dictionary(self):
        for value in (None, [], (), "invalid", 123):
            with self.subTest(value=value):
                self.assert_validation_error(
                    DirectDebitPaymentMethodService._validate_metadata,
                    value,
                )

    def test_validate_metadata_rejects_non_string_keys(self):
        self.assert_validation_error(
            DirectDebitPaymentMethodService._validate_metadata,
            {123: "value"},
        )

    def test_validate_metadata_rejects_sensitive_nested_key(self):
        self.assert_validation_error(
            DirectDebitPaymentMethodService._validate_metadata,
            {
                "payment": {
                    "credentials": {
                        "secret": "not-allowed",
                    }
                }
            },
        )

    # ------------------------------------------------------------------
    # Model integration and persistence
    # ------------------------------------------------------------------

    def test_service_operations_preserve_central_payment_method(self):
        payment_method_id = self.direct_debit.payment_method_id

        DirectDebitPaymentMethodService.set_recurring_allowed(
            self.direct_debit.pk,
            False,
        )
        DirectDebitPaymentMethodService.update_metadata(
            self.direct_debit.pk,
            {"reviewed": True},
        )

        self.assertTrue(
            self.payment_method.__class__.objects.filter(
                pk=payment_method_id
            ).exists()
        )

        self.direct_debit.refresh_from_db()
        self.assertEqual(
            self.direct_debit.payment_method_id,
            payment_method_id,
        )

    def test_update_does_not_change_primary_key(self):
        original_id = self.direct_debit.pk

        result = DirectDebitPaymentMethodService.update(
            original_id,
            bank_name="Updated Bank",
        )

        self.assertEqual(result.pk, original_id)

    def test_update_persists_changes_after_refresh(self):
        DirectDebitPaymentMethodService.update(
            self.direct_debit.pk,
            account_holder_name="Persisted Holder",
            bank_country="CA",
        )

        self.direct_debit.refresh_from_db()

        self.assertEqual(
            self.direct_debit.account_holder_name,
            "Persisted Holder",
        )
        self.assertEqual(self.direct_debit.bank_country, "CA")

    def test_service_returns_model_instances_for_mutations(self):
        operations = (
            DirectDebitPaymentMethodService.set_recurring_allowed(
                self.direct_debit.pk,
                False,
            ),
            DirectDebitPaymentMethodService.update_metadata(
                self.direct_debit.pk,
                {"updated": True},
            ),
            DirectDebitPaymentMethodService.clear_metadata(
                self.direct_debit.pk
            ),
            DirectDebitPaymentMethodService.update_bank_details(
                self.direct_debit.pk,
                bank_name="Changed Bank",
            ),
            DirectDebitPaymentMethodService.update_account_holder(
                self.direct_debit.pk,
                account_holder_name="Changed Holder",
            ),
            DirectDebitPaymentMethodService.update_debit_scheme(
                self.direct_debit.pk,
                debit_scheme=DirectDebitPaymentMethod.DebitScheme.BACS,
            ),
        )

        for result in operations:
            with self.subTest(result=result):
                self.assertIsInstance(result, DirectDebitPaymentMethod)