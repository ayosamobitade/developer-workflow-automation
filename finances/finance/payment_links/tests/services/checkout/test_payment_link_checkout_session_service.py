from datetime import timedelta
from decimal import Decimal
from uuid import uuid4
from unittest.mock import patch

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from core.finance.payment_links.models.checkout.payment_link_checkout_session import (
    PaymentLinkCheckoutSession,
)
from core.finance.payment_links.services.checkout.payment_link_checkout_session_service import (
    PaymentLinkCheckoutSessionService,
)
from core.finance.payment_links.tests.factories.payment_link_checkout_session_factory import (
    PaymentLinkCheckoutSessionFactory,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def base_session():
    return PaymentLinkCheckoutSessionFactory(
        expires_at=timezone.now() + timedelta(hours=2),
    )


@pytest.fixture
def checkout(base_session):
    return base_session.checkout


@pytest.fixture
def service():
    return PaymentLinkCheckoutSessionService


def create_session(checkout, **kwargs):
    defaults = {
        "checkout": checkout,
        "session_key": f"session-{uuid4().hex}",
        "expires_at": timezone.now() + timedelta(hours=2),
    }
    defaults.update(kwargs)
    return PaymentLinkCheckoutSessionService.create_session(**defaults)


class TestCreateSession:
    def test_creates_guest_session(self, service, checkout):
        session, created = create_session(checkout)

        assert created is True
        assert isinstance(session, PaymentLinkCheckoutSession)
        assert session.checkout == checkout
        assert session.organization_id == checkout.organization_id
        assert session.context_id == checkout.context_id
        assert session.customer_type == PaymentLinkCheckoutSession.CustomerType.GUEST
        assert session.customer_id is None
        assert session.status == PaymentLinkCheckoutSession.Status.CREATED

    def test_creates_session_with_customer_information(self, service, checkout):
        session, created = create_session(
            checkout,
            customer_email="customer@example.com",
            customer_name="Ada Customer",
            customer_phone="+2348000000000",
            customer_note="Please contact me before delivery.",
            customer_information={"company": "Example Ltd"},
        )

        assert created is True
        assert session.customer_email == "customer@example.com"
        assert session.customer_name == "Ada Customer"
        assert session.customer_phone == "+2348000000000"
        assert session.customer_note == "Please contact me before delivery."
        assert session.customer_information == {"company": "Example Ltd"}

    def test_creates_registered_customer_session(self, checkout):
        customer_id = uuid4()

        session, created = create_session(
            checkout,
            customer_type=PaymentLinkCheckoutSession.CustomerType.REGISTERED,
            customer_id=customer_id,
        )

        assert created is True
        assert session.customer_type == PaymentLinkCheckoutSession.CustomerType.REGISTERED
        assert session.customer_id == customer_id

    def test_persists_checkout_addresses_and_form_data(self, checkout):
        session, created = create_session(
            checkout,
            billing_address={"city": "Ibadan"},
            shipping_address={"city": "Lagos"},
            form_data={"quantity": 2},
            metadata={"source": "website"},
        )

        assert created is True
        assert session.billing_address == {"city": "Ibadan"}
        assert session.shipping_address == {"city": "Lagos"}
        assert session.form_data == {"quantity": 2}
        assert session.metadata == {"source": "website"}

    def test_persists_amount_and_currency(self, checkout):
        session, created = create_session(
            checkout,
            amount=Decimal("12500.5000"),
            currency="NGN",
        )

        assert created is True
        assert session.amount == Decimal("12500.5000")
        assert session.currency == "NGN"

    def test_uses_empty_objects_for_omitted_json_values(self, checkout):
        session, created = create_session(checkout)

        assert created is True
        assert session.customer_information == {}
        assert session.billing_address == {}
        assert session.shipping_address == {}
        assert session.form_data == {}
        assert session.metadata == {}

    def test_returns_existing_session_for_idempotency_key(self, checkout):
        existing, created = create_session(
            checkout,
            idempotency_key="checkout-request-001",
        )

        duplicate, duplicate_created = create_session(
            checkout,
            idempotency_key="checkout-request-001",
        )

        assert created is True
        assert duplicate_created is False
        assert duplicate.pk == existing.pk
        assert PaymentLinkCheckoutSession.objects.filter(
            idempotency_key="checkout-request-001",
            checkout=checkout,
        ).count() == 1

    def test_idempotency_is_scoped_to_checkout(self, checkout):
        existing, _ = create_session(
            checkout,
            idempotency_key="same-request-key",
        )

        other_checkout_session = PaymentLinkCheckoutSessionFactory()
        other_checkout = other_checkout_session.checkout

        new_session, created = create_session(
            other_checkout,
            idempotency_key="same-request-key",
        )

        assert created is True
        assert new_session.pk != existing.pk
        assert new_session.checkout_id == other_checkout.pk

    def test_does_not_reuse_session_without_idempotency_key(self, checkout):
        first, first_created = create_session(checkout)
        second, second_created = create_session(checkout)

        assert first_created is True
        assert second_created is True
        assert first.pk != second.pk

    def test_requires_checkout(self):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkCheckoutSessionService.create_session(
                checkout=None,
                session_key="missing-checkout",
                expires_at=timezone.now() + timedelta(hours=1),
            )

        assert "checkout" in exc_info.value.message_dict

    def test_rejects_guest_customer_id(self, checkout):
        with pytest.raises(ValidationError) as exc_info:
            create_session(checkout, customer_id=uuid4())

        assert "customer_id" in exc_info.value.message_dict

    def test_requires_customer_id_for_registered_customer(self, checkout):
        with pytest.raises(ValidationError) as exc_info:
            create_session(
                checkout,
                customer_type=PaymentLinkCheckoutSession.CustomerType.REGISTERED,
            )

        assert "customer_id" in exc_info.value.message_dict

    def test_rejects_negative_amount(self, checkout):
        with pytest.raises(ValidationError) as exc_info:
            create_session(checkout, amount=Decimal("-1.0000"))

        assert "amount" in exc_info.value.message_dict

    def test_rejects_invalid_currency(self, checkout):
        with pytest.raises(ValidationError) as exc_info:
            create_session(checkout, currency="N1")

        assert "currency" in exc_info.value.message_dict


class TestSessionRetrieval:
    def test_get_session_returns_session(self, service, base_session):
        result = service.get_session(base_session.pk)

        assert result.pk == base_session.pk

    def test_get_session_returns_none_for_unknown_id(self, service):
        assert service.get_session(uuid4()) is None

    def test_get_session_respects_organization_scope(self, base_session):
        result = PaymentLinkCheckoutSessionService.get_session(
            base_session.pk,
            organization_id=uuid4(),
        )

        assert result is None

    def test_get_session_respects_context_scope(self, base_session):
        result = PaymentLinkCheckoutSessionService.get_session(
            base_session.pk,
            organization_id=base_session.organization_id,
            context_id=uuid4(),
        )

        assert result is None

    def test_get_session_by_key_returns_session(self, base_session):
        result = PaymentLinkCheckoutSessionService.get_session_by_key(
            base_session.session_key,
        )

        assert result.pk == base_session.pk

    def test_get_session_by_key_respects_tenant_scope(self, base_session):
        result = PaymentLinkCheckoutSessionService.get_session_by_key(
            base_session.session_key,
            organization_id=uuid4(),
        )

        assert result is None

    def test_get_session_by_idempotency_key(self, base_session):
        base_session.idempotency_key = "lookup-idempotency-key"
        base_session.save(update_fields=["idempotency_key"])

        result = PaymentLinkCheckoutSessionService.get_session_by_idempotency_key(
            "lookup-idempotency-key",
            organization_id=base_session.organization_id,
            context_id=base_session.context_id,
            checkout_id=base_session.checkout_id,
        )

        assert result.pk == base_session.pk

    def test_get_session_by_payment_reference(self, base_session):
        base_session.payment_reference = "PAY-REFERENCE-001"
        base_session.save(update_fields=["payment_reference"])

        result = PaymentLinkCheckoutSessionService.get_session_by_payment_reference(
            "PAY-REFERENCE-001",
            organization_id=base_session.organization_id,
            context_id=base_session.context_id,
        )

        assert result.pk == base_session.pk

    def test_get_session_by_payment_id(self, base_session):
        payment_id = uuid4()
        base_session.payment_id = payment_id
        base_session.save(update_fields=["payment_id"])

        result = PaymentLinkCheckoutSessionService.get_session_by_payment_id(
            payment_id,
            organization_id=base_session.organization_id,
            context_id=base_session.context_id,
        )

        assert result.pk == base_session.pk


class TestUpdateSession:
    def test_updates_permitted_fields(self, base_session):
        result = PaymentLinkCheckoutSessionService.update_session(
            base_session,
            customer_email="updated@example.com",
            customer_name="Updated Customer",
            currency="NGN",
        )

        base_session.refresh_from_db()

        assert result.pk == base_session.pk
        assert base_session.customer_email == "updated@example.com"
        assert base_session.customer_name == "Updated Customer"
        assert base_session.currency == "NGN"

    def test_converts_none_json_values_to_empty_objects(self, base_session):
        PaymentLinkCheckoutSessionService.update_session(
            base_session,
            customer_information=None,
            billing_address=None,
            shipping_address=None,
            form_data=None,
            acceptance_records=None,
            metadata=None,
        )

        base_session.refresh_from_db()

        assert base_session.customer_information == {}
        assert base_session.billing_address == {}
        assert base_session.shipping_address == {}
        assert base_session.form_data == {}
        assert base_session.acceptance_records == {}
        assert base_session.metadata == {}

    def test_returns_same_instance_when_no_attributes_are_supplied(self, base_session):
        result = PaymentLinkCheckoutSessionService.update_session(base_session)

        assert result is base_session

    @pytest.mark.parametrize(
        "field_name",
        [
            "id",
            "checkout",
            "checkout_id",
            "organization_id",
            "context_id",
            "session_key",
            "created_at",
            "updated_at",
            "started_at",
            "completed_at",
            "cancelled_at",
            "last_activity_at",
            "status",
            "customer_type",
            "customer_id",
        ],
    )
    def test_rejects_protected_fields(self, base_session, field_name):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkCheckoutSessionService.update_session(
                base_session,
                **{field_name: None},
            )

        assert field_name in exc_info.value.message_dict

    def test_rejects_unknown_fields(self, base_session):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkCheckoutSessionService.update_session(
                base_session,
                unsupported_attribute="value",
            )

        assert "unsupported_attribute" in exc_info.value.message_dict

    def test_rejects_invalid_currency(self, base_session):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkCheckoutSessionService.update_session(
                base_session,
                currency="12",
            )

        assert "currency" in exc_info.value.message_dict

    def test_rejects_negative_amount(self, base_session):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkCheckoutSessionService.update_session(
                base_session,
                amount=Decimal("-10"),
            )

        assert "amount" in exc_info.value.message_dict


class TestCustomerAndCheckoutDataUpdates:
    def test_updates_customer_information(self, base_session):
        result = PaymentLinkCheckoutSessionService.update_customer_information(
            base_session,
            customer_name="Ada",
            customer_email="ada@example.com",
            customer_phone="+2348000000000",
            customer_note="Call before delivery.",
            customer_information={"occupation": "Engineer"},
        )

        base_session.refresh_from_db()

        assert result.pk == base_session.pk
        assert base_session.customer_name == "Ada"
        assert base_session.customer_email == "ada@example.com"
        assert base_session.customer_phone == "+2348000000000"
        assert base_session.customer_note == "Call before delivery."
        assert base_session.customer_information == {"occupation": "Engineer"}
        assert base_session.last_activity_at is not None

    def test_returns_same_instance_when_customer_data_is_empty(self, base_session):
        result = PaymentLinkCheckoutSessionService.update_customer_information(
            base_session,
        )

        assert result is base_session

    def test_rejects_unsupported_customer_fields(self, base_session):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkCheckoutSessionService.update_customer_information(
                base_session,
                status=PaymentLinkCheckoutSession.Status.FAILED,
            )

        assert "status" in exc_info.value.message_dict

    def test_rejects_customer_information_update_on_closed_session(self, base_session):
        base_session.status = PaymentLinkCheckoutSession.Status.FAILED
        base_session.save(update_fields=["status"])

        with pytest.raises(ValidationError):
            PaymentLinkCheckoutSessionService.update_customer_information(
                base_session,
                customer_name="Updated",
            )

    def test_updates_billing_and_shipping_addresses(self, base_session):
        result = PaymentLinkCheckoutSessionService.update_addresses(
            base_session,
            billing_address={"city": "Ibadan"},
            shipping_address={"city": "Lagos"},
        )

        base_session.refresh_from_db()

        assert result.pk == base_session.pk
        assert base_session.billing_address == {"city": "Ibadan"}
        assert base_session.shipping_address == {"city": "Lagos"}
        assert base_session.last_activity_at is not None

    def test_updates_only_supplied_address(self, base_session):
        result = PaymentLinkCheckoutSessionService.update_addresses(
            base_session,
            billing_address={"city": "Ibadan"},
        )

        assert result.billing_address == {"city": "Ibadan"}

    def test_returns_same_instance_when_no_address_is_supplied(self, base_session):
        result = PaymentLinkCheckoutSessionService.update_addresses(base_session)

        assert result is base_session

    @pytest.mark.parametrize(
        "field_name",
        ["billing_address", "shipping_address"],
    )
    def test_rejects_non_object_address_values(self, base_session, field_name):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkCheckoutSessionService.update_addresses(
                base_session,
                **{field_name: ["invalid"]},
            )

        assert field_name in exc_info.value.message_dict

    def test_rejects_address_update_on_closed_session(self, base_session):
        base_session.status = PaymentLinkCheckoutSession.Status.FAILED
        base_session.save(update_fields=["status"])

        with pytest.raises(ValidationError):
            PaymentLinkCheckoutSessionService.update_addresses(
                base_session,
                billing_address={"city": "Ibadan"},
            )

    def test_replaces_form_data(self, base_session):
        result = PaymentLinkCheckoutSessionService.update_form_data(
            base_session,
            {"quantity": 3, "delivery": True},
        )

        base_session.refresh_from_db()

        assert result.pk == base_session.pk
        assert base_session.form_data == {
            "quantity": 3,
            "delivery": True,
        }

    def test_rejects_non_object_form_data(self, base_session):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkCheckoutSessionService.update_form_data(
                base_session,
                ["invalid"],
            )

        assert "form_data" in exc_info.value.message_dict

    def test_merges_form_data(self, base_session):
        base_session.form_data = {
            "quantity": 1,
            "delivery": False,
        }
        base_session.save(update_fields=["form_data"])

        result = PaymentLinkCheckoutSessionService.merge_form_data(
            base_session,
            {
                "quantity": 4,
                "notes": "Handle with care",
            },
        )

        base_session.refresh_from_db()

        assert result.pk == base_session.pk
        assert base_session.form_data == {
            "quantity": 4,
            "delivery": False,
            "notes": "Handle with care",
        }

    def test_rejects_non_object_merge_data(self, base_session):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkCheckoutSessionService.merge_form_data(
                base_session,
                "invalid",
            )

        assert "form_data" in exc_info.value.message_dict

    def test_updates_current_step(self, base_session):
        result = PaymentLinkCheckoutSessionService.update_current_step(
            base_session,
            PaymentLinkCheckoutSession.Step.BILLING_ADDRESS,
        )

        base_session.refresh_from_db()

        assert result.pk == base_session.pk
        assert base_session.current_step == PaymentLinkCheckoutSession.Step.BILLING_ADDRESS
        assert base_session.last_activity_at is not None

    def test_rejects_invalid_current_step(self, base_session):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkCheckoutSessionService.update_current_step(
                base_session,
                "INVALID_STEP",
            )

        assert "current_step" in exc_info.value.message_dict

    def test_rejects_step_change_on_closed_session(self, base_session):
        base_session.status = PaymentLinkCheckoutSession.Status.FAILED
        base_session.save(update_fields=["status"])

        with pytest.raises(ValidationError):
            PaymentLinkCheckoutSessionService.update_current_step(
                base_session,
                PaymentLinkCheckoutSession.Step.REVIEW,
            )

    def test_rejects_step_change_on_expired_session(self, base_session):
        base_session.expires_at = timezone.now() - timedelta(minutes=1)
        base_session.save(update_fields=["expires_at"])

        with pytest.raises(ValidationError):
            PaymentLinkCheckoutSessionService.update_current_step(
                base_session,
                PaymentLinkCheckoutSession.Step.REVIEW,
            )


class TestSessionLifecycle:
    def test_starts_created_session(self, base_session):
        result = PaymentLinkCheckoutSessionService.start_session(base_session)

        base_session.refresh_from_db()

        assert result.pk == base_session.pk
        assert base_session.status == PaymentLinkCheckoutSession.Status.IN_PROGRESS
        assert base_session.started_at is not None
        assert base_session.last_activity_at is not None

    def test_rejects_starting_non_created_session(self, base_session):
        base_session.status = PaymentLinkCheckoutSession.Status.IN_PROGRESS
        base_session.save(update_fields=["status"])

        with pytest.raises(ValidationError):
            PaymentLinkCheckoutSessionService.start_session(base_session)

    def test_marks_session_pending_payment(self, base_session):
        result = PaymentLinkCheckoutSessionService.mark_pending_payment(base_session)

        base_session.refresh_from_db()

        assert result.pk == base_session.pk
        assert base_session.status == PaymentLinkCheckoutSession.Status.PENDING_PAYMENT
        assert base_session.last_activity_at is not None

    def test_marks_started_session_pending_payment(self, base_session):
        PaymentLinkCheckoutSessionService.start_session(base_session)

        result = PaymentLinkCheckoutSessionService.mark_pending_payment(base_session)

        assert result.status == PaymentLinkCheckoutSession.Status.PENDING_PAYMENT

    def test_rejects_pending_payment_for_terminal_session(self, base_session):
        base_session.status = PaymentLinkCheckoutSession.Status.FAILED
        base_session.save(update_fields=["status"])

        with pytest.raises(ValidationError):
            PaymentLinkCheckoutSessionService.mark_pending_payment(base_session)

    def test_rejects_pending_payment_for_expired_session(self, base_session):
        base_session.expires_at = timezone.now() - timedelta(minutes=1)
        base_session.save(update_fields=["expires_at"])

        with pytest.raises(ValidationError):
            PaymentLinkCheckoutSessionService.mark_pending_payment(base_session)

    def test_completes_pending_payment_session(self, base_session):
        PaymentLinkCheckoutSessionService.mark_pending_payment(base_session)

        result = PaymentLinkCheckoutSessionService.complete_session(
            base_session,
            payment_reference="PAY-COMPLETE-001",
            payment_id=uuid4(),
        )

        base_session.refresh_from_db()

        assert result.pk == base_session.pk
        assert base_session.status == PaymentLinkCheckoutSession.Status.COMPLETED
        assert base_session.completed_at is not None
        assert base_session.current_step == PaymentLinkCheckoutSession.Step.COMPLETED
        assert base_session.payment_reference == "PAY-COMPLETE-001"
        assert base_session.payment_id is not None
        assert base_session.last_activity_at is not None

    def test_completes_without_optional_payment_identifiers(self, base_session):
        PaymentLinkCheckoutSessionService.mark_pending_payment(base_session)

        result = PaymentLinkCheckoutSessionService.complete_session(base_session)

        assert result.status == PaymentLinkCheckoutSession.Status.COMPLETED

    def test_rejects_completion_when_not_pending_payment(self, base_session):
        with pytest.raises(ValidationError):
            PaymentLinkCheckoutSessionService.complete_session(base_session)

    def test_fails_session_with_failure_details(self, base_session):
        result = PaymentLinkCheckoutSessionService.fail_session(
            base_session,
            failure_code="PAYMENT_DECLINED",
            failure_message="The payment was declined.",
        )

        base_session.refresh_from_db()

        assert result.pk == base_session.pk
        assert base_session.status == PaymentLinkCheckoutSession.Status.FAILED
        assert base_session.failure_code == "PAYMENT_DECLINED"
        assert base_session.failure_message == "The payment was declined."
        assert base_session.last_activity_at is not None

    def test_rejects_failing_terminal_session(self, base_session):
        base_session.status = PaymentLinkCheckoutSession.Status.COMPLETED
        base_session.completed_at = timezone.now()
        base_session.save(update_fields=["status", "completed_at"])

        with pytest.raises(ValidationError):
            PaymentLinkCheckoutSessionService.fail_session(base_session)

    def test_cancels_open_session(self, base_session):
        result = PaymentLinkCheckoutSessionService.cancel_session(base_session)

        base_session.refresh_from_db()

        assert result.pk == base_session.pk
        assert base_session.status == PaymentLinkCheckoutSession.Status.CANCELLED
        assert base_session.cancelled_at is not None
        assert base_session.last_activity_at is not None

    def test_rejects_cancelling_terminal_session(self, base_session):
        base_session.status = PaymentLinkCheckoutSession.Status.FAILED
        base_session.save(update_fields=["status"])

        with pytest.raises(ValidationError):
            PaymentLinkCheckoutSessionService.cancel_session(base_session)

    def test_expires_session_after_expiration_time(self, base_session):
        base_session.expires_at = timezone.now() - timedelta(minutes=1)
        base_session.save(update_fields=["expires_at"])

        result = PaymentLinkCheckoutSessionService.expire_session(base_session)

        base_session.refresh_from_db()

        assert result.pk == base_session.pk
        assert base_session.status == PaymentLinkCheckoutSession.Status.EXPIRED
        assert base_session.last_activity_at is not None

    def test_rejects_expiring_session_before_expiration_time(self, base_session):
        with pytest.raises(ValidationError):
            PaymentLinkCheckoutSessionService.expire_session(base_session)

    def test_rejects_expiring_terminal_session(self, base_session):
        base_session.status = PaymentLinkCheckoutSession.Status.FAILED
        base_session.save(update_fields=["status"])

        with pytest.raises(ValidationError):
            PaymentLinkCheckoutSessionService.expire_session(base_session)

    def test_records_activity(self, base_session):
        result = PaymentLinkCheckoutSessionService.record_activity(base_session)

        base_session.refresh_from_db()

        assert result.pk == base_session.pk
        assert base_session.last_activity_at is not None

    def test_rejects_activity_on_closed_session(self, base_session):
        base_session.status = PaymentLinkCheckoutSession.Status.CANCELLED
        base_session.cancelled_at = timezone.now()
        base_session.save(update_fields=["status", "cancelled_at"])

        with pytest.raises(ValidationError):
            PaymentLinkCheckoutSessionService.record_activity(base_session)

    def test_rejects_activity_on_expired_session(self, base_session):
        base_session.expires_at = timezone.now() - timedelta(minutes=1)
        base_session.save(update_fields=["expires_at"])

        with pytest.raises(ValidationError):
            PaymentLinkCheckoutSessionService.record_activity(base_session)


class TestAcceptanceRecords:
    def test_records_terms_acceptance(self, base_session):
        result = PaymentLinkCheckoutSessionService.record_terms_acceptance(
            base_session,
            accepted=True,
        )

        base_session.refresh_from_db()

        assert result.pk == base_session.pk
        assert base_session.terms_accepted_at is not None
        assert base_session.acceptance_records["terms"]["accepted"] is True
        assert base_session.acceptance_records["terms"]["accepted_at"]

    def test_revokes_terms_acceptance(self, base_session):
        PaymentLinkCheckoutSessionService.record_terms_acceptance(
            base_session,
            accepted=True,
        )

        result = PaymentLinkCheckoutSessionService.record_terms_acceptance(
            base_session,
            accepted=False,
        )

        base_session.refresh_from_db()

        assert result.pk == base_session.pk
        assert base_session.terms_accepted_at is None
        assert base_session.acceptance_records["terms"]["accepted"] is False
        assert base_session.acceptance_records["terms"]["accepted_at"] is None

    def test_rejects_non_boolean_terms_acceptance(self, base_session):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkCheckoutSessionService.record_terms_acceptance(
                base_session,
                accepted="yes",
            )

        assert "accepted" in exc_info.value.message_dict

    def test_records_privacy_policy_acceptance(self, base_session):
        result = PaymentLinkCheckoutSessionService.record_privacy_policy_acceptance(
            base_session,
            accepted=True,
        )

        base_session.refresh_from_db()

        assert result.pk == base_session.pk
        assert base_session.privacy_policy_accepted_at is not None
        assert base_session.acceptance_records["privacy_policy"]["accepted"] is True

    def test_revokes_privacy_policy_acceptance(self, base_session):
        PaymentLinkCheckoutSessionService.record_privacy_policy_acceptance(
            base_session,
            accepted=True,
        )

        result = PaymentLinkCheckoutSessionService.record_privacy_policy_acceptance(
            base_session,
            accepted=False,
        )

        base_session.refresh_from_db()

        assert result.pk == base_session.pk
        assert base_session.privacy_policy_accepted_at is None
        assert base_session.acceptance_records["privacy_policy"]["accepted"] is False

    def test_rejects_non_boolean_privacy_acceptance(self, base_session):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkCheckoutSessionService.record_privacy_policy_acceptance(
                base_session,
                accepted=1,
            )

        assert "accepted" in exc_info.value.message_dict


class TestPaymentDetails:
    def test_sets_all_payment_details(self, base_session):
        payment_id = uuid4()

        result = PaymentLinkCheckoutSessionService.set_payment_details(
            base_session,
            payment_reference="PAY-DETAIL-001",
            payment_id=payment_id,
            amount=Decimal("2500.7500"),
            currency="NGN",
        )

        base_session.refresh_from_db()

        assert result.pk == base_session.pk
        assert base_session.payment_reference == "PAY-DETAIL-001"
        assert base_session.payment_id == payment_id
        assert base_session.amount == Decimal("2500.7500")
        assert base_session.currency == "NGN"

    def test_updates_only_supplied_payment_details(self, base_session):
        base_session.amount = Decimal("100.0000")
        base_session.currency = "NGN"
        base_session.save(update_fields=["amount", "currency"])

        result = PaymentLinkCheckoutSessionService.set_payment_details(
            base_session,
            payment_reference="PAY-ONLY-REFERENCE",
        )

        assert result.payment_reference == "PAY-ONLY-REFERENCE"
        assert result.amount == Decimal("100.0000")
        assert result.currency == "NGN"

    def test_returns_same_instance_when_no_details_are_supplied(self, base_session):
        result = PaymentLinkCheckoutSessionService.set_payment_details(base_session)

        assert result is base_session

    def test_rejects_negative_payment_amount(self, base_session):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkCheckoutSessionService.set_payment_details(
                base_session,
                amount=Decimal("-1"),
            )

        assert "amount" in exc_info.value.message_dict

    def test_rejects_invalid_currency(self, base_session):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkCheckoutSessionService.set_payment_details(
                base_session,
                currency="NG",
            )

        assert "currency" in exc_info.value.message_dict

    def test_rejects_payment_details_for_closed_session(self, base_session):
        base_session.status = PaymentLinkCheckoutSession.Status.FAILED
        base_session.save(update_fields=["status"])

        with pytest.raises(ValidationError):
            PaymentLinkCheckoutSessionService.set_payment_details(
                base_session,
                payment_reference="PAY-CLOSED",
            )


class TestExpirationExtension:
    def test_extends_expiration_by_duration(self, base_session):
        old_expiration = base_session.expires_at

        result = PaymentLinkCheckoutSessionService.extend_expiration(
            base_session,
            duration=timedelta(hours=1),
        )

        base_session.refresh_from_db()

        assert result.pk == base_session.pk
        assert base_session.expires_at == old_expiration + timedelta(hours=1)

    def test_extends_expiration_from_now_when_already_expired(self, base_session):
        base_session.expires_at = timezone.now() - timedelta(minutes=30)
        base_session.save(update_fields=["expires_at"])

        result = PaymentLinkCheckoutSessionService.extend_expiration(
            base_session,
            duration=timedelta(hours=1),
        )

        assert result.expires_at > timezone.now()

    def test_sets_explicit_future_expiration(self, base_session):
        new_expiration = timezone.now() + timedelta(days=2)

        result = PaymentLinkCheckoutSessionService.extend_expiration(
            base_session,
            expires_at=new_expiration,
        )

        assert result.expires_at == new_expiration

    def test_requires_expiration_or_duration(self, base_session):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkCheckoutSessionService.extend_expiration(base_session)

        assert "expires_at" in exc_info.value.message_dict

    def test_rejects_both_expiration_and_duration(self, base_session):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkCheckoutSessionService.extend_expiration(
                base_session,
                expires_at=timezone.now() + timedelta(days=1),
                duration=timedelta(hours=1),
            )

        assert "expires_at" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "duration",
        [
            timedelta(0),
            timedelta(seconds=-1),
            "one hour",
            3600,
        ],
    )
    def test_rejects_invalid_duration(self, base_session, duration):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkCheckoutSessionService.extend_expiration(
                base_session,
                duration=duration,
            )

        assert "duration" in exc_info.value.message_dict

    def test_rejects_past_expiration(self, base_session):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkCheckoutSessionService.extend_expiration(
                base_session,
                expires_at=timezone.now() - timedelta(minutes=1),
            )

        assert "expires_at" in exc_info.value.message_dict

    def test_rejects_extension_for_closed_session(self, base_session):
        base_session.status = PaymentLinkCheckoutSession.Status.FAILED
        base_session.save(update_fields=["status"])

        with pytest.raises(ValidationError):
            PaymentLinkCheckoutSessionService.extend_expiration(
                base_session,
                duration=timedelta(hours=1),
            )


class TestSessionCapabilitiesAndSummaries:
    def test_can_continue_delegates_to_model(self, base_session):
        with patch.object(base_session, "can_continue", return_value=True) as mocked:
            result = PaymentLinkCheckoutSessionService.can_continue(base_session)

        assert result is True
        mocked.assert_called_once_with()

    def test_can_accept_payment_delegates_to_model(self, base_session):
        with patch.object(
            base_session,
            "can_accept_payment",
            return_value=True,
        ) as mocked:
            result = PaymentLinkCheckoutSessionService.can_accept_payment(base_session)

        assert result is True
        mocked.assert_called_once_with()

    def test_get_customer_data_returns_model_data(self, base_session):
        base_session.customer_name = "Ada"
        base_session.customer_email = "ada@example.com"
        base_session.customer_information = {"company": "Example"}
        base_session.billing_address = {"city": "Ibadan"}
        base_session.shipping_address = {"city": "Lagos"}

        result = PaymentLinkCheckoutSessionService.get_customer_data(base_session)

        assert result["name"] == "Ada"
        assert result["email"] == "ada@example.com"
        assert result["information"] == {"company": "Example"}
        assert result["billing_address"] == {"city": "Ibadan"}
        assert result["shipping_address"] == {"city": "Lagos"}

    def test_get_acceptance_summary_returns_model_summary(self, base_session):
        PaymentLinkCheckoutSessionService.record_terms_acceptance(
            base_session,
            accepted=True,
        )

        result = PaymentLinkCheckoutSessionService.get_acceptance_summary(
            base_session,
        )

        assert result["terms"]["accepted"] is True
        assert result["terms"]["accepted_at"] is not None
        assert result["privacy_policy"]["accepted"] is False

    def test_get_session_summary_returns_model_summary(self, base_session):
        result = PaymentLinkCheckoutSessionService.get_session_summary(base_session)

        assert result["id"] == str(base_session.pk)
        assert result["checkout_id"] == str(base_session.checkout_id)
        assert result["status"] == base_session.status
        assert result["customer_type"] == base_session.customer_type
        assert result["expires_at"] == base_session.expires_at


class TestSelectorDelegation:
    def test_get_for_checkout_delegates(self):
        with patch.object(
            PaymentLinkCheckoutSessionService.SELECTOR,
            "get_for_checkout",
            return_value=[],
        ) as mocked:
            result = PaymentLinkCheckoutSessionService.get_for_checkout(
                uuid4(),
                organization_id=uuid4(),
                context_id=uuid4(),
            )

        assert result == []
        mocked.assert_called_once()

    def test_get_for_customer_delegates(self):
        customer_id = uuid4()

        with patch.object(
            PaymentLinkCheckoutSessionService.SELECTOR,
            "get_for_customer",
            return_value=[],
        ) as mocked:
            result = PaymentLinkCheckoutSessionService.get_for_customer(
                customer_id,
                organization_id=uuid4(),
            )

        assert result == []
        mocked.assert_called_once()

    def test_get_for_customer_email_delegates(self):
        with patch.object(
            PaymentLinkCheckoutSessionService.SELECTOR,
            "get_for_customer_email",
            return_value=[],
        ) as mocked:
            result = PaymentLinkCheckoutSessionService.get_for_customer_email(
                "customer@example.com",
                organization_id=uuid4(),
            )

        assert result == []
        mocked.assert_called_once()

    def test_get_by_status_delegates(self):
        with patch.object(
            PaymentLinkCheckoutSessionService.SELECTOR,
            "get_by_status",
            return_value=[],
        ) as mocked:
            result = PaymentLinkCheckoutSessionService.get_by_status(
                PaymentLinkCheckoutSession.Status.CREATED,
                organization_id=uuid4(),
            )

        assert result == []
        mocked.assert_called_once()

    @pytest.mark.parametrize(
        "method_name,kwargs",
        [
            ("get_open_sessions", {}),
            ("get_terminal_sessions", {}),
            ("get_expired_open_sessions", {}),
            ("get_pending_payment_sessions", {}),
            ("get_completed_sessions", {}),
            ("get_failed_sessions", {}),
            ("get_cancelled_sessions", {}),
            ("get_guest_sessions", {}),
            ("get_registered_customer_sessions", {}),
        ],
    )
    def test_session_collection_methods_delegate(self, method_name, kwargs):
        selector_method = getattr(
            PaymentLinkCheckoutSessionService.SELECTOR,
            method_name,
        )

        with patch.object(
            PaymentLinkCheckoutSessionService.SELECTOR,
            method_name,
            return_value=[],
        ) as mocked:
            result = getattr(
                PaymentLinkCheckoutSessionService,
                method_name,
            )(
                organization_id=uuid4(),
                **kwargs,
            )

        assert result == []
        mocked.assert_called_once()

    def test_get_expiring_sessions_delegates(self):
        with patch.object(
            PaymentLinkCheckoutSessionService.SELECTOR,
            "get_expiring_sessions",
            return_value=[],
        ) as mocked:
            result = PaymentLinkCheckoutSessionService.get_expiring_sessions(
                organization_id=uuid4(),
                within=timedelta(minutes=30),
            )

        assert result == []
        mocked.assert_called_once()

    def test_search_sessions_delegates(self):
        with patch.object(
            PaymentLinkCheckoutSessionService.SELECTOR,
            "search",
            return_value=[],
        ) as mocked:
            result = PaymentLinkCheckoutSessionService.search_sessions(
                "customer",
                organization_id=uuid4(),
                checkout_id=uuid4(),
            )

        assert result == []
        mocked.assert_called_once()

    def test_filter_sessions_delegates_all_filters(self):
        organization_id = uuid4()
        customer_id = uuid4()
        payment_id = uuid4()
        created_after = timezone.now()

        with patch.object(
            PaymentLinkCheckoutSessionService.SELECTOR,
            "filter_sessions",
            return_value=[],
        ) as mocked:
            result = PaymentLinkCheckoutSessionService.filter_sessions(
                organization_id=organization_id,
                customer_id=customer_id,
                customer_email="customer@example.com",
                customer_type=PaymentLinkCheckoutSession.CustomerType.REGISTERED,
                status=PaymentLinkCheckoutSession.Status.COMPLETED,
                current_step=PaymentLinkCheckoutSession.Step.COMPLETED,
                payment_reference="PAY-FILTER",
                payment_id=payment_id,
                created_after=created_after,
            )

        assert result == []
        mocked.assert_called_once_with(
            organization_id=organization_id,
            context_id=None,
            checkout_id=None,
            customer_id=customer_id,
            customer_email="customer@example.com",
            customer_type=PaymentLinkCheckoutSession.CustomerType.REGISTERED,
            status=PaymentLinkCheckoutSession.Status.COMPLETED,
            current_step=PaymentLinkCheckoutSession.Step.COMPLETED,
            payment_reference="PAY-FILTER",
            payment_id=payment_id,
            created_after=created_after,
            created_before=None,
            expires_after=None,
            expires_before=None,
            completed_after=None,
            completed_before=None,
        )

    def test_get_recent_sessions_delegates(self):
        with patch.object(
            PaymentLinkCheckoutSessionService.SELECTOR,
            "get_recent_sessions",
            return_value=[],
        ) as mocked:
            result = PaymentLinkCheckoutSessionService.get_recent_sessions(
                organization_id=uuid4(),
                limit=5,
            )

        assert result == []
        mocked.assert_called_once()

    def test_count_by_status_delegates(self):
        with patch.object(
            PaymentLinkCheckoutSessionService.SELECTOR,
            "count_by_status",
            return_value=[],
        ) as mocked:
            result = PaymentLinkCheckoutSessionService.count_by_status(
                organization_id=uuid4(),
            )

        assert result == []
        mocked.assert_called_once()

    def test_get_session_statistics_delegates(self):
        with patch.object(
            PaymentLinkCheckoutSessionService.SELECTOR,
            "get_session_statistics",
            return_value={"total_sessions": 3},
        ) as mocked:
            result = PaymentLinkCheckoutSessionService.get_session_statistics(
                organization_id=uuid4(),
                created_after=timezone.now() - timedelta(days=7),
            )

        assert result == {"total_sessions": 3}
        mocked.assert_called_once()


class TestInternalSave:
    def test_save_persists_selected_fields(self, base_session):
        base_session.customer_name = "Persisted Name"

        result = PaymentLinkCheckoutSessionService._save(
            base_session,
            "customer_name",
        )

        base_session.refresh_from_db()

        assert result.pk == base_session.pk
        assert base_session.customer_name == "Persisted Name"

    def test_save_returns_session(self, base_session):
        result = PaymentLinkCheckoutSessionService._save(base_session)

        assert result is base_session