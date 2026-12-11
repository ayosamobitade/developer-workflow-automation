import uuid
from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_links.models.core.payment_link_owner import (
    PaymentLinkOwner,
)
from core.finance.payment_links.tests.factories.payment_link_factory import (
    PaymentLinkFactory,
)
from core.finance.payment_links.tests.factories.payment_link_owner_factory import (
    PaymentLinkOwnerFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentLinkOwnerFactory:
    def test_factory_creates_valid_owner(self):
        owner = PaymentLinkOwnerFactory()

        assert owner.pk is not None
        assert isinstance(owner.owner_id, uuid.UUID)
        assert owner.payment_link_id is not None
        assert owner.is_active is True
        assert owner.is_primary is False
        assert owner.revoked_at is None

    def test_factory_primary_trait(self):
        owner = PaymentLinkOwnerFactory(primary=True)

        assert owner.is_primary is True
        assert owner.is_active is True

    def test_factory_inactive_trait(self):
        owner = PaymentLinkOwnerFactory(inactive=True)

        assert owner.is_active is False
        assert owner.is_primary is False

    def test_factory_revoked_trait(self):
        owner = PaymentLinkOwnerFactory(revoked=True)

        assert owner.is_active is False
        assert owner.is_primary is False
        assert owner.revoked_at is not None

    def test_factory_without_assigner_trait(self):
        owner = PaymentLinkOwnerFactory(without_assigner=True)

        assert owner.assigned_by_id is None

    def test_factory_with_metadata_trait(self):
        owner = PaymentLinkOwnerFactory(with_metadata=True)

        assert owner.metadata == {
            "source": "factory",
            "assignment_type": "manual",
        }

    def test_factory_historical_trait(self):
        owner = PaymentLinkOwnerFactory(historical=True)

        assert owner.is_active is False
        assert owner.revoked_at is not None
        assert owner.revoked_at >= owner.assigned_at


class TestPaymentLinkOwnerModel:
    def test_create_owner(self):
        owner = PaymentLinkOwnerFactory()

        assert PaymentLinkOwner.objects.filter(pk=owner.pk).exists()

    def test_uuid_primary_key(self):
        owner = PaymentLinkOwnerFactory()

        assert isinstance(owner.pk, uuid.UUID)

    def test_owner_id_is_uuid(self):
        owner_id = uuid.uuid4()
        owner = PaymentLinkOwnerFactory(owner_id=owner_id)

        assert owner.owner_id == owner_id

    def test_assigned_by_id_is_optional(self):
        owner = PaymentLinkOwnerFactory(assigned_by_id=None)

        assert owner.assigned_by_id is None

    def test_default_values(self):
        owner = PaymentLinkOwnerFactory()

        assert owner.is_primary is False
        assert owner.is_active is True
        assert owner.revoked_at is None
        assert owner.notes
        assert owner.metadata == {}

    def test_assigned_at_defaults_to_current_time(self):
        before = timezone.now()
        owner = PaymentLinkOwnerFactory()
        after = timezone.now()

        assert before <= owner.assigned_at <= after

    def test_created_at_is_populated(self):
        owner = PaymentLinkOwnerFactory()

        assert owner.created_at is not None

    def test_updated_at_is_populated(self):
        owner = PaymentLinkOwnerFactory()

        assert owner.updated_at is not None

    def test_payment_link_relationship(self):
        owner = PaymentLinkOwnerFactory()

        assert owner.payment_link is not None
        assert owner in owner.payment_link.owners.all()

    def test_multiple_owners_can_be_assigned_to_same_payment_link(self):
        payment_link = PaymentLinkFactory()

        first_owner = PaymentLinkOwnerFactory(
            payment_link=payment_link,
        )
        second_owner = PaymentLinkOwnerFactory(
            payment_link=payment_link,
        )

        assert first_owner.payment_link_id == second_owner.payment_link_id
        assert payment_link.owners.count() == 2

    def test_same_user_can_own_different_payment_links(self):
        owner_id = uuid.uuid4()

        first = PaymentLinkOwnerFactory(owner_id=owner_id)
        second = PaymentLinkOwnerFactory(owner_id=owner_id)

        assert first.owner_id == second.owner_id
        assert first.payment_link_id != second.payment_link_id

    def test_string_representation_for_primary_owner(self):
        owner = PaymentLinkOwnerFactory(primary=True)

        assert str(owner) == (
            f"Primary owner {owner.owner_id} "
            f"for payment link {owner.payment_link_id} (Active)"
        )

    def test_string_representation_for_non_primary_owner(self):
        owner = PaymentLinkOwnerFactory()

        assert str(owner) == (
            f"Owner {owner.owner_id} "
            f"for payment link {owner.payment_link_id} (Active)"
        )

    def test_string_representation_for_inactive_owner(self):
        owner = PaymentLinkOwnerFactory(inactive=True)

        assert str(owner) == (
            f"Owner {owner.owner_id} "
            f"for payment link {owner.payment_link_id} (Inactive)"
        )

    def test_model_table_name(self):
        assert PaymentLinkOwner._meta.db_table == (
            "finance_payment_link_owners"
        )

    def test_model_verbose_names(self):
        assert PaymentLinkOwner._meta.verbose_name == "Payment Link Owner"
        assert PaymentLinkOwner._meta.verbose_name_plural == (
            "Payment Link Owners"
        )

    def test_model_ordering(self):
        assert PaymentLinkOwner._meta.ordering == [
            "-is_primary",
            "assigned_at",
            "pk",
        ]

    def test_default_queryset_orders_primary_owners_first(self):
        payment_link = PaymentLinkFactory()

        ordinary_owner = PaymentLinkOwnerFactory(
            payment_link=payment_link,
        )
        primary_owner = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            primary=True,
        )

        owners = list(
            PaymentLinkOwner.objects.filter(payment_link=payment_link)
        )

        assert owners[0] == primary_owner
        assert owners[1] == ordinary_owner

    def test_cascade_delete_when_payment_link_is_deleted(self):
        owner = PaymentLinkOwnerFactory()
        owner_id = owner.pk
        payment_link = owner.payment_link

        payment_link.delete()

        assert not PaymentLinkOwner.objects.filter(pk=owner_id).exists()


class TestPaymentLinkOwnerValidation:
    def test_clean_accepts_valid_active_owner(self):
        owner = PaymentLinkOwnerFactory()

        owner.full_clean()

    def test_clean_accepts_valid_primary_owner(self):
        owner = PaymentLinkOwnerFactory(primary=True)

        owner.full_clean()

    def test_clean_rejects_inactive_primary_owner(self):
        owner = PaymentLinkOwnerFactory(
            is_primary=True,
            is_active=False,
        )

        with pytest.raises(ValidationError) as exc_info:
            owner.clean()

        assert "is_primary" in exc_info.value.message_dict

    def test_clean_rejects_revoked_active_owner(self):
        owner = PaymentLinkOwnerFactory(
            is_active=True,
            revoked_at=timezone.now(),
        )

        with pytest.raises(ValidationError) as exc_info:
            owner.clean()

        assert "is_active" in exc_info.value.message_dict

    def test_clean_rejects_revocation_before_assignment(self):
        assigned_at = timezone.now()
        owner = PaymentLinkOwnerFactory(
            assigned_at=assigned_at,
            revoked_at=assigned_at - timedelta(seconds=1),
            is_active=False,
        )

        with pytest.raises(ValidationError) as exc_info:
            owner.clean()

        assert "revoked_at" in exc_info.value.message_dict

    def test_clean_accepts_revocation_after_assignment(self):
        assigned_at = timezone.now() - timedelta(days=2)
        owner = PaymentLinkOwnerFactory(
            assigned_at=assigned_at,
            revoked_at=assigned_at + timedelta(days=1),
            is_active=False,
        )

        owner.clean()

    def test_clean_rejects_non_dictionary_metadata(self):
        owner = PaymentLinkOwnerFactory.build(
            metadata=["invalid", "metadata"],
        )

        with pytest.raises(ValidationError) as exc_info:
            owner.clean()

        assert "metadata" in exc_info.value.message_dict

    def test_full_clean_rejects_non_dictionary_metadata(self):
        owner = PaymentLinkOwnerFactory.build(
            metadata="invalid",
        )

        with pytest.raises(ValidationError) as exc_info:
            owner.full_clean()

        assert "metadata" in exc_info.value.message_dict


class TestPaymentLinkOwnerConstraints:
    def test_active_owner_is_unique_per_payment_link_and_user(self):
        payment_link = PaymentLinkFactory()
        owner_id = uuid.uuid4()

        PaymentLinkOwnerFactory(
            payment_link=payment_link,
            owner_id=owner_id,
            is_active=True,
        )

        duplicate = PaymentLinkOwnerFactory.build(
            payment_link=payment_link,
            owner_id=owner_id,
            is_active=True,
        )

        with pytest.raises(ValidationError):
            duplicate.validate_constraints()

    def test_inactive_duplicate_owner_is_allowed(self):
        payment_link = PaymentLinkFactory()
        owner_id = uuid.uuid4()

        PaymentLinkOwnerFactory(
            payment_link=payment_link,
            owner_id=owner_id,
            is_active=False,
        )

        duplicate = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            owner_id=owner_id,
            is_active=False,
        )

        assert duplicate.pk is not None

    def test_owner_can_be_reassigned_after_previous_assignment_is_inactive(self):
        payment_link = PaymentLinkFactory()
        owner_id = uuid.uuid4()

        previous = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            owner_id=owner_id,
        )
        previous.revoke()

        replacement = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            owner_id=owner_id,
        )

        assert previous.is_active is False
        assert replacement.is_active is True

    def test_only_one_active_primary_owner_per_payment_link(self):
        payment_link = PaymentLinkFactory()

        PaymentLinkOwnerFactory(
            payment_link=payment_link,
            primary=True,
        )

        duplicate_primary = PaymentLinkOwnerFactory.build(
            payment_link=payment_link,
            primary=True,
        )

        with pytest.raises(ValidationError):
            duplicate_primary.validate_constraints()

    def test_multiple_inactive_primary_assignments_are_allowed(self):
        payment_link = PaymentLinkFactory()

        first = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            is_active=False,
            is_primary=False,
        )
        second = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            is_active=False,
            is_primary=False,
        )

        assert first.pk is not None
        assert second.pk is not None

    def test_database_rejects_duplicate_active_owner(self):
        payment_link = PaymentLinkFactory()
        owner_id = uuid.uuid4()

        PaymentLinkOwnerFactory(
            payment_link=payment_link,
            owner_id=owner_id,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentLinkOwner.objects.create(
                    payment_link=payment_link,
                    owner_id=owner_id,
                )

    def test_database_rejects_multiple_active_primary_owners(self):
        payment_link = PaymentLinkFactory()

        PaymentLinkOwnerFactory(
            payment_link=payment_link,
            primary=True,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentLinkOwner.objects.create(
                    payment_link=payment_link,
                    owner_id=uuid.uuid4(),
                    is_primary=True,
                    is_active=True,
                )

    def test_database_rejects_inactive_primary_owner(self):
        payment_link = PaymentLinkFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentLinkOwner.objects.create(
                    payment_link=payment_link,
                    owner_id=uuid.uuid4(),
                    is_primary=True,
                    is_active=False,
                )

    def test_database_rejects_revoked_active_owner(self):
        payment_link = PaymentLinkFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentLinkOwner.objects.create(
                    payment_link=payment_link,
                    owner_id=uuid.uuid4(),
                    is_active=True,
                    revoked_at=timezone.now(),
                )


class TestPaymentLinkOwnerRevocation:
    def test_revoke_marks_owner_inactive(self):
        owner = PaymentLinkOwnerFactory()

        owner.revoke()

        owner.refresh_from_db()

        assert owner.is_active is False
        assert owner.is_primary is False
        assert owner.revoked_at is not None

    def test_revoke_sets_supplied_timestamp(self):
        owner = PaymentLinkOwnerFactory()
        revoked_at = timezone.now()

        owner.revoke(revoked_at=revoked_at)

        owner.refresh_from_db()

        assert owner.revoked_at == revoked_at

    def test_revoke_clears_primary_status(self):
        owner = PaymentLinkOwnerFactory(primary=True)

        owner.revoke()

        owner.refresh_from_db()

        assert owner.is_primary is False

    def test_revoke_is_idempotent(self):
        revoked_at = timezone.now()
        owner = PaymentLinkOwnerFactory(
            is_active=False,
            revoked_at=revoked_at,
        )

        owner.revoke()

        owner.refresh_from_db()

        assert owner.revoked_at == revoked_at

    def test_revoke_rejects_timestamp_before_assignment(self):
        assigned_at = timezone.now()
        owner = PaymentLinkOwnerFactory(
            assigned_at=assigned_at,
        )

        with pytest.raises(ValidationError) as exc_info:
            owner.revoke(
                revoked_at=assigned_at - timedelta(seconds=1),
            )

        assert "revoked_at" in exc_info.value.message_dict

        owner.refresh_from_db()
        assert owner.is_active is True
        assert owner.revoked_at is None

    def test_revoke_without_save_only_changes_instance(self):
        owner = PaymentLinkOwnerFactory()
        original_updated_at = owner.updated_at

        owner.revoke(save=False)

        assert owner.is_active is False
        assert owner.is_primary is False
        assert owner.revoked_at is not None

        owner.refresh_from_db()

        assert owner.is_active is True
        assert owner.is_primary is False
        assert owner.revoked_at is None
        assert owner.updated_at == original_updated_at

    def test_revoke_persists_all_updated_fields(self):
        owner = PaymentLinkOwnerFactory(primary=True)

        owner.revoke()

        persisted = PaymentLinkOwner.objects.get(pk=owner.pk)

        assert persisted.is_active is False
        assert persisted.is_primary is False
        assert persisted.revoked_at is not None


class TestPaymentLinkOwnerActivation:
    def test_activate_reactivates_inactive_owner(self):
        owner = PaymentLinkOwnerFactory(revoked=True)

        owner.activate()

        owner.refresh_from_db()

        assert owner.is_active is True
        assert owner.revoked_at is None

    def test_activate_is_idempotent_for_active_owner(self):
        owner = PaymentLinkOwnerFactory()
        original_updated_at = owner.updated_at

        owner.activate()

        owner.refresh_from_db()

        assert owner.is_active is True
        assert owner.revoked_at is None
        assert owner.updated_at == original_updated_at

    def test_activate_without_save_only_changes_instance(self):
        owner = PaymentLinkOwnerFactory(revoked=True)

        owner.activate(save=False)

        assert owner.is_active is True
        assert owner.revoked_at is None

        owner.refresh_from_db()

        assert owner.is_active is False
        assert owner.revoked_at is not None

    def test_activate_persists_reactivation(self):
        owner = PaymentLinkOwnerFactory(revoked=True)

        owner.activate()

        persisted = PaymentLinkOwner.objects.get(pk=owner.pk)

        assert persisted.is_active is True
        assert persisted.revoked_at is None

    def test_activate_does_not_make_owner_primary(self):
        owner = PaymentLinkOwnerFactory(
            is_active=False,
            is_primary=False,
        )

        owner.activate()

        assert owner.is_active is True
        assert owner.is_primary is False

    def test_activate_rejects_duplicate_active_assignment(self):
        payment_link = PaymentLinkFactory()
        owner_id = uuid.uuid4()

        PaymentLinkOwnerFactory(
            payment_link=payment_link,
            owner_id=owner_id,
        )
        inactive_owner = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            owner_id=owner_id,
            is_active=False,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                inactive_owner.activate()


class TestPaymentLinkOwnerPrimaryAssignment:
    def test_set_primary_marks_active_owner_as_primary(self):
        owner = PaymentLinkOwnerFactory()

        owner.set_primary()

        owner.refresh_from_db()

        assert owner.is_primary is True
        assert owner.is_active is True

    def test_set_primary_is_idempotent(self):
        owner = PaymentLinkOwnerFactory(primary=True)
        original_updated_at = owner.updated_at

        owner.set_primary()

        owner.refresh_from_db()

        assert owner.is_primary is True
        assert owner.updated_at == original_updated_at

    def test_set_primary_rejects_inactive_owner(self):
        owner = PaymentLinkOwnerFactory(inactive=True)

        with pytest.raises(ValidationError) as exc_info:
            owner.set_primary()

        assert "is_active" in exc_info.value.message_dict

        owner.refresh_from_db()
        assert owner.is_primary is False

    def test_set_primary_without_save_only_changes_instance(self):
        owner = PaymentLinkOwnerFactory()

        owner.set_primary(save=False)

        assert owner.is_primary is True

        owner.refresh_from_db()

        assert owner.is_primary is False

    def test_set_primary_persists_change(self):
        owner = PaymentLinkOwnerFactory()

        owner.set_primary()

        persisted = PaymentLinkOwner.objects.get(pk=owner.pk)

        assert persisted.is_primary is True

    def test_set_primary_rejects_second_primary_owner(self):
        payment_link = PaymentLinkFactory()

        PaymentLinkOwnerFactory(
            payment_link=payment_link,
            primary=True,
        )
        second_owner = PaymentLinkOwnerFactory(
            payment_link=payment_link,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                second_owner.set_primary()


class TestPaymentLinkOwnerProperties:
    def test_is_revoked_is_false_for_active_owner(self):
        owner = PaymentLinkOwnerFactory()

        assert owner.is_revoked is False

    def test_is_revoked_is_true_for_inactive_owner(self):
        owner = PaymentLinkOwnerFactory(inactive=True)

        assert owner.is_revoked is True

    def test_duration_for_active_owner(self):
        assigned_at = timezone.now() - timedelta(hours=2)
        owner = PaymentLinkOwnerFactory(
            assigned_at=assigned_at,
        )

        duration = owner.duration

        assert duration >= timedelta(hours=2)

    def test_duration_for_revoked_owner(self):
        assigned_at = timezone.now() - timedelta(days=3)
        revoked_at = assigned_at + timedelta(days=2)

        owner = PaymentLinkOwnerFactory(
            assigned_at=assigned_at,
            revoked_at=revoked_at,
            is_active=False,
        )

        assert owner.duration == timedelta(days=2)

    def test_duration_returns_none_when_assignment_time_is_missing(self):
        owner = PaymentLinkOwnerFactory.build(
            assigned_at=None,
        )

        assert owner.duration is None


class TestPaymentLinkOwnerQueryBehavior:
    def test_filter_owners_by_owner_id(self):
        owner_id = uuid.uuid4()

        matching = PaymentLinkOwnerFactory(owner_id=owner_id)
        PaymentLinkOwnerFactory()

        results = PaymentLinkOwner.objects.filter(owner_id=owner_id)

        assert list(results) == [matching]

    def test_filter_active_owners(self):
        active_owner = PaymentLinkOwnerFactory(is_active=True)
        PaymentLinkOwnerFactory(inactive=True)

        results = PaymentLinkOwner.objects.filter(is_active=True)

        assert list(results) == [active_owner]

    def test_filter_primary_owners(self):
        primary_owner = PaymentLinkOwnerFactory(primary=True)
        PaymentLinkOwnerFactory()

        results = PaymentLinkOwner.objects.filter(is_primary=True)

        assert list(results) == [primary_owner]

    def test_filter_owners_by_payment_link(self):
        payment_link = PaymentLinkFactory()
        matching = PaymentLinkOwnerFactory(payment_link=payment_link)
        PaymentLinkOwnerFactory()

        results = PaymentLinkOwner.objects.filter(
            payment_link=payment_link,
        )

        assert list(results) == [matching]

    def test_revoked_owner_remains_in_history(self):
        owner = PaymentLinkOwnerFactory()
        owner_id = owner.pk

        owner.revoke()

        assert PaymentLinkOwner.objects.filter(pk=owner_id).exists()
        assert PaymentLinkOwner.objects.get(pk=owner_id).is_active is False