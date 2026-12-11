import uuid
from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_links.models.checkout.payment_link_checkout_session import (
    PaymentLinkCheckoutSession,
)
from core.finance.payment_links.tests.factories.payment_link_checkout_session_factory import (
    PaymentLinkCheckoutSessionFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentLinkCheckoutSessionFactory:
    def test_factory_creates_valid_guest_session(self):
        session = PaymentLinkCheckoutSessionFactory()

        assert session.pk is not None
        assert session.checkout_id is not None
        assert session.organization_id == session.checkout.organization_id
        assert session.context_id == session.checkout.context_id
        assert session.customer_type == PaymentLinkCheckoutSession.CustomerType.GUEST
        assert session.customer_id is None
        assert session.status == PaymentLinkCheckoutSession.Status.CREATED
        assert session.session_key
        assert session.expires_at > session.created_at

    def test_factory_creates_registered_customer_session(self):
        session = PaymentLinkCheckoutSessionFactory(registered_customer=True)

        assert session.customer_type == PaymentLinkCheckoutSession.CustomerType.REGISTERED
        assert session.customer_id is not None

    def test_factory_creates_completed_session(self):
        session = PaymentLinkCheckoutSessionFactory(completed=True)

        assert session.status == PaymentLinkCheckoutSession.Status.COMPLETED
        assert session.completed_at is not None
        assert session.current_step == PaymentLinkCheckoutSession.Step.COMPLETED

    def test_factory_creates_cancelled_session(self):
        session = PaymentLinkCheckoutSessionFactory(cancelled=True)

        assert session.status == PaymentLinkCheckoutSession.Status.CANCELLED
        assert session.cancelled_at is not None

    def test_factory_creates_expired_session(self):
        session = PaymentLinkCheckoutSessionFactory(expired=True)

        assert session.status == PaymentLinkCheckoutSession.Status.EXPIRED
        assert session.expires_at <= timezone.now()


class TestPaymentLinkCheckoutSessionFields:
    def test_uses_uuid_primary_key(self):
        session = PaymentLinkCheckoutSessionFactory()

        assert isinstance(session.pk, uuid.UUID)

    def test_session_key_is_unique(self):
        first = PaymentLinkCheckoutSessionFactory()
        second = PaymentLinkCheckoutSessionFactory()

        assert first.session_key != second.session_key

    def test_default_json_fields_are_independent(self):
        first = PaymentLinkCheckoutSessionFactory()
        second = PaymentLinkCheckoutSessionFactory()

        first.metadata["source"] = "test"

        assert second.metadata == {}

    def test_tenant_scope_is_copied_from_checkout_on_save(self):
        session = PaymentLinkCheckoutSessionFactory.build()
        session.organization_id = uuid.uuid4()
        session.context_id = uuid.uuid4()

        session.save()

        assert session.organization_id == session.checkout.organization_id
        assert session.context_id == session.checkout.context_id

    def test_default_values(self):
        session = PaymentLinkCheckoutSessionFactory()

        assert session.status == PaymentLinkCheckoutSession.Status.CREATED
        assert session.customer_type == PaymentLinkCheckoutSession.CustomerType.GUEST
        assert session.current_step == PaymentLinkCheckoutSession.Step.CUSTOMER_INFORMATION
        assert session.customer_information == {}
        assert session.billing_address == {}
        assert session.shipping_address == {}
        assert session.form_data == {}
        assert session.acceptance_records == {}
        assert session.metadata == {}
        assert session.currency == "NGN"

    def test_string_representation(self):
        session = PaymentLinkCheckoutSessionFactory()

        assert str(session) == (
            f"Checkout session {session.pk} ({session.status})"
        )


class TestPaymentLinkCheckoutSessionValidation:
    def test_rejects_invalid_status(self):
        session = PaymentLinkCheckoutSessionFactory.build()
        session.status = "INVALID"

        with pytest.raises(ValidationError) as exc_info:
            session.full_clean()

        assert "status" in exc_info.value.message_dict

    def test_rejects_invalid_customer_type(self):
        session = PaymentLinkCheckoutSessionFactory.build()
        session.customer_type = "INVALID"

        with pytest.raises(ValidationError) as exc_info:
            session.full_clean()

        assert "customer_type" in exc_info.value.message_dict

    def test_rejects_invalid_current_step(self):
        session = PaymentLinkCheckoutSessionFactory.build()
        session.current_step = "INVALID"

        with pytest.raises(ValidationError) as exc_info:
            session.full_clean()

        assert "current_step" in exc_info.value.message_dict

    def test_rejects_guest_session_with_customer_id(self):
        session = PaymentLinkCheckoutSessionFactory.build()
        session.customer_id = uuid.uuid4()

        with pytest.raises(ValidationError) as exc_info:
            session.full_clean()

        assert "customer_id" in exc_info.value.message_dict

    def test_rejects_registered_session_without_customer_id(self):
        session = PaymentLinkCheckoutSessionFactory.build()
        session.customer_type = PaymentLinkCheckoutSession.CustomerType.REGISTERED
        session.customer_id = None

        with pytest.raises(ValidationError) as exc_info:
            session.full_clean()

        assert "customer_id" in exc_info.value.message_dict

    def test_rejects_negative_amount(self):
        session = PaymentLinkCheckoutSessionFactory.build(amount=Decimal("-1.0000"))

        with pytest.raises(ValidationError) as exc_info:
            session.full_clean()

        assert "amount" in exc_info.value.message_dict

    @pytest.mark.parametrize("currency", ["N", "NGNN", "12A", ""])
    def test_rejects_invalid_non_empty_currency(self, currency):
        session = PaymentLinkCheckoutSessionFactory.build(currency=currency)

        if currency == "":
            session.full_clean()
            return

        with pytest.raises(ValidationError) as exc_info:
            session.full_clean()

        assert "currency" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "field_name",
        [
            "customer_information",
            "billing_address",
            "shipping_address",
            "form_data",
            "acceptance_records",
            "metadata",
        ],
    )
    def test_rejects_non_object_json_values(self, field_name):
        session = PaymentLinkCheckoutSessionFactory.build()
        setattr(session, field_name, [])

        with pytest.raises(ValidationError) as exc_info:
            session.full_clean()

        assert field_name in exc_info.value.message_dict

    def test_rejects_completed_session_without_completion_timestamp(self):
        session = PaymentLinkCheckoutSessionFactory.build(
            status=PaymentLinkCheckoutSession.Status.COMPLETED,
            completed_at=None,
        )

        with pytest.raises(ValidationError) as exc_info:
            session.full_clean()

        assert "completed_at" in exc_info.value.message_dict

    def test_rejects_cancelled_session_without_cancellation_timestamp(self):
        session = PaymentLinkCheckoutSessionFactory.build(
            status=PaymentLinkCheckoutSession.Status.CANCELLED,
            cancelled_at=None,
        )

        with pytest.raises(ValidationError) as exc_info:
            session.full_clean()

        assert "cancelled_at" in exc_info.value.message_dict

    def test_rejects_completion_before_start(self):
        started_at = timezone.now()
        session = PaymentLinkCheckoutSessionFactory.build(
            status=PaymentLinkCheckoutSession.Status.COMPLETED,
            started_at=started_at,
            completed_at=started_at - timedelta(minutes=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            session.full_clean()

        assert "completed_at" in exc_info.value.message_dict

    def test_rejects_terms_timestamp_without_acceptance_record(self):
        session = PaymentLinkCheckoutSessionFactory.build(
            terms_accepted_at=timezone.now(),
            acceptance_records={},
        )

        with pytest.raises(ValidationError) as exc_info:
            session.full_clean()

        assert "terms_accepted_at" in exc_info.value.message_dict

    def test_rejects_privacy_timestamp_without_acceptance_record(self):
        session = PaymentLinkCheckoutSessionFactory.build(
            privacy_policy_accepted_at=timezone.now(),
            acceptance_records={},
        )

        with pytest.raises(ValidationError) as exc_info:
            session.full_clean()

        assert "privacy_policy_accepted_at" in exc_info.value.message_dict

    def test_rejects_mismatched_checkout_organization(self):
        session = PaymentLinkCheckoutSessionFactory.build()
        session.organization_id = uuid.uuid4()

        with pytest.raises(ValidationError) as exc_info:
            session.clean()

        assert "organization_id" in exc_info.value.message_dict

    def test_rejects_mismatched_checkout_context(self):
        session = PaymentLinkCheckoutSessionFactory.build()
        session.context_id = uuid.uuid4()

        with pytest.raises(ValidationError) as exc_info:
            session.clean()

        assert "context_id" in exc_info.value.message_dict


class TestPaymentLinkCheckoutSessionProperties:
    @pytest.mark.parametrize(
        ("status", "expected"),
        [
            (PaymentLinkCheckoutSession.Status.CREATED, True),
            (PaymentLinkCheckoutSession.Status.IN_PROGRESS, True),
            (PaymentLinkCheckoutSession.Status.PENDING_PAYMENT, True),
            (PaymentLinkCheckoutSession.Status.COMPLETED, False),
            (PaymentLinkCheckoutSession.Status.FAILED, False),
            (PaymentLinkCheckoutSession.Status.CANCELLED, False),
            (PaymentLinkCheckoutSession.Status.EXPIRED, False),
        ],
    )
    def test_is_open(self, status, expected):
        session = PaymentLinkCheckoutSessionFactory.build(status=status)

        assert session.is_open is expected

    @pytest.mark.parametrize(
        "status",
        [
            PaymentLinkCheckoutSession.Status.COMPLETED,
            PaymentLinkCheckoutSession.Status.FAILED,
            PaymentLinkCheckoutSession.Status.CANCELLED,
            PaymentLinkCheckoutSession.Status.EXPIRED,
        ],
    )
    def test_is_terminal(self, status):
        session = PaymentLinkCheckoutSessionFactory.build(status=status)

        assert session.is_terminal is True

    def test_non_terminal_session_is_not_terminal(self):
        session = PaymentLinkCheckoutSessionFactory.build()

        assert session.is_terminal is False

    def test_is_completed(self):
        session = PaymentLinkCheckoutSessionFactory.build(completed=True)

        assert session.is_completed is True

    def test_is_guest(self):
        session = PaymentLinkCheckoutSessionFactory.build()

        assert session.is_guest is True
        assert session.is_registered_customer is False

    def test_is_registered_customer(self):
        session = PaymentLinkCheckoutSessionFactory.build(
            registered_customer=True
        )

        assert session.is_registered_customer is True
        assert session.is_guest is False

    def test_open_session_expires_when_expiration_is_in_the_past(self):
        session = PaymentLinkCheckoutSessionFactory.build(
            expires_at=timezone.now() - timedelta(minutes=1)
        )

        assert session.is_expired is True

    def test_expired_status_is_expired(self):
        session = PaymentLinkCheckoutSessionFactory.build(expired=True)

        assert session.is_expired is True

    def test_active_session_with_future_expiration_is_not_expired(self):
        session = PaymentLinkCheckoutSessionFactory.build()

        assert session.is_expired is False

    def test_terminal_session_is_not_considered_expired_by_time(self):
        session = PaymentLinkCheckoutSessionFactory.build(
            failed=True,
            expires_at=timezone.now() - timedelta(minutes=1),
        )

        assert session.is_expired is False

    def test_remaining_time_for_open_session(self):
        session = PaymentLinkCheckoutSessionFactory.build(
            expires_at=timezone.now() + timedelta(minutes=10)
        )

        assert timedelta(0) < session.remaining_time <= timedelta(minutes=10)

    def test_remaining_time_is_zero_for_terminal_session(self):
        session = PaymentLinkCheckoutSessionFactory.build(completed=True)

        assert session.remaining_time == timedelta(0)


class TestPaymentLinkCheckoutSessionLifecycle:
    def test_mark_started(self):
        session = PaymentLinkCheckoutSessionFactory()

        session.mark_started()

        assert session.status == PaymentLinkCheckoutSession.Status.IN_PROGRESS
        assert session.started_at is not None
        assert session.last_activity_at is not None

    def test_mark_started_rejects_non_created_session(self):
        session = PaymentLinkCheckoutSessionFactory(in_progress=True)

        with pytest.raises(ValidationError):
            session.mark_started()

    def test_mark_pending_payment(self):
        session = PaymentLinkCheckoutSessionFactory(in_progress=True)

        session.mark_pending_payment()

        assert session.status == PaymentLinkCheckoutSession.Status.PENDING_PAYMENT
        assert session.last_activity_at is not None

    def test_mark_pending_payment_accepts_created_session(self):
        session = PaymentLinkCheckoutSessionFactory()

        session.mark_pending_payment()

        assert session.status == PaymentLinkCheckoutSession.Status.PENDING_PAYMENT

    def test_mark_pending_payment_rejects_terminal_session(self):
        session = PaymentLinkCheckoutSessionFactory(completed=True)

        with pytest.raises(ValidationError):
            session.mark_pending_payment()

    def test_mark_pending_payment_rejects_expired_session(self):
        session = PaymentLinkCheckoutSessionFactory(
            expires_at=timezone.now() - timedelta(minutes=1)
        )

        with pytest.raises(ValidationError):
            session.mark_pending_payment()

    def test_mark_completed(self):
        session = PaymentLinkCheckoutSessionFactory(pending_payment=True)

        session.mark_completed()

        assert session.status == PaymentLinkCheckoutSession.Status.COMPLETED
        assert session.completed_at is not None
        assert session.current_step == PaymentLinkCheckoutSession.Step.COMPLETED

    def test_mark_completed_rejects_non_pending_session(self):
        session = PaymentLinkCheckoutSessionFactory()

        with pytest.raises(ValidationError):
            session.mark_completed()

    def test_mark_failed(self):
        session = PaymentLinkCheckoutSessionFactory()
        session.mark_failed(
            failure_code="DECLINED",
            failure_message="Payment was declined.",
        )

        assert session.status == PaymentLinkCheckoutSession.Status.FAILED
        assert session.failure_code == "DECLINED"
        assert session.failure_message == "Payment was declined."
        assert session.last_activity_at is not None

    def test_mark_failed_rejects_terminal_session(self):
        session = PaymentLinkCheckoutSessionFactory(completed=True)

        with pytest.raises(ValidationError):
            session.mark_failed()

    def test_mark_cancelled(self):
        session = PaymentLinkCheckoutSessionFactory()

        session.mark_cancelled()

        assert session.status == PaymentLinkCheckoutSession.Status.CANCELLED
        assert session.cancelled_at is not None
        assert session.last_activity_at is not None

    def test_mark_cancelled_rejects_terminal_session(self):
        session = PaymentLinkCheckoutSessionFactory(completed=True)

        with pytest.raises(ValidationError):
            session.mark_cancelled()

    def test_mark_expired(self):
        session = PaymentLinkCheckoutSessionFactory(
            expires_at=timezone.now() - timedelta(minutes=1)
        )

        session.mark_expired()

        assert session.status == PaymentLinkCheckoutSession.Status.EXPIRED
        assert session.last_activity_at is not None

    def test_mark_expired_rejects_session_that_has_not_expired(self):
        session = PaymentLinkCheckoutSessionFactory()

        with pytest.raises(ValidationError):
            session.mark_expired()

    def test_mark_expired_rejects_terminal_session(self):
        session = PaymentLinkCheckoutSessionFactory(completed=True)

        with pytest.raises(ValidationError):
            session.mark_expired()

    def test_record_activity(self):
        session = PaymentLinkCheckoutSessionFactory()

        session.record_activity()

        assert session.last_activity_at is not None

    def test_record_activity_rejects_terminal_session(self):
        session = PaymentLinkCheckoutSessionFactory(completed=True)

        with pytest.raises(ValidationError):
            session.record_activity()

    def test_record_activity_rejects_expired_session(self):
        session = PaymentLinkCheckoutSessionFactory(
            expires_at=timezone.now() - timedelta(minutes=1)
        )

        with pytest.raises(ValidationError):
            session.record_activity()


class TestPaymentLinkCheckoutSessionAcceptance:
    def test_record_terms_acceptance(self):
        session = PaymentLinkCheckoutSessionFactory()

        session.record_terms_acceptance(accepted=True)

        assert session.terms_accepted_at is not None
        assert session.acceptance_records["terms"]["accepted"] is True
        assert session.acceptance_records["terms"]["accepted_at"]
        assert session.last_activity_at is not None

    def test_record_terms_rejection(self):
        session = PaymentLinkCheckoutSessionFactory(terms_accepted=True)

        session.record_terms_acceptance(accepted=False)

        assert session.terms_accepted_at is None
        assert session.acceptance_records["terms"]["accepted"] is False
        assert session.acceptance_records["terms"]["accepted_at"] is None

    def test_record_terms_acceptance_requires_boolean(self):
        session = PaymentLinkCheckoutSessionFactory()

        with pytest.raises(ValidationError):
            session.record_terms_acceptance(accepted="yes")

    def test_record_privacy_policy_acceptance(self):
        session = PaymentLinkCheckoutSessionFactory()

        session.record_privacy_policy_acceptance(accepted=True)

        assert session.privacy_policy_accepted_at is not None
        assert session.acceptance_records["privacy_policy"]["accepted"] is True
        assert session.acceptance_records["privacy_policy"]["accepted_at"]
        assert session.last_activity_at is not None

    def test_record_privacy_policy_rejection(self):
        session = PaymentLinkCheckoutSessionFactory(
            privacy_policy_accepted=True
        )

        session.record_privacy_policy_acceptance(accepted=False)

        assert session.privacy_policy_accepted_at is None
        assert session.acceptance_records["privacy_policy"]["accepted"] is False
        assert session.acceptance_records["privacy_policy"]["accepted_at"] is None

    def test_record_privacy_policy_acceptance_requires_boolean(self):
        session = PaymentLinkCheckoutSessionFactory()

        with pytest.raises(ValidationError):
            session.record_privacy_policy_acceptance(accepted=1)

    def test_acceptance_records_preserve_other_acceptance(self):
        session = PaymentLinkCheckoutSessionFactory()

        session.record_terms_acceptance(accepted=True)
        session.record_privacy_policy_acceptance(accepted=True)

        assert session.acceptance_records["terms"]["accepted"] is True
        assert session.acceptance_records["privacy_policy"]["accepted"] is True


class TestPaymentLinkCheckoutSessionPaymentEligibility:
    def test_can_continue_when_checkout_is_available(self):
        session = PaymentLinkCheckoutSessionFactory()
        session.checkout.is_available = lambda: True

        assert session.can_continue() is True

    def test_cannot_continue_when_checkout_is_unavailable(self):
        session = PaymentLinkCheckoutSessionFactory()
        session.checkout.is_available = lambda: False

        assert session.can_continue() is False

    def test_cannot_continue_when_session_is_terminal(self):
        session = PaymentLinkCheckoutSessionFactory(completed=True)
        session.checkout.is_available = lambda: True

        assert session.can_continue() is False

    def test_cannot_continue_when_session_is_expired(self):
        session = PaymentLinkCheckoutSessionFactory(
            expires_at=timezone.now() - timedelta(minutes=1)
        )
        session.checkout.is_available = lambda: True

        assert session.can_continue() is False

    def test_can_accept_payment_when_pending_and_checkout_available(self):
        session = PaymentLinkCheckoutSessionFactory(pending_payment=True)
        session.checkout.is_available = lambda: True

        assert session.can_accept_payment() is True

    def test_cannot_accept_payment_when_not_pending(self):
        session = PaymentLinkCheckoutSessionFactory()
        session.checkout.is_available = lambda: True

        assert session.can_accept_payment() is False

    def test_cannot_accept_payment_when_checkout_unavailable(self):
        session = PaymentLinkCheckoutSessionFactory(pending_payment=True)
        session.checkout.is_available = lambda: False

        assert session.can_accept_payment() is False

    def test_cannot_accept_payment_when_expired(self):
        session = PaymentLinkCheckoutSessionFactory(
            pending_payment=True,
            expires_at=timezone.now() - timedelta(minutes=1),
        )
        session.checkout.is_available = lambda: True

        assert session.can_accept_payment() is False


class TestPaymentLinkCheckoutSessionDataMethods:
    def test_get_customer_data(self):
        session = PaymentLinkCheckoutSessionFactory(
            customer_name="Ada Lovelace",
            customer_email="ada@example.com",
            customer_phone="+2348000000000",
            customer_note="Please contact me before delivery.",
            customer_information={"company": "Analytical Engines"},
            billing_address={"city": "Lagos"},
            shipping_address={"city": "Ibadan"},
        )

        data = session.get_customer_data()

        assert data == {
            "id": None,
            "type": PaymentLinkCheckoutSession.CustomerType.GUEST,
            "name": "Ada Lovelace",
            "email": "ada@example.com",
            "phone": "+2348000000000",
            "note": "Please contact me before delivery.",
            "information": {"company": "Analytical Engines"},
            "billing_address": {"city": "Lagos"},
            "shipping_address": {"city": "Ibadan"},
        }

    def test_get_acceptance_summary(self):
        session = PaymentLinkCheckoutSessionFactory(
            terms_accepted=True,
            privacy_policy_accepted=True,
        )

        summary = session.get_acceptance_summary()

        assert summary["terms"]["accepted"] is True
        assert summary["terms"]["accepted_at"] == session.terms_accepted_at
        assert summary["privacy_policy"]["accepted"] is True
        assert (
            summary["privacy_policy"]["accepted_at"]
            == session.privacy_policy_accepted_at
        )

    def test_get_session_summary(self):
        session = PaymentLinkCheckoutSessionFactory()

        summary = session.get_session_summary()

        assert summary["id"] == str(session.pk)
        assert summary["checkout_id"] == str(session.checkout_id)
        assert summary["status"] == session.status
        assert summary["current_step"] == session.current_step
        assert summary["customer_type"] == session.customer_type
        assert summary["customer_email"] == session.customer_email
        assert summary["customer_name"] == session.customer_name
        assert summary["amount"] == str(session.amount)
        assert summary["currency"] == session.currency
        assert summary["payment_reference"] == session.payment_reference
        assert summary["expires_at"] == session.expires_at
        assert summary["created_at"] == session.created_at
        assert summary["updated_at"] == session.updated_at
        assert summary["completed_at"] is None


class TestPaymentLinkCheckoutSessionDatabaseConstraints:
    def test_database_rejects_negative_amount(self):
        session = PaymentLinkCheckoutSessionFactory.build(
            amount=Decimal("-1.0000")
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                session.save()

    def test_database_rejects_guest_session_with_customer_id(self):
        session = PaymentLinkCheckoutSessionFactory.build(
            customer_id=uuid.uuid4(),
            customer_type=PaymentLinkCheckoutSession.CustomerType.GUEST,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                session.save()

    def test_database_rejects_registered_session_without_customer_id(self):
        session = PaymentLinkCheckoutSessionFactory.build(
            customer_id=None,
            customer_type=PaymentLinkCheckoutSession.CustomerType.REGISTERED,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                session.save()

    def test_database_rejects_completed_session_without_timestamp(self):
        session = PaymentLinkCheckoutSessionFactory.build(
            status=PaymentLinkCheckoutSession.Status.COMPLETED,
            completed_at=None,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                session.save()