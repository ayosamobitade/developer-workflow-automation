Pythonfrom unittest.mock import patch

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError

from core.finance.payment_methods.models.bank_account_methods.bank import Bank
from core.finance.payment_methods.services.bank_account_methods.bank_service import (
    BankAlreadyExistsError,
    BankNotFoundError,
    BankServiceError,
    BankUnavailableError,
    activate_bank,
    create_bank,
    deactivate_bank,
    delete_bank,
    get_bank,
    get_bank_by_code_or_raise,
    get_bank_by_slug_or_raise,
    get_bank_by_swift_code_or_raise,
    list_available_banks,
    list_banks,
    require_available_bank,
    set_bank_availability,
    unverify_bank,
    update_bank,
    update_bank_display_order,
    update_bank_metadata,
    update_bank_transfer_identifiers,
    update_bank_transfer_support,
    verify_bank,
)
from core.finance.payment_methods.tests.factories.bank_factory import BankFactory


pytestmark = pytest.mark.django_db


class TestCreateBank:
    def test_creates_bank_with_valid_data(self):
        bank = create_bank(
            data={
                "name": "First National Bank",
                "code": "FNB-001",
                "country_code": "NG",
                "country_name": "Nigeria",
                "bank_type": Bank.BankType.COMMERCIAL,
            }
        )

        assert isinstance(bank, Bank)
        assert bank.pk is not None
        assert bank.name == "First National Bank"
        assert bank.display_name == "First National Bank"
        assert bank.code == "FNB-001"
        assert bank.country_code == "NG"
        assert bank.slug
        assert Bank.objects.filter(pk=bank.pk).exists()

    def test_creates_bank_with_optional_fields(self):
        bank = create_bank(
            data={
                "name": "International Bank",
                "code": "INT-001",
                "country_code": "GH",
                "country_name": "Ghana",
                "bank_type": Bank.BankType.INVESTMENT,
                "swift_code": "INTLGHAC",
                "routing_number": "ROUTE-001",
                "supports_local_transfers": False,
                "supports_international_transfers": True,
                "logo_url": "https://example.com/logo.png",
                "website_url": "https://example.com",
                "metadata": {"region": "west-africa"},
                "display_order": 5,
                "is_active": True,
                "is_verified": True,
            }
        )

        assert bank.country_name == "Ghana"
        assert bank.bank_type == Bank.BankType.INVESTMENT
        assert bank.swift_code == "INTLGHAC"
        assert bank.routing_number == "ROUTE-001"
        assert bank.supports_local_transfers is False
        assert bank.supports_international_transfers is True
        assert bank.metadata == {"region": "west-africa"}
        assert bank.display_order == 5
        assert bank.is_available is True

    @pytest.mark.parametrize(
        "data",
        [
            None,
            [],
            (),
            "invalid",
            123,
        ],
    )
    def test_rejects_non_dictionary_data(self, data):
        with pytest.raises(ValidationError, match="dictionary"):
            create_bank(data=data)

    @pytest.mark.parametrize(
        "field",
        ["id", "pk", "created_at", "updated_at"],
    )
    def test_rejects_protected_fields(self, field):
        with pytest.raises(ValidationError) as exc_info:
            create_bank(data={field: "invalid"})

        assert field in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "field",
        [
            "unknown_field",
            "account_number",
            "provider",
        ],
    )
    def test_rejects_unknown_fields(self, field):
        with pytest.raises(ValidationError) as exc_info:
            create_bank(
                data={
                    "name": "Valid Bank",
                    "code": "VALID-001",
                    "country_code": "NG",
                    field: "invalid",
                }
            )

        assert field in exc_info.value.message_dict

    def test_rejects_invalid_country_code(self):
        with pytest.raises(ValidationError) as exc_info:
            create_bank(
                data={
                    "name": "Invalid Country Bank",
                    "code": "INVALID-001",
                    "country_code": "NGA",
                }
            )

        assert "country_code" in exc_info.value.message_dict

    def test_rejects_invalid_swift_code(self):
        with pytest.raises(ValidationError) as exc_info:
            create_bank(
                data={
                    "name": "Invalid SWIFT Bank",
                    "code": "SWIFT-INVALID",
                    "country_code": "NG",
                    "swift_code": "INVALID",
                }
            )

        assert "swift_code" in exc_info.value.message_dict

    def test_rejects_non_dictionary_metadata(self):
        with pytest.raises(ValidationError) as exc_info:
            create_bank(
                data={
                    "name": "Invalid Metadata Bank",
                    "code": "META-INVALID",
                    "country_code": "NG",
                    "metadata": ["invalid"],
                }
            )

        assert "metadata" in exc_info.value.message_dict

    def test_translates_database_integrity_error(self):
        with patch.object(
            Bank,
            "save",
            side_effect=IntegrityError("duplicate bank"),
        ):
            with pytest.raises(BankAlreadyExistsError):
                create_bank(
                    data={
                        "name": "Integrity Bank",
                        "code": "INTEGRITY-001",
                        "country_code": "NG",
                    }
                )

    def test_integrity_error_preserves_original_exception(self):
        original_error = IntegrityError("duplicate bank")

        with patch.object(Bank, "save", side_effect=original_error):
            with pytest.raises(BankAlreadyExistsError) as exc_info:
                create_bank(
                    data={
                        "name": "Integrity Bank",
                        "code": "INTEGRITY-002",
                        "country_code": "NG",
                    }
                )

        assert exc_info.value.__cause__ is original_error

    def test_does_not_mutate_input_data(self):
        data = {
            "name": "Immutable Input Bank",
            "code": "IMMUTABLE-001",
            "country_code": "NG",
            "metadata": {"source": "test"},
        }
        original_data = data.copy()

        create_bank(data=data)

        assert data == original_data


class TestUpdateBank:
    def test_updates_existing_bank(self):
        bank = BankFactory(name="Original Bank")

        updated_bank = update_bank(
            bank_id=bank.pk,
            data={
                "name": "Updated Bank",
                "country_name": "Nigeria",
                "is_verified": True,
            },
        )

        bank.refresh_from_db()

        assert updated_bank.pk == bank.pk
        assert bank.name == "Updated Bank"
        assert bank.display_name == "Original Bank"
        assert bank.country_name == "Nigeria"
        assert bank.is_verified is True

    def test_supports_partial_updates(self):
        bank = BankFactory(
            name="Partial Update Bank",
            country_name="Nigeria",
            is_verified=False,
        )

        updated_bank = update_bank(
            bank_id=bank.pk,
            data={"is_verified": True},
        )

        bank.refresh_from_db()

        assert updated_bank.is_verified is True
        assert bank.is_verified is True
        assert bank.name == "Partial Update Bank"
        assert bank.country_name == "Nigeria"

    def test_returns_updated_bank_instance(self):
        bank = BankFactory()

        result = update_bank(
            bank_id=bank.pk,
            data={"country_name": "Ghana"},
        )

        assert isinstance(result, Bank)
        assert result.pk == bank.pk

    def test_raises_when_bank_does_not_exist(self):
        with pytest.raises(BankNotFoundError):
            update_bank(
                bank_id="00000000-0000-0000-0000-000000000001",
                data={"name": "Missing Bank"},
            )

    def test_validates_data_before_applying_changes(self):
        bank = BankFactory(name="Unchanged Bank")

        with pytest.raises(ValidationError):
            update_bank(
                bank_id=bank.pk,
                data={"unknown_field": "invalid"},
            )

        bank.refresh_from_db()
        assert bank.name == "Unchanged Bank"

    def test_rejects_protected_fields(self):
        bank = BankFactory()

        with pytest.raises(ValidationError) as exc_info:
            update_bank(
                bank_id=bank.pk,
                data={"created_at": bank.created_at},
            )

        assert "created_at" in exc_info.value.message_dict

    def test_rejects_invalid_model_values(self):
        bank = BankFactory()

        with pytest.raises(ValidationError):
            update_bank(
                bank_id=bank.pk,
                data={"country_code": "INVALID"},
            )

        bank.refresh_from_db()
        assert len(bank.country_code) == 2

    def test_translates_integrity_error(self):
        bank = BankFactory()

        with patch.object(
            Bank,
            "save",
            side_effect=IntegrityError("duplicate bank"),
        ):
            with pytest.raises(BankAlreadyExistsError):
                update_bank(
                    bank_id=bank.pk,
                    data={"name": "Conflicting Bank"},
                )


class TestDeleteBank:
    def test_deletes_existing_bank(self):
        bank = BankFactory()

        delete_bank(bank_id=bank.pk)

        assert not Bank.objects.filter(pk=bank.pk).exists()

    def test_returns_none(self):
        bank = BankFactory()

        result = delete_bank(bank_id=bank.pk)

        assert result is None

    def test_raises_when_bank_does_not_exist(self):
        with pytest.raises(BankNotFoundError):
            delete_bank(
                bank_id="00000000-0000-0000-0000-000000000002"
            )


class TestBankActivation:
    def test_activates_inactive_bank(self):
        bank = BankFactory(is_active=False)

        result = activate_bank(bank_id=bank.pk)

        bank.refresh_from_db()
        assert result.is_active is True
        assert bank.is_active is True

    def test_activation_is_idempotent(self):
        bank = BankFactory(is_active=True)

        result = activate_bank(bank_id=bank.pk)

        bank.refresh_from_db()
        assert result.is_active is True
        assert bank.is_active is True

    def test_activation_does_not_verify_bank(self):
        bank = BankFactory(is_active=False, is_verified=False)

        activate_bank(bank_id=bank.pk)

        bank.refresh_from_db()
        assert bank.is_active is True
        assert bank.is_verified is False

    def test_deactivates_active_bank(self):
        bank = BankFactory(is_active=True)

        result = deactivate_bank(bank_id=bank.pk)

        bank.refresh_from_db()
        assert result.is_active is False
        assert bank.is_active is False

    def test_deactivation_is_idempotent(self):
        bank = BankFactory(is_active=False)

        result = deactivate_bank(bank_id=bank.pk)

        bank.refresh_from_db()
        assert result.is_active is False
        assert bank.is_active is False

    def test_verifies_unverified_bank(self):
        bank = BankFactory(is_verified=False)

        result = verify_bank(bank_id=bank.pk)

        bank.refresh_from_db()
        assert result.is_verified is True
        assert bank.is_verified is True

    def test_verification_is_idempotent(self):
        bank = BankFactory(is_verified=True)

        result = verify_bank(bank_id=bank.pk)

        bank.refresh_from_db()
        assert result.is_verified is True
        assert bank.is_verified is True

    def test_unverifies_verified_bank(self):
        bank = BankFactory(is_verified=True)

        result = unverify_bank(bank_id=bank.pk)

        bank.refresh_from_db()
        assert result.is_verified is False
        assert bank.is_verified is False

    def test_unverification_is_idempotent(self):
        bank = BankFactory(is_verified=False)

        result = unverify_bank(bank_id=bank.pk)

        bank.refresh_from_db()
        assert result.is_verified is False
        assert bank.is_verified is False

    def test_activation_raises_for_missing_bank(self):
        with pytest.raises(BankNotFoundError):
            activate_bank(
                bank_id="00000000-0000-0000-0000-000000000003"
            )

    def test_deactivation_raises_for_missing_bank(self):
        with pytest.raises(BankNotFoundError):
            deactivate_bank(
                bank_id="00000000-0000-0000-0000-000000000004"
            )

    def test_verification_raises_for_missing_bank(self):
        with pytest.raises(BankNotFoundError):
            verify_bank(
                bank_id="00000000-0000-0000-0000-000000000005"
            )

    def test_unverification_raises_for_missing_bank(self):
        with pytest.raises(BankNotFoundError):
            unverify_bank(
                bank_id="00000000-0000-0000-0000-000000000006"
            )


class TestSetBankAvailability:
    @pytest.mark.parametrize(
        ("is_active", "is_verified", "expected_available"),
        [
            (True, True, True),
            (True, False, False),
            (False, True, False),
            (False, False, False),
        ],
    )
    def test_sets_availability_states(
        self,
        is_active,
        is_verified,
        expected_available,
    ):
        bank = BankFactory(is_active=not is_active, is_verified=not is_verified)

        result = set_bank_availability(
            bank_id=bank.pk,
            is_active=is_active,
            is_verified=is_verified,
        )

        bank.refresh_from_db()
        assert result.is_active is is_active
        assert result.is_verified is is_verified
        assert bank.is_available is expected_available

    @pytest.mark.parametrize(
        ("is_active", "is_verified", "field"),
        [
            (1, True, "is_active"),
            ("true", True, "is_active"),
            (None, True, "is_active"),
            (True, 1, "is_verified"),
            (True, "false", "is_verified"),
            (True, None, "is_verified"),
        ],
    )
    def test_rejects_non_boolean_states(
        self,
        is_active,
        is_verified,
        field,
    ):
        bank = BankFactory()

        with pytest.raises(ValidationError) as exc_info:
            set_bank_availability(
                bank_id=bank.pk,
                is_active=is_active,
                is_verified=is_verified,
            )

        assert field in exc_info.value.message_dict

    def test_validates_states_before_looking_up_bank(self):
        with pytest.raises(ValidationError):
            set_bank_availability(
                bank_id="missing",
                is_active=1,
                is_verified=True,
            )

    def test_raises_for_missing_bank(self):
        with pytest.raises(BankNotFoundError):
            set_bank_availability(
                bank_id="00000000-0000-0000-0000-000000000007",
                is_active=True,
                is_verified=True,
            )

    def test_does_not_change_unchanged_states(self):
        bank = BankFactory(is_active=True, is_verified=True)
        original_updated_at = bank.updated_at

        result = set_bank_availability(
            bank_id=bank.pk,
            is_active=True,
            is_verified=True,
        )

        bank.refresh_from_db()
        assert result.is_available is True
        assert bank.updated_at == original_updated_at


class TestBankRetrieval:
    def test_get_bank_returns_existing_bank(self):
        bank = BankFactory()

        result = get_bank(bank_id=bank.pk)

        assert result.pk == bank.pk

    def test_get_bank_raises_for_missing_bank(self):
        with pytest.raises(BankNotFoundError):
            get_bank(
                bank_id="00000000-0000-0000-0000-000000000008"
            )

    def test_get_bank_by_slug_or_raise_returns_bank(self):
        bank = BankFactory()

        result = get_bank_by_slug_or_raise(slug=bank.slug)

        assert result.pk == bank.pk

    def test_get_bank_by_slug_or_raise_raises_for_missing_slug(self):
        with pytest.raises(BankNotFoundError):
            get_bank_by_slug_or_raise(slug="missing-bank")

    def test_get_bank_by_code_or_raise_returns_bank(self):
        bank = BankFactory(country_code="NG", code="LOOKUP-001")

        result = get_bank_by_code_or_raise(
            country_code="NG",
            code="LOOKUP-001",
        )

        assert result.pk == bank.pk

    def test_get_bank_by_code_or_raise_raises_for_missing_bank(self):
        with pytest.raises(BankNotFoundError):
            get_bank_by_code_or_raise(
                country_code="NG",
                code="MISSING-001",
            )

    def test_get_bank_by_swift_code_or_raise_returns_bank(self):
        bank = BankFactory(swift_code="ABNGNG22")

        result = get_bank_by_swift_code_or_raise(
            swift_code="ABNGNG22"
        )

        assert result.pk == bank.pk

    def test_get_bank_by_swift_code_or_raise_raises_for_missing_bank(self):
        with pytest.raises(BankNotFoundError):
            get_bank_by_swift_code_or_raise(
                swift_code="MISSNG22"
            )

    def test_lookup_methods_are_case_insensitive(self):
        bank = BankFactory(
            country_code="NG",
            code="CASE-001",
            swift_code="CASE NG 22".replace(" ", ""),
        )

        assert get_bank_by_slug_or_raise(
            slug=bank.slug.upper()
        ).pk == bank.pk
        assert get_bank_by_code_or_raise(
            country_code="ng",
            code="case-001",
        ).pk == bank.pk
        assert get_bank_by_swift_code_or_raise(
            swift_code=bank.swift_code.lower()
        ).pk == bank.pk


class TestBankListing:
    def test_list_banks_returns_filtered_queryset(self):
        matching = BankFactory(country_code="NG")
        BankFactory(country_code="GH")

        results = list_banks(country_code="NG")

        assert list(results) == [matching]

    def test_list_banks_passes_multiple_filters(self):
        matching = BankFactory(
            country_code="NG",
            is_active=True,
            is_verified=True,
        )
        BankFactory(
            country_code="NG",
            is_active=False,
            is_verified=True,
        )

        results = list_banks(
            country_code="NG",
            is_active=True,
            is_verified=True,
        )

        assert list(results) == [matching]

    def test_list_banks_returns_queryset(self):
        BankFactory()

        results = list_banks()

        assert hasattr(results, "filter")
        assert hasattr(results, "count")

    def test_list_banks_rejects_unsupported_selector_filter(self):
        with pytest.raises(TypeError):
            list_banks(unsupported_filter=True)

    def test_list_available_banks_returns_only_available_banks(self):
        available = BankFactory(is_active=True, is_verified=True)
        BankFactory(is_active=False, is_verified=True)
        BankFactory(is_active=True, is_verified=False)

        results = list_available_banks()

        assert list(results) == [available]

    def test_list_available_banks_can_filter_by_country(self):
        matching = BankFactory(
            country_code="NG",
            is_active=True,
            is_verified=True,
        )
        BankFactory(
            country_code="GH",
            is_active=True,
            is_verified=True,
        )

        results = list_available_banks(country_code="NG")

        assert list(results) == [matching]

    def test_list_available_banks_returns_queryset(self):
        results = list_available_banks()

        assert hasattr(results, "filter")
        assert hasattr(results, "count")


class TestRequireAvailableBank:
    def test_returns_active_and_verified_bank(self):
        bank = BankFactory(is_active=True, is_verified=True)

        result = require_available_bank(bank_id=bank.pk)

        assert result.pk == bank.pk
        assert result.is_available is True

    @pytest.mark.parametrize(
        ("is_active", "is_verified"),
        [
            (False, True),
            (True, False),
            (False, False),
        ],
    )
    def test_rejects_unavailable_bank(self, is_active, is_verified):
        bank = BankFactory(
            is_active=is_active,
            is_verified=is_verified,
        )

        with pytest.raises(BankUnavailableError):
            require_available_bank(bank_id=bank.pk)

    def test_raises_not_found_for_missing_bank(self):
        with pytest.raises(BankNotFoundError):
            require_available_bank(
                bank_id="00000000-0000-0000-0000-000000000009"
            )

    def test_unavailable_error_is_a_service_error(self):
        assert issubclass(BankUnavailableError, BankServiceError)


class TestUpdateBankTransferSupport:
    def test_updates_local_transfer_support(self):
        bank = BankFactory(
            supports_local_transfers=False,
            supports_international_transfers=False,
        )

        result = update_bank_transfer_support(
            bank_id=bank.pk,
            supports_local_transfers=True,
        )

        bank.refresh_from_db()
        assert result.supports_local_transfers is True
        assert bank.supports_local_transfers is True
        assert bank.supports_international_transfers is False

    def test_updates_international_transfer_support(self):
        bank = BankFactory(
            supports_local_transfers=True,
            supports_international_transfers=False,
        )

        result = update_bank_transfer_support(
            bank_id=bank.pk,
            supports_international_transfers=True,
        )

        bank.refresh_from_db()
        assert result.supports_international_transfers is True
        assert bank.supports_local_transfers is True

    def test_updates_both_transfer_capabilities(self):
        bank = BankFactory(
            supports_local_transfers=True,
            supports_international_transfers=False,
        )

        result = update_bank_transfer_support(
            bank_id=bank.pk,
            supports_local_transfers=False,
            supports_international_transfers=True,
        )

        bank.refresh_from_db()
        assert result.supports_local_transfers is False
        assert result.supports_international_transfers is True
        assert result.supports_transfers is True

    def test_rejects_non_boolean_local_transfer_value(self):
        bank = BankFactory()

        with pytest.raises(ValidationError) as exc_info:
            update_bank_transfer_support(
                bank_id=bank.pk,
                supports_local_transfers=1,
            )

        assert "supports_local_transfers" in exc_info.value.message_dict

    def test_rejects_non_boolean_international_transfer_value(self):
        bank = BankFactory()

        with pytest.raises(ValidationError) as exc_info:
            update_bank_transfer_support(
                bank_id=bank.pk,
                supports_international_transfers="true",
            )

        assert (
            "supports_international_transfers"
            in exc_info.value.message_dict
        )

    def test_requires_at_least_one_transfer_capability(self):
        bank = BankFactory()

        with pytest.raises(ValidationError):
            update_bank_transfer_support(bank_id=bank.pk)

    def test_validates_transfer_values_before_bank_lookup(self):
        with pytest.raises(ValidationError):
            update_bank_transfer_support(
                bank_id="missing",
                supports_local_transfers="yes",
            )

    def test_raises_for_missing_bank(self):
        with pytest.raises(BankNotFoundError):
            update_bank_transfer_support(
                bank_id="00000000-0000-0000-0000-000000000010",
                supports_local_transfers=True,
            )

    def test_unchanged_values_do_not_save_bank(self):
        bank = BankFactory(supports_local_transfers=True)

        with patch.object(Bank, "save", wraps=bank.save) as save_mock:
            result = update_bank_transfer_support(
                bank_id=bank.pk,
                supports_local_transfers=True,
            )

        assert result.pk == bank.pk
        save_mock.assert_not_called()


class TestUpdateBankMetadata:
    def test_merges_metadata_by_default(self):
        bank = BankFactory(
            metadata={
                "region": "west-africa",
                "source": "directory",
            }
        )

        result = update_bank_metadata(
            bank_id=bank.pk,
            metadata={"verified_by": "operations"},
        )

        bank.refresh_from_db()
        assert result.metadata == {
            "region": "west-africa",
            "source": "directory",
            "verified_by": "operations",
        }
        assert bank.metadata == result.metadata

    def test_new_metadata_keys_override_existing_keys(self):
        bank = BankFactory(
            metadata={
                "region": "old-region",
                "source": "directory",
            }
        )

        update_bank_metadata(
            bank_id=bank.pk,
            metadata={"region": "new-region"},
        )

        bank.refresh_from_db()
        assert bank.metadata == {
            "region": "new-region",
            "source": "directory",
        }

    def test_replaces_metadata_when_merge_is_false(self):
        bank = BankFactory(
            metadata={
                "region": "west-africa",
                "source": "directory",
            }
        )

        result = update_bank_metadata(
            bank_id=bank.pk,
            metadata={"source": "manual"},
            merge=False,
        )

        bank.refresh_from_db()
        assert result.metadata == {"source": "manual"}
        assert bank.metadata == {"source": "manual"}

    def test_accepts_empty_metadata_dictionary(self):
        bank = BankFactory(metadata={"existing": True})

        result = update_bank_metadata(
            bank_id=bank.pk,
            metadata={},
            merge=False,
        )

        bank.refresh_from_db()
        assert result.metadata == {}
        assert bank.metadata == {}

    def test_rejects_non_dictionary_metadata(self):
        bank = BankFactory()

        with pytest.raises(ValidationError) as exc_info:
            update_bank_metadata(
                bank_id=bank.pk,
                metadata=["invalid"],
            )

        assert "metadata" in exc_info.value.message_dict

    @pytest.mark.parametrize("merge", [1, "true", None])
    def test_rejects_non_boolean_merge_value(self, merge):
        bank = BankFactory()

        with pytest.raises(ValidationError) as exc_info:
            update_bank_metadata(
                bank_id=bank.pk,
                metadata={"source": "test"},
                merge=merge,
            )

        assert "merge" in exc_info.value.message_dict

    def test_validates_metadata_before_bank_lookup(self):
        with pytest.raises(ValidationError):
            update_bank_metadata(
                bank_id="missing",
                metadata=[],
            )

    def test_raises_for_missing_bank(self):
        with pytest.raises(BankNotFoundError):
            update_bank_metadata(
                bank_id="00000000-0000-0000-0000-000000000011",
                metadata={"source": "test"},
            )

    def test_unchanged_metadata_does_not_save_bank(self):
        bank = BankFactory(metadata={"source": "directory"})

        with patch.object(Bank, "save", wraps=bank.save) as save_mock:
            result = update_bank_metadata(
                bank_id=bank.pk,
                metadata={"source": "directory"},
            )

        assert result.metadata == {"source": "directory"}
        save_mock.assert_not_called()


class TestUpdateBankDisplayOrder:
    def test_updates_display_order(self):
        bank = BankFactory(display_order=1)

        result = update_bank_display_order(
            bank_id=bank.pk,
            display_order=10,
        )

        bank.refresh_from_db()
        assert result.display_order == 10
        assert bank.display_order == 10

    def test_accepts_zero_display_order(self):
        bank = BankFactory(display_order=5)

        result = update_bank_display_order(
            bank_id=bank.pk,
            display_order=0,
        )

        bank.refresh_from_db()
        assert result.display_order == 0
        assert bank.display_order == 0

    @pytest.mark.parametrize(
        "display_order",
        [-1, -10],
    )
    def test_rejects_negative_display_order(self, display_order):
        bank = BankFactory()

        with pytest.raises(ValidationError) as exc_info:
            update_bank_display_order(
                bank_id=bank.pk,
                display_order=display_order,
            )

        assert "display_order" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "display_order",
        [True, False, 1.5, "10", None],
    )
    def test_rejects_non_integer_display_order(self, display_order):
        bank = BankFactory()

        with pytest.raises(ValidationError) as exc_info:
            update_bank_display_order(
                bank_id=bank.pk,
                display_order=display_order,
            )

        assert "display_order" in exc_info.value.message_dict

    def test_validates_display_order_before_bank_lookup(self):
        with pytest.raises(ValidationError):
            update_bank_display_order(
                bank_id="missing",
                display_order=-1,
            )

    def test_raises_for_missing_bank(self):
        with pytest.raises(BankNotFoundError):
            update_bank_display_order(
                bank_id="00000000-0000-0000-0000-000000000012",
                display_order=10,
            )

    def test_unchanged_display_order_does_not_save_bank(self):
        bank = BankFactory(display_order=3)

        with patch.object(Bank, "save", wraps=bank.save) as save_mock:
            result = update_bank_display_order(
                bank_id=bank.pk,
                display_order=3,
            )

        assert result.display_order == 3
        save_mock.assert_not_called()


class TestUpdateBankTransferIdentifiers:
    def test_updates_swift_code(self):
        bank = BankFactory(swift_code="")

        result = update_bank_transfer_identifiers(
            bank_id=bank.pk,
            swift_code="abngng22",
        )

        bank.refresh_from_db()
        assert result.swift_code == "ABNGNG22"
        assert bank.swift_code == "ABNGNG22"

    def test_updates_routing_number(self):
        bank = BankFactory(routing_number="")

        result = update_bank_transfer_identifiers(
            bank_id=bank.pk,
            routing_number="  ROUTING-001  ",
        )

        bank.refresh_from_db()
        assert result.routing_number == "ROUTING-001"
        assert bank.routing_number == "ROUTING-001"

    def test_updates_both_identifiers(self):
        bank = BankFactory(swift_code="", routing_number="")

        result = update_bank_transfer_identifiers(
            bank_id=bank.pk,
            swift_code="abngng22",
            routing_number=" ROUTING-002 ",
        )

        bank.refresh_from_db()
        assert result.swift_code == "ABNGNG22"
        assert result.routing_number == "ROUTING-002"

    def test_allows_clearing_swift_code(self):
        bank = BankFactory(swift_code="ABNGNG22")

        result = update_bank_transfer_identifiers(
            bank_id=bank.pk,
            swift_code="",
        )

        bank.refresh_from_db()
        assert result.swift_code == ""
        assert bank.swift_code == ""

    def test_allows_clearing_routing_number(self):
        bank = BankFactory(routing_number="ROUTE-001")

        result = update_bank_transfer_identifiers(
            bank_id=bank.pk,
            routing_number="",
        )

        bank.refresh_from_db()
        assert result.routing_number == ""
        assert bank.routing_number == ""

    def test_rejects_non_string_swift_code(self):
        bank = BankFactory()

        with pytest.raises(ValidationError) as exc_info:
            update_bank_transfer_identifiers(
                bank_id=bank.pk,
                swift_code=123,
            )

        assert "swift_code" in exc_info.value.message_dict

    def test_rejects_non_string_routing_number(self):
        bank = BankFactory()

        with pytest.raises(ValidationError) as exc_info:
            update_bank_transfer_identifiers(
                bank_id=bank.pk,
                routing_number=123,
            )

        assert "routing_number" in exc_info.value.message_dict

    def test_requires_at_least_one_identifier(self):
        bank = BankFactory()

        with pytest.raises(ValidationError):
            update_bank_transfer_identifiers(bank_id=bank.pk)

    def test_validates_identifiers_before_bank_lookup(self):
        with pytest.raises(ValidationError):
            update_bank_transfer_identifiers(
                bank_id="missing",
                swift_code=123,
            )

    def test_rejects_invalid_swift_code(self):
        bank = BankFactory(swift_code="ABNGNG22")

        with pytest.raises(ValidationError) as exc_info:
            update_bank_transfer_identifiers(
                bank_id=bank.pk,
                swift_code="INVALID",
            )

        assert "swift_code" in exc_info.value.message_dict

        bank.refresh_from_db()
        assert bank.swift_code == "ABNGNG22"

    def test_raises_for_missing_bank(self):
        with pytest.raises(BankNotFoundError):
            update_bank_transfer_identifiers(
                bank_id="00000000-0000-0000-0000-000000000013",
                swift_code="ABNGNG22",
            )

    def test_unchanged_identifiers_do_not_save_bank(self):
        bank = BankFactory(
            swift_code="ABNGNG22",
            routing_number="ROUTE-001",
        )

        with patch.object(Bank, "save", wraps=bank.save) as save_mock:
            result = update_bank_transfer_identifiers(
                bank_id=bank.pk,
                swift_code="abngng22",
                routing_number="ROUTE-001",
            )

        assert result.swift_code == "ABNGNG22"
        assert result.routing_number == "ROUTE-001"
        save_mock.assert_not_called()


class TestBankServiceTransactions:
    def test_create_bank_rolls_back_on_failure(self):
        with patch.object(
            Bank,
            "save",
            side_effect=IntegrityError("database failure"),
        ):
            with pytest.raises(BankAlreadyExistsError):
                create_bank(
                    data={
                        "name": "Rollback Bank",
                        "code": "ROLLBACK-001",
                        "country_code": "NG",
                    }
                )

        assert not Bank.objects.filter(code="ROLLBACK-001").exists()

    def test_service_exceptions_have_expected_inheritance(self):
        assert issubclass(BankNotFoundError, BankServiceError)
        assert issubclass(BankAlreadyExistsError, BankServiceError)
        assert issubclass(BankUnavailableError, BankServiceError)

    def test_delete_does_not_affect_other_bank_records(self):
        bank = BankFactory()
        other_bank = BankFactory()

        delete_bank(bank_id=bank.pk)

        assert not Bank.objects.filter(pk=bank.pk).exists()
        assert Bank.objects.filter(pk=other_bank.pk).exists()