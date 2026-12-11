import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from core.finance.payment_providers.models.provider_transactions.payment_provider_transaction_status import (
    PaymentProviderTransactionStatus,
)
from core.finance.payment_providers.tests.factories.payment_provider_transaction_status_factory import (
    PaymentProviderTransactionStatusFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentProviderTransactionStatusFactory:
    def test_factory_creates_valid_pending_status(self):
        status = PaymentProviderTransactionStatusFactory()

        assert status.pk is not None
        assert status.category == PaymentProviderTransactionStatus.Category.PENDING
        assert status.is_initial is True
        assert status.is_terminal is False
        assert status.is_active is True

    def test_factory_generates_unique_codes_and_names(self):
        first = PaymentProviderTransactionStatusFactory()
        second = PaymentProviderTransactionStatusFactory()

        assert first.code != second.code
        assert first.name != second.name

    def test_factory_can_create_provider_specific_status(self):
        status = PaymentProviderTransactionStatusFactory(
            provider_specific=True,
        )

        assert status.provider is not None

    def test_factory_can_create_platform_wide_status(self):
        status = PaymentProviderTransactionStatusFactory(
            platform_wide=True,
        )

        assert status.provider is None

    @pytest.mark.parametrize(
        ("trait", "category", "is_success", "is_failure", "is_terminal"),
        [
            (
                "pending",
                PaymentProviderTransactionStatus.Category.PENDING,
                False,
                False,
                False,
            ),
            (
                "processing",
                PaymentProviderTransactionStatus.Category.PROCESSING,
                False,
                False,
                False,
            ),
            (
                "successful",
                PaymentProviderTransactionStatus.Category.SUCCESS,
                True,
                False,
                True,
            ),
            (
                "failed",
                PaymentProviderTransactionStatus.Category.FAILURE,
                False,
                True,
                True,
            ),
            (
                "cancelled",
                PaymentProviderTransactionStatus.Category.CANCELLED,
                False,
                False,
                True,
            ),
            (
                "refunded",
                PaymentProviderTransactionStatus.Category.REFUNDED,
                False,
                False,
                True,
            ),
            (
                "reversed",
                PaymentProviderTransactionStatus.Category.REVERSED,
                False,
                False,
                True,
            ),
            (
                "expired",
                PaymentProviderTransactionStatus.Category.EXPIRED,
                False,
                False,
                True,
            ),
            (
                "unknown",
                PaymentProviderTransactionStatus.Category.UNKNOWN,
                False,
                False,
                False,
            ),
            (
                "other",
                PaymentProviderTransactionStatus.Category.OTHER,
                False,
                False,
                False,
            ),
        ],
    )
    def test_factory_category_traits(
        self,
        trait,
        category,
        is_success,
        is_failure,
        is_terminal,
    ):
        status = PaymentProviderTransactionStatusFactory(**{trait: True})

        assert status.category == category
        assert status.is_success is is_success
        assert status.is_failure is is_failure
        assert status.is_terminal is is_terminal

    def test_factory_can_create_inactive_status(self):
        status = PaymentProviderTransactionStatusFactory(inactive=True)

        assert status.is_active is False


class TestPaymentProviderTransactionStatusModel:
    def test_creates_status_with_expected_default_values(self):
        status = PaymentProviderTransactionStatusFactory()

        assert status.category == PaymentProviderTransactionStatus.Category.PENDING
        assert status.description
        assert status.provider is None
        assert status.is_initial is True
        assert status.is_success is False
        assert status.is_failure is False
        assert status.is_terminal is False
        assert status.is_active is True
        assert status.metadata == {}

    def test_uses_uuid_primary_key(self):
        status = PaymentProviderTransactionStatusFactory()

        assert status.pk is not None
        assert len(str(status.pk)) == 36

    def test_uses_expected_database_table(self):
        assert PaymentProviderTransactionStatus._meta.db_table == (
            "payment_provider_transaction_statuses"
        )

    def test_uses_expected_model_ordering(self):
        assert PaymentProviderTransactionStatus._meta.ordering == (
            "display_order",
            "name",
        )

    def test_string_representation_returns_name(self):
        status = PaymentProviderTransactionStatusFactory(name="Awaiting Payment")

        assert str(status) == "Awaiting Payment"

    def test_normalizes_code_to_lowercase_and_strips_whitespace(self):
        status = PaymentProviderTransactionStatusFactory.build(
            code="  PAYMENT-PENDING  ",
        )

        status.save()

        assert status.code == "payment-pending"

    def test_strips_whitespace_from_name(self):
        status = PaymentProviderTransactionStatusFactory.build(
            name="  Awaiting Payment  ",
        )

        status.save()

        assert status.name == "Awaiting Payment"

    def test_normalizes_code_and_name_when_saving(self):
        status = PaymentProviderTransactionStatusFactory.build(
            code="  CUSTOM-STATUS  ",
            name="  Custom Status  ",
        )

        status.save()
        status.refresh_from_db()

        assert status.code == "custom-status"
        assert status.name == "Custom Status"

    def test_accepts_provider_specific_status(self):
        status = PaymentProviderTransactionStatusFactory(
            provider_specific=True,
        )

        assert status.provider_id is not None

    def test_accepts_platform_wide_status(self):
        status = PaymentProviderTransactionStatusFactory(
            platform_wide=True,
        )

        assert status.provider is None

    def test_accepts_dictionary_metadata(self):
        metadata = {
            "source": "provider",
            "provider_status": "awaiting_confirmation",
        }
        status = PaymentProviderTransactionStatusFactory(metadata=metadata)

        assert status.metadata == metadata

    def test_rejects_none_metadata(self):
        status = PaymentProviderTransactionStatusFactory.build(metadata=None)

        with pytest.raises(ValidationError) as exc_info:
            status.full_clean()

        assert "metadata" in exc_info.value.message_dict

    def test_rejects_non_dictionary_metadata(self):
        status = PaymentProviderTransactionStatusFactory.build(
            metadata=["invalid", "metadata"],
        )

        with pytest.raises(ValidationError) as exc_info:
            status.full_clean()

        assert "metadata" in exc_info.value.message_dict

    def test_rejects_success_flag_with_non_success_category(self):
        status = PaymentProviderTransactionStatusFactory.build(
            category=PaymentProviderTransactionStatus.Category.PENDING,
            is_success=True,
            is_failure=False,
            is_initial=False,
            is_terminal=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            status.full_clean()

        assert "category" in exc_info.value.message_dict

    def test_rejects_failure_flag_with_non_failure_category(self):
        status = PaymentProviderTransactionStatusFactory.build(
            category=PaymentProviderTransactionStatus.Category.PENDING,
            is_success=False,
            is_failure=True,
            is_initial=False,
            is_terminal=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            status.full_clean()

        assert "category" in exc_info.value.message_dict

    def test_rejects_success_category_without_success_flag(self):
        status = PaymentProviderTransactionStatusFactory.build(
            category=PaymentProviderTransactionStatus.Category.SUCCESS,
            is_success=False,
            is_failure=False,
            is_terminal=True,
            is_initial=False,
        )

        with pytest.raises(ValidationError) as exc_info:
            status.full_clean()

        assert "is_success" in exc_info.value.message_dict

    def test_rejects_failure_category_without_failure_flag(self):
        status = PaymentProviderTransactionStatusFactory.build(
            category=PaymentProviderTransactionStatus.Category.FAILURE,
            is_success=False,
            is_failure=False,
            is_terminal=True,
            is_initial=False,
        )

        with pytest.raises(ValidationError) as exc_info:
            status.full_clean()

        assert "is_failure" in exc_info.value.message_dict

    def test_rejects_status_marked_as_both_success_and_failure(self):
        status = PaymentProviderTransactionStatusFactory.build(
            category=PaymentProviderTransactionStatus.Category.SUCCESS,
            is_success=True,
            is_failure=True,
            is_initial=False,
            is_terminal=True,
        )

        with pytest.raises(ValidationError):
            status.full_clean()

    def test_rejects_initial_terminal_status(self):
        status = PaymentProviderTransactionStatusFactory.build(
            category=PaymentProviderTransactionStatus.Category.PENDING,
            is_initial=True,
            is_terminal=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            status.full_clean()

        assert "is_terminal" in exc_info.value.message_dict

    def test_rejects_empty_code(self):
        status = PaymentProviderTransactionStatusFactory.build(code="")

        with pytest.raises(ValidationError) as exc_info:
            status.full_clean()

        assert "code" in exc_info.value.message_dict

    def test_rejects_empty_name(self):
        status = PaymentProviderTransactionStatusFactory.build(name="")

        with pytest.raises(ValidationError) as exc_info:
            status.full_clean()

        assert "name" in exc_info.value.message_dict

    def test_rejects_whitespace_only_code(self):
        status = PaymentProviderTransactionStatusFactory.build(code="   ")

        with pytest.raises(ValidationError):
            status.full_clean()

    def test_rejects_whitespace_only_name(self):
        status = PaymentProviderTransactionStatusFactory.build(name="   ")

        with pytest.raises(ValidationError):
            status.full_clean()

    def test_rejects_duplicate_code(self):
        existing = PaymentProviderTransactionStatusFactory()

        duplicate = PaymentProviderTransactionStatusFactory.build(
            code=existing.code,
        )

        with pytest.raises(ValidationError) as exc_info:
            duplicate.full_clean()

        assert "code" in exc_info.value.message_dict

    def test_save_runs_model_validation(self):
        status = PaymentProviderTransactionStatusFactory.build(
            metadata=None,
        )

        with pytest.raises(ValidationError):
            status.save()

    def test_activate_sets_status_active(self):
        status = PaymentProviderTransactionStatusFactory(inactive=True)

        status.activate()
        status.refresh_from_db()

        assert status.is_active is True

    def test_deactivate_sets_status_inactive(self):
        status = PaymentProviderTransactionStatusFactory()

        status.deactivate()
        status.refresh_from_db()

        assert status.is_active is False

    def test_activate_can_be_called_repeatedly(self):
        status = PaymentProviderTransactionStatusFactory()

        status.activate()
        status.activate()
        status.refresh_from_db()

        assert status.is_active is True

    def test_deactivate_can_be_called_repeatedly(self):
        status = PaymentProviderTransactionStatusFactory(inactive=True)

        status.deactivate()
        status.deactivate()
        status.refresh_from_db()

        assert status.is_active is False

    @pytest.mark.parametrize(
        ("trait", "expected"),
        [
            ("pending", True),
            ("processing", False),
            ("successful", False),
            ("failed", False),
            ("cancelled", False),
            ("refunded", False),
            ("reversed", False),
            ("expired", False),
            ("unknown", False),
            ("other", False),
        ],
    )
    def test_is_pending_property(self, trait, expected):
        status = PaymentProviderTransactionStatusFactory(**{trait: True})

        assert status.is_pending is expected

    @pytest.mark.parametrize(
        ("trait", "expected"),
        [
            ("pending", False),
            ("processing", True),
            ("successful", False),
            ("failed", False),
            ("cancelled", False),
            ("refunded", False),
            ("reversed", False),
            ("expired", False),
            ("unknown", False),
            ("other", False),
        ],
    )
    def test_is_processing_property(self, trait, expected):
        status = PaymentProviderTransactionStatusFactory(**{trait: True})

        assert status.is_processing is expected

    @pytest.mark.parametrize(
        ("trait", "expected"),
        [
            ("pending", False),
            ("processing", False),
            ("successful", False),
            ("failed", False),
            ("cancelled", True),
            ("refunded", False),
            ("reversed", False),
            ("expired", False),
            ("unknown", False),
            ("other", False),
        ],
    )
    def test_is_cancelled_property(self, trait, expected):
        status = PaymentProviderTransactionStatusFactory(**{trait: True})

        assert status.is_cancelled is expected

    @pytest.mark.parametrize(
        ("trait", "expected"),
        [
            ("pending", False),
            ("processing", False),
            ("successful", False),
            ("failed", False),
            ("cancelled", False),
            ("refunded", True),
            ("reversed", False),
            ("expired", False),
            ("unknown", False),
            ("other", False),
        ],
    )
    def test_is_refunded_property(self, trait, expected):
        status = PaymentProviderTransactionStatusFactory(**{trait: True})

        assert status.is_refunded is expected

    @pytest.mark.parametrize(
        ("trait", "expected"),
        [
            ("pending", False),
            ("processing", False),
            ("successful", False),
            ("failed", False),
            ("cancelled", False),
            ("refunded", False),
            ("reversed", True),
            ("expired", False),
            ("unknown", False),
            ("other", False),
        ],
    )
    def test_is_reversed_property(self, trait, expected):
        status = PaymentProviderTransactionStatusFactory(**{trait: True})

        assert status.is_reversed is expected

    @pytest.mark.parametrize(
        ("trait", "expected"),
        [
            ("pending", False),
            ("processing", False),
            ("successful", False),
            ("failed", False),
            ("cancelled", False),
            ("refunded", False),
            ("reversed", False),
            ("expired", True),
            ("unknown", False),
            ("other", False),
        ],
    )
    def test_is_expired_property(self, trait, expected):
        status = PaymentProviderTransactionStatusFactory(**{trait: True})

        assert status.is_expired is expected

    @pytest.mark.parametrize(
        ("trait", "expected"),
        [
            ("pending", False),
            ("processing", False),
            ("successful", False),
            ("failed", False),
            ("cancelled", False),
            ("refunded", False),
            ("reversed", False),
            ("expired", False),
            ("unknown", True),
            ("other", False),
        ],
    )
    def test_is_unknown_property(self, trait, expected):
        status = PaymentProviderTransactionStatusFactory(**{trait: True})

        assert status.is_unknown is expected

    def test_successful_status_is_terminal(self):
        status = PaymentProviderTransactionStatusFactory(successful=True)

        assert status.is_success is True
        assert status.is_failure is False
        assert status.is_terminal is True

    def test_failed_status_is_terminal(self):
        status = PaymentProviderTransactionStatusFactory(failed=True)

        assert status.is_success is False
        assert status.is_failure is True
        assert status.is_terminal is True

    def test_pending_status_can_be_initial(self):
        status = PaymentProviderTransactionStatusFactory(pending=True)

        assert status.is_initial is True
        assert status.is_terminal is False

    def test_processing_status_is_not_initial_or_terminal(self):
        status = PaymentProviderTransactionStatusFactory(processing=True)

        assert status.is_initial is False
        assert status.is_terminal is False

    def test_metadata_defaults_to_a_new_dictionary(self):
        first = PaymentProviderTransactionStatusFactory()
        second = PaymentProviderTransactionStatusFactory()

        first.metadata["source"] = "first"

        assert second.metadata == {}

    def test_provider_relationship_uses_transaction_statuses_related_name(self):
        status = PaymentProviderTransactionStatusFactory(
            provider_specific=True,
        )

        assert status in status.provider.transaction_statuses.all()

    def test_deleting_provider_deletes_provider_specific_status(self):
        status = PaymentProviderTransactionStatusFactory(
            provider_specific=True,
        )
        provider = status.provider

        provider.delete()

        assert not PaymentProviderTransactionStatus.objects.filter(
            pk=status.pk,
        ).exists()

    def test_ordering_uses_display_order_then_name(self):
        later = PaymentProviderTransactionStatusFactory(
            display_order=2,
            name="Later",
        )
        second = PaymentProviderTransactionStatusFactory(
            display_order=1,
            name="Zulu",
        )
        first = PaymentProviderTransactionStatusFactory(
            display_order=1,
            name="Alpha",
        )

        statuses = list(
            PaymentProviderTransactionStatus.objects.filter(
                pk__in=[later.pk, second.pk, first.pk],
            )
        )

        assert statuses == [first, second, later]

    def test_activate_updates_only_active_and_updated_at_fields(self):
        status = PaymentProviderTransactionStatusFactory(inactive=True)
        original_code = status.code
        original_name = status.name

        status.activate()
        status.refresh_from_db()

        assert status.is_active is True
        assert status.code == original_code
        assert status.name == original_name

    def test_deactivate_updates_only_active_and_updated_at_fields(self):
        status = PaymentProviderTransactionStatusFactory()
        original_code = status.code
        original_name = status.name

        status.deactivate()
        status.refresh_from_db()

        assert status.is_active is False
        assert status.code == original_code
        assert status.name == original_name

    def test_database_rejects_empty_code_when_model_validation_is_bypassed(self):
        status = PaymentProviderTransactionStatusFactory.build(code="")

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderTransactionStatus.objects.bulk_create([status])

    def test_database_rejects_empty_name_when_model_validation_is_bypassed(self):
        status = PaymentProviderTransactionStatusFactory.build(name="")

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderTransactionStatus.objects.bulk_create([status])

    def test_database_rejects_success_flag_with_non_success_category(self):
        status = PaymentProviderTransactionStatusFactory.build(
            category=PaymentProviderTransactionStatus.Category.PENDING,
            is_success=True,
            is_initial=False,
            is_terminal=True,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderTransactionStatus.objects.bulk_create([status])

    def test_database_rejects_failure_flag_with_non_failure_category(self):
        status = PaymentProviderTransactionStatusFactory.build(
            category=PaymentProviderTransactionStatus.Category.PENDING,
            is_failure=True,
            is_initial=False,
            is_terminal=True,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderTransactionStatus.objects.bulk_create([status])

    def test_database_rejects_status_marked_as_success_and_failure(self):
        status = PaymentProviderTransactionStatusFactory.build(
            category=PaymentProviderTransactionStatus.Category.SUCCESS,
            is_success=True,
            is_failure=True,
            is_initial=False,
            is_terminal=True,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderTransactionStatus.objects.bulk_create([status])

    def test_database_rejects_initial_terminal_status(self):
        status = PaymentProviderTransactionStatusFactory.build(
            category=PaymentProviderTransactionStatus.Category.PENDING,
            is_initial=True,
            is_terminal=True,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderTransactionStatus.objects.bulk_create([status])