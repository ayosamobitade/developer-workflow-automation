from collections.abc import Mapping

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_audit.payment_provider_verification import (
    PaymentProviderVerification,
)
from core.finance.payment_providers.selectors.provider_audit.payment_provider_verification_selector import (
    PaymentProviderVerificationSelector,
)


class PaymentProviderVerificationService:
    """Business operations for payment provider verification records."""

    model = PaymentProviderVerification
    selector = PaymentProviderVerificationSelector

    MUTABLE_FIELDS = {
        "verification_type",
        "status",
        "environment",
        "verification_method",
        "reference",
        "name",
        "description",
        "requirements",
        "evidence",
        "result",
        "failure_reason",
        "reviewer",
        "source",
        "score",
        "started_at",
        "completed_at",
        "expires_at",
        "next_review_at",
        "is_active",
        "is_required",
        "is_current",
        "metadata",
    }

    TERMINAL_STATUSES = {
        PaymentProviderVerification.Status.VERIFIED,
        PaymentProviderVerification.Status.REJECTED,
        PaymentProviderVerification.Status.FAILED,
        PaymentProviderVerification.Status.EXPIRED,
    }

    COMPLETED_STATUSES = TERMINAL_STATUSES | {
        PaymentProviderVerification.Status.CANCELLED,
    }

    JSON_FIELDS = {
        "requirements",
        "evidence",
        "result",
        "metadata",
    }

    @classmethod
    def _normalize_data(cls, data=None, **kwargs):
        """Validate and normalize a mapping of model attributes."""
        if data is None:
            normalized = {}
        elif isinstance(data, Mapping):
            normalized = dict(data)
        else:
            raise ValidationError(
                {"data": "Verification data must be a mapping."}
            )

        normalized.update(kwargs)

        unsupported = set(normalized) - cls.MUTABLE_FIELDS
        if unsupported:
            raise ValidationError(
                {
                    "fields": (
                        "Unsupported verification fields: "
                        + ", ".join(sorted(unsupported))
                    )
                }
            )

        for field_name in cls.JSON_FIELDS:
            if field_name in normalized and normalized[field_name] is None:
                normalized[field_name] = {}

        return normalized

    @classmethod
    def _resolve_verification(cls, verification):
        """Resolve a persisted verification instance."""
        if isinstance(verification, cls.model):
            if verification.pk is None:
                raise ValidationError(
                    {"verification": "A persisted verification is required."}
                )

            try:
                return cls.selector.get_by_id(verification.pk)
            except (TypeError, ValueError):
                return None

        if verification is None:
            return None

        try:
            return cls.selector.get_by_id(verification)
        except (TypeError, ValueError):
            return None

    @classmethod
    def _require_verification(cls, verification):
        instance = cls._resolve_verification(verification)
        if instance is None:
            raise ValidationError(
                {"verification": "Payment provider verification was not found."}
            )
        return instance

    @classmethod
    def _save(cls, instance, update_fields=None):
        """Validate and persist a verification record."""
        instance.full_clean()
        instance.save(update_fields=update_fields)
        return instance

    @classmethod
    @transaction.atomic
    def create_verification(cls, provider, data=None, **kwargs):
        """Create a verification record for a payment provider."""
        if provider is None:
            raise ValidationError(
                {"provider": "A payment provider is required."}
            )

        attributes = cls._normalize_data(data, **kwargs)

        attributes.setdefault(
            "status",
            cls.model.Status.PENDING,
        )
        attributes.setdefault(
            "environment",
            cls.model.Environment.UNKNOWN,
        )
        attributes.setdefault(
            "verification_method",
            cls.model.VerificationMethod.MANUAL,
        )

        instance = cls.model(
            provider=provider,
            **attributes,
        )
        return cls._save(instance)

    @classmethod
    @transaction.atomic
    def update_verification(cls, verification, data=None, **kwargs):
        """Update mutable fields on an existing verification."""
        instance = cls._require_verification(verification)
        attributes = cls._normalize_data(data, **kwargs)

        for field_name, value in attributes.items():
            setattr(instance, field_name, value)

        return cls._save(instance)

    @classmethod
    @transaction.atomic
    def delete_verification(cls, verification):
        """Delete an existing verification record."""
        instance = cls._require_verification(verification)
        instance.delete()
        return True

    @classmethod
    def get_by_id(cls, verification_id):
        return cls.selector.get_by_id(verification_id)

    @classmethod
    def get_by_reference(cls, reference):
        return cls.selector.get_by_reference(reference)

    @classmethod
    def get_by_provider_and_reference(cls, provider, reference):
        return cls.selector.get_by_provider_and_reference(
            provider,
            reference,
        )

    @classmethod
    def get_all(cls):
        return cls.selector.get_all()

    @classmethod
    def get_for_provider(cls, provider):
        return cls.selector.get_for_provider(provider)

    @classmethod
    def get_current_for_provider(cls, provider):
        return cls.selector.get_current_for_provider(provider)

    @classmethod
    def get_current_by_type(
        cls,
        provider,
        verification_type,
        environment=None,
    ):
        return cls.selector.get_current_by_type(
            provider,
            verification_type,
            environment=environment,
        )

    @classmethod
    def get_latest_for_provider(cls, provider):
        return cls.selector.get_latest_for_provider(provider)

    @classmethod
    def get_latest_by_type(cls, provider, verification_type):
        return cls.selector.get_latest_by_type(
            provider,
            verification_type,
        )

    @classmethod
    @transaction.atomic
    def start_verification(cls, verification, started_at=None):
        """Move a pending or review-required verification into progress."""
        instance = cls._require_verification(verification)

        if instance.status not in {
            cls.model.Status.PENDING,
            cls.model.Status.REQUIRES_REVIEW,
        }:
            raise ValidationError(
                {
                    "status": (
                        "Only pending or review-required verifications "
                        "can be started."
                    )
                }
            )

        if instance.completed_at is not None:
            raise ValidationError(
                {"completed_at": "A completed verification cannot be restarted."}
            )

        instance.status = cls.model.Status.IN_PROGRESS
        instance.started_at = started_at or timezone.now()
        instance.completed_at = None
        instance.failure_reason = ""

        return cls._save(instance)

    @classmethod
    @transaction.atomic
    def complete_verification(
        cls,
        verification,
        *,
        status=PaymentProviderVerification.Status.VERIFIED,
        result=None,
        score=None,
        reviewer=None,
        failure_reason=None,
        completed_at=None,
        expires_at=None,
    ):
        """Complete a verification with a terminal outcome."""
        instance = cls._require_verification(verification)

        if status not in cls.TERMINAL_STATUSES:
            raise ValidationError(
                {
                    "status": (
                        "Completion status must be verified, rejected, "
                        "failed, or expired."
                    )
                }
            )

        completion_time = completed_at or timezone.now()

        if instance.started_at is None:
            instance.started_at = completion_time

        instance.status = status
        instance.completed_at = completion_time

        if result is not None:
            instance.result = result

        if score is not None:
            instance.score = score

        if reviewer is not None:
            instance.reviewer = reviewer

        if failure_reason is not None:
            instance.failure_reason = failure_reason

        if expires_at is not None:
            instance.expires_at = expires_at

        return cls._save(instance)

    @classmethod
    @transaction.atomic
    def mark_verified(
        cls,
        verification,
        *,
        result=None,
        score=None,
        reviewer=None,
        expires_at=None,
        completed_at=None,
    ):
        """Mark a verification as successfully verified."""
        return cls.complete_verification(
            verification,
            status=cls.model.Status.VERIFIED,
            result=result,
            score=score,
            reviewer=reviewer,
            expires_at=expires_at,
            completed_at=completed_at,
        )

    @classmethod
    @transaction.atomic
    def reject_verification(
        cls,
        verification,
        reason,
        *,
        reviewer=None,
        result=None,
        completed_at=None,
    ):
        """Reject a verification and record the reason."""
        if not reason or not str(reason).strip():
            raise ValidationError(
                {"failure_reason": "A rejection reason is required."}
            )

        return cls.complete_verification(
            verification,
            status=cls.model.Status.REJECTED,
            failure_reason=reason,
            reviewer=reviewer,
            result=result,
            completed_at=completed_at,
        )

    @classmethod
    @transaction.atomic
    def fail_verification(
        cls,
        verification,
        reason,
        *,
        reviewer=None,
        result=None,
        completed_at=None,
    ):
        """Mark a verification as failed and record the reason."""
        if not reason or not str(reason).strip():
            raise ValidationError(
                {"failure_reason": "A failure reason is required."}
            )

        return cls.complete_verification(
            verification,
            status=cls.model.Status.FAILED,
            failure_reason=reason,
            reviewer=reviewer,
            result=result,
            completed_at=completed_at,
        )

    @classmethod
    @transaction.atomic
    def expire_verification(
        cls,
        verification,
        *,
        completed_at=None,
        result=None,
    ):
        """Mark a verification as expired."""
        instance = cls._require_verification(verification)

        if instance.started_at is None:
            instance.started_at = instance.expires_at or timezone.now()

        return cls.complete_verification(
            instance,
            status=cls.model.Status.EXPIRED,
            completed_at=completed_at,
            result=result,
        )

    @classmethod
    @transaction.atomic
    def cancel_verification(
        cls,
        verification,
        *,
        reason=None,
        completed_at=None,
    ):
        """Cancel a verification that has not already been completed."""
        instance = cls._require_verification(verification)

        if instance.completed_at is not None:
            raise ValidationError(
                {"completed_at": "A completed verification cannot be cancelled."}
            )

        instance.status = cls.model.Status.CANCELLED
        instance.completed_at = completed_at or timezone.now()

        if reason is not None:
            instance.failure_reason = reason

        return cls._save(instance)

    @classmethod
    @transaction.atomic
    def require_review(cls, verification, *, next_review_at=None, reason=None):
        """Flag a verification for additional review."""
        instance = cls._require_verification(verification)

        if instance.completed_at is not None:
            raise ValidationError(
                {"completed_at": "A completed verification cannot be reviewed again."}
            )

        instance.status = cls.model.Status.REQUIRES_REVIEW

        if next_review_at is not None:
            instance.next_review_at = next_review_at

        if reason is not None:
            instance.failure_reason = reason

        return cls._save(instance)

    @classmethod
    @transaction.atomic
    def reactivate_verification(cls, verification):
        """Reactivate a verification record."""
        instance = cls._require_verification(verification)

        if instance.status == cls.model.Status.EXPIRED:
            raise ValidationError(
                {
                    "status": (
                        "An expired verification must be replaced with "
                        "a new verification record."
                    )
                }
            )

        instance.is_active = True
        instance.is_current = True

        return cls._save(instance)

    @classmethod
    @transaction.atomic
    def deactivate_verification(cls, verification):
        """Deactivate a verification and remove its current designation."""
        instance = cls._require_verification(verification)
        instance.is_active = False
        instance.is_current = False
        return cls._save(instance)

    @classmethod
    @transaction.atomic
    def set_current(cls, verification, *, is_current=True):
        """Set or clear the current designation for a verification."""
        instance = cls._require_verification(verification)

        if is_current and not instance.is_active:
            raise ValidationError(
                {"is_current": "An inactive verification cannot be current."}
            )

        instance.is_current = is_current
        return cls._save(instance)

    @classmethod
    @transaction.atomic
    def set_required(cls, verification, *, is_required=True):
        """Set whether a verification is required for provider operation."""
        instance = cls._require_verification(verification)
        instance.is_required = is_required
        return cls._save(instance)

    @classmethod
    @transaction.atomic
    def schedule_review(cls, verification, review_at):
        """Set the next review date for a verification."""
        if review_at is None:
            raise ValidationError(
                {"next_review_at": "A review date is required."}
            )

        instance = cls._require_verification(verification)
        instance.next_review_at = review_at
        return cls._save(instance)

    @classmethod
    @transaction.atomic
    def update_requirements(cls, verification, requirements, *, merge=False):
        """Replace or merge verification requirements."""
        if not isinstance(requirements, Mapping):
            raise ValidationError(
                {"requirements": "Requirements must be a mapping."}
            )

        instance = cls._require_verification(verification)
        if merge:
            instance.requirements = {
                **instance.requirements,
                **dict(requirements),
            }
        else:
            instance.requirements = dict(requirements)

        return cls._save(instance)

    @classmethod
    @transaction.atomic
    def update_evidence(cls, verification, evidence, *, merge=True):
        """Replace or merge evidence associated with a verification."""
        if not isinstance(evidence, Mapping):
            raise ValidationError(
                {"evidence": "Evidence must be a mapping."}
            )

        instance = cls._require_verification(verification)
        if merge:
            instance.evidence = {
                **instance.evidence,
                **dict(evidence),
            }
        else:
            instance.evidence = dict(evidence)

        return cls._save(instance)

    @classmethod
    @transaction.atomic
    def update_result(cls, verification, result, *, merge=False):
        """Replace or merge the structured verification result."""
        if not isinstance(result, Mapping):
            raise ValidationError(
                {"result": "Verification result must be a mapping."}
            )

        instance = cls._require_verification(verification)
        if merge:
            instance.result = {
                **instance.result,
                **dict(result),
            }
        else:
            instance.result = dict(result)

        return cls._save(instance)

    @classmethod
    @transaction.atomic
    def update_metadata(cls, verification, metadata, *, merge=True):
        """Replace or merge verification metadata."""
        if not isinstance(metadata, Mapping):
            raise ValidationError(
                {"metadata": "Metadata must be a mapping."}
            )

        instance = cls._require_verification(verification)
        if merge:
            instance.metadata = {
                **instance.metadata,
                **dict(metadata),
            }
        else:
            instance.metadata = dict(metadata)

        return cls._save(instance)

    @classmethod
    @transaction.atomic
    def set_score(cls, verification, score):
        """Set the verification score."""
        instance = cls._require_verification(verification)
        instance.score = score
        return cls._save(instance)

    @classmethod
    @transaction.atomic
    def assign_reviewer(cls, verification, reviewer):
        """Assign or update the verification reviewer."""
        instance = cls._require_verification(verification)
        instance.reviewer = reviewer or ""
        return cls._save(instance)

    @classmethod
    @transaction.atomic
    def create_many(cls, provider, records):
        """Create multiple verification records in one transaction."""
        if provider is None:
            raise ValidationError(
                {"provider": "A payment provider is required."}
            )

        if not isinstance(records, (list, tuple)):
            raise ValidationError(
                {"records": "Records must be supplied as a list or tuple."}
            )

        instances = []
        for record in records:
            attributes = cls._normalize_data(record)
            instance = cls.model(
                provider=provider,
                **attributes,
            )
            instance.full_clean()
            instances.append(instance)

        return cls.model.objects.bulk_create(instances)

    @classmethod
    def get_by_status(cls, status):
        return cls.selector.get_by_status(status)

    @classmethod
    def get_by_type(cls, verification_type):
        return cls.selector.get_by_type(verification_type)

    @classmethod
    def get_by_environment(cls, environment):
        return cls.selector.get_by_environment(environment)

    @classmethod
    def get_active(cls):
        return cls.selector.get_active()

    @classmethod
    def get_inactive(cls):
        return cls.selector.get_inactive()

    @classmethod
    def get_required(cls):
        return cls.selector.get_required()

    @classmethod
    def get_current(cls):
        return cls.selector.get_current()

    @classmethod
    def get_pending(cls):
        return cls.selector.get_pending()

    @classmethod
    def get_in_progress(cls):
        return cls.selector.get_in_progress()

    @classmethod
    def get_verified(cls):
        return cls.selector.get_verified()

    @classmethod
    def get_rejected(cls):
        return cls.selector.get_rejected()

    @classmethod
    def get_failed(cls):
        return cls.selector.get_failed()

    @classmethod
    def get_expired(cls):
        return cls.selector.get_expired()

    @classmethod
    def get_requires_review(cls):
        return cls.selector.get_requires_review()

    @classmethod
    def get_cancelled(cls):
        return cls.selector.get_cancelled()

    @classmethod
    def get_requires_attention(cls):
        return cls.selector.get_requires_attention()

    @classmethod
    def get_successful(cls):
        return cls.selector.get_successful()

    @classmethod
    def get_expired_by_date(cls, at=None):
        return cls.selector.get_expired_by_date(at=at)

    @classmethod
    def get_expiring_soon(cls, within_days=30, at=None):
        return cls.selector.get_expiring_soon(
            within_days=within_days,
            at=at,
        )

    @classmethod
    def get_due_for_review(cls, at=None):
        return cls.selector.get_due_for_review(at=at)

    @classmethod
    def get_overdue_reviews(cls, at=None):
        return cls.selector.get_overdue_reviews(at=at)

    @classmethod
    def get_started(cls):
        return cls.selector.get_started()

    @classmethod
    def get_completed(cls):
        return cls.selector.get_completed()

    @classmethod
    def get_uncompleted(cls):
        return cls.selector.get_uncompleted()

    @classmethod
    def get_by_verification_method(cls, verification_method):
        return cls.selector.get_by_verification_method(
            verification_method
        )

    @classmethod
    def get_by_reviewer(cls, reviewer):
        return cls.selector.get_by_reviewer(reviewer)

    @classmethod
    def get_by_source(cls, source):
        return cls.selector.get_by_source(source)

    @classmethod
    def get_by_score_range(cls, minimum=None, maximum=None):
        return cls.selector.get_by_score_range(
            minimum=minimum,
            maximum=maximum,
        )

    @classmethod
    def get_high_scoring(cls, minimum=80):
        return cls.selector.get_high_scoring(minimum=minimum)

    @classmethod
    def get_low_scoring(cls, maximum=50):
        return cls.selector.get_low_scoring(maximum=maximum)

    @classmethod
    def search(cls, query):
        return cls.selector.search(query)

    @classmethod
    def filter_records(cls, **filters):
        return cls.selector.filter_records(**filters)

    @classmethod
    def get_for_provider_and_type(cls, provider, verification_type):
        return cls.selector.get_for_provider_and_type(
            provider,
            verification_type,
        )

    @classmethod
    def get_for_provider_and_environment(cls, provider, environment):
        return cls.selector.get_for_provider_and_environment(
            provider,
            environment,
        )

    @classmethod
    def get_required_for_provider(cls, provider):
        return cls.selector.get_required_for_provider(provider)

    @classmethod
    def get_unresolved_for_provider(cls, provider):
        return cls.selector.get_unresolved_for_provider(provider)

    @classmethod
    def get_count_by_status(cls, provider=None):
        return cls.selector.get_count_by_status(provider=provider)

    @classmethod
    def get_count_by_type(cls, provider=None):
        return cls.selector.get_count_by_type(provider=provider)

    @classmethod
    def get_count_by_environment(cls, provider=None):
        return cls.selector.get_count_by_environment(provider=provider)

    @classmethod
    def get_provider_summary(cls, provider):
        return cls.selector.get_provider_summary(provider)

    @classmethod
    def get_global_summary(cls):
        return cls.selector.get_global_summary()