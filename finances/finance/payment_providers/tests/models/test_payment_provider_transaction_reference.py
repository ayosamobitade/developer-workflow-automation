import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_transactions.payment_provider_transaction_reference import (
    PaymentProviderTransactionReference,
)
from core.finance.payment_providers.tests.factories.payment_provider_transaction_factory import (
    PaymentProviderTransactionFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_transaction_reference_factory import (
    PaymentProviderTransactionReferenceFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentProviderTransactionReferenceFactory:
    def test_factory_creates_valid_reference(self):
        reference = PaymentProviderTransactionReferenceFactory()

        assert reference.pk is not None
        assert reference.transaction_id is not None
        assert reference.reference_type == (
            PaymentProviderTransactionReference.ReferenceType.PROVIDER
        )
        assert reference.value
        assert reference.metadata == {}

    def test_factory_supports_custom_values(self):
        reference = PaymentProviderTransactionReferenceFactory(
            reference_type=PaymentProviderTransactionReference.ReferenceType.MERCHANT,
            value="merchant-order-123",
            source="Merchant Platform",
            description="Merchant order reference",
            is_primary=True,
            metadata={"order_id": "123"},
        )

        assert reference.reference_type == (
            PaymentProviderTransactionReference.ReferenceType.MERCHANT
        )
        assert reference.value == "merchant-order-123"
        assert reference.source == "Merchant Platform"
        assert reference.description == "Merchant order reference"
        assert reference.is_primary is True
        assert reference.metadata == {"order_id": "123"}


class TestPaymentProviderTransactionReferenceModel:
    def test_creates_reference_with_default_values(self):
        reference = PaymentProviderTransactionReferenceFactory()

        assert reference.reference_type == (
            PaymentProviderTransactionReference.ReferenceType.PROVIDER
        )
        assert reference.is_primary is False
        assert reference.metadata == {}
        assert reference.created_at is not None
        assert reference.updated_at is not None

    def test_uses_uuid_primary_key(self):
        reference = PaymentProviderTransactionReferenceFactory()

        assert reference.pk is not None
        assert reference.pk.version == 4

    def test_string_representation(self):
        reference = PaymentProviderTransactionReferenceFactory(
            value="provider-txn-456",
        )

        assert str(reference) == (
            f"{reference.transaction.reference} - "
            f"{reference.reference_type}: provider-txn-456"
        )

    def test_transaction_reverse_relationship(self):
        reference = PaymentProviderTransactionReferenceFactory()

        assert reference in reference.transaction.references.all()

    def test_supports_every_reference_type(self):
        for reference_type, _label in (
            PaymentProviderTransactionReference.ReferenceType.choices
        ):
            reference = PaymentProviderTransactionReferenceFactory(
                transaction=PaymentProviderTransactionFactory(),
                reference_type=reference_type,
            )

            assert reference.reference_type == reference_type

    def test_normalizes_value_source_and_description_on_save(self):
        reference = PaymentProviderTransactionReferenceFactory.build(
            value="  provider-reference-789  ",
            source="  Payment Gateway  ",
            description="  External transaction identifier  ",
        )

        reference.save()

        reference.refresh_from_db()

        assert reference.value == "provider-reference-789"
        assert reference.source == "Payment Gateway"
        assert reference.description == "External transaction identifier"

    def test_rejects_whitespace_only_value(self):
        reference = PaymentProviderTransactionReferenceFactory.build(
            value="   ",
        )

        with pytest.raises(ValidationError) as exc_info:
            reference.save()

        assert "value" in exc_info.value.message_dict

    def test_rejects_empty_value(self):
        reference = PaymentProviderTransactionReferenceFactory.build(
            value="",
        )

        with pytest.raises(ValidationError) as exc_info:
            reference.save()

        assert "value" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "metadata",
        [
            None,
            [],
            "invalid",
            123,
            True,
        ],
    )
    def test_rejects_non_dictionary_metadata(self, metadata):
        reference = PaymentProviderTransactionReferenceFactory.build(
            metadata=metadata,
        )

        with pytest.raises(ValidationError) as exc_info:
            reference.save()

        assert "metadata" in exc_info.value.message_dict

    def test_accepts_dictionary_metadata(self):
        metadata = {
            "provider_code": "TXN-123",
            "reconciliation": {
                "batch": "BATCH-001",
                "matched": True,
            },
        }

        reference = PaymentProviderTransactionReferenceFactory(
            metadata=metadata,
        )

        assert reference.metadata == metadata

    def test_blank_optional_fields_are_valid(self):
        reference = PaymentProviderTransactionReferenceFactory(
            source="",
            description="",
        )

        assert reference.source == ""
        assert reference.description == ""

    def test_reference_type_properties(self):
        expected_properties = {
            PaymentProviderTransactionReference.ReferenceType.PROVIDER: (
                "is_provider_reference"
            ),
            PaymentProviderTransactionReference.ReferenceType.MERCHANT: (
                "is_merchant_reference"
            ),
            PaymentProviderTransactionReference.ReferenceType.CUSTOMER: (
                "is_customer_reference"
            ),
            PaymentProviderTransactionReference.ReferenceType.IDEMPOTENCY: (
                "is_idempotency_reference"
            ),
        }

        for reference_type, property_name in expected_properties.items():
            reference = PaymentProviderTransactionReferenceFactory(
                transaction=PaymentProviderTransactionFactory(),
                reference_type=reference_type,
            )

            assert getattr(reference, property_name) is True

    def test_reference_type_properties_are_false_for_other_types(self):
        reference = PaymentProviderTransactionReferenceFactory(
            reference_type=PaymentProviderTransactionReference.ReferenceType.OTHER,
        )

        assert reference.is_provider_reference is False
        assert reference.is_merchant_reference is False
        assert reference.is_customer_reference is False
        assert reference.is_idempotency_reference is False

    def test_allows_multiple_references_for_same_transaction(self):
        transaction_instance = PaymentProviderTransactionFactory()

        first = PaymentProviderTransactionReferenceFactory(
            transaction=transaction_instance,
            reference_type=PaymentProviderTransactionReference.ReferenceType.PROVIDER,
            value="provider-reference-001",
        )
        second = PaymentProviderTransactionReferenceFactory(
            transaction=transaction_instance,
            reference_type=PaymentProviderTransactionReference.ReferenceType.MERCHANT,
            value="merchant-reference-001",
        )

        assert first.transaction_id == second.transaction_id
        assert transaction_instance.references.count() == 2

    def test_allows_multiple_values_for_same_reference_type(self):
        transaction_instance = PaymentProviderTransactionFactory()

        first = PaymentProviderTransactionReferenceFactory(
            transaction=transaction_instance,
            reference_type=PaymentProviderTransactionReference.ReferenceType.PROVIDER,
            value="provider-reference-001",
        )
        second = PaymentProviderTransactionReferenceFactory(
            transaction=transaction_instance,
            reference_type=PaymentProviderTransactionReference.ReferenceType.PROVIDER,
            value="provider-reference-002",
        )

        assert first.pk != second.pk
        assert transaction_instance.references.count() == 2

    def test_rejects_duplicate_reference_value_for_same_transaction_and_type(
        self,
    ):
        transaction_instance = PaymentProviderTransactionFactory()

        PaymentProviderTransactionReferenceFactory(
            transaction=transaction_instance,
            reference_type=PaymentProviderTransactionReference.ReferenceType.PROVIDER,
            value="duplicate-reference",
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderTransactionReference.objects.create(
                    transaction=transaction_instance,
                    reference_type=PaymentProviderTransactionReference.ReferenceType.PROVIDER,
                    value="duplicate-reference",
                )

    def test_allows_same_reference_value_for_different_transactions(self):
        first = PaymentProviderTransactionReferenceFactory(
            value="shared-reference",
            reference_type=PaymentProviderTransactionReference.ReferenceType.PROVIDER,
        )
        second = PaymentProviderTransactionReferenceFactory(
            value="shared-reference",
            reference_type=PaymentProviderTransactionReference.ReferenceType.PROVIDER,
        )

        assert first.transaction_id != second.transaction_id

    def test_allows_only_one_primary_reference_per_transaction_and_type(self):
        transaction_instance = PaymentProviderTransactionFactory()

        PaymentProviderTransactionReferenceFactory(
            transaction=transaction_instance,
            reference_type=PaymentProviderTransactionReference.ReferenceType.PROVIDER,
            value="primary-reference-001",
            is_primary=True,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderTransactionReference.objects.create(
                    transaction=transaction_instance,
                    reference_type=PaymentProviderTransactionReference.ReferenceType.PROVIDER,
                    value="primary-reference-002",
                    is_primary=True,
                )

    def test_allows_primary_references_for_different_types(self):
        transaction_instance = PaymentProviderTransactionFactory()

        provider_reference = PaymentProviderTransactionReferenceFactory(
            transaction=transaction_instance,
            reference_type=PaymentProviderTransactionReference.ReferenceType.PROVIDER,
            value="provider-primary",
            is_primary=True,
        )
        merchant_reference = PaymentProviderTransactionReferenceFactory(
            transaction=transaction_instance,
            reference_type=PaymentProviderTransactionReference.ReferenceType.MERCHANT,
            value="merchant-primary",
            is_primary=True,
        )

        assert provider_reference.is_primary is True
        assert merchant_reference.is_primary is True

    def test_allows_multiple_non_primary_references_of_same_type(self):
        transaction_instance = PaymentProviderTransactionFactory()

        first = PaymentProviderTransactionReferenceFactory(
            transaction=transaction_instance,
            reference_type=PaymentProviderTransactionReference.ReferenceType.CUSTOMER,
            value="customer-reference-001",
            is_primary=False,
        )
        second = PaymentProviderTransactionReferenceFactory(
            transaction=transaction_instance,
            reference_type=PaymentProviderTransactionReference.ReferenceType.CUSTOMER,
            value="customer-reference-002",
            is_primary=False,
        )

        assert first.is_primary is False
        assert second.is_primary is False

    def test_check_constraint_rejects_empty_value(self):
        transaction_instance = PaymentProviderTransactionFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderTransactionReference.objects.create(
                    transaction=transaction_instance,
                    reference_type=PaymentProviderTransactionReference.ReferenceType.PROVIDER,
                    value="",
                )

    def test_deleting_transaction_cascades_to_references(self):
        transaction_instance = PaymentProviderTransactionFactory()

        reference = PaymentProviderTransactionReferenceFactory(
            transaction=transaction_instance,
        )
        reference_id = reference.pk

        transaction_instance.delete()

        assert not PaymentProviderTransactionReference.objects.filter(
            pk=reference_id
        ).exists()

    def test_updated_at_changes_when_reference_is_updated(self):
        reference = PaymentProviderTransactionReferenceFactory()
        original_updated_at = reference.updated_at

        reference.description = "Updated description"
        reference.save()
        reference.refresh_from_db()

        assert reference.updated_at >= original_updated_at

    def test_created_at_is_not_changed_by_update(self):
        reference = PaymentProviderTransactionReferenceFactory()
        original_created_at = reference.created_at

        reference.description = "Updated description"
        reference.save()
        reference.refresh_from_db()

        assert reference.created_at == original_created_at

    def test_model_ordering_is_newest_first(self):
        first = PaymentProviderTransactionReferenceFactory()
        second = PaymentProviderTransactionReferenceFactory()

        references = list(
            PaymentProviderTransactionReference.objects.filter(
                pk__in=[first.pk, second.pk]
            )
        )

        assert references[0].created_at >= references[1].created_at

    def test_model_metadata(self):
        model = PaymentProviderTransactionReference

        assert model._meta.app_label == "payment_providers"
        assert model._meta.db_table == (
            "payment_provider_transaction_references"
        )
        assert model._meta.ordering == ("-created_at",)

    def test_declares_expected_indexes(self):
        index_names = {
            index.name
            for index in PaymentProviderTransactionReference._meta.indexes
        }

        assert index_names == {
            "pp_tx_ref_transaction_type_idx",
            "pp_tx_ref_type_value_idx",
            "pp_tx_ref_transaction_primary_idx",
            "pp_tx_ref_source_created_idx",
        }

    def test_declares_expected_constraints(self):
        constraint_names = {
            constraint.name
            for constraint in PaymentProviderTransactionReference._meta.constraints
        }

        assert constraint_names == {
            "pp_tx_ref_value_not_empty",
            "uniq_pp_tx_reference_value",
            "uniq_pp_tx_primary_reference_type",
        }

    def test_uses_expected_foreign_key_configuration(self):
        field = PaymentProviderTransactionReference._meta.get_field(
            "transaction"
        )

        assert field.remote_field.model._meta.label == (
            "payment_providers.PaymentProviderTransaction"
        )
        assert field.remote_field.related_name == "references"
        assert field.remote_field.on_delete.__name__ == "CASCADE"

    def test_timestamp_fields_have_expected_configuration(self):
        created_at_field = PaymentProviderTransactionReference._meta.get_field(
            "created_at"
        )
        updated_at_field = PaymentProviderTransactionReference._meta.get_field(
            "updated_at"
        )

        assert created_at_field.auto_now_add is True
        assert created_at_field.db_index is True
        assert updated_at_field.auto_now is True

    def test_value_field_has_expected_configuration(self):
        field = PaymentProviderTransactionReference._meta.get_field("value")

        assert field.max_length == 255
        assert field.blank is False

    def test_source_and_description_are_optional(self):
        source_field = PaymentProviderTransactionReference._meta.get_field(
            "source"
        )
        description_field = PaymentProviderTransactionReference._meta.get_field(
            "description"
        )

        assert source_field.max_length == 100
        assert source_field.blank is True
        assert description_field.max_length == 255
        assert description_field.blank is True

    def test_primary_flag_defaults_to_false(self):
        field = PaymentProviderTransactionReference._meta.get_field(
            "is_primary"
        )

        assert field.default is False
        assert field.db_index is True

    def test_reference_type_field_uses_declared_choices(self):
        field = PaymentProviderTransactionReference._meta.get_field(
            "reference_type"
        )

        assert field.max_length == 20
        assert field.choices == (
            PaymentProviderTransactionReference.ReferenceType.choices
        )

    def test_metadata_field_uses_dictionary_default(self):
        field = PaymentProviderTransactionReference._meta.get_field(
            "metadata"
        )

        assert field.default() == {}
        assert field.blank is True