import uuid

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone


class BankAccountOwnershipVerification(models.Model):
    """
    Stores ownership-specific verification results for a bank account.

    BankAccountVerification owns the bank-account verification relationship,
    while its linked PaymentMethodVerification owns the shared verification
    lifecycle, status, provider references, and completion information.

    This model records the additional determination that the person or
    organization claiming an ownership interest has an established ownership
    relationship with the bank account.

    Ownership evidence must be stored in an approved secure evidence service.
    Only non-sensitive evidence references and metadata may be stored here.
    Never store account credentials, PINs, passwords, authentication secrets,
    raw identity documents, or plaintext account numbers.
    """

    class OwnershipType(models.TextChoices):
        ACCOUNT_HOLDER = "ACCOUNT_HOLDER", "Account Holder"
        JOINT_OWNER = "JOINT_OWNER", "Joint Owner"
        BENEFICIAL_OWNER = "BENEFICIAL_OWNER", "Beneficial Owner"
        BUSINESS_OWNER = "BUSINESS_OWNER", "Business Owner"
        AUTHORIZED_SIGNATORY = (
            "AUTHORIZED_SIGNATORY",
            "Authorized Signatory",
        )
        TRUSTEE = "TRUSTEE", "Trustee"
        LEGAL_REPRESENTATIVE = (
            "LEGAL_REPRESENTATIVE",
            "Legal Representative",
        )
        OTHER = "OTHER", "Other"

    class OwnershipResult(models.TextChoices):
        CONFIRMED = "CONFIRMED", "Confirmed"
        NOT_CONFIRMED = "NOT_CONFIRMED", "Not Confirmed"
        INCONCLUSIVE = "INCONCLUSIVE", "Inconclusive"
        PENDING = "PENDING", "Pending"
        NOT_REQUIRED = "NOT_REQUIRED", "Not Required"

    class EvidenceType(models.TextChoices):
        BANK_CONFIRMATION = "BANK_CONFIRMATION", "Bank Confirmation"
        BANK_STATEMENT = "BANK_STATEMENT", "Bank Statement"
        OWNERSHIP_DOCUMENT = "OWNERSHIP_DOCUMENT", "Ownership Document"
        BUSINESS_REGISTRATION = (
            "BUSINESS_REGISTRATION",
            "Business Registration",
        )
        AUTHORIZATION_DOCUMENT = (
            "AUTHORIZATION_DOCUMENT",
            "Authorization Document",
        )
        THIRD_PARTY_CONFIRMATION = (
            "THIRD_PARTY_CONFIRMATION",
            "Third-party Confirmation",
        )
        MANUAL_REVIEW = "MANUAL_REVIEW", "Manual Review"
        OTHER = "OTHER", "Other"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    bank_account_verification = models.OneToOneField(
        "bank_account_methods.BankAccountVerification",
        on_delete=models.CASCADE,
        related_name="ownership_verification",
        help_text=(
            "Bank-account verification record to which this ownership "
            "assessment belongs."
        ),
    )

    ownership_type = models.CharField(
        max_length=30,
        choices=OwnershipType.choices,
        default=OwnershipType.ACCOUNT_HOLDER,
        db_index=True,
        help_text=(
            "Nature of the ownership or legal authority being established."
        ),
    )

    ownership_result = models.CharField(
        max_length=20,
        choices=OwnershipResult.choices,
        default=OwnershipResult.PENDING,
        db_index=True,
        help_text=(
            "Outcome of the ownership determination. This does not replace "
            "the status of the linked shared verification record."
        ),
    )

    ownership_percentage = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(100),
        ],
        help_text=(
            "Optional percentage of ownership established by the assessment. "
            "Use only where an ownership percentage is applicable."
        ),
    )

    evidence_type = models.CharField(
        max_length=30,
        choices=EvidenceType.choices,
        default=EvidenceType.OTHER,
        help_text="Type of evidence used to establish the ownership relationship.",
    )

    evidence_reference = models.CharField(
        max_length=255,
        blank=True,
        help_text=(
            "Reference to ownership evidence stored in an approved secure "
            "document or evidence service. Do not store the evidence itself."
        ),
    )

    evidence_metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            "Non-sensitive metadata describing ownership evidence. "
            "Do not store identity documents, credentials, account numbers, "
            "or authentication secrets."
        ),
    )

    determination_reason = models.TextField(
        blank=True,
        help_text=(
            "Non-sensitive explanation supporting the ownership determination."
        ),
    )

    determined_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text=(
            "Date and time the ownership determination reached a final result."
        ),
    )

    valid_until = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text=(
            "Optional date and time after which this ownership determination "
            "should no longer be treated as current."
        ),
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    FINAL_RESULTS = {
        OwnershipResult.CONFIRMED,
        OwnershipResult.NOT_CONFIRMED,
        OwnershipResult.INCONCLUSIVE,
        OwnershipResult.NOT_REQUIRED,
    }

    class Meta:
        db_table = "finance_bank_account_ownership_verifications"
        verbose_name = "Bank Account Ownership Verification"
        verbose_name_plural = "Bank Account Ownership Verifications"
        ordering = ("-created_at",)
        indexes = [
            models.Index(
                fields=["ownership_type", "ownership_result"],
                name="baov_type_result_idx",
            ),
            models.Index(
                fields=["ownership_result", "determined_at"],
                name="baov_result_determined_idx",
            ),
            models.Index(
                fields=["valid_until"],
                name="baov_valid_until_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(ownership_percentage__isnull=True)
                    | Q(ownership_percentage__gte=0)
                    & Q(ownership_percentage__lte=100)
                ),
                name="baov_percentage_range",
            ),
            models.CheckConstraint(
                condition=(
                    Q(
                        ownership_result=OwnershipResult.PENDING,
                        determined_at__isnull=True,
                    )
                    | Q(
                        ownership_result__in=[
                            OwnershipResult.CONFIRMED,
                            OwnershipResult.NOT_CONFIRMED,
                            OwnershipResult.INCONCLUSIVE,
                            OwnershipResult.NOT_REQUIRED,
                        ],
                        determined_at__isnull=False,
                    )
                ),
                name="baov_result_has_determination_time",
            ),
            models.CheckConstraint(
                condition=(
                    Q(valid_until__isnull=True)
                    | Q(determined_at__isnull=True)
                    | Q(valid_until__gte=models.F("determined_at"))
                ),
                name="baov_validity_after_determination",
            ),
        ]

    def clean(self):
        super().clean()

        errors = {}

        self.evidence_reference = (
            self.evidence_reference or ""
        ).strip()
        self.determination_reason = (
            self.determination_reason or ""
        ).strip()

        if not isinstance(self.evidence_metadata, dict):
            errors["evidence_metadata"] = (
                "Evidence metadata must be a dictionary."
            )

        if self.ownership_percentage is not None:
            if not 0 <= self.ownership_percentage <= 100:
                errors["ownership_percentage"] = (
                    "Ownership percentage must be between 0 and 100."
                )

        if self.ownership_result == self.OwnershipResult.PENDING:
            if self.determined_at is not None:
                errors["determined_at"] = (
                    "A pending ownership assessment cannot have a "
                    "determination timestamp."
                )
        elif self.determined_at is None:
            errors["determined_at"] = (
                "A final ownership result requires a determination timestamp."
            )

        if (
            self.valid_until
            and self.determined_at
            and self.valid_until < self.determined_at
        ):
            errors["valid_until"] = (
                "Ownership validity cannot end before the determination time."
            )

        if (
            self.ownership_result == self.OwnershipResult.CONFIRMED
            and not self.evidence_reference
        ):
            errors["evidence_reference"] = (
                "An evidence reference is required for confirmed ownership."
            )

        if (
            self.ownership_result == self.OwnershipResult.CONFIRMED
            and self.bank_account_verification_id
        ):
            bank_verification = self.bank_account_verification

            if not bank_verification.is_verified:
                errors["ownership_result"] = (
                    "Ownership cannot be confirmed until the linked "
                    "bank-account verification is successful."
                )

        if (
            self.ownership_result == self.OwnershipResult.NOT_CONFIRMED
            and not self.determination_reason
        ):
            errors["determination_reason"] = (
                "A determination reason is required when ownership "
                "is not confirmed."
            )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.evidence_reference = (
            self.evidence_reference or ""
        ).strip()
        self.determination_reason = (
            self.determination_reason or ""
        ).strip()

        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def payment_method(self):
        """Return the canonical payment method associated with this assessment."""
        return self.bank_account_verification.payment_method

    @property
    def shared_verification(self):
        """Return the shared payment-method verification lifecycle record."""
        return (
            self.bank_account_verification.payment_method_verification
        )

    @property
    def is_confirmed(self):
        """Return whether ownership has been successfully established."""
        return (
            self.ownership_result == self.OwnershipResult.CONFIRMED
        )

    @property
    def is_pending(self):
        """Return whether ownership determination is still pending."""
        return (
            self.ownership_result == self.OwnershipResult.PENDING
        )

    @property
    def is_final(self):
        """Return whether ownership determination has reached a final result."""
        return self.ownership_result in self.FINAL_RESULTS

    @property
    def is_current(self):
        """Return whether a confirmed ownership determination is still valid."""
        return bool(
            self.is_confirmed
            and (
                self.valid_until is None
                or self.valid_until > timezone.now()
            )
        )

    @property
    def is_expired(self):
        """Return whether the ownership determination has passed its validity date."""
        return bool(
            self.valid_until
            and self.valid_until <= timezone.now()
        )

    def __str__(self):
        return (
            f"{self.get_ownership_type_display()} ownership verification "
            f"for bank account verification "
            f"{self.bank_account_verification_id} "
            f"({self.get_ownership_result_display()})"
        )