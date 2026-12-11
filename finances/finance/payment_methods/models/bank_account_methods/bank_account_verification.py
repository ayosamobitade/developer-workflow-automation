import uuid

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone


class BankAccountVerification(models.Model):
    """
    Stores bank-account-specific verification results.

    The shared PaymentMethodVerification model owns the verification
    lifecycle, including status, provider references, initiation, completion,
    expiry, and general failure information.

    This model stores only bank-account-specific verification information
    and links it to the shared verification record. It must not store
    plaintext account numbers, PINs, passwords, banking credentials,
    authentication secrets, or provider credentials.
    """

    class VerificationMethod(models.TextChoices):
        ACCOUNT_NAME_INQUIRY = (
            "ACCOUNT_NAME_INQUIRY",
            "Account Name Inquiry",
        )
        MICRO_DEPOSIT = "MICRO_DEPOSIT", "Micro-deposit"
        BANK_CONFIRMATION = "BANK_CONFIRMATION", "Bank Confirmation"
        OPEN_BANKING = "OPEN_BANKING", "Open Banking"
        DOCUMENT_REVIEW = "DOCUMENT_REVIEW", "Document Review"
        MANUAL_REVIEW = "MANUAL_REVIEW", "Manual Review"
        OTHER = "OTHER", "Other"

    class MatchResult(models.TextChoices):
        MATCH = "MATCH", "Match"
        PARTIAL_MATCH = "PARTIAL_MATCH", "Partial Match"
        NO_MATCH = "NO_MATCH", "No Match"
        INCONCLUSIVE = "INCONCLUSIVE", "Inconclusive"
        NOT_CHECKED = "NOT_CHECKED", "Not Checked"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    bank_account_payment_method = models.ForeignKey(
        "bank_account_methods.BankAccountPaymentMethod",
        on_delete=models.CASCADE,
        related_name="bank_account_verifications",
        help_text="Bank-account payment method being verified.",
    )

    payment_method_verification = models.OneToOneField(
        "security_and_compliance.PaymentMethodVerification",
        on_delete=models.CASCADE,
        related_name="bank_account_verification",
        help_text=(
            "Shared verification record that owns the verification lifecycle."
        ),
    )

    verification_method = models.CharField(
        max_length=30,
        choices=VerificationMethod.choices,
        default=VerificationMethod.OTHER,
        db_index=True,
        help_text="Method used to verify the bank account.",
    )

    account_name_match = models.CharField(
        max_length=20,
        choices=MatchResult.choices,
        default=MatchResult.NOT_CHECKED,
        help_text=(
            "Result of comparing the bank-reported account name with "
            "the expected account holder name."
        ),
    )

    account_number_match = models.CharField(
        max_length=20,
        choices=MatchResult.choices,
        default=MatchResult.NOT_CHECKED,
        help_text=(
            "Result of confirming that the bank account number corresponds "
            "to the submitted bank account."
        ),
    )

    account_holder_match_score = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(100),
        ],
        help_text=(
            "Optional account-holder name similarity score from 0 to 100. "
            "This is a comparison score, not a verification status."
        ),
    )

    bank_response_code = models.CharField(
        max_length=100,
        blank=True,
        help_text="Non-secret response code returned by the bank or verification provider.",
    )

    bank_response_message = models.TextField(
        blank=True,
        help_text=(
            "Non-sensitive explanation of the bank's account verification response."
        ),
    )

    evidence_reference = models.CharField(
        max_length=255,
        blank=True,
        help_text=(
            "Reference to verification evidence stored in an approved "
            "secure document or evidence service. Do not store the evidence itself here."
        ),
    )

    evidence_metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            "Non-sensitive metadata describing verification evidence. "
            "Do not store credentials, raw account numbers, identity documents, "
            "or authentication secrets."
        ),
    )

    verified_account_name = models.CharField(
        max_length=255,
        blank=True,
        help_text=(
            "Optional bank-reported account name. Store only when necessary "
            "and permitted by the applicable data-retention policy."
        ),
    )

    verified_bank_code = models.CharField(
        max_length=50,
        blank=True,
        help_text="Bank or institution code confirmed during verification, if available.",
    )

    verified_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Time at which bank-account verification was confirmed successful.",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "finance_bank_account_verifications"
        verbose_name = "Bank Account Verification"
        verbose_name_plural = "Bank Account Verifications"
        ordering = ("-created_at",)
        indexes = [
            models.Index(
                fields=["bank_account_payment_method", "verification_method"],
                name="bav_method_method_idx",
            ),
            models.Index(
                fields=["account_name_match", "account_number_match"],
                name="bav_match_results_idx",
            ),
            models.Index(
                fields=["verified_at"],
                name="bav_verified_at_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(verified_at__isnull=True)
                    | Q(account_name_match=MatchResult.MATCH)
                    & Q(account_number_match=MatchResult.MATCH)
                ),
                name="bav_verified_matches_account",
            ),
            models.CheckConstraint(
                condition=(
                    Q(
                        account_holder_match_score__isnull=True,
                    )
                    | Q(account_holder_match_score__lte=100)
                ),
                name="bav_match_score_max_100",
            ),
        ]

    def clean(self):
        super().clean()

        errors = {}

        self.bank_response_code = (
            self.bank_response_code or ""
        ).strip()
        self.bank_response_message = (
            self.bank_response_message or ""
        ).strip()
        self.evidence_reference = (
            self.evidence_reference or ""
        ).strip()
        self.verified_account_name = (
            self.verified_account_name or ""
        ).strip()
        self.verified_bank_code = (
            self.verified_bank_code or ""
        ).strip()

        if not isinstance(self.evidence_metadata, dict):
            errors["evidence_metadata"] = (
                "Evidence metadata must be a dictionary."
            )

        if self.payment_method_verification_id:
            shared_verification = self.payment_method_verification

            if (
                shared_verification.verification_type
                != shared_verification.VerificationType.BANK_ACCOUNT
            ):
                errors["payment_method_verification"] = (
                    "The linked verification record must have the "
                    "BANK_ACCOUNT verification type."
                )

            if (
                self.bank_account_payment_method_id
                and shared_verification.payment_method_id
                != self.bank_account_payment_method.payment_method_id
            ):
                errors["payment_method_verification"] = (
                    "The shared verification record must belong to the "
                    "same canonical payment method as the bank account."
                )

            if self.verified_at:
                if not shared_verification.is_successful:
                    errors["verified_at"] = (
                        "Bank-account verification can only be marked "
                        "verified when the shared verification is successful."
                    )

                if (
                    shared_verification.completed_at
                    and self.verified_at > shared_verification.completed_at
                ):
                    errors["verified_at"] = (
                        "Bank-account verification time cannot be later "
                        "than the shared verification completion time."
                    )

            if (
                shared_verification.is_successful
                and not self.verified_at
            ):
                errors["verified_at"] = (
                    "A successful shared verification must have a "
                    "bank-account verification timestamp."
                )

        if self.verified_at:
            if self.account_name_match != self.MatchResult.MATCH:
                errors["account_name_match"] = (
                    "A verified bank account must have a matching account name."
                )

            if self.account_number_match != self.MatchResult.MATCH:
                errors["account_number_match"] = (
                    "A verified bank account must have a matching account number."
                )

        if (
            self.account_holder_match_score is not None
            and not 0 <= self.account_holder_match_score <= 100
        ):
            errors["account_holder_match_score"] = (
                "Account-holder match score must be between 0 and 100."
            )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.bank_response_code = (
            self.bank_response_code or ""
        ).strip()
        self.bank_response_message = (
            self.bank_response_message or ""
        ).strip()
        self.evidence_reference = (
            self.evidence_reference or ""
        ).strip()
        self.verified_account_name = (
            self.verified_account_name or ""
        ).strip()
        self.verified_bank_code = (
            self.verified_bank_code or ""
        ).strip()

        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def payment_method(self):
        """Return the canonical payment method being verified."""
        return self.bank_account_payment_method.payment_method

    @property
    def shared_verification(self):
        """Return the shared verification lifecycle record."""
        return self.payment_method_verification

    @property
    def is_verified(self):
        """Return whether bank-account-specific verification succeeded."""
        return bool(
            self.verified_at
            and self.account_name_match == self.MatchResult.MATCH
            and self.account_number_match == self.MatchResult.MATCH
            and self.payment_method_verification.is_successful
        )

    @property
    def is_name_match(self):
        """Return whether the account-holder name was confirmed."""
        return self.account_name_match == self.MatchResult.MATCH

    @property
    def is_account_number_match(self):
        """Return whether the account number was confirmed."""
        return self.account_number_match == self.MatchResult.MATCH

    @property
    def has_complete_match(self):
        """Return whether both account name and number have matching results."""
        return (
            self.is_name_match
            and self.is_account_number_match
        )

    def __str__(self):
        return (
            f"Bank account verification "
            f"{self.pk} for payment method "
            f"{self.bank_account_payment_method_id}"
        )