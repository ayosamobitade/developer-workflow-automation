from datetime import timedelta

from django.db.models import Q, QuerySet
from django.utils import timezone

from core.finance.payment_providers.models.provider_audit.payment_provider_verification import (
    PaymentProviderVerification,
)


class PaymentProviderVerificationSelector:
    """Query and retrieval operations for payment provider verifications."""

    model = PaymentProviderVerification

    @classmethod
    def get_queryset(cls) -> QuerySet:
        """Return the base queryset with the provider relationship loaded."""
        return cls.model.objects.select_related(
            "provider",
            "provider__provider_type",
        )

    @classmethod
    def get_by_id(cls, verification_id):
        """Retrieve a verification by its primary key."""
        return cls.get_queryset().filter(pk=verification_id).first()

    @classmethod
    def get_by_reference(cls, reference):
        """Retrieve a verification by its external or internal reference."""
        if not reference:
            return None

        return (
            cls.get_queryset()
            .filter(reference=reference.strip())
            .first()
        )

    @classmethod
    def get_by_provider_and_reference(cls, provider, reference):
        """Retrieve a verification for a provider using its reference."""
        if not reference:
            return None

        provider_id = getattr(provider, "pk", provider)

        return (
            cls.get_queryset()
            .filter(
                provider_id=provider_id,
                reference=reference.strip(),
            )
            .first()
        )

    @classmethod
    def get_all(cls):
        """Return all verification records."""
        return cls.get_queryset()

    @classmethod
    def get_for_provider(cls, provider):
        """Return all verification records belonging to a provider."""
        provider_id = getattr(provider, "pk", provider)

        return cls.get_queryset().filter(provider_id=provider_id)

    @classmethod
    def get_current_for_provider(cls, provider):
        """Return current verification records for a provider."""
        provider_id = getattr(provider, "pk", provider)

        return cls.get_queryset().filter(
            provider_id=provider_id,
            is_current=True,
            is_active=True,
        )

    @classmethod
    def get_current_by_type(cls, provider, verification_type, environment=None):
        """Retrieve the current verification for a provider and type."""
        provider_id = getattr(provider, "pk", provider)

        queryset = cls.get_queryset().filter(
            provider_id=provider_id,
            verification_type=verification_type,
            is_current=True,
            is_active=True,
        )

        if environment is not None:
            queryset = queryset.filter(environment=environment)

        return queryset

    @classmethod
    def get_latest_for_provider(cls, provider):
        """Retrieve the most recently created verification for a provider."""
        provider_id = getattr(provider, "pk", provider)

        return (
            cls.get_queryset()
            .filter(provider_id=provider_id)
            .order_by("-created_at")
            .first()
        )

    @classmethod
    def get_by_status(cls, status):
        """Return verifications matching a status."""
        return cls.get_queryset().filter(status=status)

    @classmethod
    def get_by_type(cls, verification_type):
        """Return verifications matching a verification type."""
        return cls.get_queryset().filter(
            verification_type=verification_type
        )

    @classmethod
    def get_by_environment(cls, environment):
        """Return verifications matching an environment."""
        return cls.get_queryset().filter(environment=environment)

    @classmethod
    def get_active(cls):
        """Return active verification records."""
        return cls.get_queryset().filter(is_active=True)

    @classmethod
    def get_inactive(cls):
        """Return inactive verification records."""
        return cls.get_queryset().filter(is_active=False)

    @classmethod
    def get_required(cls):
        """Return verification records required for provider operation."""
        return cls.get_queryset().filter(is_required=True)

    @classmethod
    def get_current(cls):
        """Return current verification records."""
        return cls.get_queryset().filter(
            is_current=True,
            is_active=True,
        )

    @classmethod
    def get_pending(cls):
        """Return pending verification records."""
        return cls.get_by_status(PaymentProviderVerification.Status.PENDING)

    @classmethod
    def get_in_progress(cls):
        """Return verification records currently being processed."""
        return cls.get_by_status(
            PaymentProviderVerification.Status.IN_PROGRESS
        )

    @classmethod
    def get_verified(cls):
        """Return successfully verified records."""
        return cls.get_by_status(
            PaymentProviderVerification.Status.VERIFIED
        )

    @classmethod
    def get_rejected(cls):
        """Return rejected verification records."""
        return cls.get_by_status(
            PaymentProviderVerification.Status.REJECTED
        )

    @classmethod
    def get_failed(cls):
        """Return failed verification records."""
        return cls.get_by_status(
            PaymentProviderVerification.Status.FAILED
        )

    @classmethod
    def get_expired(cls):
        """Return records explicitly marked as expired."""
        return cls.get_by_status(
            PaymentProviderVerification.Status.EXPIRED
        )

    @classmethod
    def get_requires_review(cls):
        """Return records awaiting manual or additional review."""
        return cls.get_by_status(
            PaymentProviderVerification.Status.REQUIRES_REVIEW
        )

    @classmethod
    def get_cancelled(cls):
        """Return cancelled verification records."""
        return cls.get_by_status(
            PaymentProviderVerification.Status.CANCELLED
        )

    @classmethod
    def get_requires_attention(cls):
        """Return records requiring attention."""
        return cls.get_queryset().filter(
            status__in=[
                PaymentProviderVerification.Status.REQUIRES_REVIEW,
                PaymentProviderVerification.Status.FAILED,
                PaymentProviderVerification.Status.REJECTED,
                PaymentProviderVerification.Status.EXPIRED,
            ]
        )

    @classmethod
    def get_successful(cls):
        """Return verified records whose expiry date has not passed."""
        now = timezone.now()

        return cls.get_queryset().filter(
            status=PaymentProviderVerification.Status.VERIFIED,
        ).filter(
            Q(expires_at__isnull=True) | Q(expires_at__gt=now)
        )

    @classmethod
    def get_expired_by_date(cls, at=None):
        """Return records whose expiry date has passed."""
        at = at or timezone.now()

        return cls.get_queryset().filter(
            expires_at__isnull=False,
            expires_at__lte=at,
        ).exclude(
            status=PaymentProviderVerification.Status.EXPIRED
        )

    @classmethod
    def get_expiring_soon(cls, within_days=30, at=None):
        """Return active records expiring within the specified number of days."""
        at = at or timezone.now()
        cutoff = at + timedelta(days=within_days)

        return cls.get_queryset().filter(
            is_active=True,
            expires_at__gt=at,
            expires_at__lte=cutoff,
        )

    @classmethod
    def get_due_for_review(cls, at=None):
        """Return active records whose next review is due."""
        at = at or timezone.now()

        return cls.get_queryset().filter(
            is_active=True,
            next_review_at__isnull=False,
            next_review_at__lte=at,
        )

    @classmethod
    def get_overdue_reviews(cls, at=None):
        """Return active records with overdue review dates."""
        at = at or timezone.now()

        return cls.get_due_for_review(at=at).exclude(
            status=PaymentProviderVerification.Status.CANCELLED
        )

    @classmethod
    def get_started(cls):
        """Return records for which processing has started."""
        return cls.get_queryset().filter(started_at__isnull=False)

    @classmethod
    def get_completed(cls):
        """Return records with a completion timestamp."""
        return cls.get_queryset().filter(completed_at__isnull=False)

    @classmethod
    def get_uncompleted(cls):
        """Return records without a completion timestamp."""
        return cls.get_queryset().filter(completed_at__isnull=True)

    @classmethod
    def get_by_verification_method(cls, verification_method):
        """Return records matching the verification method."""
        return cls.get_queryset().filter(
            verification_method=verification_method
        )

    @classmethod
    def get_by_reviewer(cls, reviewer):
        """Return records matching a reviewer identifier."""
        if not reviewer:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(reviewer__iexact=reviewer.strip())

    @classmethod
    def get_by_source(cls, source):
        """Return records matching their initiating source."""
        if not source:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(source__iexact=source.strip())

    @classmethod
    def get_by_score_range(cls, minimum=None, maximum=None):
        """Return records with scores within the supplied range."""
        queryset = cls.get_queryset().filter(score__isnull=False)

        if minimum is not None:
            queryset = queryset.filter(score__gte=minimum)

        if maximum is not None:
            queryset = queryset.filter(score__lte=maximum)

        return queryset

    @classmethod
    def get_high_scoring(cls, minimum=80):
        """Return records with a score at or above the supplied threshold."""
        return cls.get_queryset().filter(
            score__isnull=False,
            score__gte=minimum,
        )

    @classmethod
    def get_low_scoring(cls, maximum=50):
        """Return records with a score at or below the supplied threshold."""
        return cls.get_queryset().filter(
            score__isnull=False,
            score__lte=maximum,
        )

    @classmethod
    def search(cls, query):
        """Search verification records by reference, name, reviewer, or source."""
        if not query or not query.strip():
            return cls.get_queryset().none()

        query = query.strip()

        return cls.get_queryset().filter(
            Q(reference__icontains=query)
            | Q(name__icontains=query)
            | Q(description__icontains=query)
            | Q(reviewer__icontains=query)
            | Q(source__icontains=query)
            | Q(failure_reason__icontains=query)
        ).distinct()

    @classmethod
    def filter_records(
        cls,
        *,
        provider=None,
        verification_type=None,
        status=None,
        environment=None,
        verification_method=None,
        is_active=None,
        is_required=None,
        is_current=None,
        reference=None,
        reviewer=None,
        source=None,
        started_after=None,
        started_before=None,
        completed_after=None,
        completed_before=None,
        expires_after=None,
        expires_before=None,
        next_review_after=None,
        next_review_before=None,
        score_min=None,
        score_max=None,
    ):
        """Apply optional filters to verification records."""
        queryset = cls.get_queryset()

        if provider is not None:
            provider_id = getattr(provider, "pk", provider)
            queryset = queryset.filter(provider_id=provider_id)

        if verification_type is not None:
            queryset = queryset.filter(
                verification_type=verification_type
            )

        if status is not None:
            queryset = queryset.filter(status=status)

        if environment is not None:
            queryset = queryset.filter(environment=environment)

        if verification_method is not None:
            queryset = queryset.filter(
                verification_method=verification_method
            )

        if is_active is not None:
            queryset = queryset.filter(is_active=is_active)

        if is_required is not None:
            queryset = queryset.filter(is_required=is_required)

        if is_current is not None:
            queryset = queryset.filter(is_current=is_current)

        if reference:
            queryset = queryset.filter(reference__icontains=reference.strip())

        if reviewer:
            queryset = queryset.filter(reviewer__icontains=reviewer.strip())

        if source:
            queryset = queryset.filter(source__icontains=source.strip())

        if started_after is not None:
            queryset = queryset.filter(started_at__gte=started_after)

        if started_before is not None:
            queryset = queryset.filter(started_at__lte=started_before)

        if completed_after is not None:
            queryset = queryset.filter(completed_at__gte=completed_after)

        if completed_before is not None:
            queryset = queryset.filter(completed_at__lte=completed_before)

        if expires_after is not None:
            queryset = queryset.filter(expires_at__gte=expires_after)

        if expires_before is not None:
            queryset = queryset.filter(expires_at__lte=expires_before)

        if next_review_after is not None:
            queryset = queryset.filter(next_review_at__gte=next_review_after)

        if next_review_before is not None:
            queryset = queryset.filter(next_review_at__lte=next_review_before)

        if score_min is not None:
            queryset = queryset.filter(score__gte=score_min)

        if score_max is not None:
            queryset = queryset.filter(score__lte=score_max)

        return queryset

    @classmethod
    def get_for_provider_and_type(cls, provider, verification_type):
        """Return all records for a provider and verification type."""
        provider_id = getattr(provider, "pk", provider)

        return cls.get_queryset().filter(
            provider_id=provider_id,
            verification_type=verification_type,
        )

    @classmethod
    def get_for_provider_and_environment(cls, provider, environment):
        """Return records for a provider and environment."""
        provider_id = getattr(provider, "pk", provider)

        return cls.get_queryset().filter(
            provider_id=provider_id,
            environment=environment,
        )

    @classmethod
    def get_required_for_provider(cls, provider):
        """Return required active verifications for a provider."""
        provider_id = getattr(provider, "pk", provider)

        return cls.get_queryset().filter(
            provider_id=provider_id,
            is_required=True,
            is_active=True,
        )

    @classmethod
    def get_unresolved_for_provider(cls, provider):
        """Return non-completed verification records for a provider."""
        provider_id = getattr(provider, "pk", provider)

        return cls.get_queryset().filter(
            provider_id=provider_id,
            completed_at__isnull=True,
        ).exclude(
            status=PaymentProviderVerification.Status.CANCELLED
        )

    @classmethod
    def get_latest_by_type(cls, provider, verification_type):
        """Retrieve the latest record for a provider and verification type."""
        provider_id = getattr(provider, "pk", provider)

        return (
            cls.get_queryset()
            .filter(
                provider_id=provider_id,
                verification_type=verification_type,
            )
            .order_by("-created_at")
            .first()
        )

    @classmethod
    def get_count_by_status(cls, provider=None):
        """Return verification counts grouped by status."""
        from django.db.models import Count

        queryset = cls.model.objects.all()

        if provider is not None:
            provider_id = getattr(provider, "pk", provider)
            queryset = queryset.filter(provider_id=provider_id)

        return queryset.values("status").annotate(
            count=Count("id")
        ).order_by("status")

    @classmethod
    def get_count_by_type(cls, provider=None):
        """Return verification counts grouped by verification type."""
        from django.db.models import Count

        queryset = cls.model.objects.all()

        if provider is not None:
            provider_id = getattr(provider, "pk", provider)
            queryset = queryset.filter(provider_id=provider_id)

        return queryset.values("verification_type").annotate(
            count=Count("id")
        ).order_by("verification_type")

    @classmethod
    def get_count_by_environment(cls, provider=None):
        """Return verification counts grouped by environment."""
        from django.db.models import Count

        queryset = cls.model.objects.all()

        if provider is not None:
            provider_id = getattr(provider, "pk", provider)
            queryset = queryset.filter(provider_id=provider_id)

        return queryset.values("environment").annotate(
            count=Count("id")
        ).order_by("environment")

    @classmethod
    def get_provider_summary(cls, provider):
        """Return aggregate verification statistics for a provider."""
        from django.db.models import Avg, Count

        provider_id = getattr(provider, "pk", provider)
        queryset = cls.model.objects.filter(provider_id=provider_id)

        return queryset.aggregate(
            total=Count("id"),
            active=Count("id", filter=Q(is_active=True)),
            current=Count("id", filter=Q(is_current=True)),
            required=Count("id", filter=Q(is_required=True)),
            verified=Count(
                "id",
                filter=Q(status=PaymentProviderVerification.Status.VERIFIED),
            ),
            pending=Count(
                "id",
                filter=Q(status=PaymentProviderVerification.Status.PENDING),
            ),
            failed=Count(
                "id",
                filter=Q(status=PaymentProviderVerification.Status.FAILED),
            ),
            rejected=Count(
                "id",
                filter=Q(status=PaymentProviderVerification.Status.REJECTED),
            ),
            average_score=Avg("score"),
        )

    @classmethod
    def get_global_summary(cls):
        """Return aggregate verification statistics across all providers."""
        from django.db.models import Avg, Count

        queryset = cls.model.objects.all()

        return queryset.aggregate(
            total=Count("id"),
            active=Count("id", filter=Q(is_active=True)),
            current=Count("id", filter=Q(is_current=True)),
            required=Count("id", filter=Q(is_required=True)),
            verified=Count(
                "id",
                filter=Q(status=PaymentProviderVerification.Status.VERIFIED),
            ),
            pending=Count(
                "id",
                filter=Q(status=PaymentProviderVerification.Status.PENDING),
            ),
            failed=Count(
                "id",
                filter=Q(status=PaymentProviderVerification.Status.FAILED),
            ),
            rejected=Count(
                "id",
                filter=Q(status=PaymentProviderVerification.Status.REJECTED),
            ),
            average_score=Avg("score"),
        )