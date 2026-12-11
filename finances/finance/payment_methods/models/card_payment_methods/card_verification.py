import uuid

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q


class CardVerification(models.Model):
    """
    Stores card-specific verification results.

    The shared PaymentMethodVerification model owns the verification
    lifecycle, including status, provider references, initiation, completion,
    expiry, and general failure information.

    This model stores only card-specific verification results and non-sensitive
    evidence references. It must never store full card numbers, CVV/CVC values,
    PINs, passwords, authentication secrets, magnetic-stripe data, or provider
    credentials.
    """

    class VerificationMethod(models.TextChoices):
        CARDHOLDER_AUTHENTICATION = (
            "CARDHOLDER_AUTHENTICATION",
            "Cardholder Authentication",
        )
        THREE_D_SECURE = "THREE_D_SECURE", "3-D Secure"
        ADDRESS_VERIFICATION = "ADDRESS_VERIFICATION", "Address Verification"
        CARD_VALIDATION = "CARD_VALIDATION", "Card Validation"
        AUTHORIZATION_CHECK = "AUTHORIZATION_CHECK", "Authorization Check"
        NETWORK_VERIFICATION = "NETWORK_VERIFICATION", "Network Verification"
        DOCUMENT_REVIEW = "DOCUMENT_REVIEW", "Document Review"
        MANUAL_REVIEW = "MANUAL_REVIEW", "Manual Review"
        OTHER = "OTHER", "Other"

    class MatchResult(models.TextChoices):
        MATCH = "MATCH", "Match"
        PARTIAL_MATCH = "PARTIAL_MATCH", "Partial Match"
        NO_MATCH = "NO_MATCH", "No Match"
        INCONCLUSIVE = "INCONCLUSIVE", "Inconclusive"
        NOT_CHECKED = "NOT_CHECKED", "Not Checked"

    class AuthenticationResult(models.TextChoices):
        AUTHENTICATED = "AUTHENTICATED", "Authenticated"
        ATTEMPTED = "ATTEMPTED", "Authentication Attempted"
        NOT_AUTHENTICATED = "NOT_AUTHENTICATED", "Not Authenticated"
        UNAVAILABLE = "UNAVAILABLE", "Unavailable"
        NOT_SUPPORTED = "NOT_SUPPORTED", "Not Supported"
        NOT_CHECKED = "NOT_CHECKED", "Not Checked"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    card_payment_method = models.ForeignKey(
        "card_payment_methods.CardPaymentMethod",
        on_delete=models.CASCADE,
        related_name="card_verifications",
        help_text="Card payment method being verified.",
    )

    payment_method_verification = models.OneToOneField(
        "security_and_compliance.PaymentMethodVerification",
        on_delete=models.CASCADE,
        related_name="card_verification",
        help_text=(
            "Shared verification record that owns the verification lifecycle."
        ),
    )

    verification_method = models.CharField(
        max_length=30,
        choices=VerificationMethod.choices,
        default=VerificationMethod.OTHER,
        db_index=True,
        help_text="Method used to verify the card.",
    )

    cardholder_name_match = models.CharField(
        max_length=20,
        choices=MatchResult.choices,
        default=MatchResult.NOT_CHECKED,
        help_text=(
            "Result of comparing the cardholder name with the expected "
            "payment method owner's name."
        ),
    )

    card_number_match = models.CharField(
        max_length=20,
        choices=MatchResult.choices,
        default=MatchResult.NOT_CHECKED,
        help_text=(
            "Result of confirming the submitted card against the card "
            "payment method. Never store the full card number."
        ),
    )

    expiry_match = models.CharField(
        max_length=20,
        choices=MatchResult.choices,
        default=MatchResult.NOT_CHECKED,
        help_text=(
            "Result of validating the card expiry information. "
            "Do not store raw card credentials."
        ),
    )

    billing_address_match = models.CharField(
        max_length=20,
        choices=MatchResult.choices,
        default=MatchResult.NOT_CHECKED,
        help_text=(
            "Result of the billing-address verification, when performed."
        ),
    )

    cvv_check_result = models.CharField(
        max_length=20,
        choices=MatchResult.choices,
        default=MatchResult.NOT_CHECKED,
        help_text=(
            "Result returned by the payment provider after a CVV/CVC check. "
            "Never store the CVV/CVC value itself."
        ),
    )

    authentication_result = models.CharField(
        max_length=30,
        choices=AuthenticationResult.choices,
        default=AuthenticationResult.NOT_CHECKED,
        help_text=(
            "Outcome of cardholder authentication, including 3-D Secure "
            "when applicable."
        ),
    )

    cardholder_match_score = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(100),
        ],
        help_text=(
            "Optional cardholder-name similarity score from 0 to 100. "
            "This is a comparison score, not a verification status."
        ),
    )

    provider_response_code = models.CharField(
        max_length=100,
        blank=True,
        help_text=(
            "Non-secret response code returned by the card network or "
            "verification provider."
        ),
    )

    provider_response_message = models.TextField(
        blank=True,
        help_text=(
            "Non-sensitive explanation of the card verification response."
        ),
    )

    authentication_reference = models.CharField(
        max_length=255,
        blank=True,
        help_text=(
            "Non-secret reference to a cardholder authentication or "
            "3-D Secure transaction."
        ),
    )

    evidence_reference = models.CharField(
        max_length=255,
        blank=True,
        help_text=(
            "Reference to verification evidence stored in an approved "
            "secure document or evidence service. Do not store the evidence "
            "itself here."
        ),
    )

    evidence_metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            "Non-sensitive metadata describing verification evidence. "
            "Do not store full card numbers, CVV/CVC values, PINs, "
            "authentication secrets, identity documents, or credentials."
        ),
    )

    verified_cardholder_name = models.CharField(
        max_length=255,
        blank=True,
        help_text=(
            "Optional cardholder name returned or confirmed during "
            "verification. Store only when necessary and permitted by "
            "the applicable data-retention policy."
        ),
    )

    verified_card_network = models.ForeignKey(
        "card_payment_methods.CardNetwork",
        on_delete=models.PROTECT,
        related_name="card_verifications",
        null=True,
        blank=True,
        help_text=(
            "Card network identified or confirmed during verification, "
            "if available."
        ),
    )

    verified_last_four = models.CharField(
        max_length=4,
        blank=True,
        help_text=(
            "Last four digits of the verified card, when available. "
            "Never store the full card number."
        ),
    )

    verified_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text=(
            "Time at which card-specific verification was confirmed successful."
        ),
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "finance_card_verifications"
        verbose_name = "Card Verification"
        verbose_name_plural = "Card Verifications"
        ordering = ("-created_at",)
        indexes = [
            models.Index(
                fields=["card_payment_method", "verification_method"],
                name="cv_card_method_type_idx",
            ),
            models.Index(
                fields=["cardholder_name_match", "card_number_match"],
                name="cv_card_match_results_idx",
            ),
            models.Index(
                fields=["authentication_result", "verified_at"],
                name="cv_auth_verified_at_idx",
            ),
            models.Index(
                fields=["verified_at"],
                name="cv_verified_at_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(verified_at__isnull=True)
                    | Q(cardholder_name_match=MatchResult.MATCH)
                    & Q(card_number_match=MatchResult.MATCH)
                ),
                name="cv_verified_card_matches",
            ),
            models.CheckConstraint(
                condition=(
                    Q(cardholder_match_score__isnull=True)
                    | Q(cardholder_match_score__lte=100)
                ),
                name="cv_match_score_max_100",
            ),
            models.CheckConstraint(
                condition=(
                    Q(verified_last_four="")
                    | Q(verified_last_four__regex=r"^[0-9]{4}$")
                ),
                name="cv_verified_last_four_format",
            ),
        ]

    def clean(self):
        super().clean()

        errors = {}

        self.provider_response_code = (
            self.provider_response_code or ""
        ).strip()
        self.provider_response_message = (
            self.provider_response_message or ""
        ).strip()
        self.authentication_reference = (
            self.authentication_reference or ""
        ).strip()
        self.evidence_reference = (
            self.evidence_reference or ""
        ).strip()
        self.verified_cardholder_name = (
            self.verified_cardholder_name or ""
        ).strip()
        self.verified_last_four = (
            self.verified_last_four or ""
        ).strip()

        if self.verified_last_four and (
            len(self.verified_last_four) != 4
            or not self.verified_last_four.isdigit()
        ):
            errors["verified_last_four"] = (
                "Verified last four must contain exactly four digits."
            )

        if not isinstance(self.evidence_metadata, dict):
            errors["evidence_metadata"] = (
                "Evidence metadata must be a dictionary."
            )

        if self.payment_method_verification_id:
            shared_verification = self.payment_method_verification

            if (
                shared_verification.verification_type
                != shared_verification.VerificationType.CARD
            ):
                errors["payment_method_verification"] = (
                    "The linked verification record must have the "
                    "CARD verification type."
                )

            if (
                self.card_payment_method_id
                and shared_verification.payment_method_id
                != self.card_payment_method.payment_method_id
            ):
                errors["payment_method_verification"] = (
                    "The shared verification record must belong to the "
                    "same canonical payment method as the card."
                )

            if self.verified_at:
                if not shared_verification.is_successful:
                    errors["verified_at"] = (
                        "Card verification can only be marked verified "
                        "when the shared verification is successful."
                    )

                if (
                    shared_verification.completed_at
                    and self.verified_at > shared_verification.completed_at
                ):
                    errors["verified_at"] = (
                        "Card verification time cannot be later than "
                        "the shared verification completion time."
                    )

            if (
                shared_verification.is_successful
                and not self.verified_at
            ):
                errors["verified_at"] = (
                    "A successful shared verification must have a "
                    "card verification timestamp."
                )

        if self.verified_at:
            if self.cardholder_name_match != self.MatchResult.MATCH:
                errors["cardholder_name_match"] = (
                    "A verified card must have a matching cardholder name."
                )

            if self.card_number_match != self.MatchResult.MATCH:
                errors["card_number_match"] = (
                    "A verified card must have a matching card number."
                )

        if (
            self.cardholder_match_score is not None
            and not 0 <= self.cardholder_match_score <= 100
        ):
            errors["cardholder_match_score"] = (
                "Cardholder match score must be between 0 and 100."
            )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.provider_response_code = (
            self.provider_response_code or ""
        ).strip()
        self.provider_response_message = (
            self.provider_response_message or ""
        ).strip()
        self.authentication_reference = (
            self.authentication_reference or ""
        ).strip()
        self.evidence_reference = (
            self.evidence_reference or ""
        ).strip()
        self.verified_cardholder_name = (
            self.verified_cardholder_name or ""
        ).strip()
        self.verified_last_four = (
            self.verified_last_four or ""
        ).strip()

        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def payment_method(self):
        """Return the canonical payment method being verified."""
        return self.card_payment_method.payment_method

    @property
    def shared_verification(self):
        """Return the shared verification lifecycle record."""
        return self.payment_method_verification

    @property
    def is_verified(self):
        """Return whether card-specific verification succeeded."""
        return bool(
            self.verified_at
            and self.cardholder_name_match == self.MatchResult.MATCH
            and self.card_number_match == self.MatchResult.MATCH
            and self.payment_method_verification.is_successful
        )

    @property
    def is_name_match(self):
        """Return whether the cardholder name was confirmed."""
        return self.cardholder_name_match == self.MatchResult.MATCH

    @property
    def is_card_number_match(self):
        """Return whether the card number was confirmed."""
        return self.card_number_match == self.MatchResult.MATCH

    @property
    def has_complete_match(self):
        """Return whether the cardholder name and number both match."""
        return (
            self.is_name_match
            and self.is_card_number_match
        )

    @property
    def is_authenticated(self):
        """Return whether cardholder authentication succeeded."""
        return (
            self.authentication_result
            == self.AuthenticationResult.AUTHENTICATED
        )

    def __str__(self):
        return (
            f"Card verification "
            f"{self.pk} for payment method "
            f"{self.card_payment_method_id}"
        )