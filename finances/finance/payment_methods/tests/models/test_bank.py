import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from core.finance.payment_methods.models.bank_account_methods.bank import Bank
from core.finance.payment_methods.tests.factories.bank_factory import BankFactory


pytestmark = pytest.mark.django_db


class TestBankFactory:
    def test_factory_creates_valid_bank(self):
        bank = BankFactory()

        assert isinstance(bank, Bank)
        assert bank.pk is not None
        assert bank.name
        assert bank.code
        assert bank.country_code == "NG"
        assert bank.country_name == "Nigeria"
        assert bank.bank_type == Bank.BankType.COMMERCIAL
        assert bank.display_name == bank.name
        assert bank.slug
        assert bank.is_active is True
        assert bank.is_verified is False

    def test_factory_generates_unique_bank_codes_and_slugs(self):
        first = BankFactory()
        second = BankFactory()

        assert first.pk != second.pk
        assert first.code != second.code
        assert first.slug != second.slug


class TestBankModel:
    def test_creates_bank_with_required_fields(self):
        bank = BankFactory(
            name="  Example Financial Bank  ",
            code="  EXAMPLE-001  ",
            country_code="ng",
            display_name="  Example Bank  ",
        )

        assert bank.name == "Example Financial Bank"
        assert bank.code == "EXAMPLE-001"
        assert bank.country_code == "NG"
        assert bank.display_name == "Example Bank"

    def test_generates_slug_when_not_provided(self):
        bank = BankFactory(
            name="Example National Bank",
            code="ENB-001",
            country_code="NG",
            slug="",
        )

        assert bank.slug
        assert bank.slug == "ng-example-national-bank-enb-001"

    def test_generates_unique_slug_for_duplicate_slug_candidates(self):
        first = BankFactory(
            name="Example National Bank",
            code="ENB-001",
            country_code="NG",
        )
        second = BankFactory(
            name="Example National Bank",
            code="ENB-002",
            country_code="NG",
        )

        assert first.slug != second.slug
        assert second.slug.startswith(first.slug.rsplit("-", 1)[0])

    def test_uses_name_as_display_name_when_display_name_is_blank(self):
        bank = BankFactory(
            name="Example Bank",
            display_name="",
        )

        assert bank.display_name == "Example Bank"

    def test_preserves_explicit_display_name(self):
        bank = BankFactory(
            name="Example Financial Institution",
            display_name="Example",
        )

        assert bank.display_name == "Example"

    def test_strips_text_fields_and_normalizes_country_and_swift_codes(self):
        bank = BankFactory(
            name="  Example Bank  ",
            display_name="  Example  ",
            code="  EX-100  ",
            country_code="ng",
            country_name="  Nigeria  ",
            swift_code="exampng1",
            routing_number="  ROUTE-100  ",
        )

        assert bank.name == "Example Bank"
        assert bank.display_name == "Example"
        assert bank.code == "EX-100"
        assert bank.country_code == "NG"
        assert bank.country_name == "Nigeria"
        assert bank.swift_code == "EXAMPNG1"
        assert bank.routing_number == "ROUTE-100"

    def test_default_field_values(self):
        bank = BankFactory()

        assert bank.bank_type == Bank.BankType.COMMERCIAL
        assert bank.supports_local_transfers is True
        assert bank.supports_international_transfers is False
        assert bank.metadata == {}
        assert bank.display_order >= 0
        assert bank.is_active is True
        assert bank.is_verified is False
        assert bank.swift_code == ""
        assert bank.routing_number == ""
        assert bank.logo_url == ""
        assert bank.website_url == ""

    def test_accepts_all_supported_bank_types(self):
        for index, (bank_type, _label) in enumerate(Bank.BankType.choices):
            bank = BankFactory(
                code=f"TYPE-{index:03d}",
                bank_type=bank_type,
            )

            assert bank.bank_type == bank_type

    def test_accepts_valid_eight_character_swift_code(self):
        bank = BankFactory(swift_code="ABCDNG01")

        assert bank.swift_code == "ABCDNG01"

    def test_accepts_valid_eleven_character_swift_code(self):
        bank = BankFactory(swift_code="ABCDNG01XYZ")

        assert bank.swift_code == "ABCDNG01XYZ"

    def test_allows_optional_fields_to_be_blank(self):
        bank = BankFactory(
            display_name="",
            country_name="",
            swift_code="",
            routing_number="",
            logo_url="",
            website_url="",
        )

        assert bank.display_name == bank.name
        assert bank.country_name == ""
        assert bank.swift_code == ""
        assert bank.routing_number == ""
        assert bank.logo_url == ""
        assert bank.website_url == ""

    def test_accepts_non_sensitive_metadata_dictionary(self):
        metadata = {
            "institution_category": "retail",
            "supports_virtual_accounts": True,
            "supported_channels": ["web", "mobile"],
        }

        bank = BankFactory(metadata=metadata)

        assert bank.metadata == metadata

    def test_updates_existing_bank(self):
        bank = BankFactory(name="Original Bank")
        original_slug = bank.slug

        bank.name = "Updated Bank"
        bank.display_name = "Updated"
        bank.save()

        bank.refresh_from_db()

        assert bank.name == "Updated Bank"
        assert bank.display_name == "Updated"
        assert bank.slug == original_slug

    def test_updates_updated_at_when_saved(self):
        bank = BankFactory()
        original_updated_at = bank.updated_at

        bank.name = "Changed Bank"
        bank.save()

        bank.refresh_from_db()

        assert bank.updated_at >= original_updated_at

    def test_string_representation_uses_display_name_and_country(self):
        bank = BankFactory(
            name="Example Financial Bank",
            display_name="Example",
            country_code="NG",
        )

        assert str(bank) == "Example (NG)"

    def test_string_representation_falls_back_to_name(self):
        bank = BankFactory(
            name="Example Financial Bank",
            display_name="",
            country_code="NG",
        )

        assert str(bank) == "Example Financial Bank (NG)"


class TestBankProperties:
    @pytest.mark.parametrize(
        ("is_active", "is_verified", "expected"),
        [
            (True, True, True),
            (True, False, False),
            (False, True, False),
            (False, False, False),
        ],
    )
    def test_is_available(self, is_active, is_verified, expected):
        bank = BankFactory(
            is_active=is_active,
            is_verified=is_verified,
        )

        assert bank.is_available is expected

    @pytest.mark.parametrize(
        ("supports_local", "supports_international", "expected"),
        [
            (True, False, True),
            (False, True, True),
            (True, True, True),
            (False, False, False),
        ],
    )
    def test_supports_transfers(
        self,
        supports_local,
        supports_international,
        expected,
    ):
        bank = BankFactory(
            supports_local_transfers=supports_local,
            supports_international_transfers=supports_international,
        )

        assert bank.supports_transfers is expected


class TestBankValidation:
    @pytest.mark.parametrize(
        "country_code",
        [
            "",
            "N",
            "NGA",
            "1G",
            "1!",
            "N1",
        ],
    )
    def test_rejects_invalid_country_code(self, country_code):
        with pytest.raises(ValidationError) as exc_info:
            BankFactory(country_code=country_code)

        assert "country_code" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "swift_code",
        [
            "ABC",
            "ABCDEFG",
            "ABCDEFGHI",
            "ABCD12",
            "ABCDNG0!",
            "ABCDNG01XY!",
            "1234NG01",
        ],
    )
    def test_rejects_invalid_swift_code(self, swift_code):
        with pytest.raises(ValidationError) as exc_info:
            BankFactory(swift_code=swift_code)

        assert "swift_code" in exc_info.value.message_dict

    def test_rejects_non_dictionary_metadata(self):
        with pytest.raises(ValidationError) as exc_info:
            BankFactory(metadata=["invalid", "metadata"])

        assert "metadata" in exc_info.value.message_dict

    def test_rejects_blank_name(self):
        with pytest.raises(ValidationError) as exc_info:
            BankFactory(name="")

        assert "name" in exc_info.value.message_dict

    def test_rejects_blank_code(self):
        with pytest.raises(ValidationError) as exc_info:
            BankFactory(code="")

        assert "code" in exc_info.value.message_dict

    def test_rejects_invalid_bank_type(self):
        with pytest.raises(ValidationError) as exc_info:
            BankFactory(bank_type="UNSUPPORTED")

        assert "bank_type" in exc_info.value.message_dict

    def test_rejects_duplicate_country_and_code(self):
        BankFactory(country_code="NG", code="DUPLICATE-001")

        with pytest.raises(ValidationError):
            BankFactory(country_code="NG", code="DUPLICATE-001")

    def test_allows_same_code_in_different_countries(self):
        first = BankFactory(country_code="NG", code="SHARED-001")
        second = BankFactory(country_code="GH", code="SHARED-001")

        assert first.pk != second.pk
        assert first.code == second.code
        assert first.country_code != second.country_code

    def test_rejects_duplicate_slug(self):
        BankFactory(slug="existing-bank")

        with pytest.raises(ValidationError):
            BankFactory(slug="existing-bank")

    def test_rejects_negative_display_order(self):
        with pytest.raises(ValidationError) as exc_info:
            BankFactory(display_order=-1)

        assert "display_order" in exc_info.value.message_dict

    def test_rejects_invalid_metadata_on_full_clean(self):
        bank = BankFactory.build(metadata="invalid")

        with pytest.raises(ValidationError) as exc_info:
            bank.full_clean()

        assert "metadata" in exc_info.value.message_dict

    def test_normalizes_values_during_full_clean(self):
        bank = BankFactory.build(
            name="  Example Bank  ",
            display_name="  Example  ",
            code="  EX-100  ",
            country_code="ng",
            country_name="  Nigeria  ",
            swift_code="exampng1",
        )

        bank.full_clean()

        assert bank.name == "Example Bank"
        assert bank.display_name == "Example"
        assert bank.code == "EX-100"
        assert bank.country_code == "NG"
        assert bank.country_name == "Nigeria"
        assert bank.swift_code == "EXAMPNG1"


class TestBankDatabaseConstraints:
    def test_database_enforces_unique_country_and_code(self):
        BankFactory(country_code="NG", code="DB-DUPLICATE-001")

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                Bank.objects.create(
                    name="Another Bank",
                    display_name="Another Bank",
                    code="DB-DUPLICATE-001",
                    country_code="NG",
                    slug="another-bank",
                )

    def test_database_allows_duplicate_code_across_countries(self):
        first = BankFactory(country_code="NG", code="DB-SHARED-001")
        second = BankFactory(country_code="GH", code="DB-SHARED-001")

        assert first.pk != second.pk

    def test_database_rejects_invalid_bank_type(self):
        with pytest.raises(IntegrityError):
            with transaction.atomic():
                Bank.objects.create(
                    name="Invalid Type Bank",
                    display_name="Invalid Type Bank",
                    code="DB-INVALID-TYPE",
                    country_code="NG",
                    slug="db-invalid-type",
                    bank_type="INVALID",
                )

    def test_database_rejects_negative_display_order(self):
        with pytest.raises(IntegrityError):
            with transaction.atomic():
                Bank.objects.create(
                    name="Negative Order Bank",
                    display_name="Negative Order Bank",
                    code="DB-NEGATIVE-ORDER",
                    country_code="NG",
                    slug="db-negative-order",
                    display_order=-1,
                )

    def test_database_accepts_zero_display_order(self):
        bank = BankFactory(display_order=0)

        assert bank.display_order == 0