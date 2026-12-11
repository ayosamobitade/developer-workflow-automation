from datetime import timedelta
from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_links.models.checkout.payment_link_checkout_session import (
    PaymentLinkCheckoutSession,
)
from core.finance.payment_links.selectors.checkout.payment_link_checkout_session_selector import (
    PaymentLinkCheckoutSessionSelector,
)


class PaymentLinkCheckoutSessionService:
    """Business operations for payment link checkout sessions."""

    MODEL = PaymentLinkCheckoutSession
    SELECTOR = PaymentLinkCheckoutSessionSelector

    JSON_OBJECT_FIELDS = {
        "customer_information",
        "billing_address",
        "shipping_address",
        "form_data",
        "acceptance_records",
        "metadata",
    }

    CUSTOMER_FIELDS = {
        "customer_email",
        "customer_name",
        "customer_phone",
        "customer_note",
        "customer_information",
    }

    ADDRESS_FIELDS = {
        "billing_address",
        "shipping_address",
    }

    PROTECTED_FIELDS = {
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
    }

    @classmethod
    @transaction.atomic
    def create_session(
        cls,
        *,
        checkout,
        session_key,
        expires_at,
        customer_type=PaymentLinkCheckoutSession.CustomerType.GUEST,
        customer_id=None,
        idempotency_key="",
        customer_email="",
        customer_name="",
        customer_phone="",
        customer_note="",
        customer_information=None,
        billing_address=None,
        shipping_address=None,
        form_data=None,
        amount=None,
        currency="",
        metadata=None,
    ):
        """
        Create a checkout session.

        When an idempotency key is supplied, an existing session with the
        same key and tenant/checkout scope is returned instead of creating
        another session.
        """
        if not checkout:
            raise ValidationError(
                {"checkout": "A payment link checkout is required."}
            )

        if idempotency_key:
            existing = cls.SELECTOR.get_by_idempotency_key(
                idempotency_key,
                organization_id=checkout.organization_id,
                context_id=checkout.context_id,
                checkout_id=checkout.pk,
            )
            if existing is not None:
                return existing, False

        session = cls.MODEL(
            checkout=checkout,
            organization_id=checkout.organization_id,
            context_id=checkout.context_id,
            session_key=session_key,
            expires_at=expires_at,
            customer_type=customer_type,
            customer_id=customer_id,
            idempotency_key=idempotency_key,
            customer_email=customer_email,
            customer_name=customer_name,
            customer_phone=customer_phone,
            customer_note=customer_note,
            customer_information=customer_information or {},
            billing_address=billing_address or {},
            shipping_address=shipping_address or {},
            form_data=form_data or {},
            amount=amount,
            currency=currency,
            metadata=metadata or {},
        )
        session.full_clean()

        try:
            session.save(force_insert=True)
        except IntegrityError:
            # A concurrent request may have created the idempotent session
            # after the initial lookup.
            if idempotency_key:
                existing = cls.SELECTOR.get_by_idempotency_key(
                    idempotency_key,
                    organization_id=checkout.organization_id,
                    context_id=checkout.context_id,
                    checkout_id=checkout.pk,
                )
                if existing is not None:
                    return existing, False
            raise

        return session, True

    @classmethod
    def get_session(
        cls,
        session_id,
        *,
        organization_id=None,
        context_id=None,
    ):
        """Retrieve a session within the supplied tenant scope."""
        return cls.SELECTOR.get_by_id(
            session_id,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_session_by_key(
        cls,
        session_key,
        *,
        organization_id=None,
        context_id=None,
    ):
        """Retrieve a session using its public session key."""
        return cls.SELECTOR.get_by_session_key(
            session_key,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_session_by_idempotency_key(
        cls,
        idempotency_key,
        *,
        organization_id,
        context_id=None,
        checkout_id=None,
    ):
        """Retrieve a session associated with an idempotency key."""
        return cls.SELECTOR.get_by_idempotency_key(
            idempotency_key,
            organization_id=organization_id,
            context_id=context_id,
            checkout_id=checkout_id,
        )

    @classmethod
    def get_session_by_payment_reference(
        cls,
        payment_reference,
        *,
        organization_id,
        context_id=None,
    ):
        """Retrieve a session using its payment reference."""
        return cls.SELECTOR.get_by_payment_reference(
            payment_reference,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_session_by_payment_id(
        cls,
        payment_id,
        *,
        organization_id,
        context_id=None,
    ):
        """Retrieve a session using its payment UUID."""
        return cls.SELECTOR.get_by_payment_id(
            payment_id,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def update_session(cls, session, **attributes):
        """
        Update permitted session attributes.

        Lifecycle, tenant, identity, and creation fields must be changed
        through their dedicated business operations.
        """
        if not attributes:
            return session

        protected = cls.PROTECTED_FIELDS.intersection(attributes)
        if protected:
            raise ValidationError(
                {
                    field: "This field cannot be updated directly."
                    for field in sorted(protected)
                }
            )

        unknown = set(attributes) - {
            field.name for field in cls.MODEL._meta.concrete_fields
        }
        if unknown:
            raise ValidationError(
                {
                    field: "Unknown checkout session field."
                    for field in sorted(unknown)
                }
            )

        for field_name, value in attributes.items():
            if field_name in cls.JSON_OBJECT_FIELDS and value is None:
                value = {}

            setattr(session, field_name, value)

        session.full_clean()
        cls._save(session, *attributes.keys())
        return session

    @classmethod
    def update_customer_information(cls, session, **customer_data):
        """Update customer-provided identity and information fields."""
        invalid_fields = set(customer_data) - cls.CUSTOMER_FIELDS
        if invalid_fields:
            raise ValidationError(
                {
                    field: "This is not a supported customer information field."
                    for field in sorted(invalid_fields)
                }
            )

        if not customer_data:
            return session

        for field_name, value in customer_data.items():
            setattr(session, field_name, value)

        cls._record_activity(session)
        session.full_clean()
        cls._save(session, *customer_data.keys(), "last_activity_at")
        return session

    @classmethod
    def update_addresses(
        cls,
        session,
        *,
        billing_address=None,
        shipping_address=None,
    ):
        """Update billing and/or shipping address data."""
        updates = {}

        if billing_address is not None:
            updates["billing_address"] = billing_address

        if shipping_address is not None:
            updates["shipping_address"] = shipping_address

        if not updates:
            return session

        for field_name, value in updates.items():
            if not isinstance(value, dict):
                raise ValidationError(
                    {field_name: "This value must be a valid JSON object."}
                )
            setattr(session, field_name, value)

        cls._record_activity(session)
        session.full_clean()
        cls._save(session, *updates.keys(), "last_activity_at")
        return session

    @classmethod
    def update_form_data(cls, session, form_data):
        """Replace the session's submitted form data."""
        if not isinstance(form_data, dict):
            raise ValidationError(
                {"form_data": "This value must be a valid JSON object."}
            )

        session.form_data = form_data
        cls._record_activity(session)
        session.full_clean()
        cls._save(session, "form_data", "last_activity_at")
        return session

    @classmethod
    def merge_form_data(cls, session, form_data):
        """Merge submitted values into the existing form data."""
        if not isinstance(form_data, dict):
            raise ValidationError(
                {"form_data": "This value must be a valid JSON object."}
            )

        session.form_data = {
            **(session.form_data or {}),
            **form_data,
        }
        cls._record_activity(session)
        session.full_clean()
        cls._save(session, "form_data", "last_activity_at")
        return session

    @classmethod
    def update_current_step(cls, session, current_step):
        """Move an open session to a valid checkout step."""
        if current_step not in cls.MODEL.Step.values:
            raise ValidationError(
                {"current_step": "Select a valid checkout session step."}
            )

        if not session.is_open:
            raise ValidationError(
                {"status": "A closed checkout session cannot change steps."}
            )

        if session.is_expired:
            raise ValidationError(
                {"status": "An expired checkout session cannot change steps."}
            )

        session.current_step = current_step
        cls._record_activity(session)
        cls._save(session, "current_step", "last_activity_at")
        return session

    @classmethod
    def start_session(cls, session):
        """Start a newly created checkout session."""
        session.mark_started()
        cls._save(session, "status", "started_at", "last_activity_at")
        return session

    @classmethod
    def mark_pending_payment(cls, session):
        """Move an active session into the pending-payment state."""
        session.mark_pending_payment()
        cls._save(session, "status", "last_activity_at")
        return session

    @classmethod
    def complete_session(
        cls,
        session,
        *,
        payment_reference=None,
        payment_id=None,
    ):
        """Complete a session after its payment has been confirmed."""
        session.mark_completed()

        update_fields = [
            "status",
            "completed_at",
            "current_step",
            "last_activity_at",
        ]

        if payment_reference is not None:
            session.payment_reference = payment_reference
            update_fields.append("payment_reference")

        if payment_id is not None:
            session.payment_id = payment_id
            update_fields.append("payment_id")

        cls._save(session, *update_fields)
        return session

    @classmethod
    def fail_session(
        cls,
        session,
        *,
        failure_code="",
        failure_message="",
    ):
        """Mark a non-terminal session as failed."""
        session.mark_failed(
            failure_code=failure_code,
            failure_message=failure_message,
        )
        cls._save(
            session,
            "status",
            "failure_code",
            "failure_message",
            "last_activity_at",
        )
        return session

    @classmethod
    def cancel_session(cls, session):
        """Cancel a non-terminal checkout session."""
        session.mark_cancelled()
        cls._save(
            session,
            "status",
            "cancelled_at",
            "last_activity_at",
        )
        return session

    @classmethod
    def expire_session(cls, session):
        """Mark an open session as expired after its expiration time."""
        session.mark_expired()
        cls._save(session, "status", "last_activity_at")
        return session

    @classmethod
    def record_activity(cls, session):
        """Record customer activity on an open, unexpired session."""
        session.record_activity()
        cls._save(session, "last_activity_at")
        return session

    @classmethod
    def record_terms_acceptance(cls, session, *, accepted):
        """Record or revoke the customer's terms acceptance."""
        session.record_terms_acceptance(accepted=accepted)
        session.full_clean()
        cls._save(
            session,
            "acceptance_records",
            "terms_accepted_at",
            "last_activity_at",
        )
        return session

    @classmethod
    def record_privacy_policy_acceptance(cls, session, *, accepted):
        """Record or revoke the customer's privacy policy acceptance."""
        session.record_privacy_policy_acceptance(accepted=accepted)
        session.full_clean()
        cls._save(
            session,
            "acceptance_records",
            "privacy_policy_accepted_at",
            "last_activity_at",
        )
        return session

    @classmethod
    def set_payment_details(
        cls,
        session,
        *,
        payment_reference=None,
        payment_id=None,
        amount=None,
        currency=None,
    ):
        """Set or update payment identifiers and the checkout amount."""
        if not session.is_open:
            raise ValidationError(
                {"status": "Payment details cannot be changed on a closed session."}
            )

        updates = {}

        if payment_reference is not None:
            updates["payment_reference"] = payment_reference

        if payment_id is not None:
            updates["payment_id"] = payment_id

        if amount is not None:
            updates["amount"] = amount

        if currency is not None:
            updates["currency"] = currency

        if not updates:
            return session

        for field_name, value in updates.items():
            setattr(session, field_name, value)

        session.full_clean()
        cls._save(session, *updates.keys())
        return session

    @classmethod
    def extend_expiration(cls, session, *, expires_at=None, duration=None):
        """Extend an open session's expiration time."""
        if not session.is_open:
            raise ValidationError(
                {"status": "Only open sessions can have their expiration extended."}
            )

        if expires_at is not None and duration is not None:
            raise ValidationError(
                {
                    "expires_at": (
                        "Provide either an expiration timestamp or a duration, "
                        "not both."
                    )
                }
            )

        if expires_at is None:
            if duration is None:
                raise ValidationError(
                    {"expires_at": "An expiration timestamp or duration is required."}
                )

            if not isinstance(duration, timedelta) or duration <= timedelta(0):
                raise ValidationError(
                    {"duration": "The extension duration must be positive."}
                )

            expires_at = max(session.expires_at, timezone.now()) + duration

        if expires_at <= timezone.now():
            raise ValidationError(
                {"expires_at": "The new expiration time must be in the future."}
            )

        session.expires_at = expires_at
        session.full_clean()
        cls._save(session, "expires_at")
        return session

    @classmethod
    def can_continue(cls, session):
        """Check whether the checkout session can continue."""
        return session.can_continue()

    @classmethod
    def can_accept_payment(cls, session):
        """Check whether the session can currently accept payment."""
        return session.can_accept_payment()

    @classmethod
    def get_customer_data(cls, session):
        """Return the customer's checkout information."""
        return session.get_customer_data()

    @classmethod
    def get_acceptance_summary(cls, session):
        """Return the session's terms and privacy acceptance summary."""
        return session.get_acceptance_summary()

    @classmethod
    def get_session_summary(cls, session):
        """Return a compact representation of the checkout session."""
        return session.get_session_summary()

    @classmethod
    def get_for_checkout(
        cls,
        checkout_id,
        *,
        organization_id,
        context_id=None,
    ):
        return cls.SELECTOR.get_for_checkout(
            checkout_id,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_for_customer(
        cls,
        customer_id,
        *,
        organization_id,
        context_id=None,
    ):
        return cls.SELECTOR.get_for_customer(
            customer_id,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_for_customer_email(
        cls,
        customer_email,
        *,
        organization_id,
        context_id=None,
    ):
        return cls.SELECTOR.get_for_customer_email(
            customer_email,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_by_status(
        cls,
        status,
        *,
        organization_id,
        context_id=None,
    ):
        return cls.SELECTOR.get_by_status(
            status,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_open_sessions(
        cls,
        *,
        organization_id,
        context_id=None,
        checkout_id=None,
    ):
        return cls.SELECTOR.get_open_sessions(
            organization_id=organization_id,
            context_id=context_id,
            checkout_id=checkout_id,
        )

    @classmethod
    def get_terminal_sessions(
        cls,
        *,
        organization_id,
        context_id=None,
        checkout_id=None,
    ):
        return cls.SELECTOR.get_terminal_sessions(
            organization_id=organization_id,
            context_id=context_id,
            checkout_id=checkout_id,
        )

    @classmethod
    def get_expired_open_sessions(
        cls,
        *,
        organization_id=None,
        context_id=None,
        checkout_id=None,
        as_of=None,
    ):
        return cls.SELECTOR.get_expired_open_sessions(
            organization_id=organization_id,
            context_id=context_id,
            checkout_id=checkout_id,
            as_of=as_of,
        )

    @classmethod
    def get_expiring_sessions(
        cls,
        *,
        organization_id,
        context_id=None,
        within,
        as_of=None,
    ):
        return cls.SELECTOR.get_expiring_sessions(
            organization_id=organization_id,
            context_id=context_id,
            within=within,
            as_of=as_of,
        )

    @classmethod
    def get_pending_payment_sessions(
        cls,
        *,
        organization_id,
        context_id=None,
        checkout_id=None,
    ):
        return cls.SELECTOR.get_pending_payment_sessions(
            organization_id=organization_id,
            context_id=context_id,
            checkout_id=checkout_id,
        )

    @classmethod
    def get_completed_sessions(
        cls,
        *,
        organization_id,
        context_id=None,
        checkout_id=None,
    ):
        return cls.SELECTOR.get_completed_sessions(
            organization_id=organization_id,
            context_id=context_id,
            checkout_id=checkout_id,
        )

    @classmethod
    def get_failed_sessions(
        cls,
        *,
        organization_id,
        context_id=None,
        checkout_id=None,
    ):
        return cls.SELECTOR.get_failed_sessions(
            organization_id=organization_id,
            context_id=context_id,
            checkout_id=checkout_id,
        )

    @classmethod
    def get_cancelled_sessions(
        cls,
        *,
        organization_id,
        context_id=None,
        checkout_id=None,
    ):
        return cls.SELECTOR.get_cancelled_sessions(
            organization_id=organization_id,
            context_id=context_id,
            checkout_id=checkout_id,
        )

    @classmethod
    def get_guest_sessions(
        cls,
        *,
        organization_id,
        context_id=None,
        checkout_id=None,
    ):
        return cls.SELECTOR.get_guest_sessions(
            organization_id=organization_id,
            context_id=context_id,
            checkout_id=checkout_id,
        )

    @classmethod
    def get_registered_customer_sessions(
        cls,
        *,
        organization_id,
        context_id=None,
        checkout_id=None,
    ):
        return cls.SELECTOR.get_registered_customer_sessions(
            organization_id=organization_id,
            context_id=context_id,
            checkout_id=checkout_id,
        )

    @classmethod
    def search_sessions(
        cls,
        search_term,
        *,
        organization_id,
        context_id=None,
        checkout_id=None,
    ):
        return cls.SELECTOR.search(
            search_term,
            organization_id=organization_id,
            context_id=context_id,
            checkout_id=checkout_id,
        )

    @classmethod
    def filter_sessions(
        cls,
        *,
        organization_id,
        context_id=None,
        checkout_id=None,
        customer_id=None,
        customer_email=None,
        customer_type=None,
        status=None,
        current_step=None,
        payment_reference=None,
        payment_id=None,
        created_after=None,
        created_before=None,
        expires_after=None,
        expires_before=None,
        completed_after=None,
        completed_before=None,
    ):
        return cls.SELECTOR.filter_sessions(
            organization_id=organization_id,
            context_id=context_id,
            checkout_id=checkout_id,
            customer_id=customer_id,
            customer_email=customer_email,
            customer_type=customer_type,
            status=status,
            current_step=current_step,
            payment_reference=payment_reference,
            payment_id=payment_id,
            created_after=created_after,
            created_before=created_before,
            expires_after=expires_after,
            expires_before=expires_before,
            completed_after=completed_after,
            completed_before=completed_before,
        )

    @classmethod
    def get_recent_sessions(
        cls,
        *,
        organization_id,
        context_id=None,
        limit=20,
        checkout_id=None,
    ):
        return cls.SELECTOR.get_recent_sessions(
            organization_id=organization_id,
            context_id=context_id,
            limit=limit,
            checkout_id=checkout_id,
        )

    @classmethod
    def count_by_status(
        cls,
        *,
        organization_id,
        context_id=None,
        checkout_id=None,
    ):
        return cls.SELECTOR.count_by_status(
            organization_id=organization_id,
            context_id=context_id,
            checkout_id=checkout_id,
        )

    @classmethod
    def get_session_statistics(
        cls,
        *,
        organization_id,
        context_id=None,
        checkout_id=None,
        created_after=None,
        created_before=None,
    ):
        return cls.SELECTOR.get_session_statistics(
            organization_id=organization_id,
            context_id=context_id,
            checkout_id=checkout_id,
            created_after=created_after,
            created_before=created_before,
        )

    @classmethod
    def _record_activity(cls, session):
        """Update activity time without changing the session's lifecycle."""
        if not session.is_open:
            raise ValidationError(
                {"status": "Activity cannot be recorded on a closed session."}
            )

        if session.is_expired:
            raise ValidationError(
                {"status": "Activity cannot be recorded on an expired session."}
            )

        session.last_activity_at = timezone.now()

    @classmethod
    def _save(cls, session, *field_names):
        """
        Persist explicitly changed fields while keeping updated_at current.

        An empty field list performs a normal model save.
        """
        if field_names:
            update_fields = set(field_names)
            update_fields.add("updated_at")
            session.save(update_fields=update_fields)
        else:
            session.save()

        return session