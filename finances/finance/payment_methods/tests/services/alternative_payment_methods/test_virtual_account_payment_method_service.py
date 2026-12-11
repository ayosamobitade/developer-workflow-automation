from datetime import timedelta
from unittest.mock import patch

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.utils import timezone

from core.finance.payment_methods.models.alternative_payment_methods.virtual_account_payment_method import (
    VirtualAccountPaymentMethod,
)
from core.finance.payment_methods.services.alternative_payment_methods.virtual_account_payment_method_service import (
    VirtualAccountPaymentMethodService as Service,
)
from core.finance.payment_methods.tests.factories.alternative_payment_method_details_factory import (
    PaymentMethodFactory,
)
from core.finance.payment_methods.tests.factories.virtual_account_payment_method_factory import (
    VirtualAccountPaymentMethodFactory,
)


pytestmark = pytest.mark.django_db


def create_account(**overrides):
    """Create a virtual account with valid defaults."""
    defaults = {
        "account_type": VirtualAccountPaymentMethod.AccountType.STATIC,
        "account_number": "1234567890",
        "account_name": "Test Account Holder",
        "bank_name": "Access Bank",
        "bank_code": "044",
        "provider_reference": "provider-reference-001",
        "provider_name": "Test Provider",
        "country_code": "NG",
        "currency": "NGN",
        "status": VirtualAccountPaymentMethod.AccountStatus.PENDING,
        "is_available": True,
        "is_reusable": True,
        "expires_at": None,
        "instructions": "Transfer to this account.",
        "metadata": {},
    }
    defaults.update(overrides)
    return VirtualAccountPaymentMethodFactory(**defaults)


def assert_validation_error(callable_, field=None):
    """Assert that a service operation raises a validation error."""
    with pytest.raises(ValidationError) as exc_info:
        callable_()

    if field is not None:
        assert field in exc_info.value.message_dict

    return exc_info.value


class TestVirtualAccountPaymentMethodServiceRetrieval:
    def test_get_by_id_returns_matching_account(self):
        account = create_account()

        result = Service.get_by_id(account.pk)

        assert result == account

    def test_get_by_id_returns_none_for_unknown_id(self):
        assert Service.get_by_id("00000000-0000-0000-0000-000000000001") is None

    def test_get_by_payment_method_id_returns_matching_account(self):
        account = create_account()

        result = Service.get_by_payment_method_id(account.payment_method_id)

        assert result == account

    def test_get_by_payment_method_returns_matching_account(self):
        account = create_account()

        result = Service.get_by_payment_method(account.payment_method)

        assert result == account

    def test_get_all_returns_all_accounts(self):
        accounts = [create_account() for _ in range(3)]

        result = Service.get_all()

        assert result.count() == 3
        assert set(result) == set(accounts)

    def test_get_usable_accounts_returns_only_usable_accounts(self):
        usable = create_account(
            status=VirtualAccountPaymentMethod.AccountStatus.ACTIVE,
            is_available=True,
        )
        create_account(
            status=VirtualAccountPaymentMethod.AccountStatus.PENDING,
            is_available=True,
        )
        create_account(
            status=VirtualAccountPaymentMethod.AccountStatus.INACTIVE,
            is_available=False,
        )

        assert list(Service.get_usable_accounts()) == [usable]

    def test_get_collection_passes_filters_to_selector(self):
        matching = create_account(
            country_code="GH",
            currency="GHS",
        )
        create_account(
            country_code="NG",
            currency="NGN",
        )

        result = Service.get_collection(
            country_code="GH",
            currency="GHS",
        )

        assert list(result) == [matching]


class TestVirtualAccountPaymentMethodServiceCreate:
    def test_create_with_payment_method_instance(self):
        payment_method = PaymentMethodFactory()

        account = Service.create(
            payment_method=payment_method,
            account_number="1234567890",
            account_name="Account Holder",
            bank_name="Access Bank",
            bank_code="044",
        )

        assert account.pk is not None
        assert account.payment_method_id == payment_method.pk
        assert account.status == VirtualAccountPaymentMethod.AccountStatus.PENDING
        assert account.account_number == "1234567890"

    def test_create_with_payment_method_id(self):
        payment_method = PaymentMethodFactory()

        account = Service.create(
            payment_method_id=payment_method.pk,
            account_number="1234567891",
            account_name="Account Holder",
            bank_name="Access Bank",
            bank_code="044",
        )

        assert account.payment_method_id == payment_method.pk

    def test_create_persists_optional_fields(self):
        payment_method = PaymentMethodFactory()
        expires_at = timezone.now() + timedelta(days=30)
        metadata = {"allocation_source": "provider"}

        account = Service.create(
            payment_method=payment_method,
            account_type=VirtualAccountPaymentMethod.AccountType.DYNAMIC,
            account_number="1234567892",
            account_name="Account Holder",
            bank_name="Zenith Bank",
            bank_code="057",
            provider_reference="provider-ref-002",
            provider_name="Provider Two",
            country_code="NG",
            currency="NGN",
            is_reusable=False,
            expires_at=expires_at,
            instructions="Use this account for payment.",
            metadata=metadata,
        )

        assert account.account_type == VirtualAccountPaymentMethod.AccountType.DYNAMIC
        assert account.bank_name == "Zenith Bank"
        assert account.provider_reference == "provider-ref-002"
        assert account.is_reusable is False
        assert account.expires_at == expires_at
        assert account.metadata == metadata

    def test_create_rejects_missing_payment_method(self):
        assert_validation_error(
            lambda: Service.create(
                account_number="1234567890",
                account_name="Account Holder",
                bank_name="Access Bank",
            ),
            "payment_method",
        )

    def test_create_rejects_both_payment_method_arguments(self):
        payment_method = PaymentMethodFactory()

        assert_validation_error(
            lambda: Service.create(
                payment_method=payment_method,
                payment_method_id=payment_method.pk,
                account_number="1234567890",
                account_name="Account Holder",
                bank_name="Access Bank",
            ),
            "payment_method",
        )

    def test_create_rejects_unsaved_payment_method_instance(self):
        payment_method = PaymentMethodFactory.build()

        assert_validation_error(
            lambda: Service.create(
                payment_method=payment_method,
                account_number="1234567890",
                account_name="Account Holder",
                bank_name="Access Bank",
            ),
            "payment_method",
        )

    def test_create_rejects_duplicate_payment_method_allocation(self):
        existing = create_account()

        assert_validation_error(
            lambda: Service.create(
                payment_method_id=existing.payment_method_id,
                account_number="1234567893",
                account_name="Another Holder",
                bank_name="Another Bank",
                bank_code="058",
            ),
            "payment_method",
        )

    def test_create_rejects_payment_method_in_data(self):
        payment_method = PaymentMethodFactory()

        assert_validation_error(
            lambda: Service.create(
                payment_method_id=payment_method.pk,
                payment_method=payment_method,
                account_number="1234567894",
                account_name="Account Holder",
                bank_name="Access Bank",
            ),
            "payment_method",
        )

    def test_create_rejects_payment_method_id_in_data(self):
        payment_method = PaymentMethodFactory()

        assert_validation_error(
            lambda: Service.create(
                payment_method_id=payment_method.pk,
                account_number="1234567895",
                account_name="Account Holder",
                bank_name="Access Bank",
            ),
            "payment_method",
        )

    @pytest.mark.parametrize(
        "metadata",
        [
            None,
            [],
            "invalid",
            {"password": "secret"},
            {"pin": "1234"},
            {"nested": {"otp": "123456"}},
            {"items": [{"access_token": "secret"}]},
            {"api-key": "secret"},
            {"authentication_secret": "secret"},
        ],
    )
    def test_create_rejects_invalid_or_sensitive_metadata(self, metadata):
        payment_method = PaymentMethodFactory()

        assert_validation_error(
            lambda: Service.create(
                payment_method=payment_method,
                account_number="1234567896",
                account_name="Account Holder",
                bank_name="Access Bank",
                metadata=metadata,
            ),
            "metadata",
        )

        assert not VirtualAccountPaymentMethod.objects.filter(
            payment_method_id=payment_method.pk,
        ).exists()

    def test_create_accepts_non_sensitive_nested_metadata(self):
        payment_method = PaymentMethodFactory()
        metadata = {
            "allocation": {
                "source": "provider",
                "region": "west",
            },
            "features": ["static", "reusable"],
        }

        account = Service.create(
            payment_method=payment_method,
            account_number="1234567897",
            account_name="Account Holder",
            bank_name="Access Bank",
            metadata=metadata,
        )

        assert account.metadata == metadata

    def test_create_rejects_invalid_model_fields(self):
        payment_method = PaymentMethodFactory()

        assert_validation_error(
            lambda: Service.create(
                payment_method=payment_method,
                account_number="12",
                account_name="Account Holder",
                bank_name="Access Bank",
            ),
            "account_number",
        )

    def test_create_does_not_create_record_when_validation_fails(self):
        payment_method = PaymentMethodFactory()

        with pytest.raises(ValidationError):
            Service.create(
                payment_method=payment_method,
                account_number="invalid account number!",
                account_name="Account Holder",
                bank_name="Access Bank",
            )

        assert not VirtualAccountPaymentMethod.objects.filter(
            payment_method_id=payment_method.pk,
        ).exists()


class TestVirtualAccountPaymentMethodServiceUpdate:
    def test_update_with_keyword_changes(self):
        account = create_account()

        result = Service.update(
            account.pk,
            account_name="Updated Account Holder",
            bank_name="Zenith Bank",
            provider_name="Updated Provider",
        )

        account.refresh_from_db()

        assert result.pk == account.pk
        assert account.account_name == "Updated Account Holder"
        assert account.bank_name == "Zenith Bank"
        assert account.provider_name == "Updated Provider"

    def test_update_with_data_dictionary(self):
        account = create_account()

        result = Service.update(
            account.pk,
            data={
                "account_name": "Dictionary Update",
                "currency": "USD",
            },
        )

        assert result.account_name == "Dictionary Update"
        assert result.currency == "USD"

    def test_update_combines_data_and_keyword_changes(self):
        account = create_account()

        result = Service.update(
            account.pk,
            data={"account_name": "Updated Holder"},
            bank_name="Updated Bank",
        )

        assert result.account_name == "Updated Holder"
        assert result.bank_name == "Updated Bank"

    def test_update_returns_none_for_missing_account(self):
        assert Service.update(
            "00000000-0000-0000-0000-000000000001",
            account_name="Updated",
        ) is None

    def test_update_rejects_empty_updates(self):
        account = create_account()

        assert_validation_error(
            lambda: Service.update(account.pk),
            "__all__",
        )

    def test_update_rejects_non_dictionary_data(self):
        account = create_account()

        assert_validation_error(
            lambda: Service.update(
                account.pk,
                data=["account_name"],
            ),
            "data",
        )

    def test_update_rejects_duplicate_field_arguments(self):
        account = create_account()

        assert_validation_error(
            lambda: Service.update(
                account.pk,
                data={"account_name": "First"},
                account_name="Second",
            ),
            "account_name",
        )

    @pytest.mark.parametrize(
        "field,value",
        [
            ("id", "00000000-0000-0000-0000-000000000001"),
            ("pk", "00000000-0000-0000-0000-000000000001"),
            ("payment_method", None),
            ("payment_method_id", None),
            ("status", VirtualAccountPaymentMethod.AccountStatus.ACTIVE),
            ("is_available", False),
            ("created_at", timezone.now()),
            ("updated_at", timezone.now()),
            ("unknown_field", "value"),
        ],
    )
    def test_update_rejects_protected_or_unknown_fields(self, field, value):
        account = create_account()

        assert_validation_error(
            lambda: Service.update(account.pk, **{field: value}),
            field,
        )

    def test_update_rejects_non_dictionary_metadata(self):
        account = create_account()

        assert_validation_error(
            lambda: Service.update(account.pk, metadata=[]),
            "metadata",
        )

    def test_update_rejects_sensitive_metadata(self):
        account = create_account()

        assert_validation_error(
            lambda: Service.update(
                account.pk,
                metadata={"nested": {"password": "secret"}},
            ),
            "metadata",
        )

    def test_update_validates_model_constraints(self):
        account = create_account()

        assert_validation_error(
            lambda: Service.update(
                account.pk,
                account_number="invalid number!",
            ),
            "account_number",
        )

        account.refresh_from_db()
        assert account.account_number == "1234567890"

    def test_update_normalizes_model_fields(self):
        account = create_account()

        result = Service.update(
            account.pk,
            account_number=" 123 456 7898 ",
            account_name="  Updated Holder  ",
            bank_name="  First Bank  ",
            country_code=" gh ",
            currency=" ghs ",
        )

        assert result.account_number == "1234567898"
        assert result.account_name == "Updated Holder"
        assert result.bank_name == "First Bank"
        assert result.country_code == "GH"
        assert result.currency == "GHS"

    def test_update_returns_persisted_record(self):
        account = create_account()

        result = Service.update(
            account.pk,
            account_name="Persisted Holder",
        )

        persisted = VirtualAccountPaymentMethod.objects.get(pk=account.pk)

        assert result.account_name == "Persisted Holder"
        assert persisted.account_name == "Persisted Holder"


class TestVirtualAccountPaymentMethodServiceMetadata:
    def test_update_metadata_merges_by_default(self):
        account = create_account(
            metadata={
                "allocation_source": "provider",
                "region": "west",
            },
        )

        result = Service.update_metadata(
            account.pk,
            {"provider_account_id": "provider-123"},
        )

        assert result.metadata == {
            "allocation_source": "provider",
            "region": "west",
            "provider_account_id": "provider-123",
        }

    def test_update_metadata_replaces_when_merge_is_false(self):
        account = create_account(
            metadata={
                "allocation_source": "provider",
                "region": "west",
            },
        )

        result = Service.update_metadata(
            account.pk,
            {"provider_account_id": "provider-123"},
            merge=False,
        )

        assert result.metadata == {
            "provider_account_id": "provider-123",
        }

    def test_update_metadata_can_overwrite_existing_keys(self):
        account = create_account(
            metadata={"region": "west"},
        )

        result = Service.update_metadata(
            account.pk,
            {"region": "east"},
        )

        assert result.metadata["region"] == "east"

    def test_update_metadata_returns_none_for_missing_account(self):
        assert Service.update_metadata(
            "00000000-0000-0000-0000-000000000001",
            {"region": "west"},
        ) is None

    def test_update_metadata_rejects_non_dictionary(self):
        account = create_account()

        assert_validation_error(
            lambda: Service.update_metadata(account.pk, ["invalid"]),
            "metadata",
        )

    @pytest.mark.parametrize(
        "metadata",
        [
            {"password": "secret"},
            {"nested": {"pin": "1234"}},
            {"items": [{"otp": "123456"}]},
            {"refresh-token": "secret"},
            {"api_key": "secret"},
        ],
    )
    def test_update_metadata_rejects_sensitive_keys(self, metadata):
        account = create_account(metadata={"safe": True})

        assert_validation_error(
            lambda: Service.update_metadata(account.pk, metadata),
            "metadata",
        )

        account.refresh_from_db()
        assert account.metadata == {"safe": True}

    def test_update_metadata_revalidates_merged_metadata(self):
        account = create_account(
            metadata={"safe": True},
        )

        result = Service.update_metadata(
            account.pk,
            {"region": "west"},
        )

        assert result.metadata == {
            "safe": True,
            "region": "west",
        }


class TestVirtualAccountPaymentMethodServiceConvenienceUpdates:
    def test_update_instructions(self):
        account = create_account()

        result = Service.update_instructions(
            account.pk,
            "  Pay using bank transfer.  ",
        )

        assert result.instructions == "Pay using bank transfer."

    def test_update_instructions_with_none_clears_instructions(self):
        account = create_account(
            instructions="Existing instructions",
        )

        result = Service.update_instructions(account.pk, None)

        assert result.instructions == ""

    def test_update_instructions_rejects_non_string(self):
        account = create_account()

        assert_validation_error(
            lambda: Service.update_instructions(account.pk, 123),
            "instructions",
        )

    def test_set_reusable(self):
        account = create_account(is_reusable=True)

        result = Service.set_reusable(account.pk, False)

        assert result.is_reusable is False

    @pytest.mark.parametrize("value", [None, 0, 1, "false", [], {}])
    def test_set_reusable_rejects_non_boolean_values(self, value):
        account = create_account()

        assert_validation_error(
            lambda: Service.set_reusable(account.pk, value),
            "is_reusable",
        )

    def test_convenience_updates_return_none_for_missing_account(self):
        missing_id = "00000000-0000-0000-0000-000000000001"

        assert Service.update_instructions(missing_id, "Instructions") is None
        assert Service.set_reusable(missing_id, False) is None


class TestVirtualAccountPaymentMethodServiceLifecycle:
    def test_activate_pending_account(self):
        account = create_account(
            status=VirtualAccountPaymentMethod.AccountStatus.PENDING,
            is_available=True,
        )

        result = Service.activate(account.pk)

        assert result.status == VirtualAccountPaymentMethod.AccountStatus.ACTIVE
        assert result.is_available is True
        assert result.is_usable is True

    def test_activate_inactive_account(self):
        account = create_account(
            status=VirtualAccountPaymentMethod.AccountStatus.INACTIVE,
            is_available=False,
        )

        result = Service.activate(account.pk)

        assert result.status == VirtualAccountPaymentMethod.AccountStatus.ACTIVE
        assert result.is_available is True

    @pytest.mark.parametrize(
        "status",
        [
            VirtualAccountPaymentMethod.AccountStatus.EXPIRED,
            VirtualAccountPaymentMethod.AccountStatus.CLOSED,
        ],
    )
    def test_activate_rejects_terminal_accounts(self, status):
        account = create_account(
            status=status,
            is_available=False,
        )

        assert_validation_error(
            lambda: Service.activate(account.pk),
            "status",
        )

    def test_activate_rejects_expired_date(self):
        account = create_account(
            status=VirtualAccountPaymentMethod.AccountStatus.PENDING,
            is_available=True,
        )

        VirtualAccountPaymentMethod.objects.filter(pk=account.pk).update(
            expires_at=timezone.now() - timedelta(days=1),
        )

        assert_validation_error(
            lambda: Service.activate(account.pk),
            "expires_at",
        )

    def test_activate_returns_none_for_missing_account(self):
        assert Service.activate(
            "00000000-0000-0000-0000-000000000001",
        ) is None

    def test_deactivate_account(self):
        account = create_account(
            status=VirtualAccountPaymentMethod.AccountStatus.ACTIVE,
            is_available=True,
        )

        result = Service.deactivate(account.pk)

        assert result.status == VirtualAccountPaymentMethod.AccountStatus.INACTIVE
        assert result.is_available is False

    def test_mark_pending(self):
        account = create_account(
            status=VirtualAccountPaymentMethod.AccountStatus.INACTIVE,
            is_available=False,
        )

        result = Service.mark_pending(account.pk)

        assert result.status == VirtualAccountPaymentMethod.AccountStatus.PENDING
        assert result.is_available is True

    @pytest.mark.parametrize(
        "status",
        [
            VirtualAccountPaymentMethod.AccountStatus.EXPIRED,
            VirtualAccountPaymentMethod.AccountStatus.CLOSED,
        ],
    )
    def test_mark_pending_rejects_terminal_accounts(self, status):
        account = create_account(
            status=status,
            is_available=False,
        )

        assert_validation_error(
            lambda: Service.mark_pending(account.pk),
            "status",
        )

    def test_expire_account(self):
        account = create_account(
            status=VirtualAccountPaymentMethod.AccountStatus.ACTIVE,
            is_available=True,
        )

        result = Service.expire(account.pk)

        assert result.status == VirtualAccountPaymentMethod.AccountStatus.EXPIRED
        assert result.is_available is False

    def test_close_account(self):
        account = create_account(
            status=VirtualAccountPaymentMethod.AccountStatus.ACTIVE,
            is_available=True,
        )

        result = Service.close(account.pk)

        assert result.status == VirtualAccountPaymentMethod.AccountStatus.CLOSED
        assert result.is_available is False

    def test_mark_available_for_active_account(self):
        account = create_account(
            status=VirtualAccountPaymentMethod.AccountStatus.ACTIVE,
            is_available=True,
        )
        Service.mark_unavailable(account.pk)

        result = Service.activate(account.pk)
        result = Service.mark_available(result.pk)

        assert result.status == VirtualAccountPaymentMethod.AccountStatus.ACTIVE
        assert result.is_available is True

    @pytest.mark.parametrize(
        "status",
        [
            VirtualAccountPaymentMethod.AccountStatus.PENDING,
            VirtualAccountPaymentMethod.AccountStatus.INACTIVE,
            VirtualAccountPaymentMethod.AccountStatus.EXPIRED,
            VirtualAccountPaymentMethod.AccountStatus.CLOSED,
        ],
    )
    def test_mark_available_rejects_non_active_accounts(self, status):
        account = create_account(
            status=status,
            is_available=status == VirtualAccountPaymentMethod.AccountStatus.PENDING,
        )

        assert_validation_error(
            lambda: Service.mark_available(account.pk),
            "status",
        )

    def test_mark_available_rejects_expired_account_date(self):
        account = create_account(
            status=VirtualAccountPaymentMethod.AccountStatus.ACTIVE,
            is_available=True,
        )

        VirtualAccountPaymentMethod.objects.filter(pk=account.pk).update(
            expires_at=timezone.now() - timedelta(days=1),
        )

        assert_validation_error(
            lambda: Service.mark_available(account.pk),
            "expires_at",
        )

    def test_mark_unavailable_transitions_active_to_inactive(self):
        account = create_account(
            status=VirtualAccountPaymentMethod.AccountStatus.ACTIVE,
            is_available=True,
        )

        result = Service.mark_unavailable(account.pk)

        assert result.status == VirtualAccountPaymentMethod.AccountStatus.INACTIVE
        assert result.is_available is False

    def test_mark_unavailable_preserves_pending_status(self):
        account = create_account(
            status=VirtualAccountPaymentMethod.AccountStatus.PENDING,
            is_available=True,
        )

        result = Service.mark_unavailable(account.pk)

        assert result.status == VirtualAccountPaymentMethod.AccountStatus.PENDING
        assert result.is_available is False

    def test_mark_unavailable_preserves_terminal_status(self):
        account = create_account(
            status=VirtualAccountPaymentMethod.AccountStatus.EXPIRED,
            is_available=False,
        )

        result = Service.mark_unavailable(account.pk)

        assert result.status == VirtualAccountPaymentMethod.AccountStatus.EXPIRED
        assert result.is_available is False

    def test_lifecycle_operations_return_none_for_missing_account(self):
        missing_id = "00000000-0000-0000-0000-000000000001"

        assert Service.deactivate(missing_id) is None
        assert Service.mark_pending(missing_id) is None
        assert Service.expire(missing_id) is None
        assert Service.close(missing_id) is None
        assert Service.mark_available(missing_id) is None
        assert Service.mark_unavailable(missing_id) is None


class TestVirtualAccountPaymentMethodServiceExpiration:
    def test_extend_expiration_with_explicit_datetime(self):
        account = create_account()
        expiration = timezone.now() + timedelta(days=30)

        result = Service.extend_expiration(
            account.pk,
            expires_at=expiration,
        )

        assert result.expires_at == expiration

    def test_extend_expiration_with_days(self):
        account = create_account()

        before = timezone.now()
        result = Service.extend_expiration(account.pk, days=10)
        after = timezone.now()

        assert before + timedelta(days=10) <= result.expires_at
        assert result.expires_at <= after + timedelta(days=10)

    def test_extend_expiration_rejects_both_arguments(self):
        account = create_account()

        assert_validation_error(
            lambda: Service.extend_expiration(
                account.pk,
                timezone.now() + timedelta(days=1),
                days=2,
            ),
            "expires_at",
        )

    def test_extend_expiration_rejects_missing_expiration(self):
        account = create_account()

        assert_validation_error(
            lambda: Service.extend_expiration(account.pk),
            "expires_at",
        )

    @pytest.mark.parametrize("days", [0, -1, True, 1.5, "5"])
    def test_extend_expiration_rejects_invalid_days(self, days):
        account = create_account()

        assert_validation_error(
            lambda: Service.extend_expiration(account.pk, days=days),
            "days",
        )

    def test_extend_expiration_rejects_past_datetime(self):
        account = create_account()

        assert_validation_error(
            lambda: Service.extend_expiration(
                account.pk,
                expires_at=timezone.now() - timedelta(days=1),
            ),
            "expires_at",
        )

    @pytest.mark.parametrize(
        "status",
        [
            VirtualAccountPaymentMethod.AccountStatus.EXPIRED,
            VirtualAccountPaymentMethod.AccountStatus.CLOSED,
        ],
    )
    def test_extend_expiration_rejects_terminal_accounts(self, status):
        account = create_account(
            status=status,
            is_available=False,
        )

        assert_validation_error(
            lambda: Service.extend_expiration(
                account.pk,
                days=5,
            ),
            "status",
        )

    def test_extend_expiration_returns_none_for_missing_account(self):
        assert Service.extend_expiration(
            "00000000-0000-0000-0000-000000000001",
            days=5,
        ) is None

    def test_remove_expiration(self):
        account = create_account(
            expires_at=timezone.now() + timedelta(days=5),
        )

        result = Service.remove_expiration(account.pk)

        assert result.expires_at is None

    @pytest.mark.parametrize(
        "status",
        [
            VirtualAccountPaymentMethod.AccountStatus.EXPIRED,
            VirtualAccountPaymentMethod.AccountStatus.CLOSED,
        ],
    )
    def test_remove_expiration_rejects_terminal_accounts(self, status):
        account = create_account(
            status=status,
            is_available=False,
            expires_at=timezone.now() - timedelta(days=1),
        )

        assert_validation_error(
            lambda: Service.remove_expiration(account.pk),
            "status",
        )

    def test_remove_expiration_returns_none_for_missing_account(self):
        assert Service.remove_expiration(
            "00000000-0000-0000-0000-000000000001",
        ) is None

    def test_general_update_can_remove_expiration(self):
        account = create_account(
            expires_at=timezone.now() + timedelta(days=5),
        )

        result = Service.update(account.pk, expires_at=None)

        assert result.expires_at is None


class TestVirtualAccountPaymentMethodServiceDeletion:
    def test_delete_removes_virtual_account_only(self):
        account = create_account()
        payment_method = account.payment_method

        result = Service.delete(account.pk)

        assert result is True
        assert not VirtualAccountPaymentMethod.objects.filter(
            pk=account.pk,
        ).exists()

        payment_method.refresh_from_db()
        assert payment_method.pk == account.payment_method_id

    def test_delete_returns_false_for_missing_account(self):
        assert Service.delete(
            "00000000-0000-0000-0000-000000000001",
        ) is False

    def test_delete_does_not_delete_payment_method(self):
        account = create_account()
        payment_method_id = account.payment_method_id

        Service.delete(account.pk)

        from core.finance.payment_methods.models.payment_method import (
            PaymentMethod,
        )

        assert PaymentMethod.objects.filter(pk=payment_method_id).exists()


class TestVirtualAccountPaymentMethodServiceLookupsAndCounts:
    def test_exists_for_payment_method(self):
        account = create_account()

        assert Service.exists_for_payment_method(account.payment_method_id) is True
        assert Service.exists_for_payment_method(None) is False

    def test_exists_for_bank_account(self):
        account = create_account()

        assert Service.exists_for_bank_account(
            account.bank_code,
            account.account_number,
        ) is True

        assert Service.exists_for_bank_account(
            "999",
            "0000000000",
        ) is False

    def test_get_by_bank_account(self):
        account = create_account()

        result = Service.get_by_bank_account(
            account.bank_code,
            account.account_number,
        )

        assert result == account

    def test_get_by_provider_reference(self):
        account = create_account()

        result = Service.get_by_provider_reference(
            account.provider_reference,
        )

        assert result == account

    def test_count_all(self):
        create_account()
        create_account()

        assert Service.count_all() == 2

    def test_count_available(self):
        create_account(is_available=True)
        create_account(
            status=VirtualAccountPaymentMethod.AccountStatus.INACTIVE,
            is_available=False,
        )

        assert Service.count_available() == 1

    def test_count_usable(self):
        create_account(
            status=VirtualAccountPaymentMethod.AccountStatus.ACTIVE,
            is_available=True,
        )
        create_account(
            status=VirtualAccountPaymentMethod.AccountStatus.PENDING,
            is_available=True,
        )
        create_account(
            status=VirtualAccountPaymentMethod.AccountStatus.INACTIVE,
            is_available=False,
        )

        assert Service.count_usable() == 1


class TestVirtualAccountPaymentMethodServiceValidationHelpers:
    @pytest.mark.parametrize(
        "metadata",
        [
            {"password": "secret"},
            {"passwd": "secret"},
            {"passphrase": "secret"},
            {"pin": "1234"},
            {"otp": "123456"},
            {"token": "secret"},
            {"secret": "secret"},
            {"credential": "secret"},
            {"authorization": "secret"},
            {"authentication": "secret"},
            {"session": "secret"},
            {"api_key": "secret"},
            {"apikey": "secret"},
            {"private_key": "secret"},
            {"access_key": "secret"},
            {"refresh_key": "secret"},
            {"nested": {"provider": {"access-token": "secret"}}},
            {"entries": [{"authentication_token": "secret"}]},
        ],
    )
    def test_validate_metadata_rejects_secret_like_keys(self, metadata):
        assert_validation_error(
            lambda: Service._validate_metadata(metadata),
            "metadata",
        )

    @pytest.mark.parametrize(
        "metadata",
        [
            None,
            [],
            (),
            "metadata",
            123,
        ],
    )
    def test_validate_metadata_requires_dictionary(self, metadata):
        assert_validation_error(
            lambda: Service._validate_metadata(metadata),
            "metadata",
        )

    @pytest.mark.parametrize(
        "metadata",
        [
            {},
            {"provider_reference": "reference-123"},
            {"allocation_source": "provider"},
            {"region": "west"},
            {"features": ["static", "reusable"]},
            {"provider": {"name": "Example Provider"}},
        ],
    )
    def test_validate_metadata_accepts_non_sensitive_data(self, metadata):
        Service._validate_metadata(metadata)

    def test_combine_update_data_with_keyword_changes(self):
        result = Service._combine_update_data(
            {"account_name": "Holder"},
            {"bank_name": "Access Bank"},
        )

        assert result == {
            "account_name": "Holder",
            "bank_name": "Access Bank",
        }

    def test_combine_update_data_rejects_non_dictionary(self):
        assert_validation_error(
            lambda: Service._combine_update_data([], {}),
            "data",
        )

    def test_combine_update_data_rejects_duplicate_fields(self):
        assert_validation_error(
            lambda: Service._combine_update_data(
                {"account_name": "First"},
                {"account_name": "Second"},
            ),
            "account_name",
        )

    def test_validate_update_fields_accepts_supported_fields(self):
        Service._validate_update_fields(
            {
                "account_name": "Holder",
                "bank_name": "Access Bank",
                "metadata": {},
                "is_reusable": False,
            }
        )

    def test_validate_update_fields_rejects_unsupported_fields(self):
        assert_validation_error(
            lambda: Service._validate_update_fields(
                {
                    "status": VirtualAccountPaymentMethod.AccountStatus.ACTIVE,
                    "is_available": True,
                }
            ),
            "status",
        )

    @pytest.mark.parametrize(
        "message",
        [
            "duplicate key violates unique constraint fvap_unique_bank_account",
            "duplicate key finance_virtual_account_payment_methods.bank_code account_number",
        ],
    )
    def test_build_integrity_error_for_duplicate_bank_account(self, message):
        error = Service._build_integrity_validation_error(
            IntegrityError(message),
        )

        assert isinstance(error, ValidationError)
        assert "account_number" in error.message_dict

    @pytest.mark.parametrize(
        "message",
        [
            "duplicate key violates unique constraint payment_method_id",
            "virtual_account_details already exists",
        ],
    )
    def test_build_integrity_error_for_duplicate_payment_method(self, message):
        error = Service._build_integrity_validation_error(
            IntegrityError(message),
        )

        assert isinstance(error, ValidationError)
        assert "payment_method" in error.message_dict

    def test_build_integrity_error_for_unknown_constraint(self):
        error = Service._build_integrity_validation_error(
            IntegrityError("unknown database constraint"),
        )

        assert isinstance(error, ValidationError)
        assert "__all__" in error.message_dict


class TestVirtualAccountPaymentMethodServiceAtomicOperations:
    def test_create_converts_integrity_error(self):
        payment_method = PaymentMethodFactory()

        with patch.object(
            Service.selector,
            "exists_for_payment_method",
            return_value=False,
        ), patch.object(
            Service.model,
            "save",
            side_effect=IntegrityError("unknown database constraint"),
        ):
            assert_validation_error(
                lambda: Service.create(
                    payment_method=payment_method,
                    account_number="1234567899",
                    account_name="Account Holder",
                    bank_name="Access Bank",
                ),
                "__all__",
            )

    def test_update_converts_integrity_error(self):
        account = create_account()

        with patch.object(
            Service.model,
            "save",
            side_effect=IntegrityError("unknown database constraint"),
        ):
            assert_validation_error(
                lambda: Service.update(
                    account.pk,
                    account_name="Updated Holder",
                ),
                "__all__",
            )

        account.refresh_from_db()
        assert account.account_name == "Test Account Holder"

    def test_update_metadata_rolls_back_on_model_validation_error(self):
        account = create_account(
            metadata={"existing": True},
        )

        assert_validation_error(
            lambda: Service.update_metadata(
                account.pk,
                {"safe": True, "password": "secret"},
            ),
            "metadata",
        )

        account.refresh_from_db()
        assert account.metadata == {"existing": True}

    def test_create_rejects_duplicate_bank_account_constraint(self):
        existing = create_account()
        payment_method = PaymentMethodFactory()

        assert_validation_error(
            lambda: Service.create(
                payment_method=payment_method,
                account_number=existing.account_number,
                account_name="Another Holder",
                bank_name="Another Bank",
                bank_code=existing.bank_code,
            ),
            "account_number",
        )

        assert not VirtualAccountPaymentMethod.objects.filter(
            payment_method_id=payment_method.pk,
        ).exists()