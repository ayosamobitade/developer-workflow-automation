from __future__ import annotations

from datetime import timedelta
from uuid import uuid4

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.utils import timezone

from core.finance.payment_links.services.core import payment_link_owner_service as service
from core.finance.payment_links.tests.factories.payment_link_factory import (
    PaymentLinkFactory,
)
from core.finance.payment_links.tests.factories.payment_link_owner_factory import (
    PaymentLinkOwnerFactory,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def payment_link():
    return PaymentLinkFactory()


@pytest.fixture
def owner_assignment(payment_link):
    return PaymentLinkOwnerFactory(payment_link=payment_link)


class TestAssignPaymentLinkOwner:
    def test_creates_active_owner_assignment(self, payment_link):
        owner_id = uuid4()
        assigned_by_id = uuid4()
        assigned_at = timezone.now() - timedelta(hours=1)
        metadata = {"source": "admin", "department": "finance"}

        assignment = service.assign_payment_link_owner(
            payment_link_id=payment_link.pk,
            owner_id=owner_id,
            assigned_by_id=assigned_by_id,
            assigned_at=assigned_at,
            notes="Primary finance contact",
            metadata=metadata,
        )

        assert assignment.pk is not None
        assert assignment.payment_link_id == payment_link.pk
        assert assignment.owner_id == owner_id
        assert assignment.assigned_by_id == assigned_by_id
        assert assignment.is_active is True
        assert assignment.is_primary is False
        assert assignment.assigned_at == assigned_at
        assert assignment.revoked_at is None
        assert assignment.notes == "Primary finance contact"
        assert assignment.metadata == metadata

    def test_creates_primary_owner_assignment(self, payment_link):
        assignment = service.assign_payment_link_owner(
            payment_link_id=payment_link.pk,
            owner_id=uuid4(),
            is_primary=True,
        )

        assert assignment.is_active is True
        assert assignment.is_primary is True

    def test_uses_default_values_when_optional_values_are_omitted(
        self,
        payment_link,
    ):
        before = timezone.now()

        assignment = service.assign_payment_link_owner(
            payment_link_id=payment_link.pk,
            owner_id=uuid4(),
        )

        after = timezone.now()

        assert assignment.assigned_by_id is None
        assert assignment.notes == ""
        assert assignment.metadata == {}
        assert before <= assignment.assigned_at <= after

    def test_accepts_string_uuid_identifiers(self, payment_link):
        owner_id = uuid4()

        assignment = service.assign_payment_link_owner(
            payment_link_id=str(payment_link.pk),
            owner_id=str(owner_id),
        )

        assert assignment.payment_link_id == payment_link.pk
        assert assignment.owner_id == owner_id

    def test_rejects_missing_payment_link(self):
        with pytest.raises(ValidationError) as exc_info:
            service.assign_payment_link_owner(
                payment_link_id=uuid4(),
                owner_id=uuid4(),
            )

        assert "payment_link_id" in exc_info.value.message_dict

    def test_rejects_missing_owner_id(self, payment_link):
        with pytest.raises(ValidationError) as exc_info:
            service.assign_payment_link_owner(
                payment_link_id=payment_link.pk,
                owner_id=None,
            )

        assert "owner_id" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "metadata",
        [
            [],
            "invalid",
            123,
            True,
        ],
    )
    def test_rejects_non_dictionary_metadata(self, payment_link, metadata):
        with pytest.raises(ValidationError) as exc_info:
            service.assign_payment_link_owner(
                payment_link_id=payment_link.pk,
                owner_id=uuid4(),
                metadata=metadata,
            )

        assert "metadata" in exc_info.value.message_dict

    def test_rejects_duplicate_active_owner(self, payment_link):
        owner_id = uuid4()
        PaymentLinkOwnerFactory(
            payment_link=payment_link,
            owner_id=owner_id,
        )

        with pytest.raises(ValidationError) as exc_info:
            service.assign_payment_link_owner(
                payment_link_id=payment_link.pk,
                owner_id=owner_id,
            )

        assert "owner_id" in exc_info.value.message_dict

    def test_allows_new_assignment_after_previous_assignment_is_revoked(
        self,
        payment_link,
    ):
        owner_id = uuid4()
        previous_assignment = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            owner_id=owner_id,
            revoked=True,
        )

        assignment = service.assign_payment_link_owner(
            payment_link_id=payment_link.pk,
            owner_id=owner_id,
        )

        assert assignment.pk != previous_assignment.pk
        assert assignment.owner_id == owner_id
        assert assignment.is_active is True
        assert previous_assignment.__class__.objects.get(
            pk=previous_assignment.pk
        ).is_active is False

    def test_demotes_existing_primary_owner_when_assigning_new_primary(
        self,
        payment_link,
    ):
        previous_primary = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            is_primary=True,
        )

        new_primary = service.assign_payment_link_owner(
            payment_link_id=payment_link.pk,
            owner_id=uuid4(),
            is_primary=True,
        )

        previous_primary.refresh_from_db()

        assert previous_primary.is_active is True
        assert previous_primary.is_primary is False
        assert new_primary.is_active is True
        assert new_primary.is_primary is True

    def test_does_not_demote_existing_primary_when_assigning_non_primary(
        self,
        payment_link,
    ):
        previous_primary = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            is_primary=True,
        )

        new_assignment = service.assign_payment_link_owner(
            payment_link_id=payment_link.pk,
            owner_id=uuid4(),
            is_primary=False,
        )

        previous_primary.refresh_from_db()

        assert previous_primary.is_primary is True
        assert new_assignment.is_primary is False

    def test_rejects_assignment_with_timestamp_validation_failure(
        self,
        payment_link,
        monkeypatch,
    ):
        invalid_time = timezone.now()

        monkeypatch.setattr(
            service,
            "_validate_assignment_time",
            lambda assigned_at, revoked_at=None: (_ for _ in ()).throw(
                ValidationError({"assigned_at": "Invalid assignment time."})
            ),
        )

        with pytest.raises(ValidationError) as exc_info:
            service.assign_payment_link_owner(
                payment_link_id=payment_link.pk,
                owner_id=uuid4(),
                assigned_at=invalid_time,
            )

        assert "assigned_at" in exc_info.value.message_dict

    def test_converts_integrity_error_to_validation_error(
        self,
        payment_link,
        monkeypatch,
    ):
        def raise_integrity_error(*args, **kwargs):
            raise IntegrityError("Simulated ownership constraint failure.")

        monkeypatch.setattr(
            service,
            "_save_assignment",
            raise_integrity_error,
        )

        with pytest.raises(ValidationError) as exc_info:
            service.assign_payment_link_owner(
                payment_link_id=payment_link.pk,
                owner_id=uuid4(),
            )

        assert "owner_id" in exc_info.value.message_dict

    def test_rolls_back_primary_demotion_when_new_assignment_fails(
        self,
        payment_link,
        monkeypatch,
    ):
        previous_primary = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            is_primary=True,
        )

        def raise_integrity_error(*args, **kwargs):
            raise IntegrityError("Simulated ownership constraint failure.")

        monkeypatch.setattr(
            service,
            "_save_assignment",
            raise_integrity_error,
        )

        with pytest.raises(ValidationError):
            service.assign_payment_link_owner(
                payment_link_id=payment_link.pk,
                owner_id=uuid4(),
                is_primary=True,
            )

        previous_primary.refresh_from_db()

        assert previous_primary.is_active is True
        assert previous_primary.is_primary is True


class TestRevokePaymentLinkOwner:
    def test_revokes_active_assignment(self, owner_assignment):
        revoked_at = timezone.now() + timedelta(minutes=1)

        result = service.revoke_payment_link_owner(
            owner_assignment.pk,
            revoked_at=revoked_at,
        )

        assert result.pk == owner_assignment.pk
        assert result.is_active is False
        assert result.is_primary is False
        assert result.revoked_at == revoked_at

        owner_assignment.refresh_from_db()
        assert owner_assignment.is_active is False
        assert owner_assignment.revoked_at == revoked_at

    def test_uses_current_time_when_revocation_time_is_omitted(
        self,
        owner_assignment,
    ):
        before = timezone.now()

        result = service.revoke_payment_link_owner(owner_assignment.pk)

        after = timezone.now()

        assert result.is_active is False
        assert before <= result.revoked_at <= after

    def test_revocation_is_idempotent(self, payment_link):
        original_revoked_at = timezone.now() - timedelta(days=2)
        assignment = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            revoked=True,
            revoked_at=original_revoked_at,
        )

        result = service.revoke_payment_link_owner(
            assignment.pk,
            revoked_at=timezone.now(),
        )

        assert result.pk == assignment.pk
        assert result.is_active is False
        assert result.revoked_at == original_revoked_at

    def test_rejects_revocation_before_assignment(self, payment_link):
        assigned_at = timezone.now()
        assignment = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            assigned_at=assigned_at,
        )

        with pytest.raises(ValidationError) as exc_info:
            service.revoke_payment_link_owner(
                assignment.pk,
                revoked_at=assigned_at - timedelta(seconds=1),
            )

        assert "revoked_at" in exc_info.value.message_dict

        assignment.refresh_from_db()
        assert assignment.is_active is True
        assert assignment.revoked_at is None

    def test_rejects_nonexistent_assignment(self):
        with pytest.raises(ValidationError) as exc_info:
            service.revoke_payment_link_owner(uuid4())

        assert "owner_assignment_id" in exc_info.value.message_dict

    def test_rejects_assignment_with_missing_parent_payment_link(
        self,
        owner_assignment,
    ):
        owner_assignment.payment_link.delete()

        with pytest.raises(ValidationError) as exc_info:
            service.revoke_payment_link_owner(owner_assignment.pk)

        assert "owner_assignment_id" in exc_info.value.message_dict


class TestActivatePaymentLinkOwner:
    def test_reactivates_revoked_assignment(self, payment_link):
        assignment = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            revoked=True,
        )

        result = service.activate_payment_link_owner(assignment.pk)

        assert result.pk == assignment.pk
        assert result.is_active is True
        assert result.revoked_at is None

        assignment.refresh_from_db()
        assert assignment.is_active is True
        assert assignment.revoked_at is None

    def test_activation_is_idempotent_for_active_assignment(
        self,
        owner_assignment,
    ):
        original_updated_at = owner_assignment.updated_at

        result = service.activate_payment_link_owner(owner_assignment.pk)

        assert result.pk == owner_assignment.pk
        assert result.is_active is True

        owner_assignment.refresh_from_db()
        assert owner_assignment.updated_at == original_updated_at

    def test_rejects_activation_when_another_active_assignment_exists(
        self,
        payment_link,
    ):
        owner_id = uuid4()
        active_assignment = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            owner_id=owner_id,
        )
        revoked_assignment = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            owner_id=owner_id,
            revoked=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            service.activate_payment_link_owner(revoked_assignment.pk)

        assert "owner_id" in exc_info.value.message_dict

        revoked_assignment.refresh_from_db()
        active_assignment.refresh_from_db()

        assert revoked_assignment.is_active is False
        assert revoked_assignment.revoked_at is not None
        assert active_assignment.is_active is True

    def test_allows_activation_when_no_duplicate_active_assignment_exists(
        self,
        payment_link,
    ):
        owner_id = uuid4()
        revoked_assignment = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            owner_id=owner_id,
            revoked=True,
        )

        result = service.activate_payment_link_owner(
            revoked_assignment.pk
        )

        assert result.owner_id == owner_id
        assert result.is_active is True
        assert result.revoked_at is None

    def test_rejects_nonexistent_assignment(self):
        with pytest.raises(ValidationError) as exc_info:
            service.activate_payment_link_owner(uuid4())

        assert "owner_assignment_id" in exc_info.value.message_dict

    def test_rejects_assignment_with_missing_parent_payment_link(
        self,
        owner_assignment,
    ):
        owner_assignment.payment_link.delete()

        with pytest.raises(ValidationError) as exc_info:
            service.activate_payment_link_owner(owner_assignment.pk)

        assert "owner_assignment_id" in exc_info.value.message_dict

    def test_converts_integrity_error_to_validation_error(
        self,
        payment_link,
        monkeypatch,
    ):
        assignment = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            revoked=True,
        )

        def raise_integrity_error(*args, **kwargs):
            raise IntegrityError("Simulated ownership constraint failure.")

        monkeypatch.setattr(
            service,
            "_save_assignment",
            raise_integrity_error,
        )

        with pytest.raises(ValidationError) as exc_info:
            service.activate_payment_link_owner(assignment.pk)

        assert "owner_id" in exc_info.value.message_dict

        assignment.refresh_from_db()
        assert assignment.is_active is False


class TestSetPaymentLinkPrimaryOwner:
    def test_sets_active_assignment_as_primary(self, payment_link):
        assignment = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            is_primary=False,
        )

        result = service.set_payment_link_primary_owner(assignment.pk)

        assert result.pk == assignment.pk
        assert result.is_active is True
        assert result.is_primary is True

        assignment.refresh_from_db()
        assert assignment.is_primary is True

    def test_demotes_previous_primary_owner(self, payment_link):
        previous_primary = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            is_primary=True,
        )
        new_assignment = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            is_primary=False,
        )

        result = service.set_payment_link_primary_owner(
            new_assignment.pk
        )

        previous_primary.refresh_from_db()

        assert result.is_primary is True
        assert previous_primary.is_active is True
        assert previous_primary.is_primary is False

    def test_is_idempotent_for_existing_primary_assignment(
        self,
        payment_link,
    ):
        assignment = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            is_primary=True,
        )
        original_updated_at = assignment.updated_at

        result = service.set_payment_link_primary_owner(assignment.pk)

        assert result.pk == assignment.pk
        assert result.is_primary is True

        assignment.refresh_from_db()
        assert assignment.updated_at == original_updated_at

    def test_rejects_inactive_assignment(self, payment_link):
        assignment = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            revoked=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            service.set_payment_link_primary_owner(assignment.pk)

        assert "is_active" in exc_info.value.message_dict

    def test_rejects_nonexistent_assignment(self):
        with pytest.raises(ValidationError) as exc_info:
            service.set_payment_link_primary_owner(uuid4())

        assert "owner_assignment_id" in exc_info.value.message_dict

    def test_rejects_assignment_with_missing_parent_payment_link(
        self,
        owner_assignment,
    ):
        owner_assignment.payment_link.delete()

        with pytest.raises(ValidationError) as exc_info:
            service.set_payment_link_primary_owner(owner_assignment.pk)

        assert "owner_assignment_id" in exc_info.value.message_dict

    def test_converts_integrity_error_to_validation_error(
        self,
        payment_link,
        monkeypatch,
    ):
        assignment = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            is_primary=False,
        )

        def raise_integrity_error(*args, **kwargs):
            raise IntegrityError("Simulated primary-owner constraint failure.")

        monkeypatch.setattr(
            service,
            "_save_assignment",
            raise_integrity_error,
        )

        with pytest.raises(ValidationError) as exc_info:
            service.set_payment_link_primary_owner(assignment.pk)

        assert "is_primary" in exc_info.value.message_dict

        assignment.refresh_from_db()
        assert assignment.is_primary is False

    def test_rolls_back_previous_primary_demotion_when_handoff_fails(
        self,
        payment_link,
        monkeypatch,
    ):
        previous_primary = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            is_primary=True,
        )
        new_assignment = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            is_primary=False,
        )

        def raise_integrity_error(*args, **kwargs):
            raise IntegrityError("Simulated primary-owner constraint failure.")

        monkeypatch.setattr(
            service,
            "_save_assignment",
            raise_integrity_error,
        )

        with pytest.raises(ValidationError):
            service.set_payment_link_primary_owner(new_assignment.pk)

        previous_primary.refresh_from_db()
        new_assignment.refresh_from_db()

        assert previous_primary.is_primary is True
        assert new_assignment.is_primary is False


class TestRemovePaymentLinkOwner:
    def test_permanently_deletes_assignment(self, owner_assignment):
        assignment_id = owner_assignment.pk

        result = service.remove_payment_link_owner(assignment_id)

        assert result is None
        assert not owner_assignment.__class__.objects.filter(
            pk=assignment_id
        ).exists()

    def test_rejects_nonexistent_assignment(self):
        with pytest.raises(ValidationError) as exc_info:
            service.remove_payment_link_owner(uuid4())

        assert "owner_assignment_id" in exc_info.value.message_dict

    def test_rejects_assignment_with_missing_parent_payment_link(
        self,
        owner_assignment,
    ):
        owner_assignment.payment_link.delete()

        with pytest.raises(ValidationError) as exc_info:
            service.remove_payment_link_owner(owner_assignment.pk)

        assert "owner_assignment_id" in exc_info.value.message_dict


class TestUpdatePaymentLinkOwnerNotes:
    def test_updates_notes(self, owner_assignment):
        result = service.update_payment_link_owner_notes(
            owner_assignment.pk,
            notes="Updated internal ownership notes.",
        )

        assert result.notes == "Updated internal ownership notes."

        owner_assignment.refresh_from_db()
        assert owner_assignment.notes == "Updated internal ownership notes."

    def test_allows_empty_notes(self, owner_assignment):
        owner_assignment.notes = "Existing notes"
        owner_assignment.save(update_fields=["notes"])

        result = service.update_payment_link_owner_notes(
            owner_assignment.pk,
            notes="",
        )

        assert result.notes == ""

    @pytest.mark.parametrize(
        "notes",
        [
            None,
            123,
            [],
            {},
            True,
        ],
    )
    def test_rejects_non_string_notes(self, owner_assignment, notes):
        with pytest.raises(ValidationError) as exc_info:
            service.update_payment_link_owner_notes(
                owner_assignment.pk,
                notes=notes,
            )

        assert "notes" in exc_info.value.message_dict

        owner_assignment.refresh_from_db()
        assert owner_assignment.notes == ""

    def test_rejects_nonexistent_assignment(self):
        with pytest.raises(ValidationError) as exc_info:
            service.update_payment_link_owner_notes(
                uuid4(),
                notes="Updated notes",
            )

        assert "owner_assignment_id" in exc_info.value.message_dict


class TestUpdatePaymentLinkOwnerMetadata:
    def test_replaces_metadata(self, owner_assignment):
        owner_assignment.metadata = {
            "source": "legacy",
            "reviewed": False,
        }
        owner_assignment.save(update_fields=["metadata"])

        new_metadata = {
            "source": "admin",
            "reviewed": True,
            "reference": "FIN-001",
        }

        result = service.update_payment_link_owner_metadata(
            owner_assignment.pk,
            metadata=new_metadata,
        )

        assert result.metadata == new_metadata

        owner_assignment.refresh_from_db()
        assert owner_assignment.metadata == new_metadata

    def test_replaces_existing_metadata_instead_of_merging(
        self,
        owner_assignment,
    ):
        owner_assignment.metadata = {"old_key": "old_value"}
        owner_assignment.save(update_fields=["metadata"])

        result = service.update_payment_link_owner_metadata(
            owner_assignment.pk,
            metadata={"new_key": "new_value"},
        )

        assert result.metadata == {"new_key": "new_value"}
        assert "old_key" not in result.metadata

    def test_accepts_empty_dictionary(self, owner_assignment):
        result = service.update_payment_link_owner_metadata(
            owner_assignment.pk,
            metadata={},
        )

        assert result.metadata == {}

    @pytest.mark.parametrize(
        "metadata",
        [
            None,
            [],
            "invalid",
            123,
            True,
        ],
    )
    def test_rejects_non_dictionary_metadata(
        self,
        owner_assignment,
        metadata,
    ):
        with pytest.raises(ValidationError) as exc_info:
            service.update_payment_link_owner_metadata(
                owner_assignment.pk,
                metadata=metadata,
            )

        assert "metadata" in exc_info.value.message_dict

    def test_rejects_nonexistent_assignment(self):
        with pytest.raises(ValidationError) as exc_info:
            service.update_payment_link_owner_metadata(
                uuid4(),
                metadata={"key": "value"},
            )

        assert "owner_assignment_id" in exc_info.value.message_dict


class TestPaymentLinkOwnerRetrievalServices:
    def test_get_payment_link_owner_service_returns_assignment(
        self,
        owner_assignment,
    ):
        result = service.get_payment_link_owner_service(
            owner_assignment.pk
        )

        assert result.pk == owner_assignment.pk

    def test_get_payment_link_owner_service_returns_none_for_unknown_id(self):
        assert service.get_payment_link_owner_service(uuid4()) is None

    def test_get_payment_link_owners_service_applies_filters(
        self,
        payment_link,
    ):
        owner_id = uuid4()
        expected = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            owner_id=owner_id,
        )
        PaymentLinkOwnerFactory(
            payment_link=payment_link,
            owner_id=uuid4(),
        )

        result = service.get_payment_link_owners_service(
            payment_link_id=payment_link.pk,
            owner_id=owner_id,
        )

        assert list(result) == [expected]

    def test_get_active_payment_link_owners_service(
        self,
        payment_link,
    ):
        active = PaymentLinkOwnerFactory(payment_link=payment_link)
        PaymentLinkOwnerFactory(
            payment_link=payment_link,
            revoked=True,
        )

        result = service.get_active_payment_link_owners_service(
            payment_link.pk
        )

        assert list(result) == [active]

    def test_get_inactive_payment_link_owners_service(
        self,
        payment_link,
    ):
        inactive = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            revoked=True,
        )
        PaymentLinkOwnerFactory(payment_link=payment_link)

        result = service.get_inactive_payment_link_owners_service(
            payment_link.pk
        )

        assert list(result) == [inactive]

    def test_get_primary_payment_link_owner_service_returns_primary(
        self,
        payment_link,
    ):
        primary = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            is_primary=True,
        )
        PaymentLinkOwnerFactory(payment_link=payment_link)

        result = service.get_primary_payment_link_owner_service(
            payment_link.pk
        )

        assert result.pk == primary.pk

    def test_get_primary_payment_link_owner_service_returns_none_without_primary(
        self,
        payment_link,
    ):
        PaymentLinkOwnerFactory(payment_link=payment_link)

        result = service.get_primary_payment_link_owner_service(
            payment_link.pk
        )

        assert result is None

    def test_get_payment_link_owner_for_user_service(
        self,
        payment_link,
    ):
        owner_id = uuid4()
        expected = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            owner_id=owner_id,
        )

        result = service.get_payment_link_owner_for_user_service(
            payment_link_id=payment_link.pk,
            owner_id=owner_id,
        )

        assert result.pk == expected.pk

    def test_get_payment_link_owner_for_user_service_filters_by_active_status(
        self,
        payment_link,
    ):
        owner_id = uuid4()
        inactive = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            owner_id=owner_id,
            revoked=True,
        )

        result = service.get_payment_link_owner_for_user_service(
            payment_link_id=payment_link.pk,
            owner_id=owner_id,
            is_active=False,
        )

        assert result.pk == inactive.pk

    def test_get_payment_link_owners_for_user_service(
        self,
        payment_link,
    ):
        owner_id = uuid4()
        expected = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            owner_id=owner_id,
        )
        PaymentLinkOwnerFactory(
            payment_link=PaymentLinkFactory(),
            owner_id=owner_id,
        )
        PaymentLinkOwnerFactory(
            payment_link=payment_link,
            owner_id=uuid4(),
        )

        result = service.get_payment_link_owners_for_user_service(
            owner_id,
            is_active=True,
        )

        assert set(result) == {
            expected,
            PaymentLinkOwnerFactory(
                payment_link=PaymentLinkFactory(),
                owner_id=owner_id,
            ),
        } - set()

    def test_get_payment_link_owners_for_user_service_filters_primary(
        self,
        payment_link,
    ):
        owner_id = uuid4()
        primary = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            owner_id=owner_id,
            is_primary=True,
        )
        PaymentLinkOwnerFactory(
            payment_link=PaymentLinkFactory(),
            owner_id=owner_id,
            is_primary=False,
        )

        result = service.get_payment_link_owners_for_user_service(
            owner_id,
            is_primary=True,
        )

        assert list(result) == [primary]

    def test_get_payment_link_owners_assigned_by_service(
        self,
        payment_link,
    ):
        assigned_by_id = uuid4()
        expected = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            assigned_by_id=assigned_by_id,
        )
        PaymentLinkOwnerFactory(
            payment_link=payment_link,
            assigned_by_id=uuid4(),
        )

        result = service.get_payment_link_owners_assigned_by_service(
            assigned_by_id,
            is_active=True,
        )

        assert list(result) == [expected]

    def test_get_payment_link_owner_history_service_includes_all_assignments(
        self,
        payment_link,
    ):
        active = PaymentLinkOwnerFactory(payment_link=payment_link)
        inactive = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            revoked=True,
        )

        result = service.get_payment_link_owner_history_service(
            payment_link.pk
        )

        assert set(result) == {active, inactive}

    def test_get_payment_link_primary_owner_history_service(
        self,
        payment_link,
    ):
        primary = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            is_primary=True,
        )
        PaymentLinkOwnerFactory(payment_link=payment_link)

        result = service.get_payment_link_primary_owner_history_service(
            payment_link.pk
        )

        assert list(result) == [primary]

    def test_get_recent_payment_link_owner_assignments_service(
        self,
        payment_link,
    ):
        older = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            assigned_at=timezone.now() - timedelta(days=2),
        )
        newer = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            assigned_at=timezone.now() - timedelta(days=1),
        )

        result = service.get_recent_payment_link_owner_assignments_service(
            limit=2,
            payment_link_id=payment_link.pk,
        )

        assert list(result) == [newer, older]

    def test_get_recent_payment_link_owner_assignments_service_filters_owner(
        self,
        payment_link,
    ):
        owner_id = uuid4()
        expected = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            owner_id=owner_id,
        )
        PaymentLinkOwnerFactory(
            payment_link=payment_link,
            owner_id=uuid4(),
        )

        result = service.get_recent_payment_link_owner_assignments_service(
            owner_id=owner_id,
        )

        assert list(result) == [expected]

    def test_get_payment_link_owner_queryset_service_uses_default_options(
        self,
        owner_assignment,
    ):
        queryset = service.get_payment_link_owner_queryset_service()

        assert queryset.model is owner_assignment.__class__
        assert queryset.query.select_related is not False

    def test_get_payment_link_owner_queryset_service_accepts_loading_options(
        self,
        owner_assignment,
    ):
        queryset = service.get_payment_link_owner_queryset_service(
            select_related=False,
            prefetch_related=True,
        )

        assert queryset.model is owner_assignment.__class__
        assert queryset.query.select_related is False


class TestPaymentLinkOwnerExistenceAndCounts:
    def test_payment_link_owner_exists_service_returns_true(
        self,
        owner_assignment,
    ):
        assert service.payment_link_owner_exists_service(
            payment_link_id=owner_assignment.payment_link_id,
            owner_id=owner_assignment.owner_id,
        ) is True

    def test_payment_link_owner_exists_service_returns_false_for_unknown_owner(
        self,
        payment_link,
    ):
        assert service.payment_link_owner_exists_service(
            payment_link_id=payment_link.pk,
            owner_id=uuid4(),
        ) is False

    def test_payment_link_owner_exists_service_filters_active_status(
        self,
        payment_link,
    ):
        assignment = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            revoked=True,
        )

        assert service.payment_link_owner_exists_service(
            payment_link_id=payment_link.pk,
            owner_id=assignment.owner_id,
            is_active=False,
        ) is True

        assert service.payment_link_owner_exists_service(
            payment_link_id=payment_link.pk,
            owner_id=assignment.owner_id,
            is_active=True,
        ) is False

    def test_has_active_payment_link_owner_service_returns_true(
        self,
        owner_assignment,
    ):
        assert service.has_active_payment_link_owner_service(
            payment_link_id=owner_assignment.payment_link_id,
            owner_id=owner_assignment.owner_id,
        ) is True

    def test_has_active_payment_link_owner_service_returns_false_for_revoked_owner(
        self,
        payment_link,
    ):
        assignment = PaymentLinkOwnerFactory(
            payment_link=payment_link,
            revoked=True,
        )

        assert service.has_active_payment_link_owner_service(
            payment_link_id=payment_link.pk,
            owner_id=assignment.owner_id,
        ) is False

    def test_has_primary_payment_link_owner_service_returns_true(
        self,
        payment_link,
    ):
        PaymentLinkOwnerFactory(
            payment_link=payment_link,
            is_primary=True,
        )

        assert service.has_primary_payment_link_owner_service(
            payment_link.pk
        ) is True

    def test_has_primary_payment_link_owner_service_returns_false_without_primary(
        self,
        payment_link,
    ):
        PaymentLinkOwnerFactory(payment_link=payment_link)

        assert service.has_primary_payment_link_owner_service(
            payment_link.pk
        ) is False

    def test_count_payment_link_owners_service_counts_all_assignments(
        self,
        payment_link,
    ):
        PaymentLinkOwnerFactory(payment_link=payment_link)
        PaymentLinkOwnerFactory(payment_link=payment_link)
        PaymentLinkOwnerFactory(
            payment_link=payment_link,
            revoked=True,
        )

        assert service.count_payment_link_owners_service(
            payment_link_id=payment_link.pk,
        ) == 3

    def test_count_payment_link_owners_service_filters_active_status(
        self,
        payment_link,
    ):
        PaymentLinkOwnerFactory(payment_link=payment_link)
        PaymentLinkOwnerFactory(
            payment_link=payment_link,
            revoked=True,
        )

        assert service.count_payment_link_owners_service(
            payment_link_id=payment_link.pk,
            is_active=True,
        ) == 1

        assert service.count_payment_link_owners_service(
            payment_link_id=payment_link.pk,
            is_active=False,
        ) == 1

    def test_count_payment_link_owners_service_filters_primary_status(
        self,
        payment_link,
    ):
        PaymentLinkOwnerFactory(
            payment_link=payment_link,
            is_primary=True,
        )
        PaymentLinkOwnerFactory(
            payment_link=payment_link,
            is_primary=False,
        )

        assert service.count_payment_link_owners_service(
            payment_link_id=payment_link.pk,
            is_primary=True,
        ) == 1

        assert service.count_payment_link_owners_service(
            payment_link_id=payment_link.pk,
            is_primary=False,
        ) == 1

    def test_count_active_payment_links_for_owner_service_counts_distinct_links(
        self,
    ):
        owner_id = uuid4()
        first_link = PaymentLinkFactory()
        second_link = PaymentLinkFactory()

        PaymentLinkOwnerFactory(
            payment_link=first_link,
            owner_id=owner_id,
        )
        PaymentLinkOwnerFactory(
            payment_link=second_link,
            owner_id=owner_id,
        )
        PaymentLinkOwnerFactory(
            payment_link=PaymentLinkFactory(),
            owner_id=owner_id,
            revoked=True,
        )

        assert service.count_active_payment_links_for_owner_service(
            owner_id
        ) == 2