from __future__ import annotations

import uuid
from typing import Any
from urllib.parse import urlparse

from django.contrib.auth.hashers import check_password, make_password
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone


class PaymentLinkAccessPolicy(models.Model):
    """
    Defines the access and security requirements for a payment link.

    A policy controls how a payment link can be accessed, including public
    access, token protection, password protection, authentication
    requirements, domain restrictions, IP restrictions, and rate limiting.

    Runtime access attempts and outcomes belong to PaymentLinkAccessLog.
    Individual access credentials and revocable tokens belong to
    PaymentLinkAccessToken.
    """

    class AccessMode(models.TextChoices):
        PUBLIC = "public", "Public"
        TOKEN = "token", "Token Protected"
        PASSWORD = "password", "Password Protected"
        AUTHENTICATED = "authenticated", "Authenticated Users"
        RESTRICTED = "restricted", "Restricted"

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        DISABLED = "disabled", "Disabled"
        SCHEDULED = "scheduled", "Scheduled"
        EXPIRED = "expired", "Expired"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    payment_link = models.OneToOneField(
        "payment_links.PaymentLink",
        on_delete=models.CASCADE,
        related_name="access_policy",
        help_text="Payment link governed by this access policy.",
    )

    organization_id = models.UUIDField(
        db_index=True,
        help_text="UUID of the organization that owns the payment link.",
    )

    context_id = models.UUIDField(
        null=True,
        blank=True,
        db_index=True,
        help_text="UUID of the platform context associated with the payment link.",
    )

    name = models.CharField(
        max_length=150,
        blank=True,
        default="",
        help_text="Optional administrative name for this access policy.",
    )

    description = models.TextField(
        blank=True,
        default="",
        help_text="Internal description of the access policy.",
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
        db_index=True,
        help_text="Administrative status of the access policy.",
    )

    access_mode = models.CharField(
        max_length=20,
        choices=AccessMode.choices,
        default=AccessMode.PUBLIC,
        db_index=True,
        help_text="Primary access mechanism required by the payment link.",
    )

    is_enabled = models.BooleanField(
        default=True,
        db_index=True,
        help_text="Whether this access policy is enabled.",
    )

    require_authentication = models.BooleanField(
        default=False,
        help_text="Whether visitors must have an authenticated account.",
    )

    allow_public_access = models.BooleanField(
        default=True,
        help_text="Whether unauthenticated public access is permitted.",
    )

    allow_embedded_access = models.BooleanField(
        default=False,
        help_text="Whether the payment link may be accessed through an embedded integration.",
    )

    allow_api_access = models.BooleanField(
        default=False,
        help_text="Whether API-based access is permitted.",
    )

    password_hash = models.CharField(
        max_length=256,
        blank=True,
        default="",
        help_text="Hashed access password. Plaintext passwords must never be stored.",
    )

    password_required = models.BooleanField(
        default=False,
        help_text="Whether visitors must provide the configured access password.",
    )

    password_max_attempts = models.PositiveSmallIntegerField(
        default=5,
        validators=[
            MinValueValidator(1),
            MaxValueValidator(100),
        ],
        help_text="Maximum password verification attempts allowed within the rate-limit window.",
    )

    password_lockout_minutes = models.PositiveSmallIntegerField(
        default=15,
        validators=[
            MinValueValidator(1),
            MaxValueValidator(1440),
        ],
        help_text="Duration of a password-attempt lockout in minutes.",
    )

    token_required = models.BooleanField(
        default=False,
        help_text="Whether a valid access token is required.",
    )

    allow_multiple_tokens = models.BooleanField(
        default=True,
        help_text="Whether multiple active access tokens may exist for this payment link.",
    )

    token_expiration_required = models.BooleanField(
        default=False,
        help_text="Whether access tokens must have an expiration date.",
    )

    max_active_tokens = models.PositiveIntegerField(
        null=True,
        blank=True,
        validators=[
            MinValueValidator(1),
            MaxValueValidator(100000),
        ],
        help_text="Maximum number of simultaneously active access tokens. Null means unlimited.",
    )

    restrict_domains = models.BooleanField(
        default=False,
        help_text="Whether access is restricted to explicitly allowed domains.",
    )

    allowed_domains = models.JSONField(
        default=list,
        blank=True,
        help_text="List of permitted hostnames for browser or embedded access.",
    )

    restrict_ip_addresses = models.BooleanField(
        default=False,
        help_text="Whether access is restricted to explicitly allowed IP addresses or networks.",
    )

    allowed_ip_addresses = models.JSONField(
        default=list,
        blank=True,
        help_text="List of permitted IP addresses or CIDR networks.",
    )

    enable_rate_limiting = models.BooleanField(
        default=True,
        help_text="Whether access-attempt rate limiting should be enforced.",
    )

    rate_limit_max_attempts = models.PositiveIntegerField(
        default=60,
        validators=[
            MinValueValidator(1),
            MaxValueValidator(1000000),
        ],
        help_text="Maximum number of access attempts allowed within the rate-limit window.",
    )

    rate_limit_window_seconds = models.PositiveIntegerField(
        default=60,
        validators=[
            MinValueValidator(1),
            MaxValueValidator(86400),
        ],
        help_text="Duration of the rate-limit window in seconds.",
    )

    rate_limit_lockout_seconds = models.PositiveIntegerField(
        default=300,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(604800),
        ],
        help_text="Duration of a rate-limit lockout in seconds. Zero disables lockout.",
    )

    enable_suspicious_access_detection = models.BooleanField(
        default=True,
        help_text="Whether suspicious access patterns should be flagged for further handling.",
    )

    block_suspicious_access = models.BooleanField(
        default=False,
        help_text="Whether access attempts identified as suspicious should be denied.",
    )

    starts_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Date and time from which this policy becomes effective.",
    )

    expires_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Date and time after which this policy is no longer effective.",
    )

    last_activated_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Date and time when this policy was most recently activated.",
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text="Additional non-sensitive policy configuration.",
    )

    internal_notes = models.TextField(
        blank=True,
        default="",
        help_text="Internal administrative notes that are not exposed to visitors.",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "finance_payment_link_access_policies"

        verbose_name = "Payment Link Access Policy"
        verbose_name_plural = "Payment Link Access Policies"

        ordering = ["-created_at"]

        indexes = [
            models.Index(
                fields=["organization_id", "status"],
                name="placcess_policy_org_status_idx",
            ),
            models.Index(
                fields=["organization_id", "access_mode"],
                name="placcess_policy_org_mode_idx",
            ),
            models.Index(
                fields=["context_id", "status"],
                name="placcess_policy_ctx_status_idx",
            ),
            models.Index(
                fields=["status", "starts_at", "expires_at"],
                name="placcess_policy_validity_idx",
            ),
            models.Index(
                fields=["is_enabled", "status"],
                name="placcess_policy_enabled_idx",
            ),
        ]

        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(expires_at__isnull=True)
                    | Q(starts_at__isnull=True)
                    | Q(expires_at__gt=models.F("starts_at"))
                ),
                name="placcess_policy_valid_dates",
            ),
            models.CheckConstraint(
                condition=Q(password_max_attempts__gte=1),
                name="placcess_policy_password_attempts",
            ),
            models.CheckConstraint(
                condition=Q(rate_limit_max_attempts__gte=1),
                name="placcess_policy_rate_attempts",
            ),
            models.CheckConstraint(
                condition=Q(rate_limit_window_seconds__gte=1),
                name="placcess_policy_rate_window",
            ),
        ]

    def __str__(self) -> str:
        return (
            f"Access policy for {self.payment_link_id} "
            f"({self.access_mode}, {self.status})"
        )

    def clean(self) -> None:
        super().clean()

        errors: dict[str, str] = {}

        if self.payment_link_id and self.organization_id:
            link_organization_id = getattr(
                self.payment_link,
                "organization_id",
                None,
            )

            if (
                link_organization_id is not None
                and link_organization_id != self.organization_id
            ):
                errors["organization_id"] = (
                    "The organization must match the payment link owner."
                )

        if self.payment_link_id:
            link_context_id = getattr(
                self.payment_link,
                "context_id",
                None,
            )

            if link_context_id != self.context_id:
                errors["context_id"] = (
                    "The context must match the payment link context."
                )

        if self.access_mode not in self.AccessMode.values:
            errors["access_mode"] = "Unsupported payment link access mode."

        if self.status not in self.Status.values:
            errors["status"] = "Unsupported payment link access policy status."

        if self.password_required or self.access_mode == self.AccessMode.PASSWORD:
            if not self.password_hash:
                errors["password_hash"] = (
                    "A hashed password is required for password-protected access."
                )

        if self.token_required or self.access_mode == self.AccessMode.TOKEN:
            if (
                self.max_active_tokens is not None
                and self.max_active_tokens < 1
            ):
                errors["max_active_tokens"] = (
                    "The maximum number of active tokens must be positive."
                )

        if self.access_mode == self.AccessMode.PUBLIC:
            if self.require_authentication:
                errors["require_authentication"] = (
                    "Public access mode cannot require account authentication."
                )

            if self.password_required or self.token_required:
                errors["access_mode"] = (
                    "Public access mode cannot require a password or access token."
                )

        if self.access_mode == self.AccessMode.PASSWORD:
            if not self.password_required:
                errors["password_required"] = (
                    "Password access mode requires password protection."
                )

        if self.access_mode == self.AccessMode.TOKEN:
            if not self.token_required:
                errors["token_required"] = (
                    "Token access mode requires token protection."
                )

        if self.access_mode == self.AccessMode.AUTHENTICATED:
            if not self.require_authentication:
                errors["require_authentication"] = (
                    "Authenticated access mode requires account authentication."
                )

        if self.access_mode == self.AccessMode.RESTRICTED:
            if not (
                self.require_authentication
                or self.password_required
                or self.token_required
                or self.restrict_domains
                or self.restrict_ip_addresses
            ):
                errors["access_mode"] = (
                    "Restricted access mode requires at least one access restriction."
                )

        if not self.allow_public_access and not (
            self.require_authentication
            or self.password_required
            or self.token_required
            or self.restrict_domains
            or self.restrict_ip_addresses
        ):
            errors["allow_public_access"] = (
                "Disabling public access requires another access restriction."
            )

        if self.restrict_domains:
            if not isinstance(self.allowed_domains, list) or not self.allowed_domains:
                errors["allowed_domains"] = (
                    "At least one allowed domain is required when domain restrictions are enabled."
                )
            else:
                normalized_domains = []

                for domain in self.allowed_domains:
                    if not isinstance(domain, str) or not domain.strip():
                        errors["allowed_domains"] = (
                            "Allowed domains must contain non-empty hostnames."
                        )
                        break

                    normalized_domain = domain.strip().lower()

                    if "://" in normalized_domain:
                        parsed = urlparse(normalized_domain)

                        if (
                            parsed.scheme not in {"http", "https"}
                            or not parsed.hostname
                            or parsed.path not in {"", "/"}
                            or parsed.query
                            or parsed.fragment
                        ):
                            errors["allowed_domains"] = (
                                "Allowed domains must be hostnames, not full URLs or paths."
                            )
                            break

                        normalized_domain = parsed.hostname

                    if (
                        "/" in normalized_domain
                        or ":" in normalized_domain
                        or "@" in normalized_domain
                        or any(character.isspace() for character in normalized_domain)
                    ):
                        errors["allowed_domains"] = (
                            "Allowed domains must contain valid hostnames."
                        )
                        break

                    normalized_domains.append(normalized_domain)

                if "allowed_domains" not in errors:
                    self.allowed_domains = list(dict.fromkeys(normalized_domains))

        elif self.allowed_domains:
            if not isinstance(self.allowed_domains, list):
                errors["allowed_domains"] = (
                    "Allowed domains must be provided as a list."
                )

        if self.restrict_ip_addresses:
            if (
                not isinstance(self.allowed_ip_addresses, list)
                or not self.allowed_ip_addresses
            ):
                errors["allowed_ip_addresses"] = (
                    "At least one allowed IP address or network is required when IP restrictions are enabled."
                )
            else:
                import ipaddress

                normalized_addresses = []

                for address in self.allowed_ip_addresses:
                    if not isinstance(address, str) or not address.strip():
                        errors["allowed_ip_addresses"] = (
                            "Allowed IP addresses must be non-empty strings."
                        )
                        break

                    try:
                        network = ipaddress.ip_network(
                            address.strip(),
                            strict=False,
                        )
                    except ValueError:
                        errors["allowed_ip_addresses"] = (
                            f"Invalid IP address or network: {address!r}."
                        )
                        break

                    normalized_addresses.append(str(network))

                if "allowed_ip_addresses" not in errors:
                    self.allowed_ip_addresses = list(
                        dict.fromkeys(normalized_addresses)
                    )

        elif self.allowed_ip_addresses:
            if not isinstance(self.allowed_ip_addresses, list):
                errors["allowed_ip_addresses"] = (
                    "Allowed IP addresses must be provided as a list."
                )

        if self.allowed_domains and not isinstance(self.allowed_domains, list):
            errors["allowed_domains"] = (
                "Allowed domains must be provided as a list."
            )

        if self.allowed_ip_addresses and not isinstance(
            self.allowed_ip_addresses,
            list,
        ):
            errors["allowed_ip_addresses"] = (
                "Allowed IP addresses must be provided as a list."
            )

        if not isinstance(self.metadata, dict):
            errors["metadata"] = (
                "Access policy metadata must be provided as a dictionary."
            )

        if self.starts_at and self.expires_at:
            if self.expires_at <= self.starts_at:
                errors["expires_at"] = (
                    "The expiration date must be later than the start date."
                )

        if errors:
            raise ValidationError(errors)

    @property
    def is_active(self) -> bool:
        """Return whether the policy is enabled and currently effective."""
        now = timezone.now()

        return (
            self.is_enabled
            and self.status == self.Status.ACTIVE
            and (self.starts_at is None or self.starts_at <= now)
            and (self.expires_at is None or self.expires_at > now)
        )

    @property
    def is_expired(self) -> bool:
        """Return whether the policy has passed its expiration date."""
        return (
            self.expires_at is not None
            and self.expires_at <= timezone.now()
        ) or self.status == self.Status.EXPIRED

    @property
    def is_scheduled(self) -> bool:
        """Return whether the policy is scheduled to become effective."""
        return (
            self.status == self.Status.SCHEDULED
            or (
                self.starts_at is not None
                and self.starts_at > timezone.now()
                and self.status == self.Status.ACTIVE
            )
        )

    @property
    def requires_password(self) -> bool:
        """Return whether visitors must provide a password."""
        return (
            self.password_required
            or self.access_mode == self.AccessMode.PASSWORD
        )

    @property
    def requires_token(self) -> bool:
        """Return whether visitors must provide an access token."""
        return (
            self.token_required
            or self.access_mode == self.AccessMode.TOKEN
        )

    @property
    def requires_authentication(self) -> bool:
        """Return whether visitors must authenticate an account."""
        return (
            self.require_authentication
            or self.access_mode == self.AccessMode.AUTHENTICATED
        )

    @property
    def has_domain_restrictions(self) -> bool:
        return self.restrict_domains and bool(self.allowed_domains)

    @property
    def has_ip_restrictions(self) -> bool:
        return self.restrict_ip_addresses and bool(self.allowed_ip_addresses)

    def set_password(self, raw_password: str) -> None:
        """
        Hash and assign an access password.

        The raw password is never persisted. An empty password clears the
        configured password and disables password protection.
        """
        if not isinstance(raw_password, str):
            raise TypeError("The access password must be a string.")

        if not raw_password:
            self.password_hash = ""
            self.password_required = False
            return

        self.password_hash = make_password(raw_password)
        self.password_required = True

    def check_password(self, raw_password: str) -> bool:
        """Verify a supplied password against the stored password hash."""
        if not self.password_hash or not isinstance(raw_password, str):
            return False

        return check_password(raw_password, self.password_hash)

    def clear_password(self) -> None:
        """Remove the configured password and disable password protection."""
        self.password_hash = ""
        self.password_required = False

        if self.access_mode == self.AccessMode.PASSWORD:
            self.access_mode = self.AccessMode.PUBLIC

    def activate(self, *, save: bool = True) -> None:
        """Enable the policy and record its activation time."""
        self.status = self.Status.ACTIVE
        self.is_enabled = True
        self.last_activated_at = timezone.now()

        if save:
            self.full_clean()
            self.save(
                update_fields=[
                    "status",
                    "is_enabled",
                    "last_activated_at",
                    "updated_at",
                ]
            )

    def disable(self, *, save: bool = True) -> None:
        """Disable the policy without deleting its configuration."""
        self.status = self.Status.DISABLED
        self.is_enabled = False

        if save:
            self.save(update_fields=["status", "is_enabled", "updated_at"])

    def set_allowed_domains(
        self,
        domains: list[str],
        *,
        save: bool = False,
    ) -> None:
        """Replace the allowed-domain list and enable domain restrictions."""
        self.allowed_domains = domains
        self.restrict_domains = True

        if save:
            self.full_clean()
            self.save(
                update_fields=[
                    "allowed_domains",
                    "restrict_domains",
                    "updated_at",
                ]
            )

    def set_allowed_ip_addresses(
        self,
        addresses: list[str],
        *,
        save: bool = False,
    ) -> None:
        """Replace the allowed IP/network list and enable IP restrictions."""
        self.allowed_ip_addresses = addresses
        self.restrict_ip_addresses = True

        if save:
            self.full_clean()
            self.save(
                update_fields=[
                    "allowed_ip_addresses",
                    "restrict_ip_addresses",
                    "updated_at",
                ]
            )

    def allows_domain(self, domain: str) -> bool:
        """
        Check whether a hostname satisfies the configured domain restriction.

        Exact hostnames and their subdomains are accepted. A hostname must
        not be accepted merely because its text ends with an allowed domain.
        """
        if not self.restrict_domains:
            return True

        if not isinstance(domain, str) or not domain.strip():
            return False

        candidate = domain.strip().lower()

        if "://" in candidate:
            parsed = urlparse(candidate)

            if not parsed.hostname:
                return False

            candidate = parsed.hostname

        candidate = candidate.rstrip(".")

        for allowed_domain in self.allowed_domains:
            if not isinstance(allowed_domain, str):
                continue

            allowed = allowed_domain.strip().lower().rstrip(".")

            if candidate == allowed or candidate.endswith(f".{allowed}"):
                return True

        return False

    def allows_ip_address(self, ip_address: str) -> bool:
        """Check whether an IP address satisfies the configured IP restriction."""
        if not self.restrict_ip_addresses:
            return True

        if not isinstance(ip_address, str) or not ip_address.strip():
            return False

        import ipaddress

        try:
            candidate = ipaddress.ip_address(ip_address.strip())
        except ValueError:
            return False

        for allowed_address in self.allowed_ip_addresses:
            if not isinstance(allowed_address, str):
                continue

            try:
                network = ipaddress.ip_network(
                    allowed_address,
                    strict=False,
                )
            except ValueError:
                continue

            if candidate in network:
                return True

        return False

    def get_access_requirements(self) -> dict[str, Any]:
        """Return a non-secret summary of the policy's access requirements."""
        return {
            "access_mode": self.access_mode,
            "is_enabled": self.is_enabled,
            "is_active": self.is_active,
            "allow_public_access": self.allow_public_access,
            "require_authentication": self.requires_authentication,
            "password_required": self.requires_password,
            "token_required": self.requires_token,
            "restrict_domains": self.restrict_domains,
            "restrict_ip_addresses": self.restrict_ip_addresses,
            "enable_rate_limiting": self.enable_rate_limiting,
            "rate_limit_max_attempts": self.rate_limit_max_attempts,
            "rate_limit_window_seconds": self.rate_limit_window_seconds,
            "enable_suspicious_access_detection": (
                self.enable_suspicious_access_detection
            ),
            "block_suspicious_access": self.block_suspicious_access,
            "starts_at": self.starts_at,
            "expires_at": self.expires_at,
        }