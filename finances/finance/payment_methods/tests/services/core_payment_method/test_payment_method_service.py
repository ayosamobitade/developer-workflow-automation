from datetime import timedelta
from uuid import uuid4

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from core.finance.payment_methods.models.core_payment_method.payment_method import (
    PaymentMethod,
)
from core.finance.payment_methods.services.core_payment_method.payment_method_service import (
    activate_payment_method,
    bulk_update_payment_method_status,
    bulk_update_payment_method_verification,
    create_payment_method,
    deactivate_payment_method,
    delete_payment_method,
    expire_payment_method,
    expire_payment_method_verification,
    fail_payment_method_verification,
    get_or_create_payment_method,
    mark_payment_method_used,
    mark_payment_method_verification_pending,
    merge_payment_method_metadata,
    remove_payment_method,
    set_payment_method_reusable,
    suspend_payment_method,
    update_payment_method,
    update_payment_method_metadata,
    update_payment_method_status,
    update_payment_method_verification,
    verify_payment_method,
)
from core.finance.payment_methods.tests.factories.payment_method_factory import (
    PaymentMethodFactory,
)
from core.finance.payment_methods.tests.factories.payment_method_provider_factory import (
    PaymentMethodProviderFactory,
)
from core.finance.payment_methods.tests.factories.payment_method_type_factory import (
    PaymentMethodTypeFactory,
)


pytestmark = pytest.mark.django_db


class TestCreatePaymentMethod:
    def test_creates_payment_method_with_required_fields(self):
        payment_method_type = PaymentMethodTypeFactory()

        payment_method = create_payment_method(
            payment_method_type=payment_method_type,
        )

        assert payment_method.pk is not None
        assert payment_method.payment_method_type == payment_method_type
        assert payment_method.provider is None
        assert payment_method.status == PaymentMethod.Status.PENDING
        assert payment_method.is_active is False
        assert payment_method.verification_status == (
            PaymentMethod.VerificationStatus.NOT_REQUIRED
        )
        assert payment_method.is_verified is False
        assert payment_method.is_reusable is True
        assert payment_method.metadata == {}

    def test_creates_payment_method_with_supplied_fields(self):
        payment_method_type = PaymentMethodTypeFactory()
        provider = PaymentMethodProviderFactory()
        provider.supported_payment_method_types.add(payment_method_type)
        metadata = {"source": "customer_portal", "reference": "ref-123"}

        payment_method = create_payment_method(
            payment_method_type=payment_method_type,
            provider=provider,
            display_name="Personal Card",
            nickname="My Card",
            description="Personal payment instrument",
            masked_identifier="****4242",
            status=PaymentMethod.Status.ACTIVE,
            verification_status=PaymentMethod.VerificationStatus.VERIFIED,
            is_verified=True,
            is_reusable=False,
            metadata=metadata,
        )

        assert payment_method.payment_method_type == payment_method_type
        assert payment_method.provider == provider
        assert payment_method.display_name == "Personal Card"
        assert payment_method.nickname == "My Card"
        assert payment_method.description == "Personal payment instrument"
        assert payment_method.masked_identifier == "****4242"
        assert payment_method.status == PaymentMethod.Status.ACTIVE
        assert payment_method.is_active is True
        assert payment_method.verification_status == (
            PaymentMethod.VerificationStatus.VERIFIED
        )
        assert payment_method.is_verified is True
        assert payment_method.is_reusable is False
        assert payment_method.metadata == metadata

    def test_defaults_is_active_to_true_for_active_status(self):
        payment_method = create_payment_method(
            payment_method_type=PaymentMethodTypeFactory(),
            status=PaymentMethod.Status.ACTIVE,
        )

        assert payment_method.is_active is True

    def test_defaults_is_active_to_false_for_non_active_statuses(self):
        for status in (
            PaymentMethod.Status.PENDING,
            PaymentMethod.Status.INACTIVE,
            PaymentMethod.Status.SUSPENDED,
            PaymentMethod.Status.EXPIRED,
            PaymentMethod.Status.REMOVED,
        ):
            payment_method = create_payment_method(
                payment_method_type=PaymentMethodTypeFactory(),
                status=status,
            )

            assert payment_method.is_active is False

    def test_respects_explicit_is_active_value(self):
        payment_method = create_payment_method(
            payment_method_type=PaymentMethodTypeFactory(),
            status=PaymentMethod.Status.ACTIVE,
            is_active=True,
        )

        assert payment_method.is_active is True

    def test_rejects_inconsistent_active_state(self):
        with pytest.raises(ValidationError):
            create_payment_method(
                payment_method_type=PaymentMethodTypeFactory(),
                status=PaymentMethod.Status.ACTIVE,
                is_active=False,
            )

    def test_rejects_active_flag_for_non_active_status(self):
        with pytest.raises(ValidationError):
            create_payment_method(
                payment_method_type=PaymentMethodTypeFactory(),
                status=PaymentMethod.Status.PENDING,
                is_active=True,
            )

    def test_rejects_verified_flag_with_non_verified_status(self):
        with pytest.raises(ValidationError):
            create_payment_method(
                payment_method_type=PaymentMethodTypeFactory(),
                is_verified=True,
                verification_status=PaymentMethod.VerificationStatus.PENDING,
            )

    def test_rejects_provider_that_does_not_support_payment_method_type(self):
        payment_method_type = PaymentMethodTypeFactory()
        provider = PaymentMethodProviderFactory()

        with pytest.raises(ValidationError):
            create_payment_method(
                payment_method_type=payment_method_type,
                provider=provider,
            )

    def test_accepts_provider_that_supports_payment_method_type(self):
        payment_method_type = PaymentMethodTypeFactory()
        provider = PaymentMethodProviderFactory()
        provider.supported_payment_method_types.add(payment_method_type)

        payment_method = create_payment_method(
            payment_method_type=payment_method_type,
            provider=provider,
        )

        assert payment_method.provider == provider

    def test_preserves_explicit_empty_metadata(self):
        payment_method = create_payment_method(
            payment_method_type=PaymentMethodTypeFactory(),
            metadata={},
        )

        assert payment_method.metadata == {}

    def test_persists_last_used_timestamp(self):
        used_at = timezone.now() - timedelta(days=2)

        payment_method = create_payment_method(
            payment_method_type=PaymentMethodTypeFactory(),
            last_used_at=used_at,
        )

        assert payment_method.last_used_at == used_at


class TestUpdatePaymentMethod:
    def test_updates_multiple_supported_fields(self):
        payment_method = PaymentMethodFactory()
        new_name = "Updated Payment Method"
        new_metadata = {"source": "updated"}

        updated = update_payment_method(
            payment_method.pk,
            display_name=new_name,
            nickname="Updated Nickname",
            description="Updated description",
            masked_identifier="****9876",
            is_reusable=False,
            metadata=new_metadata,
        )

        assert updated.pk == payment_method.pk
        assert updated.display_name == new_name
        assert updated.nickname == "Updated Nickname"
        assert updated.description == "Updated description"
        assert updated.masked_identifier == "****9876"
        assert updated.is_reusable is False
        assert updated.metadata == new_metadata

        payment_method.refresh_from_db()
        assert payment_method.display_name == new_name
        assert payment_method.metadata == new_metadata

    def test_updates_payment_method_type(self):
        payment_method = PaymentMethodFactory()
        new_type = PaymentMethodTypeFactory()

        updated = update_payment_method(
            payment_method.pk,
            payment_method_type=new_type,
        )

        assert updated.payment_method_type == new_type

    def test_updates_provider_when_provider_supports_type(self):
        payment_method = PaymentMethodFactory(provider=None)
        provider = PaymentMethodProviderFactory()
        provider.supported_payment_method_types.add(
            payment_method.payment_method_type
        )

        updated = update_payment_method(
            payment_method.pk,
            provider=provider,
        )

        assert updated.provider == provider

    def test_rejects_provider_that_does_not_support_type(self):
        payment_method = PaymentMethodFactory(provider=None)
        provider = PaymentMethodProviderFactory()

        with pytest.raises(ValidationError):
            update_payment_method(
                payment_method.pk,
                provider=provider,
            )

    def test_rejects_unsupported_update_fields(self):
        payment_method = PaymentMethodFactory()

        with pytest.raises(ValidationError) as exc_info:
            update_payment_method(
                payment_method.pk,
                created_at=timezone.now(),
            )

        assert "fields" in exc_info.value.message_dict

    def test_rejects_primary_key_update(self):
        payment_method = PaymentMethodFactory()

        with pytest.raises(ValidationError):
            update_payment_method(
                payment_method.pk,
                id=uuid4(),
            )

    def test_rejects_unknown_update_fields(self):
        payment_method = PaymentMethodFactory()

        with pytest.raises(ValidationError):
            update_payment_method(
                payment_method.pk,
                unknown_field="value",
            )

    def test_returns_unchanged_instance_when_no_fields_are_supplied(self):
        payment_method = PaymentMethodFactory()
        original_updated_at = payment_method.updated_at

        updated = update_payment_method(payment_method.pk)

        assert updated.pk == payment_method.pk
        assert updated.updated_at == original_updated_at

    def test_raises_does_not_exist_for_missing_payment_method(self):
        with pytest.raises(PaymentMethod.DoesNotExist):
            update_payment_method(uuid4(), display_name="Missing")

    def test_rejects_inconsistent_status_and_active_flag(self):
        payment_method = PaymentMethodFactory()

        with pytest.raises(ValidationError):
            update_payment_method(
                payment_method.pk,
                status=PaymentMethod.Status.SUSPENDED,
            )

    def test_rejects_inconsistent_verification_fields(self):
        payment_method = PaymentMethodFactory()

        with pytest.raises(ValidationError):
            update_payment_method(
                payment_method.pk,
                is_verified=True,
                verification_status=PaymentMethod.VerificationStatus.PENDING,
            )


class TestUpdatePaymentMethodStatus:
    @pytest.mark.parametrize(
        ("status", "expected_active"),
        [
            (PaymentMethod.Status.PENDING, False),
            (PaymentMethod.Status.ACTIVE, True),
            (PaymentMethod.Status.INACTIVE, False),
            (PaymentMethod.Status.SUSPENDED, False),
            (PaymentMethod.Status.EXPIRED, False),
            (PaymentMethod.Status.REMOVED, False),
        ],
    )
    def test_updates_status_and_active_flag(self, status, expected_active):
        payment_method = PaymentMethodFactory()

        updated = update_payment_method_status(payment_method.pk, status)

        assert updated.status == status
        assert updated.is_active is expected_active

        payment_method.refresh_from_db()
        assert payment_method.status == status
        assert payment_method.is_active is expected_active

    def test_rejects_invalid_status(self):
        payment_method = PaymentMethodFactory()

        with pytest.raises(ValidationError) as exc_info:
            update_payment_method_status(
                payment_method.pk,
                "UNKNOWN",
            )

        assert "status" in exc_info.value.message_dict

    def test_validates_status_before_retrieving_record(self):
        with pytest.raises(ValidationError):
            update_payment_method_status(uuid4(), "UNKNOWN")

    def test_raises_does_not_exist_for_missing_payment_method(self):
        with pytest.raises(PaymentMethod.DoesNotExist):
            update_payment_method_status(
                uuid4(),
                PaymentMethod.Status.INACTIVE,
            )


class TestPaymentMethodLifecycleActions:
    def test_activate_payment_method(self):
        payment_method = PaymentMethodFactory(
            status=PaymentMethod.Status.INACTIVE,
            is_active=False,
        )

        activated = activate_payment_method(payment_method.pk)

        assert activated.status == PaymentMethod.Status.ACTIVE
        assert activated.is_active is True

    def test_activation_does_not_change_verification_status(self):
        payment_method = PaymentMethodFactory(
            status=PaymentMethod.Status.INACTIVE,
            is_active=False,
            verification_status=PaymentMethod.VerificationStatus.PENDING,
            is_verified=False,
        )

        activated = activate_payment_method(payment_method.pk)

        assert activated.status == PaymentMethod.Status.ACTIVE
        assert activated.is_active is True
        assert activated.verification_status == (
            PaymentMethod.VerificationStatus.PENDING
        )
        assert activated.is_verified is False
        assert activated.is_available is False

    def test_deactivate_payment_method(self):
        payment_method = PaymentMethodFactory()

        deactivated = deactivate_payment_method(payment_method.pk)

        assert deactivated.status == PaymentMethod.Status.INACTIVE
        assert deactivated.is_active is False

    def test_suspend_payment_method(self):
        payment_method = PaymentMethodFactory()

        suspended = suspend_payment_method(payment_method.pk)

        assert suspended.status == PaymentMethod.Status.SUSPENDED
        assert suspended.is_active is False

    def test_expire_payment_method(self):
        payment_method = PaymentMethodFactory()

        expired = expire_payment_method(payment_method.pk)

        assert expired.status == PaymentMethod.Status.EXPIRED
        assert expired.is_active is False

    def test_remove_payment_method_retains_database_record(self):
        payment_method = PaymentMethodFactory()

        removed = remove_payment_method(payment_method.pk)

        assert removed.status == PaymentMethod.Status.REMOVED
        assert removed.is_active is False
        assert PaymentMethod.objects.filter(pk=payment_method.pk).exists()

    def test_lifecycle_action_raises_for_missing_payment_method(self):
        with pytest.raises(PaymentMethod.DoesNotExist):
            deactivate_payment_method(uuid4())


class TestPaymentMethodVerification:
    @pytest.mark.parametrize(
        ("verification_status", "expected_verified"),
        [
            (PaymentMethod.VerificationStatus.NOT_REQUIRED, False),
            (PaymentMethod.VerificationStatus.PENDING, False),
            (PaymentMethod.VerificationStatus.VERIFIED, True),
            (PaymentMethod.VerificationStatus.FAILED, False),
            (PaymentMethod.VerificationStatus.EXPIRED, False),
        ],
    )
    def test_updates_verification_status_and_flag(
        self,
        verification_status,
        expected_verified,
    ):
        payment_method = PaymentMethodFactory()

        updated = update_payment_method_verification(
            payment_method.pk,
            verification_status,
        )

        assert updated.verification_status == verification_status
        assert updated.is_verified is expected_verified

        payment_method.refresh_from_db()
        assert payment_method.verification_status == verification_status
        assert payment_method.is_verified is expected_verified

    def test_rejects_invalid_verification_status(self):
        payment_method = PaymentMethodFactory()

        with pytest.raises(ValidationError) as exc_info:
            update_payment_method_verification(
                payment_method.pk,
                "UNKNOWN",
            )

        assert "verification_status" in exc_info.value.message_dict

    def test_validates_verification_status_before_retrieving_record(self):
        with pytest.raises(ValidationError):
            update_payment_method_verification(uuid4(), "UNKNOWN")

    def test_raises_does_not_exist_for_missing_payment_method(self):
        with pytest.raises(PaymentMethod.DoesNotExist):
            update_payment_method_verification(
                uuid4(),
                PaymentMethod.VerificationStatus.VERIFIED,
            )

    def test_verify_payment_method(self):
        payment_method = PaymentMethodFactory()

        verified = verify_payment_method(payment_method.pk)

        assert verified.verification_status == (
            PaymentMethod.VerificationStatus.VERIFIED
        )
        assert verified.is_verified is True

    def test_mark_verification_pending(self):
        payment_method = PaymentMethodFactory(verified=True)

        updated = mark_payment_method_verification_pending(payment_method.pk)

        assert updated.verification_status == (
            PaymentMethod.VerificationStatus.PENDING
        )
        assert updated.is_verified is False

    def test_fail_verification(self):
        payment_method = PaymentMethodFactory(verified=True)

        updated = fail_payment_method_verification(payment_method.pk)

        assert updated.verification_status == (
            PaymentMethod.VerificationStatus.FAILED
        )
        assert updated.is_verified is False

    def test_expire_verification(self):
        payment_method = PaymentMethodFactory(verified=True)

        updated = expire_payment_method_verification(payment_method.pk)

        assert updated.verification_status == (
            PaymentMethod.VerificationStatus.EXPIRED
        )
        assert updated.is_verified is False


class TestSetPaymentMethodReusable:
    @pytest.mark.parametrize("is_reusable", [True, False])
    def test_updates_reusable_flag(self, is_reusable):
        payment_method = PaymentMethodFactory()

        updated = set_payment_method_reusable(
            payment_method.pk,
            is_reusable,
        )

        assert updated.is_reusable is is_reusable

        payment_method.refresh_from_db()
        assert payment_method.is_reusable is is_reusable

    @pytest.mark.parametrize("invalid_value", ["true", 1, None, [], {}])
    def test_rejects_non_boolean_values(self, invalid_value):
        payment_method = PaymentMethodFactory()

        with pytest.raises(ValidationError) as exc_info:
            set_payment_method_reusable(
                payment_method.pk,
                invalid_value,
            )

        assert "is_reusable" in exc_info.value.message_dict

    def test_validates_value_before_retrieving_record(self):
        with pytest.raises(ValidationError):
            set_payment_method_reusable(uuid4(), "yes")

    def test_raises_does_not_exist_for_valid_value_and_missing_record(self):
        with pytest.raises(PaymentMethod.DoesNotExist):
            set_payment_method_reusable(uuid4(), True)


class TestMarkPaymentMethodUsed:
    def test_records_supplied_timestamp(self):
        payment_method = PaymentMethodFactory()
        used_at = timezone.now() - timedelta(hours=3)

        updated = mark_payment_method_used(
            payment_method.pk,
            used_at=used_at,
        )

        assert updated.last_used_at == used_at

        payment_method.refresh_from_db()
        assert payment_method.last_used_at == used_at

    def test_uses_current_time_when_timestamp_is_omitted(self):
        payment_method = PaymentMethodFactory()
        before = timezone.now()

        updated = mark_payment_method_used(payment_method.pk)

        after = timezone.now()

        assert before <= updated.last_used_at <= after

    def test_raises_does_not_exist_for_missing_payment_method(self):
        with pytest.raises(PaymentMethod.DoesNotExist):
            mark_payment_method_used(uuid4())


class TestPaymentMethodMetadata:
    def test_replaces_metadata(self):
        payment_method = PaymentMethodFactory(
            metadata={"old_key": "old_value"},
        )
        new_metadata = {"new_key": "new_value"}

        updated = update_payment_method_metadata(
            payment_method.pk,
            new_metadata,
        )

        assert updated.metadata == new_metadata

        payment_method.refresh_from_db()
        assert payment_method.metadata == new_metadata

    def test_accepts_empty_metadata_dictionary(self):
        payment_method = PaymentMethodFactory(
            metadata={"existing": True},
        )

        updated = update_payment_method_metadata(
            payment_method.pk,
            {},
        )

        assert updated.metadata == {}

    @pytest.mark.parametrize(
        "invalid_metadata",
        ["metadata", ["value"], 123, None],
    )
    def test_rejects_non_dictionary_metadata(self, invalid_metadata):
        payment_method = PaymentMethodFactory()

        with pytest.raises(ValidationError) as exc_info:
            update_payment_method_metadata(
                payment_method.pk,
                invalid_metadata,
            )

        assert "metadata" in exc_info.value.message_dict

    def test_merges_metadata_without_discarding_existing_keys(self):
        payment_method = PaymentMethodFactory(
            metadata={
                "source": "web",
                "theme": "dark",
                "retained": True,
            },
        )

        updated = merge_payment_method_metadata(
            payment_method.pk,
            {
                "theme": "light",
                "new_key": "new_value",
            },
        )

        assert updated.metadata == {
            "source": "web",
            "theme": "light",
            "retained": True,
            "new_key": "new_value",
        }

    def test_merge_replaces_values_for_matching_keys(self):
        payment_method = PaymentMethodFactory(
            metadata={"attempts": 1},
        )

        updated = merge_payment_method_metadata(
            payment_method.pk,
            {"attempts": 2},
        )

        assert updated.metadata["attempts"] == 2

    def test_merge_handles_empty_existing_metadata(self):
        payment_method = PaymentMethodFactory(metadata={})

        updated = merge_payment_method_metadata(
            payment_method.pk,
            {"source": "mobile"},
        )

        assert updated.metadata == {"source": "mobile"}

    @pytest.mark.parametrize(
        "invalid_metadata",
        ["metadata", ["value"], 123, None],
    )
    def test_merge_rejects_non_dictionary_metadata(self, invalid_metadata):
        payment_method = PaymentMethodFactory()

        with pytest.raises(ValidationError) as exc_info:
            merge_payment_method_metadata(
                payment_method.pk,
                invalid_metadata,
            )

        assert "metadata" in exc_info.value.message_dict

    def test_metadata_update_raises_for_missing_payment_method(self):
        with pytest.raises(PaymentMethod.DoesNotExist):
            update_payment_method_metadata(uuid4(), {})

    def test_metadata_merge_raises_for_missing_payment_method(self):
        with pytest.raises(PaymentMethod.DoesNotExist):
            merge_payment_method_metadata(uuid4(), {})


class TestDeletePaymentMethod:
    def test_permanently_deletes_payment_method(self):
        payment_method = PaymentMethodFactory()
        payment_method_id = payment_method.pk

        result = delete_payment_method(payment_method_id)

        assert result is None
        assert not PaymentMethod.objects.filter(pk=payment_method_id).exists()

    def test_raises_does_not_exist_for_missing_payment_method(self):
        with pytest.raises(PaymentMethod.DoesNotExist):
            delete_payment_method(uuid4())


class TestBulkUpdatePaymentMethodStatus:
    @pytest.mark.parametrize(
        ("status", "expected_active"),
        [
            (PaymentMethod.Status.PENDING, False),
            (PaymentMethod.Status.ACTIVE, True),
            (PaymentMethod.Status.INACTIVE, False),
            (PaymentMethod.Status.SUSPENDED, False),
            (PaymentMethod.Status.EXPIRED, False),
            (PaymentMethod.Status.REMOVED, False),
        ],
    )
    def test_updates_status_for_all_matching_records(
        self,
        status,
        expected_active,
    ):
        payment_methods = PaymentMethodFactory.create_batch(3)
        payment_method_ids = [method.pk for method in payment_methods]

        updated_count = bulk_update_payment_method_status(
            payment_method_ids,
            status,
        )

        assert updated_count == 3

        for payment_method in payment_methods:
            payment_method.refresh_from_db()
            assert payment_method.status == status
            assert payment_method.is_active is expected_active

    def test_returns_zero_when_no_ids_match(self):
        updated_count = bulk_update_payment_method_status(
            [uuid4(), uuid4()],
            PaymentMethod.Status.INACTIVE,
        )

        assert updated_count == 0

    def test_returns_zero_for_empty_id_collection(self):
        updated_count = bulk_update_payment_method_status(
            [],
            PaymentMethod.Status.INACTIVE,
        )

        assert updated_count == 0

    def test_does_not_update_records_outside_supplied_ids(self):
        selected = PaymentMethodFactory()
        unselected = PaymentMethodFactory()

        bulk_update_payment_method_status(
            [selected.pk],
            PaymentMethod.Status.SUSPENDED,
        )

        selected.refresh_from_db()
        unselected.refresh_from_db()

        assert selected.status == PaymentMethod.Status.SUSPENDED
        assert unselected.status == PaymentMethod.Status.ACTIVE

    def test_rejects_invalid_status(self):
        payment_method = PaymentMethodFactory()

        with pytest.raises(ValidationError) as exc_info:
            bulk_update_payment_method_status(
                [payment_method.pk],
                "UNKNOWN",
            )

        assert "status" in exc_info.value.message_dict

        payment_method.refresh_from_db()
        assert payment_method.status == PaymentMethod.Status.ACTIVE

    def test_handles_duplicate_ids_without_double_counting(self):
        payment_method = PaymentMethodFactory()

        updated_count = bulk_update_payment_method_status(
            [payment_method.pk, payment_method.pk],
            PaymentMethod.Status.INACTIVE,
        )

        assert updated_count == 1


class TestBulkUpdatePaymentMethodVerification:
    @pytest.mark.parametrize(
        ("verification_status", "expected_verified"),
        [
            (PaymentMethod.VerificationStatus.NOT_REQUIRED, False),
            (PaymentMethod.VerificationStatus.PENDING, False),
            (PaymentMethod.VerificationStatus.VERIFIED, True),
            (PaymentMethod.VerificationStatus.FAILED, False),
            (PaymentMethod.VerificationStatus.EXPIRED, False),
        ],
    )
    def test_updates_verification_for_all_matching_records(
        self,
        verification_status,
        expected_verified,
    ):
        payment_methods = PaymentMethodFactory.create_batch(3)
        payment_method_ids = [method.pk for method in payment_methods]

        updated_count = bulk_update_payment_method_verification(
            payment_method_ids,
            verification_status,
        )

        assert updated_count == 3

        for payment_method in payment_methods:
            payment_method.refresh_from_db()
            assert payment_method.verification_status == verification_status
            assert payment_method.is_verified is expected_verified

    def test_returns_zero_when_no_ids_match(self):
        updated_count = bulk_update_payment_method_verification(
            [uuid4()],
            PaymentMethod.VerificationStatus.VERIFIED,
        )

        assert updated_count == 0

    def test_returns_zero_for_empty_id_collection(self):
        updated_count = bulk_update_payment_method_verification(
            [],
            PaymentMethod.VerificationStatus.PENDING,
        )

        assert updated_count == 0

    def test_does_not_update_records_outside_supplied_ids(self):
        selected = PaymentMethodFactory()
        unselected = PaymentMethodFactory()

        bulk_update_payment_method_verification(
            [selected.pk],
            PaymentMethod.VerificationStatus.FAILED,
        )

        selected.refresh_from_db()
        unselected.refresh_from_db()

        assert selected.verification_status == (
            PaymentMethod.VerificationStatus.FAILED
        )
        assert selected.is_verified is False
        assert unselected.verification_status == (
            PaymentMethod.VerificationStatus.NOT_REQUIRED
        )

    def test_rejects_invalid_verification_status(self):
        payment_method = PaymentMethodFactory()

        with pytest.raises(ValidationError) as exc_info:
            bulk_update_payment_method_verification(
                [payment_method.pk],
                "UNKNOWN",
            )

        assert "verification_status" in exc_info.value.message_dict

        payment_method.refresh_from_db()
        assert payment_method.verification_status == (
            PaymentMethod.VerificationStatus.NOT_REQUIRED
        )

    def test_handles_duplicate_ids_without_double_counting(self):
        payment_method = PaymentMethodFactory()

        updated_count = bulk_update_payment_method_verification(
            [payment_method.pk, payment_method.pk],
            PaymentMethod.VerificationStatus.VERIFIED,
        )

        assert updated_count == 1


class TestGetOrCreatePaymentMethod:
    def test_creates_payment_method_when_no_match_exists(self):
        payment_method_type = PaymentMethodTypeFactory()

        payment_method, created = get_or_create_payment_method(
            payment_method_type=payment_method_type,
            masked_identifier="****4242",
        )

        assert created is True
        assert payment_method.pk is not None
        assert payment_method.payment_method_type == payment_method_type
        assert payment_method.masked_identifier == "****4242"
        assert payment_method.status == PaymentMethod.Status.PENDING
        assert payment_method.is_active is False

    def test_returns_existing_payment_method_when_match_exists(self):
        existing = PaymentMethodFactory(
            masked_identifier="****4242",
        )

        payment_method, created = get_or_create_payment_method(
            payment_method_type=existing.payment_method_type,
            masked_identifier="****4242",
        )

        assert created is False
        assert payment_method.pk == existing.pk

    def test_lookup_is_scoped_to_payment_method_type(self):
        first_type = PaymentMethodTypeFactory()
        second_type = PaymentMethodTypeFactory()
        existing = PaymentMethodFactory(
            payment_method_type=first_type,
            masked_identifier="****4242",
        )

        payment_method, created = get_or_create_payment_method(
            payment_method_type=second_type,
            masked_identifier="****4242",
        )

        assert created is True
        assert payment_method.pk != existing.pk
        assert payment_method.payment_method_type == second_type

    def test_applies_supported_defaults_when_creating(self):
        payment_method_type = PaymentMethodTypeFactory()
        provider = PaymentMethodProviderFactory()
        provider.supported_payment_method_types.add(payment_method_type)
        metadata = {"source": "checkout"}

        payment_method, created = get_or_create_payment_method(
            payment_method_type=payment_method_type,
            masked_identifier="****9876",
            defaults={
                "provider": provider,
                "display_name": "Business Card",
                "nickname": "Company Card",
                "description": "Company payment instrument",
                "status": PaymentMethod.Status.ACTIVE,
                "verification_status": (
                    PaymentMethod.VerificationStatus.VERIFIED
                ),
                "is_verified": True,
                "is_reusable": False,
                "metadata": metadata,
            },
        )

        assert created is True
        assert payment_method.provider == provider
        assert payment_method.display_name == "Business Card"
        assert payment_method.nickname == "Company Card"
        assert payment_method.description == "Company payment instrument"
        assert payment_method.status == PaymentMethod.Status.ACTIVE
        assert payment_method.is_active is True
        assert payment_method.verification_status == (
            PaymentMethod.VerificationStatus.VERIFIED
        )
        assert payment_method.is_verified is True
        assert payment_method.is_reusable is False
        assert payment_method.metadata == metadata

    def test_does_not_apply_defaults_to_existing_record(self):
        existing = PaymentMethodFactory(
            masked_identifier="****4242",
            display_name="Existing Method",
        )

        payment_method, created = get_or_create_payment_method(
            payment_method_type=existing.payment_method_type,
            masked_identifier="****4242",
            defaults={"display_name": "Replacement Name"},
        )

        assert created is False
        assert payment_method.pk == existing.pk
        assert payment_method.display_name == "Existing Method"

    def test_uses_empty_defaults_when_none_is_supplied(self):
        payment_method_type = PaymentMethodTypeFactory()

        payment_method, created = get_or_create_payment_method(
            payment_method_type=payment_method_type,
            masked_identifier="****1234",
            defaults=None,
        )

        assert created is True
        assert payment_method.metadata == {}

    def test_rejects_unsupported_default_fields(self):
        payment_method_type = PaymentMethodTypeFactory()

        with pytest.raises(ValidationError) as exc_info:
            get_or_create_payment_method(
                payment_method_type=payment_method_type,
                masked_identifier="****1234",
                defaults={"created_at": timezone.now()},
            )

        assert "defaults" in exc_info.value.message_dict

    def test_rejects_primary_key_in_defaults(self):
        payment_method_type = PaymentMethodTypeFactory()

        with pytest.raises(ValidationError):
            get_or_create_payment_method(
                payment_method_type=payment_method_type,
                masked_identifier="****1234",
                defaults={"id": uuid4()},
            )

    def test_does_not_create_duplicate_for_same_type_and_masked_identifier(
        self,
    ):
        payment_method_type = PaymentMethodTypeFactory()

        first, first_created = get_or_create_payment_method(
            payment_method_type=payment_method_type,
            masked_identifier="****1111",
        )
        second, second_created = get_or_create_payment_method(
            payment_method_type=payment_method_type,
            masked_identifier="****1111",
        )

        assert first_created is True
        assert second_created is False
        assert first.pk == second.pk
        assert PaymentMethod.objects.filter(
            payment_method_type=payment_method_type,
            masked_identifier="****1111",
        ).count() == 1

    def test_rejects_invalid_defaults_that_fail_model_validation(self):
        payment_method_type = PaymentMethodTypeFactory()

        with pytest.raises(ValidationError):
            get_or_create_payment_method(
                payment_method_type=payment_method_type,
                masked_identifier="****1234",
                defaults={
                    "status": PaymentMethod.Status.ACTIVE,
                    "is_active": False,
                },
            )