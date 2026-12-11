from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from core.finance.payment_methods.models.core_payment_method.payment_method import (
    PaymentMethod,
)
from core.finance.payment_methods.selectors.core_payment_method.payment_method_selector import (
    get_payment_method_by_id,
    get_payment_methods,
)


@transaction.atomic
def create_payment_method(
    *,
    payment_method_type,
    provider=None,
    display_name="",
    nickname="",
    description="",
    masked_identifier="",
    status=PaymentMethod.Status.PENDING,
    verification_status=PaymentMethod.VerificationStatus.NOT_REQUIRED,
    is_active=None,
    is_verified=False,
    is_reusable=True,
    last_used_at=None,
    metadata=None,
):
    """
    Create and persist a payment method.

    New payment methods default to an inactive state while pending.
    The model's validation rules are enforced by save().
    """
    if is_active is None:
        is_active = status == PaymentMethod.Status.ACTIVE

    payment_method = PaymentMethod(
        payment_method_type=payment_method_type,
        provider=provider,
        display_name=display_name,
        nickname=nickname,
        description=description,
        masked_identifier=masked_identifier,
        status=status,
        verification_status=verification_status,
        is_active=is_active,
        is_verified=is_verified,
        is_reusable=is_reusable,
        last_used_at=last_used_at,
        metadata={} if metadata is None else metadata,
    )
    payment_method.save()

    return payment_method


@transaction.atomic
def update_payment_method(payment_method_id, **update_fields):
    """
    Update a payment method using the supplied model field values.

    Only editable business fields are accepted. The model's full_clean()
    validation runs when the instance is saved.
    """
    payment_method = get_payment_method_by_id(payment_method_id)

    if payment_method is None:
        raise PaymentMethod.DoesNotExist(
            f"Payment method '{payment_method_id}' does not exist."
        )

    allowed_fields = {
        "payment_method_type",
        "provider",
        "display_name",
        "nickname",
        "description",
        "masked_identifier",
        "status",
        "verification_status",
        "is_active",
        "is_verified",
        "is_reusable",
        "last_used_at",
        "metadata",
    }

    invalid_fields = set(update_fields) - allowed_fields

    if invalid_fields:
        raise ValidationError(
            {
                "fields": (
                    "Unsupported payment method update fields: "
                    f"{', '.join(sorted(invalid_fields))}."
                )
            }
        )

    for field, value in update_fields.items():
        setattr(payment_method, field, value)

    if update_fields:
        payment_method.save()

    return payment_method


@transaction.atomic
def update_payment_method_status(payment_method_id, status):
    """
    Change a payment method's lifecycle status while maintaining
    the model's active-state consistency rules.
    """
    valid_statuses = PaymentMethod.Status.values

    if status not in valid_statuses:
        raise ValidationError(
            {"status": f"Invalid payment method status: {status}."}
        )

    payment_method = get_payment_method_by_id(payment_method_id)

    if payment_method is None:
        raise PaymentMethod.DoesNotExist(
            f"Payment method '{payment_method_id}' does not exist."
        )

    payment_method.status = status
    payment_method.is_active = status == PaymentMethod.Status.ACTIVE
    payment_method.save()

    return payment_method


@transaction.atomic
def activate_payment_method(payment_method_id):
    """
    Activate a payment method.

    Activation does not bypass verification requirements. A payment
    method with a pending, failed, or expired verification status may
    be activated as a lifecycle state, but it will not be considered
    available until its verification status is eligible.
    """
    return update_payment_method_status(
        payment_method_id,
        PaymentMethod.Status.ACTIVE,
    )


@transaction.atomic
def deactivate_payment_method(payment_method_id):
    """
    Deactivate a payment method without permanently removing its record.
    """
    return update_payment_method_status(
        payment_method_id,
        PaymentMethod.Status.INACTIVE,
    )


@transaction.atomic
def suspend_payment_method(payment_method_id):
    """
    Suspend a payment method and make it inactive.
    """
    return update_payment_method_status(
        payment_method_id,
        PaymentMethod.Status.SUSPENDED,
    )


@transaction.atomic
def expire_payment_method(payment_method_id):
    """
    Mark a payment method as expired and make it inactive.
    """
    return update_payment_method_status(
        payment_method_id,
        PaymentMethod.Status.EXPIRED,
    )


@transaction.atomic
def remove_payment_method(payment_method_id):
    """
    Mark a payment method as removed without deleting its audit record.
    """
    return update_payment_method_status(
        payment_method_id,
        PaymentMethod.Status.REMOVED,
    )


@transaction.atomic
def update_payment_method_verification(
    payment_method_id,
    verification_status,
):
    """
    Update verification status and maintain the verified flag.

    The verified flag is True only when verification_status is VERIFIED.
    """
    if verification_status not in PaymentMethod.VerificationStatus.values:
        raise ValidationError(
            {
                "verification_status": (
                    "Invalid payment method verification status: "
                    f"{verification_status}."
                )
            }
        )

    payment_method = get_payment_method_by_id(payment_method_id)

    if payment_method is None:
        raise PaymentMethod.DoesNotExist(
            f"Payment method '{payment_method_id}' does not exist."
        )

    payment_method.verification_status = verification_status
    payment_method.is_verified = (
        verification_status == PaymentMethod.VerificationStatus.VERIFIED
    )
    payment_method.save()

    return payment_method


@transaction.atomic
def verify_payment_method(payment_method_id):
    """
    Mark a payment method as successfully verified.
    """
    return update_payment_method_verification(
        payment_method_id,
        PaymentMethod.VerificationStatus.VERIFIED,
    )


@transaction.atomic
def mark_payment_method_verification_pending(payment_method_id):
    """
    Mark a payment method as awaiting verification.
    """
    return update_payment_method_verification(
        payment_method_id,
        PaymentMethod.VerificationStatus.PENDING,
    )


@transaction.atomic
def fail_payment_method_verification(payment_method_id):
    """
    Mark a payment method's verification attempt as failed.
    """
    return update_payment_method_verification(
        payment_method_id,
        PaymentMethod.VerificationStatus.FAILED,
    )


@transaction.atomic
def expire_payment_method_verification(payment_method_id):
    """
    Mark a payment method's verification as expired.
    """
    return update_payment_method_verification(
        payment_method_id,
        PaymentMethod.VerificationStatus.EXPIRED,
    )


@transaction.atomic
def set_payment_method_reusable(payment_method_id, is_reusable):
    """
    Enable or disable the payment method's eligibility for reuse.
    """
    if not isinstance(is_reusable, bool):
        raise ValidationError(
            {"is_reusable": "is_reusable must be a boolean value."}
        )

    return update_payment_method(
        payment_method_id,
        is_reusable=is_reusable,
    )


@transaction.atomic
def mark_payment_method_used(payment_method_id, used_at=None):
    """
    Record when a payment method was last used.

    The supplied timestamp is accepted to support recording usage
    from an external operation. The current time is used by default.
    """
    payment_method = get_payment_method_by_id(payment_method_id)

    if payment_method is None:
        raise PaymentMethod.DoesNotExist(
            f"Payment method '{payment_method_id}' does not exist."
        )

    payment_method.last_used_at = (
        timezone.now() if used_at is None else used_at
    )
    payment_method.save()

    return payment_method


@transaction.atomic
def update_payment_method_metadata(payment_method_id, metadata):
    """
    Replace a payment method's non-sensitive metadata.

    Credentials, provider secrets, raw instrument numbers, CVVs, PINs,
    passwords, and authentication data must not be stored in metadata.
    """
    if not isinstance(metadata, dict):
        raise ValidationError(
            {"metadata": "Payment method metadata must be a dictionary."}
        )

    return update_payment_method(
        payment_method_id,
        metadata=metadata,
    )


@transaction.atomic
def merge_payment_method_metadata(payment_method_id, metadata):
    """
    Merge non-sensitive metadata into the existing metadata dictionary.

    Values with matching keys are replaced by the supplied values.
    """
    if not isinstance(metadata, dict):
        raise ValidationError(
            {"metadata": "Payment method metadata must be a dictionary."}
        )

    payment_method = get_payment_method_by_id(payment_method_id)

    if payment_method is None:
        raise PaymentMethod.DoesNotExist(
            f"Payment method '{payment_method_id}' does not exist."
        )

    current_metadata = payment_method.metadata or {}
    merged_metadata = {**current_metadata, **metadata}

    payment_method.metadata = merged_metadata
    payment_method.save()

    return payment_method


@transaction.atomic
def delete_payment_method(payment_method_id):
    """
    Permanently delete a payment method.

    Related records protected by database relationships may prevent
    deletion. Callers should normally prefer remove_payment_method()
    when retaining the payment method's history is required.
    """
    payment_method = get_payment_method_by_id(payment_method_id)

    if payment_method is None:
        raise PaymentMethod.DoesNotExist(
            f"Payment method '{payment_method_id}' does not exist."
        )

    payment_method.delete()


@transaction.atomic
def bulk_update_payment_method_status(
    payment_method_ids,
    status,
):
    """
    Update the lifecycle status of multiple payment methods.

    Each instance is saved individually so model validation and
    save-time business rules are enforced.
    Returns the number of updated payment methods.
    """
    if status not in PaymentMethod.Status.values:
        raise ValidationError(
            {"status": f"Invalid payment method status: {status}."}
        )

    payment_methods = get_payment_methods().filter(
        pk__in=set(payment_method_ids)
    )

    updated_count = 0

    for payment_method in payment_methods:
        payment_method.status = status
        payment_method.is_active = status == PaymentMethod.Status.ACTIVE
        payment_method.save()
        updated_count += 1

    return updated_count


@transaction.atomic
def bulk_update_payment_method_verification(
    payment_method_ids,
    verification_status,
):
    """
    Update verification status for multiple payment methods.

    The verified flag is synchronized for every updated instance.
    Returns the number of updated payment methods.
    """
    if verification_status not in PaymentMethod.VerificationStatus.values:
        raise ValidationError(
            {
                "verification_status": (
                    "Invalid payment method verification status: "
                    f"{verification_status}."
                )
            }
        )

    payment_methods = get_payment_methods().filter(
        pk__in=set(payment_method_ids)
    )

    is_verified = (
        verification_status == PaymentMethod.VerificationStatus.VERIFIED
    )
    updated_count = 0

    for payment_method in payment_methods:
        payment_method.verification_status = verification_status
        payment_method.is_verified = is_verified
        payment_method.save()
        updated_count += 1

    return updated_count


def get_or_create_payment_method(
    *,
    payment_method_type,
    masked_identifier,
    defaults=None,
):
    """
    Retrieve an existing payment method by payment type and masked
    identifier, or create one using the supplied defaults.

    The lookup uses only the supplied non-sensitive masked identifier.
    It must not be used as a substitute for secure provider token
    or instrument identity verification.
    """
    defaults = {} if defaults is None else dict(defaults)

    if not isinstance(defaults, dict):
        raise ValidationError(
            {"defaults": "Payment method defaults must be a dictionary."}
        )

    allowed_fields = {
        "provider",
        "display_name",
        "nickname",
        "description",
        "status",
        "verification_status",
        "is_active",
        "is_verified",
        "is_reusable",
        "last_used_at",
        "metadata",
    }

    invalid_fields = set(defaults) - allowed_fields

    if invalid_fields:
        raise ValidationError(
            {
                "defaults": (
                    "Unsupported payment method defaults: "
                    f"{', '.join(sorted(invalid_fields))}."
                )
            }
        )

    with transaction.atomic():
        payment_method = get_payment_methods(
            payment_method_type_id=payment_method_type.pk,
        ).filter(
            masked_identifier=masked_identifier
        ).first()

        if payment_method is not None:
            return payment_method, False

        payment_method = create_payment_method(
            payment_method_type=payment_method_type,
            masked_identifier=masked_identifier,
            **defaults,
        )

        return payment_method, True