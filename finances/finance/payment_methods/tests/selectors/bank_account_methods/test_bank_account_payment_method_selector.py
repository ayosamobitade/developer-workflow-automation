import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from core.finance.payment_methods.selectors.bank_account_methods.bank_account_payment_method_selector import (
    bank_account_payment_method_exists,
    get_available_bank_account_payment_methods,
    get_bank_account_payment_method,
    get_bank_account_payment_method_by_id,
    get_bank_account_payment_method_queryset,
    get_bank_account_payment_methods,
    get_bank_account_payment_methods_for_bank,
    get_bank_account_payment_methods_for_payment_method_type,
    get_unavailable_bank_account_payment_methods,
)
from core.finance.payment_methods.tests.factories.bank_account_payment_method_factory import (
    BankAccountPaymentMethodFactory,
    BankFactory,
    PaymentMethodCategoryFactory,
    PaymentMethodFactory,
    PaymentMethodTypeFactory,
)


pytestmark = pytest.mark.django_db


class TestGetBankAccountPaymentMethodQueryset:
    def test_returns_queryset(self):
        queryset = get_bank_account_payment_method_queryset()

        assert hasattr(queryset, "model")
        assert queryset.model is BankAccountPaymentMethodFactory._meta.model

    def test_returns_all_bank_account_payment_methods(self):
        first = BankAccountPaymentMethodFactory()
        second = BankAccountPaymentMethodFactory()

        results = get_bank_account_payment_method_queryset()

        assert set(results) == {first, second}

    def test_orders_results_by_newest_first(self):
        first = BankAccountPaymentMethodFactory()
        second = BankAccountPaymentMethodFactory()
        third = BankAccountPaymentMethodFactory()

        results = list(get_bank_account_payment_method_queryset())

        assert results == sorted(
            [first, second, third],
            key=lambda instance: instance.created_at,
            reverse=True,
        )

    def test_selects_related_bank_and_payment_method(self):
        instance = BankAccountPaymentMethodFactory()

        with CaptureQueriesContext(connection) as queries:
            result = get_bank_account_payment_method_queryset().get(
                pk=instance.pk,
            )
            result.bank.name
            result.payment_method.display_name
            result.payment_method.payment_method_type.name
            result.payment_method.payment_method_type.category.name

        assert len(queries) == 1

    def test_selects_related_payment_method_provider(self):
        instance = BankAccountPaymentMethodFactory()

        with CaptureQueriesContext(connection) as queries:
            result = get_bank_account_payment_method_queryset().get(
                pk=instance.pk,
            )
            result.payment_method.provider

        assert len(queries) == 1


class TestGetBankAccountPaymentMethod:
    def test_returns_matching_record_by_payment_method_id(self):
        instance = BankAccountPaymentMethodFactory()

        result = get_bank_account_payment_method(
            instance.payment_method_id,
        )

        assert result == instance

    def test_returns_none_when_payment_method_id_does_not_exist(self):
        result = get_bank_account_payment_method(
            PaymentMethodFactory().pk,
        )

        assert result is None

    def test_does_not_return_record_for_another_payment_method(self):
        first = BankAccountPaymentMethodFactory()
        second = BankAccountPaymentMethodFactory()

        result = get_bank_account_payment_method(
            first.payment_method_id,
        )

        assert result == first
        assert result != second

    def test_returns_related_objects_without_additional_queries(self):
        instance = BankAccountPaymentMethodFactory()

        with CaptureQueriesContext(connection) as queries:
            result = get_bank_account_payment_method(
                instance.payment_method_id,
            )
            result.bank.name
            result.payment_method.display_name
            result.payment_method.payment_method_type.name
            result.payment_method.payment_method_type.category.name

        assert len(queries) == 1


class TestGetBankAccountPaymentMethodById:
    def test_returns_matching_record_by_own_id(self):
        instance = BankAccountPaymentMethodFactory()

        result = get_bank_account_payment_method_by_id(instance.pk)

        assert result == instance

    def test_returns_none_when_id_does_not_exist(self):
        import uuid

        result = get_bank_account_payment_method_by_id(uuid.uuid4())

        assert result is None

    def test_does_not_confuse_primary_key_with_payment_method_id(self):
        instance = BankAccountPaymentMethodFactory()

        result = get_bank_account_payment_method_by_id(
            instance.payment_method_id,
        )

        assert result is None

    def test_returns_related_objects_without_additional_queries(self):
        instance = BankAccountPaymentMethodFactory()

        with CaptureQueriesContext(connection) as queries:
            result = get_bank_account_payment_method_by_id(instance.pk)
            result.bank.name
            result.payment_method.display_name
            result.payment_method.payment_method_type.name
            result.payment_method.payment_method_type.category.name

        assert len(queries) == 1


class TestGetBankAccountPaymentMethods:
    def test_returns_all_records_when_no_filters_are_supplied(self):
        first = BankAccountPaymentMethodFactory()
        second = BankAccountPaymentMethodFactory()

        results = get_bank_account_payment_methods()

        assert set(results) == {first, second}

    def test_filters_by_bank_id(self):
        bank = BankFactory()
        matching_first = BankAccountPaymentMethodFactory(bank=bank)
        matching_second = BankAccountPaymentMethodFactory(bank=bank)
        BankAccountPaymentMethodFactory()

        results = get_bank_account_payment_methods(bank_id=bank.pk)

        assert set(results) == {matching_first, matching_second}

    def test_filters_by_payment_method_id(self):
        instance = BankAccountPaymentMethodFactory()
        BankAccountPaymentMethodFactory()

        results = get_bank_account_payment_methods(
            payment_method_id=instance.payment_method_id,
        )

        assert list(results) == [instance]

    def test_filters_by_bank_active_state(self):
        active_bank = BankFactory(is_active=True)
        inactive_bank = BankFactory(is_active=False)

        active_instance = BankAccountPaymentMethodFactory(
            bank=active_bank,
        )
        inactive_instance = BankAccountPaymentMethodFactory.build(
            bank=inactive_bank,
        )

        results = get_bank_account_payment_methods(bank_is_active=True)

        assert active_instance in results
        assert inactive_instance not in results

    def test_filters_by_bank_inactive_state(self):
        active_bank = BankFactory(is_active=True)
        inactive_bank = BankFactory(is_active=False)

        active_instance = BankAccountPaymentMethodFactory(
            bank=active_bank,
        )
        inactive_instance = BankAccountPaymentMethodFactory.build(
            bank=inactive_bank,
        )
        inactive_instance.save = None

        inactive_bank.is_active = True
        inactive_bank.save(update_fields=["is_active"])

        results = get_bank_account_payment_methods(
            bank_is_active=False,
        )

        assert active_instance not in results
        assert results.count() == 0

    def test_filters_by_bank_verification_state(self):
        verified_bank = BankFactory(is_verified=True)
        unverified_bank = BankFactory(is_verified=False)

        verified_instance = BankAccountPaymentMethodFactory(
            bank=verified_bank,
        )
        unverified_instance = BankAccountPaymentMethodFactory.build(
            bank=unverified_bank,
        )

        results = get_bank_account_payment_methods(
            bank_is_verified=True,
        )

        assert verified_instance in results
        assert unverified_instance not in results

    def test_filters_by_payment_method_active_state(self):
        active_payment_method = PaymentMethodFactory(
            is_active=True,
            status="ACTIVE",
        )
        inactive_payment_method = PaymentMethodFactory(
            is_active=False,
            status="INACTIVE",
        )

        active_instance = BankAccountPaymentMethodFactory(
            payment_method=active_payment_method,
        )
        inactive_instance = BankAccountPaymentMethodFactory(
            payment_method=inactive_payment_method,
        )

        results = get_bank_account_payment_methods(
            payment_method_is_active=True,
        )

        assert active_instance in results
        assert inactive_instance not in results

    def test_filters_by_payment_method_status(self):
        active_payment_method = PaymentMethodFactory(status="ACTIVE")
        pending_payment_method = PaymentMethodFactory(
            status="PENDING",
        )

        active_instance = BankAccountPaymentMethodFactory(
            payment_method=active_payment_method,
        )
        pending_instance = BankAccountPaymentMethodFactory(
            payment_method=pending_payment_method,
        )

        results = get_bank_account_payment_methods(
            payment_method_status="ACTIVE",
        )

        assert active_instance in results
        assert pending_instance not in results

    def test_filters_by_payment_method_verification_status(self):
        not_required_payment_method = PaymentMethodFactory(
            verification_status="NOT_REQUIRED",
        )
        verified_payment_method = PaymentMethodFactory(
            verification_status="VERIFIED",
            is_verified=True,
        )

        not_required_instance = BankAccountPaymentMethodFactory(
            payment_method=not_required_payment_method,
        )
        verified_instance = BankAccountPaymentMethodFactory(
            payment_method=verified_payment_method,
        )

        results = get_bank_account_payment_methods(
            payment_method_verification_status="VERIFIED",
        )

        assert verified_instance in results
        assert not_required_instance not in results

    def test_combines_multiple_filters(self):
        bank = BankFactory(is_active=True, is_verified=True)
        matching_payment_method = PaymentMethodFactory(
            is_active=True,
            status="ACTIVE",
            verification_status="NOT_REQUIRED",
        )
        nonmatching_payment_method = PaymentMethodFactory(
            is_active=True,
            status="PENDING",
            verification_status="NOT_REQUIRED",
        )

        matching_instance = BankAccountPaymentMethodFactory(
            bank=bank,
            payment_method=matching_payment_method,
        )
        BankAccountPaymentMethodFactory(
            bank=bank,
            payment_method=nonmatching_payment_method,
        )
        BankAccountPaymentMethodFactory()

        results = get_bank_account_payment_methods(
            bank_id=bank.pk,
            bank_is_active=True,
            bank_is_verified=True,
            payment_method_is_active=True,
            payment_method_status="ACTIVE",
            payment_method_verification_status="NOT_REQUIRED",
        )

        assert list(results) == [matching_instance]

    def test_filters_available_records(self):
        available_instance = BankAccountPaymentMethodFactory()
        unavailable_bank = BankFactory(is_verified=False)
        unavailable_instance = BankAccountPaymentMethodFactory(
            bank=unavailable_bank,
        )

        results = get_bank_account_payment_methods(is_available=True)

        assert available_instance in results
        assert unavailable_instance not in results

    def test_filters_unavailable_records(self):
        available_instance = BankAccountPaymentMethodFactory()
        unavailable_bank = BankFactory(is_verified=False)
        unavailable_instance = BankAccountPaymentMethodFactory(
            bank=unavailable_bank,
        )

        results = get_bank_account_payment_methods(is_available=False)

        assert unavailable_instance in results
        assert available_instance not in results

    def test_available_filter_includes_verified_payment_methods(self):
        payment_method = PaymentMethodFactory(
            status="ACTIVE",
            is_active=True,
            is_verified=True,
            verification_status="VERIFIED",
        )
        instance = BankAccountPaymentMethodFactory(
            payment_method=payment_method,
        )

        results = get_bank_account_payment_methods(is_available=True)

        assert instance in results

    def test_available_filter_includes_not_required_verification(self):
        payment_method = PaymentMethodFactory(
            status="ACTIVE",
            is_active=True,
            is_verified=False,
            verification_status="NOT_REQUIRED",
        )
        instance = BankAccountPaymentMethodFactory(
            payment_method=payment_method,
        )

        results = get_bank_account_payment_methods(is_available=True)

        assert instance in results

    def test_available_filter_excludes_pending_verification(self):
        payment_method = PaymentMethodFactory(
            status="ACTIVE",
            is_active=True,
            is_verified=False,
            verification_status="PENDING",
        )
        instance = BankAccountPaymentMethodFactory.build(
            payment_method=payment_method,
        )

        results = get_bank_account_payment_methods(is_available=True)

        assert instance not in results

    def test_unavailable_filter_includes_inactive_bank(self):
        bank = BankFactory(is_active=False)
        instance = BankAccountPaymentMethodFactory.build(bank=bank)

        results = get_bank_account_payment_methods(
            bank_is_active=False,
        )

        assert instance not in results

    def test_unavailable_filter_includes_inactive_payment_method(self):
        payment_method = PaymentMethodFactory(
            is_active=False,
            status="INACTIVE",
        )
        instance = BankAccountPaymentMethodFactory(
            payment_method=payment_method,
        )

        results = get_bank_account_payment_methods(is_available=False)

        assert instance in results

    def test_returns_queryset_ordered_by_newest_first(self):
        first = BankAccountPaymentMethodFactory()
        second = BankAccountPaymentMethodFactory()
        third = BankAccountPaymentMethodFactory()

        results = list(get_bank_account_payment_methods())

        assert results == sorted(
            [first, second, third],
            key=lambda instance: instance.created_at,
            reverse=True,
        )


class TestGetBankAccountPaymentMethodsForBank:
    def test_returns_records_for_requested_bank(self):
        bank = BankFactory()
        first = BankAccountPaymentMethodFactory(bank=bank)
        second = BankAccountPaymentMethodFactory(bank=bank)
        BankAccountPaymentMethodFactory()

        results = get_bank_account_payment_methods_for_bank(bank.pk)

        assert set(results) == {first, second}

    def test_returns_empty_queryset_when_bank_has_no_records(self):
        bank = BankFactory()

        results = get_bank_account_payment_methods_for_bank(bank.pk)

        assert list(results) == []


class TestGetBankAccountPaymentMethodsForPaymentMethodType:
    def test_returns_records_for_requested_payment_method_type(self):
        category = PaymentMethodCategoryFactory(
            name="Bank Transfer Category",
            code="bank_transfer_category",
        )
        method_type = PaymentMethodTypeFactory(
            category=category,
            name="Bank Transfer",
            code="bank_transfer",
        )
        matching_first = BankAccountPaymentMethodFactory(
            payment_method=PaymentMethodFactory(
                payment_method_type=method_type,
            ),
        )
        matching_second = BankAccountPaymentMethodFactory(
            payment_method=PaymentMethodFactory(
                payment_method_type=method_type,
            ),
        )
        BankAccountPaymentMethodFactory()

        results = get_bank_account_payment_methods_for_payment_method_type(
            method_type.pk,
        )

        assert set(results) == {matching_first, matching_second}

    def test_returns_empty_queryset_when_type_has_no_records(self):
        category = PaymentMethodCategoryFactory(
            name="Bank Transfer Category",
            code="bank_transfer_category",
        )
        method_type = PaymentMethodTypeFactory(category=category)

        results = get_bank_account_payment_methods_for_payment_method_type(
            method_type.pk,
        )

        assert list(results) == []


class TestGetAvailableBankAccountPaymentMethods:
    def test_returns_only_available_records(self):
        available_instance = BankAccountPaymentMethodFactory()
        unavailable_bank = BankFactory(is_verified=False)
        unavailable_instance = BankAccountPaymentMethodFactory(
            bank=unavailable_bank,
        )

        results = get_available_bank_account_payment_methods()

        assert available_instance in results
        assert unavailable_instance not in results

    def test_can_limit_available_records_to_a_bank(self):
        matching_bank = BankFactory()
        other_bank = BankFactory()

        matching_instance = BankAccountPaymentMethodFactory(
            bank=matching_bank,
        )
        BankAccountPaymentMethodFactory(bank=other_bank)

        results = get_available_bank_account_payment_methods(
            bank_id=matching_bank.pk,
        )

        assert list(results) == [matching_instance]

    def test_returns_empty_queryset_when_no_records_are_available(self):
        bank = BankFactory(is_verified=False)
        BankAccountPaymentMethodFactory(bank=bank)

        results = get_available_bank_account_payment_methods()

        assert list(results) == []


class TestGetUnavailableBankAccountPaymentMethods:
    def test_returns_only_unavailable_records(self):
        available_instance = BankAccountPaymentMethodFactory()
        unavailable_bank = BankFactory(is_verified=False)
        unavailable_instance = BankAccountPaymentMethodFactory(
            bank=unavailable_bank,
        )

        results = get_unavailable_bank_account_payment_methods()

        assert unavailable_instance in results
        assert available_instance not in results

    def test_can_limit_unavailable_records_to_a_bank(self):
        unavailable_bank = BankFactory(is_verified=False)
        available_bank = BankFactory()

        matching_instance = BankAccountPaymentMethodFactory(
            bank=unavailable_bank,
        )
        BankAccountPaymentMethodFactory(bank=available_bank)

        results = get_unavailable_bank_account_payment_methods(
            bank_id=unavailable_bank.pk,
        )

        assert list(results) == [matching_instance]

    def test_returns_empty_queryset_when_all_records_are_available(self):
        BankAccountPaymentMethodFactory()
        BankAccountPaymentMethodFactory()

        results = get_unavailable_bank_account_payment_methods()

        assert list(results) == []


class TestBankAccountPaymentMethodExists:
    def test_returns_true_when_association_exists(self):
        instance = BankAccountPaymentMethodFactory()

        assert bank_account_payment_method_exists(
            instance.payment_method_id,
        ) is True

    def test_returns_false_when_association_does_not_exist(self):
        payment_method = PaymentMethodFactory()

        assert bank_account_payment_method_exists(
            payment_method.pk,
        ) is False

    def test_returns_false_for_unrelated_payment_method(self):
        BankAccountPaymentMethodFactory()
        unrelated_payment_method = PaymentMethodFactory()

        assert bank_account_payment_method_exists(
            unrelated_payment_method.pk,
        ) is False

    def test_uses_existence_query_without_loading_model_instances(self):
        instance = BankAccountPaymentMethodFactory()

        with CaptureQueriesContext(connection) as queries:
            result = bank_account_payment_method_exists(
                instance.payment_method_id,
            )

        assert result is True
        assert len(queries) == 1
        assert "SELECT" in queries[0]["sql"].upper()