import pytest
from django.core.exceptions import ValidationError

from core.finance.payment_providers.models.provider_transactions.payment_provider_transaction_status import (
    PaymentProviderTransactionStatus,
)
from core.finance.payment_providers.services.provider_transactions.payment_provider_transaction_status_service import (
    activate_payment_provider_transaction_status,
    create_payment_provider_transaction_status,
    deactivate_payment_provider_transaction_status,
    delete_payment_provider_transaction_status,
    ensure_initial_payment_provider_transaction_status,
    get_or_create_payment_provider_transaction_status,
    get_payment_provider_transaction_status,
    get_payment_provider_transaction_status_by_status_code,
    get_payment_provider_transaction_status_by_status_name,
    list_active_payment_provider_transaction_statuses,
    list_failed_payment_provider_transaction_statuses,
    list_initial_payment_provider_transaction_statuses,
    list_payment_provider_transaction_statuses,
    list_payment_provider_transaction_statuses_by_category,
    list_payment_provider_transaction_statuses_by_provider,
    list_successful_payment_provider_transaction_statuses,
    list_terminal_payment_provider_transaction_statuses,
    search_payment_provider_transaction_statuses,
    update_payment_provider_transaction_status,
    validate_payment_provider_transaction_status,
)


pytestmark = pytest.mark.django_db


def create_status(**overrides):
    defaults = {
        "code": "pending",
        "name": "Pending",
        "category": PaymentProviderTransactionStatus.Category.PENDING,
    }
    defaults.update(overrides)
    return create_payment_provider_transaction_status(**defaults)


class TestCreatePaymentProviderTransactionStatus:
    def test_creates_platform_wide_status(self):
        status = create_status()

        assert status.pk is not None
        assert status.code == "pending"
        assert status.name == "Pending"
        assert status.provider is None
        assert status.is_active is True
        assert status.metadata == {}

    def test_normalizes_code_and_name(self):
        status = create_status(
            code="  PAYMENT-PENDING  ",
            name="  Payment Pending  ",
        )

        assert status.code == "payment-pending"
        assert status.name == "Payment Pending"

    def test_accepts_all_supported_status_fields(self):
        status = create_status(
            code="processing",
            name="Processing",
            category=PaymentProviderTransactionStatus.Category.PROCESSING,
            description="The payment is being processed.",
            is_initial=True,
            is_terminal=False,
            is_active=True,
            display_order=10,
            metadata={"source": "gateway"},
        )

        assert status.description == "The payment is being processed."
        assert status.is_initial is True
        assert status.display_order == 10
        assert status.metadata == {"source": "gateway"}

    def test_defaults_metadata_to_empty_dictionary(self):
        status = create_status()

        assert status.metadata == {}

    def test_rejects_blank_code(self):
        with pytest.raises(ValidationError):
            create_status(code="   ")

    def test_rejects_non_string_code(self):
        with pytest.raises(ValidationError):
            create_status(code=None)

    def test_rejects_blank_name(self):
        with pytest.raises(ValidationError):
            create_status(name="   ")

    def test_rejects_non_string_name(self):
        with pytest.raises(ValidationError):
            create_status(name=None)

    def test_rejects_non_dictionary_metadata(self):
        with pytest.raises(ValidationError):
            create_status(metadata=["invalid"])

    def test_rejects_success_category_without_success_flag(self):
        with pytest.raises(ValidationError):
            create_status(
                category=PaymentProviderTransactionStatus.Category.SUCCESS,
            )

    def test_rejects_failure_category_without_failure_flag(self):
        with pytest.raises(ValidationError):
            create_status(
                category=PaymentProviderTransactionStatus.Category.FAILURE,
            )

    def test_rejects_success_flag_with_wrong_category(self):
        with pytest.raises(ValidationError):
            create_status(
                category=PaymentProviderTransactionStatus.Category.PENDING,
                is_success=True,
            )

    def test_rejects_failure_flag_with_wrong_category(self):
        with pytest.raises(ValidationError):
            create_status(
                category=PaymentProviderTransactionStatus.Category.PENDING,
                is_failure=True,
            )

    def test_rejects_status_marked_as_both_success_and_failure(self):
        with pytest.raises(ValidationError):
            create_status(
                category=PaymentProviderTransactionStatus.Category.SUCCESS,
                is_success=True,
                is_failure=True,
            )

    def test_rejects_initial_terminal_status(self):
        with pytest.raises(ValidationError):
            create_status(
                is_initial=True,
                is_terminal=True,
            )

    def test_rejects_duplicate_code(self):
        create_status()

        with pytest.raises(ValidationError):
            create_status(name="Another Pending Status")

    def test_persists_status_to_database(self):
        status = create_status(
            code="persisted",
            name="Persisted",
            metadata={"configured": True},
        )

        persisted = PaymentProviderTransactionStatus.objects.get(pk=status.pk)

        assert persisted.code == "persisted"
        assert persisted.name == "Persisted"
        assert persisted.metadata == {"configured": True}


class TestUpdatePaymentProviderTransactionStatus:
    def test_updates_supported_fields(self):
        status = create_status()

        updated = update_payment_provider_transaction_status(
            status.pk,
            name="Awaiting Payment",
            description="Waiting for payment confirmation.",
            display_order=5,
            metadata={"updated": True},
        )

        assert updated.pk == status.pk
        assert updated.name == "Awaiting Payment"
        assert updated.description == "Waiting for payment confirmation."
        assert updated.display_order == 5
        assert updated.metadata == {"updated": True}

    def test_normalizes_updated_code_and_name(self):
        status = create_status()

        updated = update_payment_provider_transaction_status(
            status.pk,
            code="  awaiting-payment ",
            name="  Awaiting Payment ",
        )

        assert updated.code == "awaiting-payment"
        assert updated.name == "Awaiting Payment"

    def test_updates_category_and_matching_success_flag(self):
        status = create_status()

        updated = update_payment_provider_transaction_status(
            status.pk,
            category=PaymentProviderTransactionStatus.Category.SUCCESS,
            is_success=True,
            is_initial=False,
        )

        assert updated.category == PaymentProviderTransactionStatus.Category.SUCCESS
        assert updated.is_success is True

    def test_updates_category_and_matching_failure_flag(self):
        status = create_status()

        updated = update_payment_provider_transaction_status(
            status.pk,
            category=PaymentProviderTransactionStatus.Category.FAILURE,
            is_failure=True,
        )

        assert updated.category == PaymentProviderTransactionStatus.Category.FAILURE
        assert updated.is_failure is True

    def test_rejects_unsupported_fields(self):
        status = create_status()

        with pytest.raises(ValidationError):
            update_payment_provider_transaction_status(
                status.pk,
                created_at=status.created_at,
            )

    def test_rejects_invalid_metadata(self):
        status = create_status()

        with pytest.raises(ValidationError):
            update_payment_provider_transaction_status(
                status.pk,
                metadata="invalid",
            )

    def test_rejects_blank_updated_code(self):
        status = create_status()

        with pytest.raises(ValidationError):
            update_payment_provider_transaction_status(
                status.pk,
                code=" ",
            )

    def test_rejects_blank_updated_name(self):
        status = create_status()

        with pytest.raises(ValidationError):
            update_payment_provider_transaction_status(
                status.pk,
                name=" ",
            )

    def test_rejects_invalid_success_category_combination(self):
        status = create_status()

        with pytest.raises(ValidationError):
            update_payment_provider_transaction_status(
                status.pk,
                is_success=True,
            )

    def test_rejects_duplicate_code(self):
        first = create_status()
        second = create_status(
            code="processing",
            name="Processing",
            category=PaymentProviderTransactionStatus.Category.PROCESSING,
        )

        with pytest.raises(ValidationError):
            update_payment_provider_transaction_status(
                second.pk,
                code=first.code,
            )

        second.refresh_from_db()
        assert second.code == "processing"

    def test_rejects_missing_status(self):
        with pytest.raises(ValidationError):
            update_payment_provider_transaction_status(
                "00000000-0000-0000-0000-000000000000",
                name="Missing",
            )

    def test_returns_existing_status_when_no_changes_are_given(self):
        status = create_status()

        result = update_payment_provider_transaction_status(status.pk)

        assert result.pk == status.pk

    def test_rejects_missing_status_when_no_changes_are_given(self):
        with pytest.raises(ValidationError):
            update_payment_provider_transaction_status(
                "00000000-0000-0000-0000-000000000000"
            )


class TestStatusActivationAndDeactivation:
    def test_activates_inactive_status(self):
        status = create_status(is_active=False)

        activated = activate_payment_provider_transaction_status(status.pk)

        assert activated.is_active is True
        status.refresh_from_db()
        assert status.is_active is True

    def test_activation_is_idempotent(self):
        status = create_status()

        activated = activate_payment_provider_transaction_status(status.pk)

        assert activated.is_active is True

    def test_deactivates_active_status(self):
        status = create_status()

        deactivated = deactivate_payment_provider_transaction_status(status.pk)

        assert deactivated.is_active is False
        status.refresh_from_db()
        assert status.is_active is False

    def test_deactivation_is_idempotent(self):
        status = create_status(is_active=False)

        deactivated = deactivate_payment_provider_transaction_status(status.pk)

        assert deactivated.is_active is False

    def test_activation_rejects_missing_status(self):
        with pytest.raises(ValidationError):
            activate_payment_provider_transaction_status(
                "00000000-0000-0000-0000-000000000000"
            )

    def test_deactivation_rejects_missing_status(self):
        with pytest.raises(ValidationError):
            deactivate_payment_provider_transaction_status(
                "00000000-0000-0000-0000-000000000000"
            )


class TestDeletePaymentProviderTransactionStatus:
    def test_deletes_existing_status(self):
        status = create_status()

        result = delete_payment_provider_transaction_status(status.pk)

        assert result is None
        assert not PaymentProviderTransactionStatus.objects.filter(
            pk=status.pk
        ).exists()

    def test_rejects_deleting_missing_status(self):
        with pytest.raises(ValidationError):
            delete_payment_provider_transaction_status(
                "00000000-0000-0000-0000-000000000000"
            )


class TestPaymentProviderTransactionStatusRetrieval:
    def test_gets_status_by_id(self):
        status = create_status()

        result = get_payment_provider_transaction_status(status.pk)

        assert result.pk == status.pk

    def test_returns_none_for_unknown_id(self):
        result = get_payment_provider_transaction_status(
            "00000000-0000-0000-0000-000000000000"
        )

        assert result is None

    def test_gets_status_by_code_case_insensitively(self):
        status = create_status(code="payment-pending")

        result = get_payment_provider_transaction_status_by_status_code(
            "PAYMENT-PENDING"
        )

        assert result.pk == status.pk

    def test_gets_status_by_code_with_surrounding_whitespace(self):
        status = create_status(code="payment-pending")

        result = get_payment_provider_transaction_status_by_status_code(
            "  payment-pending  "
        )

        assert result.pk == status.pk

    def test_returns_none_for_empty_code(self):
        assert get_payment_provider_transaction_status_by_status_code("") is None

    def test_returns_none_for_unknown_code(self):
        assert (
            get_payment_provider_transaction_status_by_status_code("unknown-code")
            is None
        )

    def test_gets_status_by_name_case_insensitively(self):
        status = create_status(name="Awaiting Payment")

        result = get_payment_provider_transaction_status_by_status_name(
            "awaiting payment"
        )

        assert result.pk == status.pk

    def test_gets_status_by_name_with_surrounding_whitespace(self):
        status = create_status(name="Awaiting Payment")

        result = get_payment_provider_transaction_status_by_status_name(
            "  Awaiting Payment  "
        )

        assert result.pk == status.pk

    def test_returns_none_for_empty_name(self):
        assert get_payment_provider_transaction_status_by_status_name("") is None

    def test_returns_none_for_unknown_name(self):
        assert (
            get_payment_provider_transaction_status_by_status_name("Unknown")
            is None
        )

    def test_lists_all_statuses(self):
        first = create_status(code="pending", name="Pending")
        second = create_status(
            code="processing",
            name="Processing",
            category=PaymentProviderTransactionStatus.Category.PROCESSING,
        )

        results = list(list_payment_provider_transaction_statuses())

        assert {item.pk for item in results} == {first.pk, second.pk}

    def test_lists_statuses_with_default_model_ordering(self):
        later = create_status(
            code="later",
            name="Later",
            display_order=20,
        )
        earlier = create_status(
            code="earlier",
            name="Earlier",
            display_order=1,
        )

        results = list(list_payment_provider_transaction_statuses())

        assert results.index(earlier) < results.index(later)


class TestPaymentProviderTransactionStatusListing:
    def test_lists_platform_wide_statuses_for_none_provider(self):
        platform_status = create_status()
        results = list(
            list_payment_provider_transaction_statuses_by_provider(None)
        )

        assert [item.pk for item in results] == [platform_status.pk]

    def test_lists_active_statuses(self):
        active = create_status(code="active", name="Active")
        create_status(
            code="inactive",
            name="Inactive",
            is_active=False,
        )

        results = list(list_active_payment_provider_transaction_statuses())

        assert [item.pk for item in results] == [active.pk]

    def test_filters_active_statuses_by_category(self):
        pending = create_status()
        create_status(
            code="processing",
            name="Processing",
            category=PaymentProviderTransactionStatus.Category.PROCESSING,
        )

        results = list(
            list_active_payment_provider_transaction_statuses(
                category=PaymentProviderTransactionStatus.Category.PENDING
            )
        )

        assert [item.pk for item in results] == [pending.pk]

    def test_lists_statuses_by_category(self):
        pending = create_status()
        create_status(
            code="processing",
            name="Processing",
            category=PaymentProviderTransactionStatus.Category.PROCESSING,
        )

        results = list(
            list_payment_provider_transaction_statuses_by_category(
                PaymentProviderTransactionStatus.Category.PENDING
            )
        )

        assert [item.pk for item in results] == [pending.pk]

    def test_category_listing_can_limit_to_active_statuses(self):
        active = create_status()
        create_status(
            code="inactive",
            name="Inactive",
            is_active=False,
        )

        results = list(
            list_payment_provider_transaction_statuses_by_category(
                PaymentProviderTransactionStatus.Category.PENDING,
                active_only=True,
            )
        )

        assert [item.pk for item in results] == [active.pk]

    def test_category_listing_returns_empty_for_empty_category(self):
        results = list(
            list_payment_provider_transaction_statuses_by_category("")
        )

        assert results == []

    def test_lists_initial_statuses(self):
        initial = create_status(is_initial=True)
        create_status(
            code="not-initial",
            name="Not Initial",
            is_initial=False,
        )

        results = list(list_initial_payment_provider_transaction_statuses())

        assert [item.pk for item in results] == [initial.pk]

    def test_initial_listing_can_include_inactive_statuses(self):
        inactive_initial = create_status(
            is_initial=True,
            is_active=False,
        )

        results = list(
            list_initial_payment_provider_transaction_statuses(
                active_only=False
            )
        )

        assert [item.pk for item in results] == [inactive_initial.pk]

    def test_lists_terminal_statuses(self):
        terminal = create_status(
            code="cancelled",
            name="Cancelled",
            category=PaymentProviderTransactionStatus.Category.CANCELLED,
            is_terminal=True,
        )
        create_status(code="pending", name="Pending")

        results = list(list_terminal_payment_provider_transaction_statuses())

        assert [item.pk for item in results] == [terminal.pk]

    def test_terminal_listing_can_include_inactive_statuses(self):
        inactive_terminal = create_status(
            code="inactive-terminal",
            name="Inactive Terminal",
            category=PaymentProviderTransactionStatus.Category.CANCELLED,
            is_terminal=True,
            is_active=False,
        )

        results = list(
            list_terminal_payment_provider_transaction_statuses(
                active_only=False
            )
        )

        assert [item.pk for item in results] == [inactive_terminal.pk]

    def test_lists_successful_statuses(self):
        successful = create_status(
            code="success",
            name="Successful",
            category=PaymentProviderTransactionStatus.Category.SUCCESS,
            is_success=True,
        )

        results = list(list_successful_payment_provider_transaction_statuses())

        assert [item.pk for item in results] == [successful.pk]

    def test_successful_listing_can_include_inactive_statuses(self):
        successful = create_status(
            code="success",
            name="Successful",
            category=PaymentProviderTransactionStatus.Category.SUCCESS,
            is_success=True,
            is_active=False,
        )

        results = list(
            list_successful_payment_provider_transaction_statuses(
                active_only=False
            )
        )

        assert [item.pk for item in results] == [successful.pk]

    def test_lists_failed_statuses(self):
        failed = create_status(
            code="failed",
            name="Failed",
            category=PaymentProviderTransactionStatus.Category.FAILURE,
            is_failure=True,
        )

        results = list(list_failed_payment_provider_transaction_statuses())

        assert [item.pk for item in results] == [failed.pk]

    def test_failed_listing_can_include_inactive_statuses(self):
        failed = create_status(
            code="failed",
            name="Failed",
            category=PaymentProviderTransactionStatus.Category.FAILURE,
            is_failure=True,
            is_active=False,
        )

        results = list(
            list_failed_payment_provider_transaction_statuses(
                active_only=False
            )
        )

        assert [item.pk for item in results] == [failed.pk]


class TestSearchPaymentProviderTransactionStatuses:
    def test_searches_by_code(self):
        matching = create_status(code="payment-pending")
        create_status(code="processing", name="Processing")

        results = list(
            search_payment_provider_transaction_statuses(
                search="payment-pend"
            )
        )

        assert [item.pk for item in results] == [matching.pk]

    def test_searches_by_name(self):
        matching = create_status(name="Awaiting Settlement")
        create_status(
            code="processing",
            name="Processing",
            category=PaymentProviderTransactionStatus.Category.PROCESSING,
        )

        results = list(
            search_payment_provider_transaction_statuses(
                search="settlement"
            )
        )

        assert [item.pk for item in results] == [matching.pk]

    def test_searches_by_description(self):
        matching = create_status(
            description="Waiting for the payment gateway."
        )
        create_status(
            code="processing",
            name="Processing",
            category=PaymentProviderTransactionStatus.Category.PROCESSING,
            description="The gateway is processing the request.",
        )

        results = list(
            search_payment_provider_transaction_statuses(
                search="payment gateway"
            )
        )

        assert [item.pk for item in results] == [matching.pk]

    def test_search_is_case_insensitive(self):
        matching = create_status(code="payment-pending")

        results = list(
            search_payment_provider_transaction_statuses(
                search="PAYMENT-PENDING"
            )
        )

        assert [item.pk for item in results] == [matching.pk]

    def test_filters_by_active_flag(self):
        active = create_status()
        create_status(
            code="inactive",
            name="Inactive",
            is_active=False,
        )

        results = list(
            search_payment_provider_transaction_statuses(is_active=True)
        )

        assert [item.pk for item in results] == [active.pk]

    def test_filters_by_initial_flag(self):
        initial = create_status(is_initial=True)
        create_status(
            code="not-initial",
            name="Not Initial",
            is_initial=False,
        )

        results = list(
            search_payment_provider_transaction_statuses(is_initial=True)
        )

        assert [item.pk for item in results] == [initial.pk]

    def test_filters_by_success_flag(self):
        successful = create_status(
            code="success",
            name="Success",
            category=PaymentProviderTransactionStatus.Category.SUCCESS,
            is_success=True,
        )

        results = list(
            search_payment_provider_transaction_statuses(is_success=True)
        )

        assert [item.pk for item in results] == [successful.pk]

    def test_filters_by_failure_flag(self):
        failed = create_status(
            code="failure",
            name="Failure",
            category=PaymentProviderTransactionStatus.Category.FAILURE,
            is_failure=True,
        )

        results = list(
            search_payment_provider_transaction_statuses(is_failure=True)
        )

        assert [item.pk for item in results] == [failed.pk]

    def test_filters_by_terminal_flag(self):
        terminal = create_status(
            code="cancelled",
            name="Cancelled",
            category=PaymentProviderTransactionStatus.Category.CANCELLED,
            is_terminal=True,
        )

        results = list(
            search_payment_provider_transaction_statuses(is_terminal=True)
        )

        assert [item.pk for item in results] == [terminal.pk]

    def test_combines_search_and_category_filters(self):
        matching = create_status(
            code="pending-payment",
            name="Pending Payment",
        )
        create_status(
            code="pending-review",
            name="Pending Review",
        )
        create_status(
            code="processing-payment",
            name="Processing Payment",
            category=PaymentProviderTransactionStatus.Category.PROCESSING,
        )

        results = list(
            search_payment_provider_transaction_statuses(
                search="payment",
                category=PaymentProviderTransactionStatus.Category.PENDING,
            )
        )

        assert [item.pk for item in results] == [matching.pk]

    def test_accepts_an_existing_queryset(self):
        first = create_status()
        create_status(
            code="processing",
            name="Processing",
            category=PaymentProviderTransactionStatus.Category.PROCESSING,
        )
        queryset = PaymentProviderTransactionStatus.objects.filter(
            pk=first.pk
        )

        results = list(
            search_payment_provider_transaction_statuses(
                queryset=queryset,
                is_active=True,
            )
        )

        assert [item.pk for item in results] == [first.pk]

    def test_empty_search_does_not_filter_results(self):
        first = create_status()
        second = create_status(
            code="processing",
            name="Processing",
            category=PaymentProviderTransactionStatus.Category.PROCESSING,
        )

        results = list(
            search_payment_provider_transaction_statuses(search="   ")
        )

        assert {item.pk for item in results} == {first.pk, second.pk}


class TestGetOrCreatePaymentProviderTransactionStatus:
    def test_creates_status_when_code_does_not_exist(self):
        status, created = get_or_create_payment_provider_transaction_status(
            code="  payment-pending ",
            defaults={"name": "Payment Pending"},
        )

        assert created is True
        assert status.code == "payment-pending"
        assert status.name == "Payment Pending"

    def test_returns_existing_status_without_modifying_it(self):
        existing = create_status(
            code="payment-pending",
            name="Original Name",
        )

        status, created = get_or_create_payment_provider_transaction_status(
            code=" PAYMENT-PENDING ",
            defaults={"name": "Replacement Name"},
        )

        assert created is False
        assert status.pk == existing.pk
        assert status.name == "Original Name"

    def test_requires_name_when_creating(self):
        with pytest.raises(ValidationError):
            get_or_create_payment_provider_transaction_status(
                code="new-status"
            )

    def test_rejects_blank_code(self):
        with pytest.raises(ValidationError):
            get_or_create_payment_provider_transaction_status(
                code=" ",
                defaults={"name": "New Status"},
            )

    def test_applies_all_valid_defaults(self):
        status, created = get_or_create_payment_provider_transaction_status(
            code="success",
            defaults={
                "name": "Successful",
                "category": PaymentProviderTransactionStatus.Category.SUCCESS,
                "is_success": True,
                "is_terminal": True,
                "metadata": {"origin": "test"},
            },
        )

        assert created is True
        assert status.is_success is True
        assert status.is_terminal is True
        assert status.metadata == {"origin": "test"}

    def test_rejects_unsupported_default_fields(self):
        with pytest.raises(ValidationError):
            get_or_create_payment_provider_transaction_status(
                code="new-status",
                defaults={
                    "name": "New Status",
                    "unsupported": True,
                },
            )


class TestEnsureInitialPaymentProviderTransactionStatus:
    def test_returns_active_initial_status_by_id(self):
        status = create_status(is_initial=True)

        result = ensure_initial_payment_provider_transaction_status(
            status_id=status.pk
        )

        assert result.pk == status.pk

    def test_returns_active_initial_status_by_code(self):
        status = create_status(
            code="initial-pending",
            is_initial=True,
        )

        result = ensure_initial_payment_provider_transaction_status(
            code="INITIAL-PENDING"
        )

        assert result.pk == status.pk

    def test_rejects_when_neither_identifier_is_supplied(self):
        with pytest.raises(ValidationError):
            ensure_initial_payment_provider_transaction_status()

    def test_rejects_when_both_identifiers_are_supplied(self):
        status = create_status(is_initial=True)

        with pytest.raises(ValidationError):
            ensure_initial_payment_provider_transaction_status(
                status_id=status.pk,
                code=status.code,
            )

    def test_rejects_unknown_status_id(self):
        with pytest.raises(ValidationError):
            ensure_initial_payment_provider_transaction_status(
                status_id="00000000-0000-0000-0000-000000000000"
            )

    def test_rejects_unknown_status_code(self):
        with pytest.raises(ValidationError):
            ensure_initial_payment_provider_transaction_status(
                code="unknown-status"
            )

    def test_rejects_inactive_status(self):
        status = create_status(
            is_initial=True,
            is_active=False,
        )

        with pytest.raises(ValidationError):
            ensure_initial_payment_provider_transaction_status(
                status_id=status.pk
            )

    def test_rejects_non_initial_status(self):
        status = create_status(is_initial=False)

        with pytest.raises(ValidationError):
            ensure_initial_payment_provider_transaction_status(
                status_id=status.pk
            )

    def test_rejects_provider_specific_status_without_provider(self):
        provider_id = "00000000-0000-0000-0000-000000000001"
        status = create_status(
            provider_id=provider_id,
            is_initial=True,
        )

        with pytest.raises(ValidationError):
            ensure_initial_payment_provider_transaction_status(
                status_id=status.pk
            )

    def test_rejects_status_belonging_to_another_provider(self):
        status = create_status(
            provider_id="00000000-0000-0000-0000-000000000001",
            is_initial=True,
        )

        with pytest.raises(ValidationError):
            ensure_initial_payment_provider_transaction_status(
                provider="00000000-0000-0000-0000-000000000002",
                status_id=status.pk,
            )

    def test_accepts_platform_wide_status_for_provider(self):
        status = create_status(is_initial=True)

        result = ensure_initial_payment_provider_transaction_status(
            provider="00000000-0000-0000-0000-000000000001",
            status_id=status.pk,
        )

        assert result.pk == status.pk


class TestValidatePaymentProviderTransactionStatus:
    def test_returns_valid_saved_status(self):
        status = create_status()

        result = validate_payment_provider_transaction_status(status)

        assert result.pk == status.pk

    def test_rejects_non_model_instance(self):
        with pytest.raises(ValidationError):
            validate_payment_provider_transaction_status(object())

    def test_rejects_unsaved_status(self):
        status = PaymentProviderTransactionStatus(
            code="unsaved",
            name="Unsaved",
        )

        with pytest.raises(ValidationError):
            validate_payment_provider_transaction_status(status)

    def test_rejects_inactive_status_by_default(self):
        status = create_status(is_active=False)

        with pytest.raises(ValidationError):
            validate_payment_provider_transaction_status(status)

    def test_allows_inactive_status_when_active_not_required(self):
        status = create_status(is_active=False)

        result = validate_payment_provider_transaction_status(
            status,
            require_active=False,
        )

        assert result.pk == status.pk

    def test_requires_initial_status_when_requested(self):
        initial = create_status(is_initial=True)

        result = validate_payment_provider_transaction_status(
            initial,
            require_initial=True,
        )

        assert result.pk == initial.pk

    def test_rejects_non_initial_status_when_required(self):
        status = create_status(is_initial=False)

        with pytest.raises(ValidationError):
            validate_payment_provider_transaction_status(
                status,
                require_initial=True,
            )

    def test_requires_terminal_status_when_requested(self):
        terminal = create_status(
            code="cancelled",
            name="Cancelled",
            category=PaymentProviderTransactionStatus.Category.CANCELLED,
            is_terminal=True,
        )

        result = validate_payment_provider_transaction_status(
            terminal,
            require_terminal=True,
        )

        assert result.pk == terminal.pk

    def test_rejects_non_terminal_status_when_required(self):
        status = create_status()

        with pytest.raises(ValidationError):
            validate_payment_provider_transaction_status(
                status,
                require_terminal=True,
            )

    def test_requires_success_status_when_requested(self):
        successful = create_status(
            code="success",
            name="Successful",
            category=PaymentProviderTransactionStatus.Category.SUCCESS,
            is_success=True,
        )

        result = validate_payment_provider_transaction_status(
            successful,
            require_success=True,
        )

        assert result.pk == successful.pk

    def test_rejects_non_success_status_when_required(self):
        status = create_status()

        with pytest.raises(ValidationError):
            validate_payment_provider_transaction_status(
                status,
                require_success=True,
            )

    def test_requires_failure_status_when_requested(self):
        failed = create_status(
            code="failure",
            name="Failed",
            category=PaymentProviderTransactionStatus.Category.FAILURE,
            is_failure=True,
        )

        result = validate_payment_provider_transaction_status(
            failed,
            require_failure=True,
        )

        assert result.pk == failed.pk

    def test_rejects_non_failure_status_when_required(self):
        status = create_status()

        with pytest.raises(ValidationError):
            validate_payment_provider_transaction_status(
                status,
                require_failure=True,
            )

    def test_rejects_conflicting_success_and_failure_requirements(self):
        successful = create_status(
            code="success",
            name="Successful",
            category=PaymentProviderTransactionStatus.Category.SUCCESS,
            is_success=True,
        )

        with pytest.raises(ValidationError):
            validate_payment_provider_transaction_status(
                successful,
                require_success=True,
                require_failure=True,
            )

    def test_accepts_platform_wide_status_for_provider(self):
        status = create_status()

        result = validate_payment_provider_transaction_status(
            status,
            provider="00000000-0000-0000-0000-000000000001",
        )

        assert result.pk == status.pk

    def test_rejects_status_for_another_provider(self):
        status = create_status(
            provider_id="00000000-0000-0000-0000-000000000001",
        )

        with pytest.raises(ValidationError):
            validate_payment_provider_transaction_status(
                status,
                provider="00000000-0000-0000-0000-000000000002",
            )

    def test_accepts_status_for_matching_provider_id(self):
        provider_id = "00000000-0000-0000-0000-000000000001"
        status = create_status(provider_id=provider_id)

        result = validate_payment_provider_transaction_status(
            status,
            provider=provider_id,
        )

        assert result.pk == status.pk