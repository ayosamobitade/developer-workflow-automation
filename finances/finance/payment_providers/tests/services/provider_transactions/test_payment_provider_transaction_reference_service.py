from uuid import uuid4

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from core.finance.payment_providers.models.provider_transactions.payment_provider_transaction_reference import (
    PaymentProviderTransactionReference,
)
from core.finance.payment_providers.services.provider_transactions.payment_provider_transaction_reference_service import (
    create_payment_provider_transaction_reference,
    delete_payment_provider_transaction_reference,
    delete_payment_provider_transaction_references_for_transaction,
    get_or_create_payment_provider_transaction_reference,
    get_payment_provider_transaction_reference,
    get_payment_provider_transaction_reference_by_value,
    get_payment_provider_transaction_reference_records,
    get_primary_payment_provider_transaction_reference_record,
    list_payment_provider_transaction_references,
    merge_payment_provider_transaction_reference_metadata,
    remove_payment_provider_transaction_reference_metadata_keys,
    replace_payment_provider_transaction_reference_metadata,
    search_payment_provider_transaction_reference_records,
    set_primary_payment_provider_transaction_reference,
    unset_primary_payment_provider_transaction_reference,
    update_payment_provider_transaction_reference,
)
from core.finance.payment_providers.tests.factories.payment_provider_transaction_reference_factory import (
    PaymentProviderTransactionReferenceFactory,
)


pytestmark = pytest.mark.django_db


ReferenceType = PaymentProviderTransactionReference.ReferenceType


def create_reference(**kwargs):
    return PaymentProviderTransactionReferenceFactory(**kwargs)


class TestCreatePaymentProviderTransactionReference:
    def test_creates_reference_using_transaction_instance(self):
        existing = create_reference()
        transaction = existing.transaction

        reference = create_payment_provider_transaction_reference(
            transaction=transaction,
            reference_type=ReferenceType.MERCHANT,
            value="merchant-reference-001",
        )

        assert reference.pk is not None
        assert reference.transaction == transaction
        assert reference.reference_type == ReferenceType.MERCHANT
        assert reference.value == "merchant-reference-001"
        assert reference.is_primary is False

    def test_creates_reference_using_transaction_id(self):
        existing = create_reference()

        reference = create_payment_provider_transaction_reference(
            transaction_id=existing.transaction_id,
            reference_type=ReferenceType.CUSTOMER,
            value="customer-reference-001",
        )

        assert reference.transaction_id == existing.transaction_id
        assert reference.reference_type == ReferenceType.CUSTOMER

    def test_uses_default_reference_type(self):
        existing = create_reference()

        reference = create_payment_provider_transaction_reference(
            transaction=existing.transaction,
            value="default-type-reference",
        )

        assert reference.reference_type == ReferenceType.PROVIDER

    def test_normalizes_text_fields(self):
        existing = create_reference()

        reference = create_payment_provider_transaction_reference(
            transaction=existing.transaction,
            value="  normalized-value  ",
            source="  payment gateway  ",
            description="  external reference  ",
        )

        assert reference.value == "normalized-value"
        assert reference.source == "payment gateway"
        assert reference.description == "external reference"

    def test_uses_empty_metadata_when_metadata_is_omitted(self):
        existing = create_reference()

        reference = create_payment_provider_transaction_reference(
            transaction=existing.transaction,
            value="metadata-default-reference",
        )

        assert reference.metadata == {}

    def test_preserves_supplied_metadata(self):
        existing = create_reference()
        metadata = {"origin": "gateway", "attempt": 2}

        reference = create_payment_provider_transaction_reference(
            transaction=existing.transaction,
            value="metadata-reference",
            metadata=metadata,
        )

        assert reference.metadata == metadata

    def test_creates_primary_reference(self):
        existing = create_reference()

        reference = create_payment_provider_transaction_reference(
            transaction=existing.transaction,
            reference_type=ReferenceType.MERCHANT,
            value="primary-merchant-reference",
            is_primary=True,
        )

        assert reference.is_primary is True

    def test_demotes_existing_primary_reference_of_same_type(self):
        existing = create_reference(
            reference_type=ReferenceType.PROVIDER,
            is_primary=True,
        )

        new_reference = create_payment_provider_transaction_reference(
            transaction=existing.transaction,
            reference_type=ReferenceType.PROVIDER,
            value="replacement-provider-reference",
            is_primary=True,
        )

        existing.refresh_from_db()
        new_reference.refresh_from_db()

        assert existing.is_primary is False
        assert new_reference.is_primary is True

    def test_does_not_demote_primary_reference_of_another_type(self):
        existing = create_reference(
            reference_type=ReferenceType.PROVIDER,
            is_primary=True,
        )

        new_reference = create_payment_provider_transaction_reference(
            transaction=existing.transaction,
            reference_type=ReferenceType.MERCHANT,
            value="primary-merchant-reference",
            is_primary=True,
        )

        existing.refresh_from_db()

        assert existing.is_primary is True
        assert new_reference.is_primary is True

    def test_requires_transaction_or_transaction_id(self):
        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_transaction_reference(
                value="missing-transaction-reference",
            )

        assert "transaction" in exc_info.value.message_dict

    def test_rejects_mismatched_transaction_and_transaction_id(self):
        first = create_reference()
        second = create_reference()

        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_transaction_reference(
                transaction=first.transaction,
                transaction_id=second.transaction_id,
                value="mismatched-transaction-reference",
            )

        assert "transaction" in exc_info.value.message_dict

    def test_rejects_nonexistent_transaction_id(self):
        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_transaction_reference(
                transaction_id=uuid4(),
                value="nonexistent-transaction-reference",
            )

        assert "transaction" in exc_info.value.message_dict

    def test_rejects_invalid_reference_type(self):
        existing = create_reference()

        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_transaction_reference(
                transaction=existing.transaction,
                reference_type="INVALID",
                value="invalid-type-reference",
            )

        assert "reference_type" in exc_info.value.message_dict

    def test_rejects_whitespace_only_value(self):
        existing = create_reference()

        with pytest.raises(ValidationError):
            create_payment_provider_transaction_reference(
                transaction=existing.transaction,
                value="   ",
            )

    def test_rejects_duplicate_reference_value_for_same_transaction_and_type(self):
        existing = create_reference(
            reference_type=ReferenceType.PROVIDER,
            value="duplicate-provider-reference",
        )

        with pytest.raises(ValidationError):
            create_payment_provider_transaction_reference(
                transaction=existing.transaction,
                reference_type=ReferenceType.PROVIDER,
                value="duplicate-provider-reference",
            )

    def test_allows_same_value_for_different_reference_types(self):
        existing = create_reference(
            reference_type=ReferenceType.PROVIDER,
            value="shared-reference-value",
        )

        reference = create_payment_provider_transaction_reference(
            transaction=existing.transaction,
            reference_type=ReferenceType.MERCHANT,
            value="shared-reference-value",
        )

        assert reference.value == existing.value
        assert reference.reference_type != existing.reference_type


class TestGetPaymentProviderTransactionReference:
    def test_returns_existing_reference(self):
        reference = create_reference()

        result = get_payment_provider_transaction_reference(reference.pk)

        assert result.pk == reference.pk

    def test_accepts_string_uuid(self):
        reference = create_reference()

        result = get_payment_provider_transaction_reference(str(reference.pk))

        assert result.pk == reference.pk

    def test_raises_validation_error_for_missing_reference(self):
        with pytest.raises(ValidationError) as exc_info:
            get_payment_provider_transaction_reference(uuid4())

        assert "reference" in exc_info.value.message_dict


class TestListAndSearchPaymentProviderTransactionReferences:
    def test_lists_all_references(self):
        first = create_reference()
        second = create_reference()

        results = list(list_payment_provider_transaction_references())

        assert first in results
        assert second in results

    def test_filters_by_transaction(self):
        first = create_reference()
        second = create_reference()

        results = list(
            list_payment_provider_transaction_references(
                transaction_id=first.transaction_id,
            )
        )

        assert first in results
        assert second not in results

    def test_filters_by_reference_type(self):
        provider_reference = create_reference(
            reference_type=ReferenceType.PROVIDER,
        )
        merchant_reference = create_reference(
            reference_type=ReferenceType.MERCHANT,
        )

        results = list(
            list_payment_provider_transaction_references(
                reference_type=ReferenceType.MERCHANT,
            )
        )

        assert merchant_reference in results
        assert provider_reference not in results

    def test_filters_by_value_substring(self):
        matching = create_reference(value="searchable-reference-001")
        create_reference(value="unrelated-reference-002")

        results = list(
            list_payment_provider_transaction_references(
                value="searchable",
            )
        )

        assert matching in results
        assert len(results) == 1

    def test_filters_by_source_substring(self):
        matching = create_reference(source="gateway-alpha")
        create_reference(source="gateway-beta")

        results = list(
            list_payment_provider_transaction_references(
                source="alpha",
            )
        )

        assert matching in results
        assert len(results) == 1

    def test_filters_by_primary_status(self):
        primary = create_reference(is_primary=True)
        create_reference(is_primary=False)

        results = list(
            list_payment_provider_transaction_references(
                is_primary=True,
            )
        )

        assert primary in results
        assert all(reference.is_primary for reference in results)

    def test_filters_by_created_date_range(self):
        reference = create_reference()
        later_than_reference = timezone.now() + timezone.timedelta(seconds=1)

        results = list(
            list_payment_provider_transaction_references(
                created_before=later_than_reference,
                created_after=reference.created_at,
            )
        )

        assert reference in results

    def test_combines_multiple_filters(self):
        transaction_reference = create_reference(
            reference_type=ReferenceType.MERCHANT,
            source="combined-filter-source",
            is_primary=True,
        )
        create_reference(
            reference_type=ReferenceType.PROVIDER,
            source="combined-filter-source",
            is_primary=True,
        )
        create_reference(
            reference_type=ReferenceType.MERCHANT,
            source="another-source",
            is_primary=True,
        )

        results = list(
            list_payment_provider_transaction_references(
                transaction_id=transaction_reference.transaction_id,
                reference_type=ReferenceType.MERCHANT,
                source="combined-filter",
                is_primary=True,
            )
        )

        assert results == [transaction_reference]

    def test_searches_reference_value(self):
        matching = create_reference(value="unique-search-value-123")
        create_reference(value="unrelated-value-456")

        results = list(
            search_payment_provider_transaction_reference_records(
                "unique-search-value",
            )
        )

        assert matching in results

    def test_searches_reference_source(self):
        matching = create_reference(source="unique-search-source")
        create_reference(source="other-source")

        results = list(
            search_payment_provider_transaction_reference_records(
                "unique-search-source",
            )
        )

        assert matching in results

    def test_searches_reference_description(self):
        matching = create_reference(
            description="unique searchable description",
        )
        create_reference(description="unrelated description")

        results = list(
            search_payment_provider_transaction_reference_records(
                "unique searchable description",
            )
        )

        assert matching in results

    def test_search_returns_no_results_for_blank_term(self):
        create_reference()

        assert list(
            search_payment_provider_transaction_reference_records("   ")
        ) == []


class TestUpdatePaymentProviderTransactionReference:
    def test_updates_supported_fields(self):
        reference = create_reference()

        updated = update_payment_provider_transaction_reference(
            reference.pk,
            reference_type=ReferenceType.MERCHANT,
            value="updated-reference-value",
            source="updated-source",
            description="updated-description",
            metadata={"updated": True},
        )

        reference.refresh_from_db()

        assert updated.pk == reference.pk
        assert reference.reference_type == ReferenceType.MERCHANT
        assert reference.value == "updated-reference-value"
        assert reference.source == "updated-source"
        assert reference.description == "updated-description"
        assert reference.metadata == {"updated": True}

    def test_normalizes_updated_text_fields(self):
        reference = create_reference()

        updated = update_payment_provider_transaction_reference(
            reference.pk,
            value="  updated value  ",
            source="  updated source  ",
            description="  updated description  ",
        )

        assert updated.value == "updated value"
        assert updated.source == "updated source"
        assert updated.description == "updated description"

    def test_does_not_allow_transaction_reassignment(self):
        reference = create_reference()
        another_reference = create_reference()

        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_transaction_reference(
                reference.pk,
                transaction=another_reference.transaction,
            )

        assert "transaction" in exc_info.value.message_dict

    def test_rejects_unsupported_fields(self):
        reference = create_reference()

        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_transaction_reference(
                reference.pk,
                created_at=timezone.now(),
            )

        assert "created_at" in exc_info.value.message_dict

    def test_returns_existing_reference_when_no_changes_are_supplied(self):
        reference = create_reference()

        result = update_payment_provider_transaction_reference(reference.pk)

        assert result.pk == reference.pk

    def test_raises_error_when_reference_does_not_exist(self):
        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_transaction_reference(
                uuid4(),
                value="updated-value",
            )

        assert "reference" in exc_info.value.message_dict

    def test_rejects_invalid_reference_type(self):
        reference = create_reference()

        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_transaction_reference(
                reference.pk,
                reference_type="INVALID",
            )

        assert "reference_type" in exc_info.value.message_dict

    def test_rejects_whitespace_only_updated_value(self):
        reference = create_reference()

        with pytest.raises(ValidationError):
            update_payment_provider_transaction_reference(
                reference.pk,
                value="   ",
            )

    def test_demotes_existing_primary_when_updated_to_primary(self):
        existing = create_reference(
            reference_type=ReferenceType.PROVIDER,
            is_primary=True,
        )
        target = create_reference(
            transaction=existing.transaction,
            reference_type=ReferenceType.PROVIDER,
            is_primary=False,
        )

        updated = update_payment_provider_transaction_reference(
            target.pk,
            is_primary=True,
        )

        existing.refresh_from_db()

        assert updated.is_primary is True
        assert existing.is_primary is False

    def test_demotes_primary_reference_of_new_type(self):
        transaction_reference = create_reference(
            reference_type=ReferenceType.MERCHANT,
            is_primary=True,
        )
        target = create_reference(
            transaction=transaction_reference.transaction,
            reference_type=ReferenceType.PROVIDER,
            is_primary=False,
        )

        updated = update_payment_provider_transaction_reference(
            target.pk,
            reference_type=ReferenceType.MERCHANT,
            is_primary=True,
        )

        transaction_reference.refresh_from_db()

        assert updated.reference_type == ReferenceType.MERCHANT
        assert updated.is_primary is True
        assert transaction_reference.is_primary is False


class TestPrimaryReferenceOperations:
    def test_sets_reference_as_primary(self):
        reference = create_reference(is_primary=False)

        result = set_primary_payment_provider_transaction_reference(
            reference.pk,
        )

        reference.refresh_from_db()

        assert result.is_primary is True
        assert reference.is_primary is True

    def test_demotes_existing_primary_when_setting_another_primary(self):
        existing = create_reference(
            reference_type=ReferenceType.PROVIDER,
            is_primary=True,
        )
        target = create_reference(
            transaction=existing.transaction,
            reference_type=ReferenceType.PROVIDER,
            is_primary=False,
        )

        result = set_primary_payment_provider_transaction_reference(
            target.pk,
        )

        existing.refresh_from_db()

        assert result.is_primary is True
        assert existing.is_primary is False

    def test_setting_already_primary_reference_is_idempotent(self):
        reference = create_reference(is_primary=True)

        result = set_primary_payment_provider_transaction_reference(
            reference.pk,
        )

        reference.refresh_from_db()

        assert result.pk == reference.pk
        assert reference.is_primary is True

    def test_unsets_primary_status(self):
        reference = create_reference(is_primary=True)

        result = unset_primary_payment_provider_transaction_reference(
            reference.pk,
        )

        reference.refresh_from_db()

        assert result.is_primary is False
        assert reference.is_primary is False

    def test_unsetting_non_primary_reference_is_idempotent(self):
        reference = create_reference(is_primary=False)

        result = unset_primary_payment_provider_transaction_reference(
            reference.pk,
        )

        assert result.pk == reference.pk
        assert result.is_primary is False

    def test_raises_error_when_setting_missing_reference_as_primary(self):
        with pytest.raises(ValidationError) as exc_info:
            set_primary_payment_provider_transaction_reference(uuid4())

        assert "reference" in exc_info.value.message_dict

    def test_raises_error_when_unsetting_missing_reference(self):
        with pytest.raises(ValidationError) as exc_info:
            unset_primary_payment_provider_transaction_reference(uuid4())

        assert "reference" in exc_info.value.message_dict

    def test_gets_primary_reference_record(self):
        reference = create_reference(
            reference_type=ReferenceType.MERCHANT,
            is_primary=True,
        )

        result = get_primary_payment_provider_transaction_reference_record(
            reference.transaction_id,
            ReferenceType.MERCHANT,
        )

        assert result.pk == reference.pk

    def test_raises_error_when_primary_reference_does_not_exist(self):
        reference = create_reference(is_primary=False)

        with pytest.raises(ValidationError) as exc_info:
            get_primary_payment_provider_transaction_reference_record(
                reference.transaction_id,
                ReferenceType.MERCHANT,
            )

        assert "reference" in exc_info.value.message_dict


class TestDeletePaymentProviderTransactionReference:
    def test_deletes_existing_reference(self):
        reference = create_reference()
        reference_id = reference.pk

        result = delete_payment_provider_transaction_reference(reference_id)

        assert result is True
        assert not PaymentProviderTransactionReference.objects.filter(
            pk=reference_id
        ).exists()

    def test_raises_error_when_reference_does_not_exist(self):
        with pytest.raises(ValidationError) as exc_info:
            delete_payment_provider_transaction_reference(uuid4())

        assert "reference" in exc_info.value.message_dict

    def test_deletes_all_references_for_transaction(self):
        first = create_reference()
        second = create_reference(transaction=first.transaction)
        unrelated = create_reference()

        deleted_count = (
            delete_payment_provider_transaction_references_for_transaction(
                first.transaction_id,
            )
        )

        assert deleted_count == 2
        assert not PaymentProviderTransactionReference.objects.filter(
            pk=first.pk
        ).exists()
        assert not PaymentProviderTransactionReference.objects.filter(
            pk=second.pk
        ).exists()
        assert PaymentProviderTransactionReference.objects.filter(
            pk=unrelated.pk
        ).exists()

    def test_returns_zero_when_transaction_has_no_references(self):
        reference = create_reference()
        transaction = reference.transaction

        reference.delete()

        deleted_count = (
            delete_payment_provider_transaction_references_for_transaction(
                transaction.pk,
            )
        )

        assert deleted_count == 0

    def test_raises_error_for_nonexistent_transaction(self):
        with pytest.raises(ValidationError) as exc_info:
            delete_payment_provider_transaction_references_for_transaction(
                uuid4(),
            )

        assert "transaction" in exc_info.value.message_dict


class TestGetOrCreatePaymentProviderTransactionReference:
    def test_creates_reference_when_no_match_exists(self):
        existing = create_reference()

        reference, created = (
            get_or_create_payment_provider_transaction_reference(
                transaction=existing.transaction,
                reference_type=ReferenceType.MERCHANT,
                value="new-get-or-create-reference",
            )
        )

        assert created is True
        assert reference.transaction_id == existing.transaction_id
        assert reference.reference_type == ReferenceType.MERCHANT
        assert reference.value == "new-get-or-create-reference"

    def test_returns_existing_reference_when_match_exists(self):
        existing = create_reference(
            reference_type=ReferenceType.PROVIDER,
            value="existing-get-or-create-reference",
        )

        reference, created = (
            get_or_create_payment_provider_transaction_reference(
                transaction=existing.transaction,
                reference_type=ReferenceType.PROVIDER,
                value="existing-get-or-create-reference",
            )
        )

        assert created is False
        assert reference.pk == existing.pk

    def test_normalizes_value_before_lookup(self):
        existing = create_reference(
            reference_type=ReferenceType.MERCHANT,
            value="normalized-get-or-create-value",
        )

        reference, created = (
            get_or_create_payment_provider_transaction_reference(
                transaction=existing.transaction,
                reference_type=ReferenceType.MERCHANT,
                value="  normalized-get-or-create-value  ",
            )
        )

        assert created is False
        assert reference.pk == existing.pk

    def test_does_not_update_existing_record_attributes(self):
        existing = create_reference(
            reference_type=ReferenceType.MERCHANT,
            value="unchanged-existing-reference",
            source="original-source",
            metadata={"original": True},
        )

        reference, created = (
            get_or_create_payment_provider_transaction_reference(
                transaction=existing.transaction,
                reference_type=ReferenceType.MERCHANT,
                value="unchanged-existing-reference",
                source="new-source",
                metadata={"new": True},
            )
        )

        assert created is False
        assert reference.pk == existing.pk
        assert reference.source == "original-source"
        assert reference.metadata == {"original": True}

    def test_demotes_existing_primary_when_creating_primary_reference(self):
        existing = create_reference(
            reference_type=ReferenceType.PROVIDER,
            is_primary=True,
        )

        reference, created = (
            get_or_create_payment_provider_transaction_reference(
                transaction=existing.transaction,
                reference_type=ReferenceType.PROVIDER,
                value="new-primary-reference",
                is_primary=True,
            )
        )

        existing.refresh_from_db()

        assert created is True
        assert reference.is_primary is True
        assert existing.is_primary is False

    def test_does_not_demote_existing_primary_when_returning_existing_record(self):
        existing = create_reference(
            reference_type=ReferenceType.PROVIDER,
            value="existing-primary-reference",
            is_primary=True,
        )

        reference, created = (
            get_or_create_payment_provider_transaction_reference(
                transaction=existing.transaction,
                reference_type=ReferenceType.PROVIDER,
                value="existing-primary-reference",
                is_primary=False,
            )
        )

        existing.refresh_from_db()

        assert created is False
        assert reference.pk == existing.pk
        assert existing.is_primary is True

    def test_requires_transaction_or_transaction_id(self):
        with pytest.raises(ValidationError) as exc_info:
            get_or_create_payment_provider_transaction_reference(
                value="missing-transaction-reference",
            )

        assert "transaction" in exc_info.value.message_dict

    def test_rejects_mismatched_transaction_and_transaction_id(self):
        first = create_reference()
        second = create_reference()

        with pytest.raises(ValidationError) as exc_info:
            get_or_create_payment_provider_transaction_reference(
                transaction=first.transaction,
                transaction_id=second.transaction_id,
                value="mismatched-get-or-create-reference",
            )

        assert "transaction" in exc_info.value.message_dict

    def test_rejects_invalid_reference_type(self):
        existing = create_reference()

        with pytest.raises(ValidationError) as exc_info:
            get_or_create_payment_provider_transaction_reference(
                transaction=existing.transaction,
                reference_type="INVALID",
                value="invalid-get-or-create-reference",
            )

        assert "reference_type" in exc_info.value.message_dict


class TestReferenceMetadataOperations:
    def test_replaces_metadata(self):
        reference = create_reference(
            metadata={"old": True, "retained": "before"},
        )

        updated = replace_payment_provider_transaction_reference_metadata(
            reference.pk,
            {"new": True},
        )

        reference.refresh_from_db()

        assert updated.metadata == {"new": True}
        assert reference.metadata == {"new": True}

    def test_rejects_non_dictionary_metadata_when_replacing(self):
        reference = create_reference()

        with pytest.raises(ValidationError) as exc_info:
            replace_payment_provider_transaction_reference_metadata(
                reference.pk,
                ["invalid"],
            )

        assert "metadata" in exc_info.value.message_dict

    def test_merges_metadata(self):
        reference = create_reference(
            metadata={"existing": "value", "shared": "old"},
        )

        updated = merge_payment_provider_transaction_reference_metadata(
            reference.pk,
            {"new": "value", "shared": "new"},
        )

        reference.refresh_from_db()

        assert updated.metadata == {
            "existing": "value",
            "shared": "new",
            "new": "value",
        }
        assert reference.metadata == updated.metadata

    def test_rejects_non_dictionary_metadata_when_merging(self):
        reference = create_reference()

        with pytest.raises(ValidationError) as exc_info:
            merge_payment_provider_transaction_reference_metadata(
                reference.pk,
                ["invalid"],
            )

        assert "metadata" in exc_info.value.message_dict

    def test_removes_selected_metadata_keys(self):
        reference = create_reference(
            metadata={
                "keep": "value",
                "remove": "value",
                "also_remove": "value",
            },
        )

        updated = remove_payment_provider_transaction_reference_metadata_keys(
            reference.pk,
            ["remove", "also_remove"],
        )

        reference.refresh_from_db()

        assert updated.metadata == {"keep": "value"}
        assert reference.metadata == {"keep": "value"}

    def test_ignores_metadata_keys_that_do_not_exist(self):
        reference = create_reference(metadata={"keep": "value"})

        updated = remove_payment_provider_transaction_reference_metadata_keys(
            reference.pk,
            ["missing"],
        )

        assert updated.metadata == {"keep": "value"}

    def test_accepts_tuple_and_set_of_metadata_keys(self):
        tuple_reference = create_reference(
            metadata={"remove": True, "keep": True},
        )
        set_reference = create_reference(
            metadata={"remove": True, "keep": True},
        )

        tuple_result = (
            remove_payment_provider_transaction_reference_metadata_keys(
                tuple_reference.pk,
                ("remove",),
            )
        )
        set_result = (
            remove_payment_provider_transaction_reference_metadata_keys(
                set_reference.pk,
                {"remove"},
            )
        )

        assert tuple_result.metadata == {"keep": True}
        assert set_result.metadata == {"keep": True}

    @pytest.mark.parametrize(
        "keys",
        [
            "remove",
            123,
            None,
            {"valid", 123},
        ],
    )
    def test_rejects_invalid_metadata_key_collection(self, keys):
        reference = create_reference()

        with pytest.raises(ValidationError) as exc_info:
            remove_payment_provider_transaction_reference_metadata_keys(
                reference.pk,
                keys,
            )

        assert "keys" in exc_info.value.message_dict

    def test_raises_error_when_merging_metadata_for_missing_reference(self):
        with pytest.raises(ValidationError) as exc_info:
            merge_payment_provider_transaction_reference_metadata(
                uuid4(),
                {"key": "value"},
            )

        assert "reference" in exc_info.value.message_dict

    def test_raises_error_when_removing_metadata_for_missing_reference(self):
        with pytest.raises(ValidationError) as exc_info:
            remove_payment_provider_transaction_reference_metadata_keys(
                uuid4(),
                ["key"],
            )

        assert "reference" in exc_info.value.message_dict


class TestGetPaymentProviderTransactionReferenceByValue:
    def test_gets_reference_by_value(self):
        reference = create_reference(value="lookup-reference-value")

        result = get_payment_provider_transaction_reference_by_value(
            "lookup-reference-value",
        )

        assert result.pk == reference.pk

    def test_filters_lookup_by_transaction(self):
        first = create_reference(value="shared-lookup-value")
        second = create_reference(value="shared-lookup-value")

        result = get_payment_provider_transaction_reference_by_value(
            "shared-lookup-value",
            transaction_id=second.transaction_id,
        )

        assert result.pk == second.pk
        assert result.pk != first.pk

    def test_filters_lookup_by_reference_type(self):
        provider_reference = create_reference(
            value="typed-lookup-value",
            reference_type=ReferenceType.PROVIDER,
        )
        merchant_reference = create_reference(
            value="typed-lookup-value",
            reference_type=ReferenceType.MERCHANT,
        )

        result = get_payment_provider_transaction_reference_by_value(
            "typed-lookup-value",
            reference_type=ReferenceType.MERCHANT,
        )

        assert result.pk == merchant_reference.pk
        assert result.pk != provider_reference.pk

    def test_raises_error_when_no_reference_matches(self):
        with pytest.raises(ValidationError) as exc_info:
            get_payment_provider_transaction_reference_by_value(
                "missing-lookup-value",
            )

        assert "reference" in exc_info.value.message_dict