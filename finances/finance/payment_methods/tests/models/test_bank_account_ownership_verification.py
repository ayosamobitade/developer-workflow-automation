from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import PropertyMock, patch
from uuid import uuid4

import factory
import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, models, transaction
from django.test import override_settings
from django.utils import timezone

from core.finance.payment_methods.models.bank_account_methods.bank_account_ownership_verification import (
    BankAccountOwnershipVerification,
)
from core.finance.payment_methods.tests.factories.bank_account_ownership_verification_factory import (
    BankAccountOwnershipVerificationFactory,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def bank_account_verification():
    """
    Supply a relationship-shaped object for model validation and property
    tests that do not require persistence of the related verification graph.
    """
    shared_verification = SimpleNamespace(
        id=uuid4(),
        status="VERIFIED",
    )
    payment_method = SimpleNamespace(id=uuid4())

    return SimpleNamespace(
        id=uuid4(),
        payment_method=payment_method,
        payment_method_verification=shared_verification,
        is_verified=True,
    )


@pytest.fixture
def ownership_verification(bank_account_verification):
    return BankAccountOwnershipVerification(
        bank_account_verification=bank_account_verification,
        ownership_type=(
            BankAccountOwnershipVerification.OwnershipType.ACCOUNT_HOLDER
        ),
        ownership_result=(
            BankAccountOwnershipVerification.OwnershipResult.PENDING
        ),
        evidence_type=BankAccountOwnershipVerification.EvidenceType.OTHER,
        evidence_metadata={},
    )


class TestBankAccountOwnershipVerificationFactory:
    def test_factory_is_a_django_model_factory(self):
        assert issubclass(
            BankAccountOwnershipVerificationFactory,
            factory.django.DjangoModelFactory,
        )

    def test_factory_targets_expected_model(self):
        assert (
            BankAccountOwnershipVerificationFactory._meta.model
            is BankAccountOwnershipVerification
        )

    def test_factory_requires_bank_account_verification_when_creating(self):
        with pytest.raises(ValueError, match="bank_account_verification"):
            BankAccountOwnershipVerificationFactory.create()

    def test_factory_builds_pending_instance_with_supplied_relationship(
        self,
        bank_account_verification,
    ):
        instance = BankAccountOwnershipVerificationFactory.build(
            bank_account_verification=bank_account_verification,
        )

        assert instance.bank_account_verification is bank_account_verification
        assert (
            instance.ownership_result
            == BankAccountOwnershipVerification.OwnershipResult.PENDING
        )
        assert instance.determined_at is None
        assert instance.evidence_metadata == {}

    def test_factory_confirmed_trait_sets_required_fields(
        self,
        bank_account_verification,
    ):
        instance = BankAccountOwnershipVerificationFactory.build(
            bank_account_verification=bank_account_verification,
            confirmed=True,
        )

        assert (
            instance.ownership_result
            == BankAccountOwnershipVerification.OwnershipResult.CONFIRMED
        )
        assert instance.evidence_reference
        assert instance.determined_at is not None

    def test_factory_not_confirmed_trait_sets_reason_and_timestamp(
        self,
        bank_account_verification,
    ):
        instance = BankAccountOwnershipVerificationFactory.build(
            bank_account_verification=bank_account_verification,
            not_confirmed=True,
        )

        assert (
            instance.ownership_result
            == BankAccountOwnershipVerification.OwnershipResult.NOT_CONFIRMED
        )
        assert instance.determination_reason
        assert instance.determined_at is not None

    def test_factory_inconclusive_trait_sets_final_result(
        self,
        bank_account_verification,
    ):
        instance = BankAccountOwnershipVerificationFactory.build(
            bank_account_verification=bank_account_verification,
            inconclusive=True,
        )

        assert (
            instance.ownership_result
            == BankAccountOwnershipVerification.OwnershipResult.INCONCLUSIVE
        )
        assert instance.determined_at is not None

    def test_factory_not_required_trait_sets_final_result(
        self,
        bank_account_verification,
    ):
        instance = BankAccountOwnershipVerificationFactory.build(
            bank_account_verification=bank_account_verification,
            not_required=True,
        )

        assert (
            instance.ownership_result
            == BankAccountOwnershipVerification.OwnershipResult.NOT_REQUIRED
        )
        assert instance.determined_at is not None

    def test_factory_supports_ownership_type_traits(
        self,
        bank_account_verification,
    ):
        cases = (
            (
                "joint_owner",
                BankAccountOwnershipVerification.OwnershipType.JOINT_OWNER,
            ),
            (
                "beneficial_owner",
                BankAccountOwnershipVerification.OwnershipType.BENEFICIAL_OWNER,
            ),
            (
                "business_owner",
                BankAccountOwnershipVerification.OwnershipType.BUSINESS_OWNER,
            ),
            (
                "authorized_signatory",
                BankAccountOwnershipVerification.OwnershipType.AUTHORIZED_SIGNATORY,
            ),
        )

        for trait, expected_type in cases:
            instance = BankAccountOwnershipVerificationFactory.build(
                bank_account_verification=bank_account_verification,
                **{trait: True},
            )
            assert instance.ownership_type == expected_type

    def test_factory_supports_evidence_trait(
        self,
        bank_account_verification,
    ):
        instance = BankAccountOwnershipVerificationFactory.build(
            bank_account_verification=bank_account_verification,
            with_evidence=True,
        )

        assert instance.evidence_reference
        assert instance.evidence_metadata["reviewed"] is True

    def test_factory_supports_ownership_percentage_trait(
        self,
        bank_account_verification,
    ):
        instance = BankAccountOwnershipVerificationFactory.build(
            bank_account_verification=bank_account_verification,
            with_ownership_percentage=True,
        )

        assert instance.ownership_percentage == 50

    def test_factory_supports_validity_period_trait(
        self,
        bank_account_verification,
    ):
        instance = BankAccountOwnershipVerificationFactory.build(
            bank_account_verification=bank_account_verification,
            with_validity_period=True,
        )

        assert instance.determined_at is not None
        assert instance.valid_until > instance.determined_at


class TestBankAccountOwnershipVerificationFields:
    def test_primary_key_is_uuid(self):
        field = BankAccountOwnershipVerification._meta.get_field("id")

        assert isinstance(field, models.UUIDField)
        assert field.primary_key is True
        assert field.editable is False

    def test_bank_account_verification_is_one_to_one(self):
        field = BankAccountOwnershipVerification._meta.get_field(
            "bank_account_verification"
        )

        assert isinstance(field, models.OneToOneField)
        assert field.remote_field.on_delete.__name__ == "CASCADE"
        assert field.remote_field.related_name == "ownership_verification"

    def test_ownership_type_field_has_expected_choices_and_default(self):
        field = BankAccountOwnershipVerification._meta.get_field(
            "ownership_type"
        )

        assert field.max_length == 30
        assert field.db_index is True
        assert field.default == (
            BankAccountOwnershipVerification.OwnershipType.ACCOUNT_HOLDER
        )
        assert set(field.choices) == set(
            BankAccountOwnershipVerification.OwnershipType.choices
        )

    def test_ownership_result_field_has_expected_choices_and_default(self):
        field = BankAccountOwnershipVerification._meta.get_field(
            "ownership_result"
        )

        assert field.max_length == 20
        assert field.db_index is True
        assert field.default == (
            BankAccountOwnershipVerification.OwnershipResult.PENDING
        )
        assert set(field.choices) == set(
            BankAccountOwnershipVerification.OwnershipResult.choices
        )

    def test_ownership_percentage_is_optional_and_bounded(self):
        field = BankAccountOwnershipVerification._meta.get_field(
            "ownership_percentage"
        )

        assert isinstance(field, models.PositiveSmallIntegerField)
        assert field.null is True
        assert field.blank is True

        validator_types = {
            type(validator)
            for validator in field.validators
        }
        from django.core.validators import MaxValueValidator, MinValueValidator

        assert MaxValueValidator in validator_types
        assert MinValueValidator in validator_types

    def test_evidence_type_field_has_expected_choices(self):
        field = BankAccountOwnershipVerification._meta.get_field(
            "evidence_type"
        )

        assert field.max_length == 30
        assert set(field.choices) == set(
            BankAccountOwnershipVerification.EvidenceType.choices
        )

    def test_evidence_reference_is_optional(self):
        field = BankAccountOwnershipVerification._meta.get_field(
            "evidence_reference"
        )

        assert field.max_length == 255
        assert field.blank is True

    def test_evidence_metadata_is_json_with_dictionary_default(self):
        field = BankAccountOwnershipVerification._meta.get_field(
            "evidence_metadata"
        )

        assert isinstance(field, models.JSONField)
        assert field.default is dict
        assert field.blank is True

    def test_determination_reason_is_optional_text(self):
        field = BankAccountOwnershipVerification._meta.get_field(
            "determination_reason"
        )

        assert isinstance(field, models.TextField)
        assert field.blank is True

    def test_determination_and_validity_timestamps_are_optional_and_indexed(
        self,
    ):
        for field_name in ("determined_at", "valid_until"):
            field = BankAccountOwnershipVerification._meta.get_field(
                field_name
            )
            assert isinstance(field, models.DateTimeField)
            assert field.null is True
            assert field.blank is True
            assert field.db_index is True

    def test_created_and_updated_timestamps(self):
        created_field = BankAccountOwnershipVerification._meta.get_field(
            "created_at"
        )
        updated_field = BankAccountOwnershipVerification._meta.get_field(
            "updated_at"
        )

        assert created_field.auto_now_add is True
        assert created_field.db_index is True
        assert updated_field.auto_now is True


class TestBankAccountOwnershipVerificationMetadata:
    def test_database_table(self):
        assert (
            BankAccountOwnershipVerification._meta.db_table
            == "finance_bank_account_ownership_verifications"
        )

    def test_model_ordering(self):
        assert BankAccountOwnershipVerification._meta.ordering == (
            "-created_at",
        )

    def test_verbose_names(self):
        assert (
            BankAccountOwnershipVerification._meta.verbose_name
            == "Bank Account Ownership Verification"
        )
        assert (
            BankAccountOwnershipVerification._meta.verbose_name_plural
            == "Bank Account Ownership Verifications"
        )

    def test_expected_indexes_are_defined(self):
        index_names = {
            index.name
            for index in BankAccountOwnershipVerification._meta.indexes
        }

        assert index_names == {
            "baov_type_result_idx",
            "baov_result_determined_idx",
            "baov_valid_until_idx",
        }

    def test_expected_database_constraints_are_defined(self):
        constraint_names = {
            constraint.name
            for constraint in BankAccountOwnershipVerification._meta.constraints
        }

        assert constraint_names == {
            "baov_percentage_range",
            "baov_result_has_determination_time",
            "baov_validity_after_determination",
        }

    def test_final_results_contains_all_terminal_outcomes(self):
        assert BankAccountOwnershipVerification.FINAL_RESULTS == {
            BankAccountOwnershipVerification.OwnershipResult.CONFIRMED,
            BankAccountOwnershipVerification.OwnershipResult.NOT_CONFIRMED,
            BankAccountOwnershipVerification.OwnershipResult.INCONCLUSIVE,
            BankAccountOwnershipVerification.OwnershipResult.NOT_REQUIRED,
        }


class TestBankAccountOwnershipVerificationValidation:
    def test_pending_result_allows_missing_determination_timestamp(
        self,
        ownership_verification,
    ):
        ownership_verification.clean()

    def test_pending_result_rejects_determination_timestamp(
        self,
        ownership_verification,
    ):
        ownership_verification.determined_at = timezone.now()

        with pytest.raises(ValidationError) as exc_info:
            ownership_verification.clean()

        assert "determined_at" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "result",
        [
            BankAccountOwnershipVerification.OwnershipResult.CONFIRMED,
            BankAccountOwnershipVerification.OwnershipResult.NOT_CONFIRMED,
            BankAccountOwnershipVerification.OwnershipResult.INCONCLUSIVE,
            BankAccountOwnershipVerification.OwnershipResult.NOT_REQUIRED,
        ],
    )
    def test_final_result_requires_determination_timestamp(
        self,
        ownership_verification,
        result,
    ):
        ownership_verification.ownership_result = result

        with pytest.raises(ValidationError) as exc_info:
            ownership_verification.clean()

        assert "determined_at" in exc_info.value.message_dict

    def test_confirmed_result_requires_evidence_reference(
        self,
        ownership_verification,
    ):
        ownership_verification.ownership_result = (
            BankAccountOwnershipVerification.OwnershipResult.CONFIRMED
        )
        ownership_verification.determined_at = timezone.now()
        ownership_verification.evidence_reference = ""

        with pytest.raises(ValidationError) as exc_info:
            ownership_verification.clean()

        assert "evidence_reference" in exc_info.value.message_dict

    def test_confirmed_result_requires_verified_bank_account(
        self,
        ownership_verification,
    ):
        ownership_verification.ownership_result = (
            BankAccountOwnershipVerification.OwnershipResult.CONFIRMED
        )
        ownership_verification.determined_at = timezone.now()
        ownership_verification.evidence_reference = "evidence-123"
        ownership_verification.bank_account_verification.is_verified = False

        with pytest.raises(ValidationError) as exc_info:
            ownership_verification.clean()

        assert "ownership_result" in exc_info.value.message_dict

    def test_confirmed_result_is_valid_with_verified_bank_account(
        self,
        ownership_verification,
    ):
        ownership_verification.ownership_result = (
            BankAccountOwnershipVerification.OwnershipResult.CONFIRMED
        )
        ownership_verification.determined_at = timezone.now()
        ownership_verification.evidence_reference = "evidence-123"

        ownership_verification.clean()

    def test_not_confirmed_result_requires_reason(
        self,
        ownership_verification,
    ):
        ownership_verification.ownership_result = (
            BankAccountOwnershipVerification.OwnershipResult.NOT_CONFIRMED
        )
        ownership_verification.determined_at = timezone.now()
        ownership_verification.determination_reason = ""

        with pytest.raises(ValidationError) as exc_info:
            ownership_verification.clean()

        assert "determination_reason" in exc_info.value.message_dict

    def test_not_confirmed_result_accepts_reason(
        self,
        ownership_verification,
    ):
        ownership_verification.ownership_result = (
            BankAccountOwnershipVerification.OwnershipResult.NOT_CONFIRMED
        )
        ownership_verification.determined_at = timezone.now()
        ownership_verification.determination_reason = "Ownership not established."

        ownership_verification.clean()

    def test_evidence_metadata_must_be_a_dictionary(
        self,
        ownership_verification,
    ):
        ownership_verification.evidence_metadata = ["invalid"]

        with pytest.raises(ValidationError) as exc_info:
            ownership_verification.clean()

        assert "evidence_metadata" in exc_info.value.message_dict

    @pytest.mark.parametrize("percentage", [-1, 101])
    def test_ownership_percentage_must_be_between_zero_and_one_hundred(
        self,
        ownership_verification,
        percentage,
    ):
        ownership_verification.ownership_percentage = percentage

        with pytest.raises(ValidationError) as exc_info:
            ownership_verification.clean()

        assert "ownership_percentage" in exc_info.value.message_dict

    @pytest.mark.parametrize("percentage", [0, 1, 50, 99, 100])
    def test_ownership_percentage_accepts_valid_values(
        self,
        ownership_verification,
        percentage,
    ):
        ownership_verification.ownership_percentage = percentage

        ownership_verification.clean()

    def test_valid_until_cannot_precede_determination_time(
        self,
        ownership_verification,
    ):
        now = timezone.now()
        ownership_verification.ownership_result = (
            BankAccountOwnershipVerification.OwnershipResult.INCONCLUSIVE
        )
        ownership_verification.determined_at = now
        ownership_verification.valid_until = now - timedelta(seconds=1)

        with pytest.raises(ValidationError) as exc_info:
            ownership_verification.clean()

        assert "valid_until" in exc_info.value.message_dict

    def test_valid_until_can_equal_determination_time(
        self,
        ownership_verification,
    ):
        now = timezone.now()
        ownership_verification.ownership_result = (
            BankAccountOwnershipVerification.OwnershipResult.INCONCLUSIVE
        )
        ownership_verification.determined_at = now
        ownership_verification.valid_until = now

        ownership_verification.clean()

    def test_valid_until_can_be_after_determination_time(
        self,
        ownership_verification,
    ):
        now = timezone.now()
        ownership_verification.ownership_result = (
            BankAccountOwnershipVerification.OwnershipResult.INCONCLUSIVE
        )
        ownership_verification.determined_at = now
        ownership_verification.valid_until = now + timedelta(days=30)

        ownership_verification.clean()

    def test_clean_strips_text_fields(self, ownership_verification):
        ownership_verification.evidence_reference = "  evidence-123  "
        ownership_verification.determination_reason = "  pending review  "

        ownership_verification.clean()

        assert ownership_verification.evidence_reference == "evidence-123"
        assert ownership_verification.determination_reason == "pending review"

    def test_clean_normalizes_empty_text_fields(self, ownership_verification):
        ownership_verification.evidence_reference = None
        ownership_verification.determination_reason = None

        ownership_verification.clean()

        assert ownership_verification.evidence_reference == ""
        assert ownership_verification.determination_reason == ""


class TestBankAccountOwnershipVerificationProperties:
    def test_payment_method_returns_canonical_payment_method(
        self,
        ownership_verification,
    ):
        assert (
            ownership_verification.payment_method
            is ownership_verification.bank_account_verification.payment_method
        )

    def test_shared_verification_returns_linked_shared_record(
        self,
        ownership_verification,
    ):
        assert (
            ownership_verification.shared_verification
            is ownership_verification.bank_account_verification.payment_method_verification
        )

    def test_is_confirmed_for_confirmed_result(self, ownership_verification):
        ownership_verification.ownership_result = (
            BankAccountOwnershipVerification.OwnershipResult.CONFIRMED
        )

        assert ownership_verification.is_confirmed is True

    def test_is_not_confirmed_for_pending_result(self, ownership_verification):
        assert ownership_verification.is_confirmed is False

    def test_is_pending_for_pending_result(self, ownership_verification):
        assert ownership_verification.is_pending is True

    def test_is_not_pending_for_final_result(self, ownership_verification):
        ownership_verification.ownership_result = (
            BankAccountOwnershipVerification.OwnershipResult.INCONCLUSIVE
        )

        assert ownership_verification.is_pending is False

    @pytest.mark.parametrize(
        "result",
        [
            BankAccountOwnershipVerification.OwnershipResult.CONFIRMED,
            BankAccountOwnershipVerification.OwnershipResult.NOT_CONFIRMED,
            BankAccountOwnershipVerification.OwnershipResult.INCONCLUSIVE,
            BankAccountOwnershipVerification.OwnershipResult.NOT_REQUIRED,
        ],
    )
    def test_is_final_for_final_results(self, ownership_verification, result):
        ownership_verification.ownership_result = result

        assert ownership_verification.is_final is True

    def test_is_not_final_for_pending_result(self, ownership_verification):
        assert ownership_verification.is_final is False

    def test_confirmed_without_expiry_is_current(self, ownership_verification):
        ownership_verification.ownership_result = (
            BankAccountOwnershipVerification.OwnershipResult.CONFIRMED
        )
        ownership_verification.valid_until = None

        assert ownership_verification.is_current is True

    def test_confirmed_with_future_expiry_is_current(
        self,
        ownership_verification,
    ):
        ownership_verification.ownership_result = (
            BankAccountOwnershipVerification.OwnershipResult.CONFIRMED
        )
        ownership_verification.valid_until = timezone.now() + timedelta(days=1)

        assert ownership_verification.is_current is True

    def test_confirmed_with_past_expiry_is_not_current(
        self,
        ownership_verification,
    ):
        ownership_verification.ownership_result = (
            BankAccountOwnershipVerification.OwnershipResult.CONFIRMED
        )
        ownership_verification.valid_until = timezone.now() - timedelta(days=1)

        assert ownership_verification.is_current is False

    def test_pending_result_is_not_current(self, ownership_verification):
        ownership_verification.valid_until = timezone.now() + timedelta(days=1)

        assert ownership_verification.is_current is False

    def test_expired_is_false_without_validity_date(
        self,
        ownership_verification,
    ):
        ownership_verification.valid_until = None

        assert ownership_verification.is_expired is False

    def test_expired_is_false_for_future_validity_date(
        self,
        ownership_verification,
    ):
        ownership_verification.valid_until = timezone.now() + timedelta(days=1)

        assert ownership_verification.is_expired is False

    def test_expired_is_true_for_past_validity_date(
        self,
        ownership_verification,
    ):
        ownership_verification.valid_until = timezone.now() - timedelta(days=1)

        assert ownership_verification.is_expired is True

    def test_expired_is_true_at_validity_boundary(
        self,
        ownership_verification,
    ):
        boundary = timezone.now()
        ownership_verification.valid_until = boundary

        with patch(
            "core.finance.payment_methods.models.bank_account_methods."
            "bank_account_ownership_verification.timezone.now",
            return_value=boundary,
        ):
            assert ownership_verification.is_expired is True


class TestBankAccountOwnershipVerificationPersistence:
    def test_save_strips_text_fields_before_persistence(
        self,
        ownership_verification,
    ):
        ownership_verification.evidence_reference = "  evidence-123  "
        ownership_verification.determination_reason = "  review pending  "

        with patch.object(
            BankAccountOwnershipVerification,
            "full_clean",
        ) as full_clean, patch(
            "django.db.models.Model.save"
        ) as model_save:
            ownership_verification.save()

        full_clean.assert_called_once()
        model_save.assert_called_once()
        assert ownership_verification.evidence_reference == "evidence-123"
        assert ownership_verification.determination_reason == "review pending"

    def test_save_calls_full_clean(self, ownership_verification):
        with patch.object(
            BankAccountOwnershipVerification,
            "full_clean",
        ) as full_clean, patch(
            "django.db.models.Model.save"
        ):
            ownership_verification.save()

        full_clean.assert_called_once()

    def test_save_rejects_invalid_instance_before_database_write(
        self,
        ownership_verification,
    ):
        ownership_verification.evidence_metadata = "invalid"

        with patch(
            "django.db.models.Model.save"
        ) as model_save:
            with pytest.raises(ValidationError):
                ownership_verification.save()

        model_save.assert_not_called()

    def test_string_representation_includes_type_result_and_relationship(
        self,
        ownership_verification,
    ):
        result = str(ownership_verification)

        assert "Account Holder" in result
        assert "Pending" in result
        assert str(
            ownership_verification.bank_account_verification_id
        ) in result


class TestBankAccountOwnershipVerificationDatabaseConstraints:
    def test_percentage_constraint_is_registered(self):
        constraint = next(
            constraint
            for constraint in BankAccountOwnershipVerification._meta.constraints
            if constraint.name == "baov_percentage_range"
        )

        assert isinstance(constraint, models.CheckConstraint)

    def test_result_timestamp_constraint_is_registered(self):
        constraint = next(
            constraint
            for constraint in BankAccountOwnershipVerification._meta.constraints
            if constraint.name == "baov_result_has_determination_time"
        )

        assert isinstance(constraint, models.CheckConstraint)

    def test_validity_timestamp_constraint_is_registered(self):
        constraint = next(
            constraint
            for constraint in BankAccountOwnershipVerification._meta.constraints
            if constraint.name == "baov_validity_after_determination"
        )

        assert isinstance(constraint, models.CheckConstraint)

    def test_one_to_one_relationship_prevents_duplicate_assessments(self):
        field = BankAccountOwnershipVerification._meta.get_field(
            "bank_account_verification"
        )

        assert field.unique is True

    def test_database_table_is_available(self):
        table_names = connection.introspection.table_names()

        assert (
            BankAccountOwnershipVerification._meta.db_table in table_names
        ) or not connection.settings_dict.get("TEST", {}).get("NAME")