from django.db.models import Q
from django.utils import timezone

from core.finance.payment_links.models.checkout.payment_link_checkout_session import (
    PaymentLinkCheckoutSession,
)


class PaymentLinkCheckoutSessionSelector:
    """Optimized read queries for payment link checkout sessions."""

    @staticmethod
    def get_queryset(*, organization_id=None, context_id=None):
        """
        Return the base queryset, optionally scoped to an organization and context.

        Checkout is selected eagerly because session lifecycle operations and
        availability checks commonly access its configuration.
        """
        queryset = PaymentLinkCheckoutSession.objects.select_related(
            "checkout",
        )

        if organization_id is not None:
            queryset = queryset.filter(organization_id=organization_id)

        if context_id is not None:
            queryset = queryset.filter(context_id=context_id)

        return queryset

    @staticmethod
    def get_by_id(session_id, *, organization_id=None, context_id=None):
        """Retrieve a checkout session by its UUID."""
        queryset = PaymentLinkCheckoutSessionSelector.get_queryset(
            organization_id=organization_id,
            context_id=context_id,
        )
        return queryset.filter(pk=session_id).first()

    @staticmethod
    def get_by_session_key(session_key, *, organization_id=None, context_id=None):
        """Retrieve a checkout session using its public session key."""
        queryset = PaymentLinkCheckoutSessionSelector.get_queryset(
            organization_id=organization_id,
            context_id=context_id,
        )
        return queryset.filter(session_key=session_key).first()

    @staticmethod
    def get_by_idempotency_key(
        idempotency_key,
        *,
        organization_id,
        context_id=None,
        checkout_id=None,
    ):
        """Retrieve a session associated with an idempotency key."""
        queryset = PaymentLinkCheckoutSessionSelector.get_queryset(
            organization_id=organization_id,
            context_id=context_id,
        ).filter(idempotency_key=idempotency_key)

        if checkout_id is not None:
            queryset = queryset.filter(checkout_id=checkout_id)

        return queryset.first()

    @staticmethod
    def get_by_payment_reference(
        payment_reference,
        *,
        organization_id,
        context_id=None,
    ):
        """Retrieve a session by its payment reference."""
        queryset = PaymentLinkCheckoutSessionSelector.get_queryset(
            organization_id=organization_id,
            context_id=context_id,
        )
        return queryset.filter(payment_reference=payment_reference).first()

    @staticmethod
    def get_by_payment_id(
        payment_id,
        *,
        organization_id,
        context_id=None,
    ):
        """Retrieve a session by its associated payment UUID."""
        queryset = PaymentLinkCheckoutSessionSelector.get_queryset(
            organization_id=organization_id,
            context_id=context_id,
        )
        return queryset.filter(payment_id=payment_id).first()

    @staticmethod
    def get_for_checkout(
        checkout_id,
        *,
        organization_id,
        context_id=None,
    ):
        """Return all sessions belonging to a checkout configuration."""
        return (
            PaymentLinkCheckoutSessionSelector.get_queryset(
                organization_id=organization_id,
                context_id=context_id,
            )
            .filter(checkout_id=checkout_id)
            .order_by("-created_at")
        )

    @staticmethod
    def get_for_customer(
        customer_id,
        *,
        organization_id,
        context_id=None,
    ):
        """Return sessions belonging to a registered customer."""
        return (
            PaymentLinkCheckoutSessionSelector.get_queryset(
                organization_id=organization_id,
                context_id=context_id,
            )
            .filter(
                customer_id=customer_id,
                customer_type=PaymentLinkCheckoutSession.CustomerType.REGISTERED,
            )
            .order_by("-created_at")
        )

    @staticmethod
    def get_for_customer_email(
        customer_email,
        *,
        organization_id,
        context_id=None,
    ):
        """Return sessions associated with a customer email address."""
        return (
            PaymentLinkCheckoutSessionSelector.get_queryset(
                organization_id=organization_id,
                context_id=context_id,
            )
            .filter(customer_email__iexact=customer_email.strip())
            .order_by("-created_at")
        )

    @staticmethod
    def get_by_status(
        status,
        *,
        organization_id,
        context_id=None,
    ):
        """Return sessions matching a specific lifecycle status."""
        return (
            PaymentLinkCheckoutSessionSelector.get_queryset(
                organization_id=organization_id,
                context_id=context_id,
            )
            .filter(status=status)
            .order_by("-created_at")
        )

    @staticmethod
    def get_open_sessions(
        *,
        organization_id,
        context_id=None,
        checkout_id=None,
    ):
        """Return sessions that have not reached a terminal state."""
        queryset = PaymentLinkCheckoutSessionSelector.get_queryset(
            organization_id=organization_id,
            context_id=context_id,
        ).filter(
            status__in=[
                PaymentLinkCheckoutSession.Status.CREATED,
                PaymentLinkCheckoutSession.Status.IN_PROGRESS,
                PaymentLinkCheckoutSession.Status.PENDING_PAYMENT,
            ]
        )

        if checkout_id is not None:
            queryset = queryset.filter(checkout_id=checkout_id)

        return queryset.order_by("expires_at", "-created_at")

    @staticmethod
    def get_terminal_sessions(
        *,
        organization_id,
        context_id=None,
        checkout_id=None,
    ):
        """Return sessions that have reached a terminal state."""
        queryset = PaymentLinkCheckoutSessionSelector.get_queryset(
            organization_id=organization_id,
            context_id=context_id,
        ).filter(
            status__in=[
                PaymentLinkCheckoutSession.Status.COMPLETED,
                PaymentLinkCheckoutSession.Status.FAILED,
                PaymentLinkCheckoutSession.Status.CANCELLED,
                PaymentLinkCheckoutSession.Status.EXPIRED,
            ]
        )

        if checkout_id is not None:
            queryset = queryset.filter(checkout_id=checkout_id)

        return queryset.order_by("-created_at")

    @staticmethod
    def get_expired_open_sessions(
        *,
        organization_id=None,
        context_id=None,
        checkout_id=None,
        as_of=None,
    ):
        """
        Return open sessions whose expiration time has passed.

        These sessions have not necessarily had their status updated to EXPIRED.
        """
        as_of = as_of or timezone.now()

        queryset = PaymentLinkCheckoutSessionSelector.get_queryset(
            organization_id=organization_id,
            context_id=context_id,
        ).filter(
            status__in=[
                PaymentLinkCheckoutSession.Status.CREATED,
                PaymentLinkCheckoutSession.Status.IN_PROGRESS,
                PaymentLinkCheckoutSession.Status.PENDING_PAYMENT,
            ],
            expires_at__lte=as_of,
        )

        if checkout_id is not None:
            queryset = queryset.filter(checkout_id=checkout_id)

        return queryset.order_by("expires_at")

    @staticmethod
    def get_expiring_sessions(
        *,
        organization_id,
        context_id=None,
        within,
        as_of=None,
    ):
        """Return open sessions expiring within a supplied duration."""
        as_of = as_of or timezone.now()
        expiration_limit = as_of + within

        return (
            PaymentLinkCheckoutSessionSelector.get_queryset(
                organization_id=organization_id,
                context_id=context_id,
            )
            .filter(
                status__in=[
                    PaymentLinkCheckoutSession.Status.CREATED,
                    PaymentLinkCheckoutSession.Status.IN_PROGRESS,
                    PaymentLinkCheckoutSession.Status.PENDING_PAYMENT,
                ],
                expires_at__gt=as_of,
                expires_at__lte=expiration_limit,
            )
            .order_by("expires_at")
        )

    @staticmethod
    def get_pending_payment_sessions(
        *,
        organization_id,
        context_id=None,
        checkout_id=None,
    ):
        """Return sessions awaiting payment."""
        queryset = PaymentLinkCheckoutSessionSelector.get_queryset(
            organization_id=organization_id,
            context_id=context_id,
        ).filter(status=PaymentLinkCheckoutSession.Status.PENDING_PAYMENT)

        if checkout_id is not None:
            queryset = queryset.filter(checkout_id=checkout_id)

        return queryset.order_by("-created_at")

    @staticmethod
    def get_completed_sessions(
        *,
        organization_id,
        context_id=None,
        checkout_id=None,
    ):
        """Return successfully completed sessions."""
        queryset = PaymentLinkCheckoutSessionSelector.get_queryset(
            organization_id=organization_id,
            context_id=context_id,
        ).filter(status=PaymentLinkCheckoutSession.Status.COMPLETED)

        if checkout_id is not None:
            queryset = queryset.filter(checkout_id=checkout_id)

        return queryset.order_by("-completed_at", "-created_at")

    @staticmethod
    def get_failed_sessions(
        *,
        organization_id,
        context_id=None,
        checkout_id=None,
    ):
        """Return sessions that failed during checkout or payment."""
        queryset = PaymentLinkCheckoutSessionSelector.get_queryset(
            organization_id=organization_id,
            context_id=context_id,
        ).filter(status=PaymentLinkCheckoutSession.Status.FAILED)

        if checkout_id is not None:
            queryset = queryset.filter(checkout_id=checkout_id)

        return queryset.order_by("-created_at")

    @staticmethod
    def get_cancelled_sessions(
        *,
        organization_id,
        context_id=None,
        checkout_id=None,
    ):
        """Return cancelled checkout sessions."""
        queryset = PaymentLinkCheckoutSessionSelector.get_queryset(
            organization_id=organization_id,
            context_id=context_id,
        ).filter(status=PaymentLinkCheckoutSession.Status.CANCELLED)

        if checkout_id is not None:
            queryset = queryset.filter(checkout_id=checkout_id)

        return queryset.order_by("-cancelled_at", "-created_at")

    @staticmethod
    def get_guest_sessions(
        *,
        organization_id,
        context_id=None,
        checkout_id=None,
    ):
        """Return sessions created for guest customers."""
        queryset = PaymentLinkCheckoutSessionSelector.get_queryset(
            organization_id=organization_id,
            context_id=context_id,
        ).filter(customer_type=PaymentLinkCheckoutSession.CustomerType.GUEST)

        if checkout_id is not None:
            queryset = queryset.filter(checkout_id=checkout_id)

        return queryset.order_by("-created_at")

    @staticmethod
    def get_registered_customer_sessions(
        *,
        organization_id,
        context_id=None,
        checkout_id=None,
    ):
        """Return sessions created for registered customers."""
        queryset = PaymentLinkCheckoutSessionSelector.get_queryset(
            organization_id=organization_id,
            context_id=context_id,
        ).filter(
            customer_type=PaymentLinkCheckoutSession.CustomerType.REGISTERED,
            customer_id__isnull=False,
        )

        if checkout_id is not None:
            queryset = queryset.filter(checkout_id=checkout_id)

        return queryset.order_by("-created_at")

    @staticmethod
    def search(
        search_term,
        *,
        organization_id,
        context_id=None,
        checkout_id=None,
    ):
        """Search sessions by customer and payment identifiers."""
        search_term = (search_term or "").strip()

        queryset = PaymentLinkCheckoutSessionSelector.get_queryset(
            organization_id=organization_id,
            context_id=context_id,
        )

        if checkout_id is not None:
            queryset = queryset.filter(checkout_id=checkout_id)

        if not search_term:
            return queryset.none()

        return (
            queryset.filter(
                Q(customer_email__icontains=search_term)
                | Q(customer_name__icontains=search_term)
                | Q(customer_phone__icontains=search_term)
                | Q(session_key__icontains=search_term)
                | Q(payment_reference__icontains=search_term)
                | Q(idempotency_key__icontains=search_term)
            )
            .order_by("-created_at")
        )

    @staticmethod
    def filter_sessions(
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
        """Apply supported session filters without evaluating the queryset."""
        queryset = PaymentLinkCheckoutSessionSelector.get_queryset(
            organization_id=organization_id,
            context_id=context_id,
        )

        filters = {}

        if checkout_id is not None:
            filters["checkout_id"] = checkout_id

        if customer_id is not None:
            filters["customer_id"] = customer_id

        if customer_email:
            filters["customer_email__iexact"] = customer_email.strip()

        if customer_type is not None:
            filters["customer_type"] = customer_type

        if status is not None:
            filters["status"] = status

        if current_step is not None:
            filters["current_step"] = current_step

        if payment_reference:
            filters["payment_reference"] = payment_reference

        if payment_id is not None:
            filters["payment_id"] = payment_id

        if created_after is not None:
            filters["created_at__gte"] = created_after

        if created_before is not None:
            filters["created_at__lte"] = created_before

        if expires_after is not None:
            filters["expires_at__gte"] = expires_after

        if expires_before is not None:
            filters["expires_at__lte"] = expires_before

        if completed_after is not None:
            filters["completed_at__gte"] = completed_after

        if completed_before is not None:
            filters["completed_at__lte"] = completed_before

        return queryset.filter(**filters).order_by("-created_at")

    @staticmethod
    def get_recent_sessions(
        *,
        organization_id,
        context_id=None,
        limit=20,
        checkout_id=None,
    ):
        """Return the most recently created sessions."""
        queryset = PaymentLinkCheckoutSessionSelector.get_queryset(
            organization_id=organization_id,
            context_id=context_id,
        )

        if checkout_id is not None:
            queryset = queryset.filter(checkout_id=checkout_id)

        return queryset.order_by("-created_at")[:max(0, limit)]

    @staticmethod
    def count_by_status(
        *,
        organization_id,
        context_id=None,
        checkout_id=None,
    ):
        """Return counts grouped by lifecycle status."""
        from django.db.models import Count

        queryset = PaymentLinkCheckoutSessionSelector.get_queryset(
            organization_id=organization_id,
            context_id=context_id,
        )

        if checkout_id is not None:
            queryset = queryset.filter(checkout_id=checkout_id)

        return queryset.values("status").annotate(total=Count("id")).order_by(
            "status"
        )

    @staticmethod
    def get_session_statistics(
        *,
        organization_id,
        context_id=None,
        checkout_id=None,
        created_after=None,
        created_before=None,
    ):
        """Return aggregate session metrics for a tenant scope."""
        from django.db.models import Avg, Count, Max, Min, Sum

        queryset = PaymentLinkCheckoutSessionSelector.get_queryset(
            organization_id=organization_id,
            context_id=context_id,
        )

        if checkout_id is not None:
            queryset = queryset.filter(checkout_id=checkout_id)

        if created_after is not None:
            queryset = queryset.filter(created_at__gte=created_after)

        if created_before is not None:
            queryset = queryset.filter(created_at__lte=created_before)

        return queryset.aggregate(
            total_sessions=Count("id"),
            completed_sessions=Count(
                "id",
                filter=Q(status=PaymentLinkCheckoutSession.Status.COMPLETED),
            ),
            failed_sessions=Count(
                "id",
                filter=Q(status=PaymentLinkCheckoutSession.Status.FAILED),
            ),
            cancelled_sessions=Count(
                "id",
                filter=Q(status=PaymentLinkCheckoutSession.Status.CANCELLED),
            ),
            expired_sessions=Count(
                "id",
                filter=Q(status=PaymentLinkCheckoutSession.Status.EXPIRED),
            ),
            open_sessions=Count(
                "id",
                filter=Q(
                    status__in=[
                        PaymentLinkCheckoutSession.Status.CREATED,
                        PaymentLinkCheckoutSession.Status.IN_PROGRESS,
                        PaymentLinkCheckoutSession.Status.PENDING_PAYMENT,
                    ]
                ),
            ),
            total_amount=Sum("amount"),
            average_amount=Avg("amount"),
            earliest_session=Min("created_at"),
            latest_session=Max("created_at"),
        )