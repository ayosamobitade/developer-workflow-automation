import uuid

from django.core.exceptions import ValidationError
from django.db import models


class BankAccountPaymentMethod(models.Model):
    """
    Associates a canonical PaymentMethod with its bank account instrument
    classification and financial institution.

    Account numbers, account holder information, and other account-specific
    identifiers belong in BankAccountDetails. This model maintains the
    relationship between the generic payment method and the selected bank.
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    payment_method = models.OneToOneField(
        "core_payment_method.PaymentMethod",
        on_delete=models.CASCADE,
        related_name="bank_account_method",
        help_text="Canonical payment method represented by this bank account.",
    )

    bank = models.ForeignKey(
        "bank_account_methods.Bank",
        on_delete=models.PROTECT,
        related_name="bank_account_payment_methods",
        help_text="Financial institution associated with this bank account.",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "finance_bank_account_payment_methods"
        verbose_name = "Bank Account Payment Method"
        verbose_name_plural = "Bank Account Payment Methods"
        ordering = ("-created_at",)
        indexes = [
            models.Index(
                fields=["bank", "created_at"],
                name="bapm_bank_created_idx",
            ),
        ]

    def clean(self):
        super().clean()

        errors = {}

        if self.payment_method_id:
            payment_method = self.payment_method

            if payment_method.payment_method_type_id:
                method_type = payment_method.payment_method_type
                category = method_type.category

                category_name = (
                    getattr(category, "code", "") or
                    getattr(category, "name", "")
                ).strip().upper()

                type_code = (
                    getattr(method_type, "code", "") or
                    getattr(method_type, "name", "")
                ).strip().upper()

                if (
                    "BANK" not in category_name
                    and "BANK" not in type_code
                ):
                    errors["payment_method"] = (
                        "The selected payment method type must represent "
                        "a bank account."
                    )

        if self.bank_id and not self.bank.is_active:
            errors["bank"] = (
                "An inactive bank cannot be assigned to a bank account "
                "payment method."
            )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def is_available(self):
        """
        Indicates whether the associated bank account method is available.
        """
        return (
            self.bank.is_available
            and self.payment_method.is_available
        )

    def __str__(self):
        return (
            f"Bank account payment method "
            f"({self.payment_method_id}) - {self.bank}"
        )