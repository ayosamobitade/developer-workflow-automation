from datetime import timedelta
from unittest.mock import patch

import pytest
from django.contrib.auth.hashers import check_password
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_links.models.access.payment_link_access_policy import (
    PaymentLinkAccessPolicy,
)
from core.finance.payment_links.tests.factories.payment_link_access_policy_factory import (
    PaymentLinkAccessPolicyFactory,
)
from core.finance.payment_links.tests.factories.payment_link_factory import (
    PaymentLinkFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentLinkAccessPolicyFactory:
    def test_factory_creates_valid_policy(self):
        policy = PaymentLinkAccessPolicyFactory()

        assert policy.pk is not None
        assert policy.payment_link_id is not None
        assert policy.organization_id == policy.payment_link.organization_id
        assert policy.context_id == policy.payment_link.context_id
        assert policy.access_mode == PaymentLinkAccessPolicy.AccessMode.PUBLIC
        assert policy.status == PaymentLinkAccessPolicy.Status.ACTIVE

    def test_factory_creates_password_protected_policy(self):
        policy = PaymentLinkAccessPolicyFactory(password_protected=True)

        assert policy.access_mode == PaymentLinkAccessPolicy.AccessMode.PASSWORD
        assert policy.password_required is True
        assert policy.password_hash
        assert policy.check_password("test-password")

    def test_factory_creates_token_protected_policy(self):
        policy = PaymentLinkAccessPolicyFactory(token_protected=True)

        assert policy.access_mode == PaymentLinkAccessPolicy.AccessMode.TOKEN
        assert policy.token_required is True

    def test_factory_creates_authenticated_policy(self):
        policy = PaymentLinkAccessPolicyFactory(authenticated=True)

        assert (
            policy.access_mode
            == PaymentLinkAccessPolicy.AccessMode.AUTHENTICATED
        )
        assert policy.require_authentication is True
        assert policy.allow_public_access is False

    def test_factory_creates_domain_restricted_policy(self):
        policy = PaymentLinkAccessPolicyFactory(domain_restricted=True)

        assert policy.restrict_domains is True
        assert policy.allowed_domains
        assert policy.access_mode == PaymentLinkAccessPolicy.AccessMode.RESTRICTED

    def test_factory_creates_ip_restricted_policy(self):
        policy = PaymentLinkAccessPolicyFactory(ip_restricted=True)

        assert policy.restrict_ip_addresses is True
        assert policy.allowed_ip_addresses
        assert policy.access_mode == PaymentLinkAccessPolicy.AccessMode.RESTRICTED


class TestPaymentLinkAccessPolicyModel:
    def test_creates_policy_with_default_values(self):
        policy = PaymentLinkAccessPolicyFactory()

        assert policy.status == PaymentLinkAccessPolicy.Status.ACTIVE
        assert policy.access_mode == PaymentLinkAccessPolicy.AccessMode.PUBLIC
        assert policy.is_enabled is True
        assert policy.require_authentication is False
        assert policy.allow_public_access is True
        assert policy.allow_embedded_access is False
        assert policy.allow_api_access is False
        assert policy.password_hash == ""
        assert policy.password_required is False
        assert policy.password_max_attempts == 5
        assert policy.password_lockout_minutes == 15
        assert policy.token_required is False
        assert policy.allow_multiple_tokens is True
        assert policy.token_expiration_required is False
        assert policy.max_active_tokens is None
        assert policy.restrict_domains is False
        assert policy.allowed_domains == []
        assert policy.restrict_ip_addresses is False
        assert policy.allowed_ip_addresses == []
        assert policy.enable_rate_limiting is True
        assert policy.rate_limit_max_attempts == 60
        assert policy.rate_limit_window_seconds == 60
        assert policy.rate_limit_lockout_seconds == 300
        assert policy.enable_suspicious_access_detection is True
        assert policy.block_suspicious_access is False
        assert policy.metadata == {}

    def test_generates_uuid_primary_key(self):
        policy = PaymentLinkAccessPolicyFactory()

        assert policy.pk is not None
        assert len(str(policy.pk)) == 36

    def test_enforces_one_policy_per_payment_link(self):
        payment_link = PaymentLinkFactory()

        PaymentLinkAccessPolicyFactory(payment_link=payment_link)

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentLinkAccessPolicyFactory(payment_link=payment_link)

    def test_uses_expected_database_table(self):
        assert (
            PaymentLinkAccessPolicy._meta.db_table
            == "finance_payment_link_access_policies"
        )

    def test_uses_expected_ordering(self):
        assert PaymentLinkAccessPolicy._meta.ordering == ["-created_at"]

    def test_string_representation_contains_link_and_policy_values(self):
        policy = PaymentLinkAccessPolicyFactory()

        result = str(policy)

        assert str(policy.payment_link_id) in result
        assert policy.access_mode in result
        assert policy.status in result

    def test_created_and_updated_timestamps_are_populated(self):
        policy = PaymentLinkAccessPolicyFactory()

        assert policy.created_at is not None
        assert policy.updated_at is not None

    def test_metadata_uses_independent_default_dictionaries(self):
        first = PaymentLinkAccessPolicyFactory()
        second = PaymentLinkAccessPolicyFactory()

        first.metadata["source"] = "first"

        assert second.metadata == {}


class TestPaymentLinkAccessPolicyValidation:
    def test_rejects_organization_mismatch(self):
        policy = PaymentLinkAccessPolicyFactory(
            organization_id=PaymentLinkFactory().organization_id,
        )

        with pytest.raises(ValidationError) as exc_info:
            policy.full_clean()

        assert "organization_id" in exc_info.value.message_dict

    def test_rejects_context_mismatch(self):
        payment_link = PaymentLinkFactory()

        if payment_link.context_id is None:
            pytest.skip("The payment link factory does not assign a context.")

        policy = PaymentLinkAccessPolicyFactory(
            payment_link=payment_link,
            context_id=PaymentLinkFactory().context_id,
        )

        if policy.context_id == payment_link.context_id:
            policy.context_id = PaymentLinkFactory().pk

        with pytest.raises(ValidationError) as exc_info:
            policy.full_clean()

        assert "context_id" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "access_mode",
        ["invalid", "", "unknown"],
    )
    def test_rejects_unsupported_access_mode(self, access_mode):
        policy = PaymentLinkAccessPolicyFactory.build(
            access_mode=access_mode,
        )

        with pytest.raises(ValidationError) as exc_info:
            policy.full_clean()

        assert "access_mode" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "status",
        ["invalid", "", "unknown"],
    )
    def test_rejects_unsupported_status(self, status):
        policy = PaymentLinkAccessPolicyFactory.build(status=status)

        with pytest.raises(ValidationError) as exc_info:
            policy.full_clean()

        assert "status" in exc_info.value.message_dict

    def test_password_mode_requires_password_hash(self):
        policy = PaymentLinkAccessPolicyFactory.build(
            access_mode=PaymentLinkAccessPolicy.AccessMode.PASSWORD,
            password_required=True,
            password_hash="",
        )

        with pytest.raises(ValidationError) as exc_info:
            policy.full_clean()

        assert "password_hash" in exc_info.value.message_dict

    def test_password_required_requires_password_hash(self):
        policy = PaymentLinkAccessPolicyFactory.build(
            password_required=True,
            password_hash="",
        )

        with pytest.raises(ValidationError) as exc_info:
            policy.full_clean()

        assert "password_hash" in exc_info.value.message_dict

    def test_token_mode_requires_token_protection(self):
        policy = PaymentLinkAccessPolicyFactory.build(
            access_mode=PaymentLinkAccessPolicy.AccessMode.TOKEN,
            token_required=False,
        )

        with pytest.raises(ValidationError) as exc_info:
            policy.full_clean()

        assert "token_required" in exc_info.value.message_dict

    def test_authenticated_mode_requires_authentication(self):
        policy = PaymentLinkAccessPolicyFactory.build(
            access_mode=PaymentLinkAccessPolicy.AccessMode.AUTHENTICATED,
            require_authentication=False,
        )

        with pytest.raises(ValidationError) as exc_info:
            policy.full_clean()

        assert "require_authentication" in exc_info.value.message_dict

    def test_public_mode_rejects_required_authentication(self):
        policy = PaymentLinkAccessPolicyFactory.build(
            access_mode=PaymentLinkAccessPolicy.AccessMode.PUBLIC,
            require_authentication=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            policy.full_clean()

        assert "require_authentication" in exc_info.value.message_dict

    def test_public_mode_rejects_password_protection(self):
        policy = PaymentLinkAccessPolicyFactory.build(
            access_mode=PaymentLinkAccessPolicy.AccessMode.PUBLIC,
            password_required=True,
            password_hash="hashed-password",
        )

        with pytest.raises(ValidationError) as exc_info:
            policy.full_clean()

        assert "access_mode" in exc_info.value.message_dict

    def test_public_mode_rejects_token_protection(self):
        policy = PaymentLinkAccessPolicyFactory.build(
            access_mode=PaymentLinkAccessPolicy.AccessMode.PUBLIC,
            token_required=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            policy.full_clean()

        assert "access_mode" in exc_info.value.message_dict

    def test_restricted_mode_requires_at_least_one_restriction(self):
        policy = PaymentLinkAccessPolicyFactory.build(
            access_mode=PaymentLinkAccessPolicy.AccessMode.RESTRICTED,
            require_authentication=False,
            password_required=False,
            token_required=False,
            restrict_domains=False,
            restrict_ip_addresses=False,
        )

        with pytest.raises(ValidationError) as exc_info:
            policy.full_clean()

        assert "access_mode" in exc_info.value.message_dict

    def test_disabling_public_access_requires_another_restriction(self):
        policy = PaymentLinkAccessPolicyFactory.build(
            allow_public_access=False,
            require_authentication=False,
            password_required=False,
            token_required=False,
            restrict_domains=False,
            restrict_ip_addresses=False,
        )

        with pytest.raises(ValidationError) as exc_info:
            policy.full_clean()

        assert "allow_public_access" in exc_info.value.message_dict

    def test_domain_restriction_requires_nonempty_domain_list(self):
        policy = PaymentLinkAccessPolicyFactory.build(
            restrict_domains=True,
            allowed_domains=[],
        )

        with pytest.raises(ValidationError) as exc_info:
            policy.full_clean()

        assert "allowed_domains" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "domains",
        [
            ["example.com/path"],
            ["ftp://example.com"],
            ["https://example.com/path"],
            ["https://example.com?query=1"],
            [""],
            ["   "],
            [None],
            ["example.com:8080"],
        ],
    )
    def test_rejects_invalid_allowed_domains(self, domains):
        policy = PaymentLinkAccessPolicyFactory.build(
            restrict_domains=True,
            allowed_domains=domains,
        )

        with pytest.raises(ValidationError) as exc_info:
            policy.full_clean()

        assert "allowed_domains" in exc_info.value.message_dict

    def test_normalizes_and_deduplicates_allowed_domains(self):
        policy = PaymentLinkAccessPolicyFactory.build(
            restrict_domains=True,
            allowed_domains=[
                " EXAMPLE.COM ",
                "https://Example.com",
                "payments.example.org",
            ],
        )

        policy.full_clean()

        assert policy.allowed_domains == [
            "example.com",
            "payments.example.org",
        ]

    def test_rejects_non_list_allowed_domains_when_restriction_is_enabled(self):
        policy = PaymentLinkAccessPolicyFactory.build(
            restrict_domains=True,
            allowed_domains="example.com",
        )

        with pytest.raises(ValidationError) as exc_info:
            policy.full_clean()

        assert "allowed_domains" in exc_info.value.message_dict

    def test_ip_restriction_requires_nonempty_address_list(self):
        policy = PaymentLinkAccessPolicyFactory.build(
            restrict_ip_addresses=True,
            allowed_ip_addresses=[],
        )

        with pytest.raises(ValidationError) as exc_info:
            policy.full_clean()

        assert "allowed_ip_addresses" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "addresses",
        [
            ["not-an-ip"],
            [""],
            ["   "],
            [None],
        ],
    )
    def test_rejects_invalid_allowed_ip_addresses(self, addresses):
        policy = PaymentLinkAccessPolicyFactory.build(
            restrict_ip_addresses=True,
            allowed_ip_addresses=addresses,
        )

        with pytest.raises(ValidationError) as exc_info:
            policy.full_clean()

        assert "allowed_ip_addresses" in exc_info.value.message_dict

    def test_normalizes_and_deduplicates_allowed_ip_networks(self):
        policy = PaymentLinkAccessPolicyFactory.build(
            restrict_ip_addresses=True,
            allowed_ip_addresses=[
                "192.0.2.10",
                "192.0.2.10/32",
                "2001:db8::1",
            ],
        )

        policy.full_clean()

        assert policy.allowed_ip_addresses == [
            "192.0.2.10/32",
            "2001:db8::1/128",
        ]

    def test_rejects_non_dictionary_metadata(self):
        policy = PaymentLinkAccessPolicyFactory.build(
            metadata=["invalid"],
        )

        with pytest.raises(ValidationError) as exc_info:
            policy.full_clean()

        assert "metadata" in exc_info.value.message_dict

    def test_rejects_expiration_before_start(self):
        start = timezone.now()
        policy = PaymentLinkAccessPolicyFactory.build(
            starts_at=start,
            expires_at=start - timedelta(seconds=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            policy.full_clean()

        assert "expires_at" in exc_info.value.message_dict

    def test_accepts_expiration_after_start(self):
        start = timezone.now()

        policy = PaymentLinkAccessPolicyFactory.build(
            starts_at=start,
            expires_at=start + timedelta(days=1),
        )

        policy.full_clean()

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("password_max_attempts", 0),
            ("password_max_attempts", 101),
            ("password_lockout_minutes", 0),
            ("password_lockout_minutes", 1441),
            ("max_active_tokens", 0),
            ("max_active_tokens", 100001),
            ("rate_limit_max_attempts", 0),
            ("rate_limit_max_attempts", 1000001),
            ("rate_limit_window_seconds", 0),
            ("rate_limit_window_seconds", 86401),
            ("rate_limit_lockout_seconds", -1),
            ("rate_limit_lockout_seconds", 604801),
        ],
    )
    def test_validates_numeric_field_ranges(self, field, value):
        policy = PaymentLinkAccessPolicyFactory.build(**{field: value})

        with pytest.raises(ValidationError):
            policy.full_clean()

    def test_accepts_null_max_active_tokens(self):
        policy = PaymentLinkAccessPolicyFactory.build(max_active_tokens=None)

        policy.full_clean()

        assert policy.max_active_tokens is None


class TestPaymentLinkAccessPolicyPasswordMethods:
    def test_set_password_hashes_raw_password(self):
        policy = PaymentLinkAccessPolicyFactory.build()

        policy.set_password("strong-test-password")

        assert policy.password_hash
        assert policy.password_hash != "strong-test-password"
        assert check_password("strong-test-password", policy.password_hash)
        assert policy.password_required is True

    def test_check_password_accepts_correct_password(self):
        policy = PaymentLinkAccessPolicyFactory(password_protected=True)

        assert policy.check_password("test-password") is True

    def test_check_password_rejects_incorrect_password(self):
        policy = PaymentLinkAccessPolicyFactory(password_protected=True)

        assert policy.check_password("incorrect-password") is False

    def test_check_password_returns_false_without_password_hash(self):
        policy = PaymentLinkAccessPolicyFactory.build()

        assert policy.check_password("any-password") is False

    @pytest.mark.parametrize("raw_password", [None, 123, [], {}])
    def test_check_password_returns_false_for_non_string_input(self, raw_password):
        policy = PaymentLinkAccessPolicyFactory(password_protected=True)

        assert policy.check_password(raw_password) is False

    def test_set_password_rejects_non_string_input(self):
        policy = PaymentLinkAccessPolicyFactory.build()

        with pytest.raises(TypeError):
            policy.set_password(123)

    def test_set_empty_password_clears_hash_and_required_flag(self):
        policy = PaymentLinkAccessPolicyFactory(password_protected=True)

        policy.set_password("")

        assert policy.password_hash == ""
        assert policy.password_required is False

    def test_clear_password_removes_password_and_switches_password_mode_to_public(self):
        policy = PaymentLinkAccessPolicyFactory(password_protected=True)

        policy.clear_password()

        assert policy.password_hash == ""
        assert policy.password_required is False
        assert policy.access_mode == PaymentLinkAccessPolicy.AccessMode.PUBLIC

    def test_clear_password_preserves_other_access_modes(self):
        policy = PaymentLinkAccessPolicyFactory(token_protected=True)
        policy.password_hash = "existing-hash"
        policy.password_required = True

        policy.clear_password()

        assert policy.password_hash == ""
        assert policy.password_required is False
        assert policy.access_mode == PaymentLinkAccessPolicy.AccessMode.TOKEN


class TestPaymentLinkAccessPolicyProperties:
    def test_is_active_for_enabled_active_policy_without_date_limits(self):
        policy = PaymentLinkAccessPolicyFactory()

        assert policy.is_active is True

    def test_is_not_active_when_disabled(self):
        policy = PaymentLinkAccessPolicyFactory(disabled=True)

        assert policy.is_active is False

    def test_is_not_active_when_status_is_not_active(self):
        policy = PaymentLinkAccessPolicyFactory(
            status=PaymentLinkAccessPolicy.Status.SCHEDULED,
        )

        assert policy.is_active is False

    def test_is_active_at_start_boundary(self):
        now = timezone.now()
        policy = PaymentLinkAccessPolicyFactory(
            starts_at=now - timedelta(seconds=1),
            expires_at=now + timedelta(days=1),
        )

        assert policy.is_active is True

    def test_is_not_active_before_start(self):
        policy = PaymentLinkAccessPolicyFactory(
            starts_at=timezone.now() + timedelta(days=1),
        )

        assert policy.is_active is False

    def test_is_not_active_at_expiration_boundary(self):
        policy = PaymentLinkAccessPolicyFactory(
            expires_at=timezone.now(),
        )

        assert policy.is_active is False

    def test_is_expired_when_expiration_is_in_the_past(self):
        policy = PaymentLinkAccessPolicyFactory(
            expires_at=timezone.now() - timedelta(seconds=1),
        )

        assert policy.is_expired is True

    def test_is_expired_when_status_is_expired(self):
        policy = PaymentLinkAccessPolicyFactory(
            status=PaymentLinkAccessPolicy.Status.EXPIRED,
        )

        assert policy.is_expired is True

    def test_is_not_expired_without_expiration_or_expired_status(self):
        policy = PaymentLinkAccessPolicyFactory()

        assert policy.is_expired is False

    def test_is_scheduled_when_status_is_scheduled(self):
        policy = PaymentLinkAccessPolicyFactory(
            status=PaymentLinkAccessPolicy.Status.SCHEDULED,
        )

        assert policy.is_scheduled is True

    def test_is_scheduled_when_active_policy_starts_in_future(self):
        policy = PaymentLinkAccessPolicyFactory(
            starts_at=timezone.now() + timedelta(days=1),
        )

        assert policy.is_scheduled is True

    def test_is_not_scheduled_for_current_active_policy(self):
        policy = PaymentLinkAccessPolicyFactory()

        assert policy.is_scheduled is False

    def test_requires_password_property(self):
        password_policy = PaymentLinkAccessPolicyFactory(
            password_protected=True,
        )
        public_policy = PaymentLinkAccessPolicyFactory()

        assert password_policy.requires_password is True
        assert public_policy.requires_password is False

    def test_requires_token_property(self):
        token_policy = PaymentLinkAccessPolicyFactory(token_protected=True)
        public_policy = PaymentLinkAccessPolicyFactory()

        assert token_policy.requires_token is True
        assert public_policy.requires_token is False

    def test_requires_authentication_property(self):
        authenticated_policy = PaymentLinkAccessPolicyFactory(
            authenticated=True,
        )
        public_policy = PaymentLinkAccessPolicyFactory()

        assert authenticated_policy.requires_authentication is True
        assert public_policy.requires_authentication is False

    def test_has_domain_restrictions_property(self):
        restricted_policy = PaymentLinkAccessPolicyFactory(
            domain_restricted=True,
        )
        unrestricted_policy = PaymentLinkAccessPolicyFactory()

        assert restricted_policy.has_domain_restrictions is True
        assert unrestricted_policy.has_domain_restrictions is False

    def test_has_ip_restrictions_property(self):
        restricted_policy = PaymentLinkAccessPolicyFactory(
            ip_restricted=True,
        )
        unrestricted_policy = PaymentLinkAccessPolicyFactory()

        assert restricted_policy.has_ip_restrictions is True
        assert unrestricted_policy.has_ip_restrictions is False


class TestPaymentLinkAccessPolicyStateMethods:
    def test_activate_updates_policy_state(self):
        policy = PaymentLinkAccessPolicyFactory(disabled=True)

        policy.activate()

        assert policy.status == PaymentLinkAccessPolicy.Status.ACTIVE
        assert policy.is_enabled is True
        assert policy.last_activated_at is not None

        policy.refresh_from_db()
        assert policy.status == PaymentLinkAccessPolicy.Status.ACTIVE
        assert policy.is_enabled is True
        assert policy.last_activated_at is not None

    def test_activate_without_save_changes_only_instance(self):
        policy = PaymentLinkAccessPolicyFactory(disabled=True)
        original_activation_time = policy.last_activated_at

        policy.activate(save=False)

        assert policy.status == PaymentLinkAccessPolicy.Status.ACTIVE
        assert policy.is_enabled is True
        assert policy.last_activated_at is not None

        policy.refresh_from_db()
        assert policy.status == PaymentLinkAccessPolicy.Status.DISABLED
        assert policy.is_enabled is False
        assert policy.last_activated_at == original_activation_time

    def test_activate_rejects_invalid_policy_configuration(self):
        policy = PaymentLinkAccessPolicyFactory(disabled=True)
        policy.access_mode = PaymentLinkAccessPolicy.AccessMode.PASSWORD
        policy.password_required = True
        policy.password_hash = ""

        with pytest.raises(ValidationError):
            policy.activate()

        policy.refresh_from_db()
        assert policy.status == PaymentLinkAccessPolicy.Status.DISABLED

    def test_disable_updates_policy_state(self):
        policy = PaymentLinkAccessPolicyFactory()

        policy.disable()

        assert policy.status == PaymentLinkAccessPolicy.Status.DISABLED
        assert policy.is_enabled is False

        policy.refresh_from_db()
        assert policy.status == PaymentLinkAccessPolicy.Status.DISABLED
        assert policy.is_enabled is False

    def test_disable_without_save_changes_only_instance(self):
        policy = PaymentLinkAccessPolicyFactory()

        policy.disable(save=False)

        assert policy.status == PaymentLinkAccessPolicy.Status.DISABLED
        assert policy.is_enabled is False

        policy.refresh_from_db()
        assert policy.status == PaymentLinkAccessPolicy.Status.ACTIVE
        assert policy.is_enabled is True

    def test_set_allowed_domains_updates_configuration_without_saving(self):
        policy = PaymentLinkAccessPolicyFactory()

        policy.set_allowed_domains(["example.com", "payments.example.org"])

        assert policy.restrict_domains is True
        assert policy.allowed_domains == [
            "example.com",
            "payments.example.org",
        ]

        policy.refresh_from_db()
        assert policy.restrict_domains is False
        assert policy.allowed_domains == []

    def test_set_allowed_domains_can_save_configuration(self):
        policy = PaymentLinkAccessPolicyFactory()

        policy.set_allowed_domains(
            ["EXAMPLE.COM"],
            save=True,
        )

        policy.refresh_from_db()
        assert policy.restrict_domains is True
        assert policy.allowed_domains == ["example.com"]

    def test_set_allowed_domains_rejects_invalid_configuration_when_saving(self):
        policy = PaymentLinkAccessPolicyFactory()

        with pytest.raises(ValidationError):
            policy.set_allowed_domains(["invalid/path"], save=True)

        policy.refresh_from_db()
        assert policy.restrict_domains is False
        assert policy.allowed_domains == []

    def test_set_allowed_ip_addresses_updates_configuration_without_saving(self):
        policy = PaymentLinkAccessPolicyFactory()

        policy.set_allowed_ip_addresses(["192.0.2.10"])

        assert policy.restrict_ip_addresses is True
        assert policy.allowed_ip_addresses == ["192.0.2.10"]

        policy.refresh_from_db()
        assert policy.restrict_ip_addresses is False
        assert policy.allowed_ip_addresses == []

    def test_set_allowed_ip_addresses_can_save_configuration(self):
        policy = PaymentLinkAccessPolicyFactory()

        policy.set_allowed_ip_addresses(
            ["192.0.2.10"],
            save=True,
        )

        policy.refresh_from_db()
        assert policy.restrict_ip_addresses is True
        assert policy.allowed_ip_addresses == ["192.0.2.10/32"]

    def test_set_allowed_ip_addresses_rejects_invalid_configuration_when_saving(self):
        policy = PaymentLinkAccessPolicyFactory()

        with pytest.raises(ValidationError):
            policy.set_allowed_ip_addresses(["invalid-ip"], save=True)

        policy.refresh_from_db()
        assert policy.restrict_ip_addresses is False
        assert policy.allowed_ip_addresses == []


class TestPaymentLinkAccessPolicyDomainChecks:
    def test_allows_any_domain_when_domain_restriction_is_disabled(self):
        policy = PaymentLinkAccessPolicyFactory()

        assert policy.allows_domain("untrusted.example") is True

    def test_allows_exact_configured_domain(self):
        policy = PaymentLinkAccessPolicyFactory(domain_restricted=True)

        assert policy.allows_domain("example.com") is True

    def test_allows_subdomain_of_configured_domain(self):
        policy = PaymentLinkAccessPolicyFactory(domain_restricted=True)

        assert policy.allows_domain("checkout.example.com") is True

    def test_domain_check_is_case_insensitive(self):
        policy = PaymentLinkAccessPolicyFactory(domain_restricted=True)

        assert policy.allows_domain("CHECKOUT.EXAMPLE.COM") is True

    def test_domain_check_accepts_url_input(self):
        policy = PaymentLinkAccessPolicyFactory(domain_restricted=True)

        assert policy.allows_domain("https://checkout.example.com/pay") is True

    def test_domain_check_rejects_unlisted_domain(self):
        policy = PaymentLinkAccessPolicyFactory(domain_restricted=True)

        assert policy.allows_domain("other.com") is False

    def test_domain_check_rejects_suffix_spoofing(self):
        policy = PaymentLinkAccessPolicyFactory(domain_restricted=True)

        assert policy.allows_domain("notexample.com") is False

    def test_domain_check_rejects_empty_input_when_restricted(self):
        policy = PaymentLinkAccessPolicyFactory(domain_restricted=True)

        assert policy.allows_domain("") is False
        assert policy.allows_domain("   ") is False

    def test_domain_check_rejects_non_string_input_when_restricted(self):
        policy = PaymentLinkAccessPolicyFactory(domain_restricted=True)

        assert policy.allows_domain(None) is False


class TestPaymentLinkAccessPolicyIPAddressChecks:
    def test_allows_any_ip_when_ip_restriction_is_disabled(self):
        policy = PaymentLinkAccessPolicyFactory()

        assert policy.allows_ip_address("203.0.113.10") is True

    def test_allows_ip_inside_configured_ipv4_network(self):
        policy = PaymentLinkAccessPolicyFactory(ip_restricted=True)

        assert policy.allows_ip_address("192.0.2.25") is True

    def test_rejects_ip_outside_configured_ipv4_network(self):
        policy = PaymentLinkAccessPolicyFactory(ip_restricted=True)

        assert policy.allows_ip_address("198.51.100.10") is False

    def test_allows_ip_inside_configured_ipv6_network(self):
        policy = PaymentLinkAccessPolicyFactory(
            restrict_ip_addresses=True,
            allowed_ip_addresses=["2001:db8::/32"],
        )

        assert policy.allows_ip_address("2001:db8::10") is True

    def test_rejects_invalid_ip_input(self):
        policy = PaymentLinkAccessPolicyFactory(ip_restricted=True)

        assert policy.allows_ip_address("not-an-ip") is False

    def test_rejects_empty_ip_input_when_restricted(self):
        policy = PaymentLinkAccessPolicyFactory(ip_restricted=True)

        assert policy.allows_ip_address("") is False
        assert policy.allows_ip_address("   ") is False

    def test_rejects_non_string_ip_input_when_restricted(self):
        policy = PaymentLinkAccessPolicyFactory(ip_restricted=True)

        assert policy.allows_ip_address(None) is False


class TestPaymentLinkAccessPolicyRequirements:
    def test_returns_non_secret_access_requirements(self):
        policy = PaymentLinkAccessPolicyFactory(
            password_protected=True,
            enable_rate_limiting=True,
            rate_limit_max_attempts=25,
            rate_limit_window_seconds=120,
        )

        requirements = policy.get_access_requirements()

        assert requirements == {
            "access_mode": PaymentLinkAccessPolicy.AccessMode.PASSWORD,
            "is_enabled": True,
            "is_active": True,
            "allow_public_access": True,
            "require_authentication": False,
            "password_required": True,
            "token_required": False,
            "restrict_domains": False,
            "restrict_ip_addresses": False,
            "enable_rate_limiting": True,
            "rate_limit_max_attempts": 25,
            "rate_limit_window_seconds": 120,
            "enable_suspicious_access_detection": True,
            "block_suspicious_access": False,
            "starts_at": None,
            "expires_at": None,
        }

    def test_does_not_expose_password_hash(self):
        policy = PaymentLinkAccessPolicyFactory(password_protected=True)

        requirements = policy.get_access_requirements()

        assert "password_hash" not in requirements
        assert "test-password" not in str(requirements)

    def test_reports_disabled_policy_as_inactive(self):
        policy = PaymentLinkAccessPolicyFactory(disabled=True)

        requirements = policy.get_access_requirements()

        assert requirements["is_active"] is False
        assert requirements["is_enabled"] is False


class TestPaymentLinkAccessPolicyDatabaseBehavior:
    def test_cascade_deletes_policy_when_payment_link_is_deleted(self):
        policy = PaymentLinkAccessPolicyFactory()
        policy_id = policy.pk

        policy.payment_link.delete()

        assert not PaymentLinkAccessPolicy.objects.filter(pk=policy_id).exists()

    def test_persists_policy_configuration(self):
        policy = PaymentLinkAccessPolicyFactory(
            domain_restricted=True,
            metadata={"environment": "test"},
            internal_notes="Internal policy note",
        )

        policy.refresh_from_db()

        assert policy.restrict_domains is True
        assert policy.allowed_domains == [
            "example.com",
            "payments.example.org",
        ]
        assert policy.metadata == {"environment": "test"}
        assert policy.internal_notes == "Internal policy note"

    def test_updated_at_changes_after_save(self):
        policy = PaymentLinkAccessPolicyFactory()
        original_updated_at = policy.updated_at

        with patch("django.utils.timezone.now") as mocked_now:
            later = original_updated_at + timedelta(minutes=1)
            mocked_now.return_value = later
            policy.name = "Updated policy"
            policy.save(update_fields=["name", "updated_at"])

        policy.refresh_from_db()

        assert policy.updated_at > original_updated_at