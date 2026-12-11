from __future__ import annotations

import uuid
from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_links.models.distribution.payment_link_share import (
    PaymentLinkShare,
)
from core.finance.payment_links.tests.factories.payment_link_share_factory import (
    PaymentLinkShareFactory,
)


@pytest.mark.django_db
class TestPaymentLinkShareCreation:
    def test_factory_creates_valid_share(self):
        share = PaymentLinkShareFactory()

        assert isinstance(share, PaymentLinkShare)
        assert share.pk is not None
        assert share.payment_link_id is not None
        assert share.channel == PaymentLinkShare.Channel.DIRECT
        assert share.status == PaymentLinkShare.Status.CREATED
        assert share.share_token
        assert share.created_at is not None
        assert share.updated_at is not None

    def test_share_uses_uuid_primary_key(self):
        share = PaymentLinkShareFactory()

        assert isinstance(share.pk, uuid.UUID)

    def test_share_token_is_generated_when_not_supplied(self):
        share = PaymentLinkShareFactory.build(share_token="")
        assert share.share_token == ""

        share.save()

        assert share.share_token
        assert len(share.share_token) <= 128

    def test_generated_share_tokens_are_unique(self):
        first = PaymentLinkShareFactory()
        second = PaymentLinkShareFactory()

        assert first.share_token != second.share_token

    def test_generate_share_token_returns_secure_url_safe_token(self):
        token = PaymentLinkShare.generate_share_token()

        assert isinstance(token, str)
        assert token
        assert len(token) >= 32
        assert len(token) <= 128

    def test_explicit_share_token_is_preserved(self):
        token = "custom-share-token"
        share = PaymentLinkShareFactory(share_token=token)

        assert share.share_token == token

    def test_default_field_values(self):
        share = PaymentLinkShareFactory()

        assert share.created_by_id is not None
        assert share.recipient_name == ""
        assert share.recipient_email == ""
        assert share.recipient_phone == ""
        assert share.recipient_identifier == ""
        assert share.message == ""
        assert share.metadata == {}
        assert share.shared_at is None
        assert share.revoked_at is None
        assert share.expires_at is None

    def test_metadata_uses_independent_default_dictionaries(self):
        first = PaymentLinkShareFactory(metadata={"source": "first"})
        second = PaymentLinkShareFactory()

        first.metadata["changed"] = True

        assert second.metadata == {}

    def test_factory_can_create_share_with_each_channel(self):
        for channel, _label in PaymentLinkShare.Channel.choices:
            share = PaymentLinkShareFactory(channel=channel)

            assert share.channel == channel

    def test_factory_can_create_each_status_with_required_timestamps(self):
        shared = PaymentLinkShareFactory(shared=True)
        revoked = PaymentLinkShareFactory(revoked=True)
        expired = PaymentLinkShareFactory(expired=True)

        assert shared.status == PaymentLinkShare.Status.SHARED
        assert shared.shared_at is not None

        assert revoked.status == PaymentLinkShare.Status.REVOKED
        assert revoked.revoked_at is not None

        assert expired.status == PaymentLinkShare.Status.EXPIRED
        assert expired.expires_at is not None

    def test_share_can_store_recipient_details(self):
        share = PaymentLinkShareFactory(
            recipient_name="Jane Doe",
            recipient_email="jane@example.com",
            recipient_phone="+15551234567",
            recipient_identifier="customer-123",
        )

        assert share.recipient_name == "Jane Doe"
        assert share.recipient_email == "jane@example.com"
        assert share.recipient_phone == "+15551234567"
        assert share.recipient_identifier == "customer-123"

    def test_share_can_store_url_message_reference_and_metadata(self):
        metadata = {"campaign": "summer", "source": "email"}
        share = PaymentLinkShareFactory(
            share_url="https://example.com/payment/share/abc",
            message="Please use this link to complete your payment.",
            reference="external-reference-123",
            metadata=metadata,
        )

        assert share.share_url == "https://example.com/payment/share/abc"
        assert share.message == (
            "Please use this link to complete your payment."
        )
        assert share.reference == "external-reference-123"
        assert share.metadata == metadata

    def test_created_by_id_can_be_null(self):
        share = PaymentLinkShareFactory(created_by_id=None)

        assert share.created_by_id is None


@pytest.mark.django_db
class TestPaymentLinkShareModelMetadata:
    def test_model_table_name(self):
        assert PaymentLinkShare._meta.db_table == (
            "finance_payment_link_shares"
        )

    def test_model_verbose_names(self):
        assert PaymentLinkShare._meta.verbose_name == "Payment Link Share"
        assert PaymentLinkShare._meta.verbose_name_plural == (
            "Payment Link Shares"
        )

    def test_default_ordering_is_newest_first(self):
        assert PaymentLinkShare._meta.ordering == ["-created_at"]

    def test_payment_link_relationship_uses_expected_related_name(self):
        field = PaymentLinkShare._meta.get_field("payment_link")

        assert field.remote_field.related_name == "shares"
        assert field.remote_field.on_delete is not None

    def test_share_token_is_unique(self):
        first = PaymentLinkShareFactory()
        second = PaymentLinkShareFactory.build(
            payment_link=first.payment_link,
            share_token=first.share_token,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                second.save()

    def test_string_representation_includes_payment_link_channel_and_token(self):
        share = PaymentLinkShareFactory(
            channel=PaymentLinkShare.Channel.EMAIL,
        )

        result = str(share)

        assert share.payment_link.name in result
        assert share.get_channel_display() in result
        assert share.share_token in result

    def test_expected_indexes_are_declared(self):
        index_names = {
            index.name for index in PaymentLinkShare._meta.indexes
        }

        assert {
            "pls_link_status_idx",
            "pls_link_channel_idx",
            "pls_link_shared_idx",
            "pls_channel_status_idx",
            "pls_creator_created_idx",
        }.issubset(index_names)

    def test_expected_database_constraints_are_declared(self):
        constraint_names = {
            constraint.name
            for constraint in PaymentLinkShare._meta.constraints
        }

        assert {
            "pls_expiry_after_shared",
            "pls_shared_requires_timestamp",
            "pls_revoked_requires_timestamp",
        }.issubset(constraint_names)

    def test_timestamps_are_populated_on_creation(self):
        before = timezone.now()
        share = PaymentLinkShareFactory()
        after = timezone.now()

        assert before <= share.created_at <= after
        assert before <= share.updated_at <= after


@pytest.mark.django_db
class TestPaymentLinkShareValidation:
    def test_clean_accepts_valid_share(self):
        share = PaymentLinkShareFactory.build(
            status=PaymentLinkShare.Status.SHARED,
            shared_at=timezone.now(),
            metadata={"source": "email"},
        )

        share.clean()

    def test_clean_rejects_expiration_equal_to_share_timestamp(self):
        shared_at = timezone.now()
        share = PaymentLinkShareFactory.build(
            shared_at=shared_at,
            expires_at=shared_at,
        )

        with pytest.raises(ValidationError) as exc_info:
            share.clean()

        assert "expires_at" in exc_info.value.message_dict

    def test_clean_rejects_expiration_before_share_timestamp(self):
        shared_at = timezone.now()
        share = PaymentLinkShareFactory.build(
            shared_at=shared_at,
            expires_at=shared_at - timedelta(seconds=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            share.clean()

        assert "expires_at" in exc_info.value.message_dict

    def test_clean_accepts_expiration_after_share_timestamp(self):
        shared_at = timezone.now()
        share = PaymentLinkShareFactory.build(
            shared_at=shared_at,
            expires_at=shared_at + timedelta(days=1),
        )

        share.clean()

    def test_clean_requires_timestamp_for_shared_status(self):
        share = PaymentLinkShareFactory.build(
            status=PaymentLinkShare.Status.SHARED,
            shared_at=None,
        )

        with pytest.raises(ValidationError) as exc_info:
            share.clean()

        assert "shared_at" in exc_info.value.message_dict

    def test_clean_accepts_shared_status_with_timestamp(self):
        share = PaymentLinkShareFactory.build(
            status=PaymentLinkShare.Status.SHARED,
            shared_at=timezone.now(),
        )

        share.clean()

    def test_clean_requires_timestamp_for_revoked_status(self):
        share = PaymentLinkShareFactory.build(
            status=PaymentLinkShare.Status.REVOKED,
            revoked_at=None,
        )

        with pytest.raises(ValidationError) as exc_info:
            share.clean()

        assert "revoked_at" in exc_info.value.message_dict

    def test_clean_accepts_revoked_status_with_timestamp(self):
        share = PaymentLinkShareFactory.build(
            status=PaymentLinkShare.Status.REVOKED,
            revoked_at=timezone.now(),
        )

        share.clean()

    @pytest.mark.parametrize(
        "metadata",
        [
            None,
            [],
            (),
            "invalid",
            123,
            True,
        ],
    )
    def test_clean_rejects_non_dictionary_metadata(self, metadata):
        share = PaymentLinkShareFactory.build(metadata=metadata)

        with pytest.raises(ValidationError) as exc_info:
            share.clean()

        assert "metadata" in exc_info.value.message_dict

    def test_clean_accepts_empty_metadata_dictionary(self):
        share = PaymentLinkShareFactory.build(metadata={})

        share.clean()

    def test_full_clean_rejects_invalid_recipient_email(self):
        share = PaymentLinkShareFactory.build(
            recipient_email="not-an-email",
        )

        with pytest.raises(ValidationError):
            share.full_clean()

    def test_full_clean_rejects_invalid_share_url(self):
        share = PaymentLinkShareFactory.build(
            share_url="not-a-valid-url",
        )

        with pytest.raises(ValidationError):
            share.full_clean()

    def test_database_rejects_expiration_not_after_share_timestamp(self):
        shared_at = timezone.now()
        share = PaymentLinkShareFactory.build(
            shared_at=shared_at,
            expires_at=shared_at,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                share.save()

    def test_database_rejects_shared_status_without_timestamp(self):
        share = PaymentLinkShareFactory.build(
            status=PaymentLinkShare.Status.SHARED,
            shared_at=None,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                share.save()

    def test_database_rejects_revoked_status_without_timestamp(self):
        share = PaymentLinkShareFactory.build(
            status=PaymentLinkShare.Status.REVOKED,
            revoked_at=None,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                share.save()


@pytest.mark.django_db
class TestPaymentLinkShareProperties:
    def test_is_shared_is_true_for_shared_status(self):
        share = PaymentLinkShareFactory(shared=True)

        assert share.is_shared is True

    def test_is_shared_is_false_for_other_status(self):
        share = PaymentLinkShareFactory(status=PaymentLinkShare.Status.CREATED)

        assert share.is_shared is False

    def test_is_revoked_is_true_for_revoked_status(self):
        share = PaymentLinkShareFactory(revoked=True)

        assert share.is_revoked is True

    def test_is_revoked_is_false_for_other_status(self):
        share = PaymentLinkShareFactory(status=PaymentLinkShare.Status.SHARED, shared_at=timezone.now())

        assert share.is_revoked is False

    def test_is_expired_is_true_for_expired_status(self):
        share = PaymentLinkShareFactory(
            status=PaymentLinkShare.Status.EXPIRED,
        )

        assert share.is_expired is True

    def test_is_expired_is_true_when_expiration_is_in_the_past(self):
        share = PaymentLinkShareFactory(
            status=PaymentLinkShare.Status.SHARED,
            shared_at=timezone.now() - timedelta(days=2),
            expires_at=timezone.now() - timedelta(days=1),
        )

        assert share.is_expired is True

    def test_is_expired_is_false_when_expiration_is_in_the_future(self):
        share = PaymentLinkShareFactory(
            status=PaymentLinkShare.Status.SHARED,
            shared_at=timezone.now(),
            expires_at=timezone.now() + timedelta(days=1),
        )

        assert share.is_expired is False

    def test_is_expired_is_false_without_expiration(self):
        share = PaymentLinkShareFactory()

        assert share.is_expired is False

    def test_is_active_is_true_for_current_shared_share(self):
        share = PaymentLinkShareFactory(
            shared=True,
            expires_at=timezone.now() + timedelta(days=1),
        )

        assert share.is_active is True

    def test_is_active_is_false_for_created_share(self):
        share = PaymentLinkShareFactory()

        assert share.is_active is False

    def test_is_active_is_false_for_revoked_share(self):
        share = PaymentLinkShareFactory(revoked=True)

        assert share.is_active is False

    def test_is_active_is_false_for_expired_share(self):
        share = PaymentLinkShareFactory(
            shared=True,
            expires_at=timezone.now() - timedelta(seconds=1),
        )

        assert share.is_active is False

    def test_has_recipient_is_true_for_email(self):
        share = PaymentLinkShareFactory(recipient_email="jane@example.com")

        assert share.has_recipient is True

    def test_has_recipient_is_true_for_phone(self):
        share = PaymentLinkShareFactory(recipient_phone="+15551234567")

        assert share.has_recipient is True

    def test_has_recipient_is_true_for_recipient_identifier(self):
        share = PaymentLinkShareFactory(
            recipient_identifier="customer-123",
        )

        assert share.has_recipient is True

    def test_has_recipient_is_false_without_recipient_details(self):
        share = PaymentLinkShareFactory(
            recipient_email="",
            recipient_phone="",
            recipient_identifier="",
        )

        assert share.has_recipient is False


@pytest.mark.django_db
class TestPaymentLinkShareLifecycleMethods:
    def test_mark_as_shared_updates_status_and_timestamp(self):
        share = PaymentLinkShareFactory()

        share.mark_as_shared()

        assert share.status == PaymentLinkShare.Status.SHARED
        assert share.shared_at is not None
        assert share.revoked_at is None

        share.refresh_from_db()
        assert share.status == PaymentLinkShare.Status.SHARED
        assert share.shared_at is not None
        assert share.revoked_at is None

    def test_mark_as_shared_uses_supplied_timestamp(self):
        share = PaymentLinkShareFactory()
        shared_at = timezone.now() - timedelta(hours=2)

        share.mark_as_shared(shared_at=shared_at)

        assert share.shared_at == shared_at
        assert share.status == PaymentLinkShare.Status.SHARED

    def test_mark_as_shared_clears_previous_revocation_timestamp(self):
        share = PaymentLinkShareFactory(revoked=True)

        share.mark_as_shared()

        assert share.revoked_at is None
        assert share.status == PaymentLinkShare.Status.SHARED

    def test_mark_as_shared_can_skip_database_save(self):
        share = PaymentLinkShareFactory()
        original_status = share.status
        shared_at = timezone.now()

        share.mark_as_shared(shared_at=shared_at, save=False)

        assert share.status == PaymentLinkShare.Status.SHARED
        assert share.shared_at == shared_at

        share.refresh_from_db()
        assert share.status == original_status
        assert share.shared_at is None

    def test_mark_as_shared_persists_updated_fields(self):
        share = PaymentLinkShareFactory()
        shared_at = timezone.now()

        share.mark_as_shared(shared_at=shared_at)

        share.refresh_from_db()

        assert share.status == PaymentLinkShare.Status.SHARED
        assert share.shared_at == shared_at

    def test_revoke_updates_status_and_timestamp(self):
        share = PaymentLinkShareFactory()

        share.revoke()

        assert share.status == PaymentLinkShare.Status.REVOKED
        assert share.revoked_at is not None

        share.refresh_from_db()
        assert share.status == PaymentLinkShare.Status.REVOKED
        assert share.revoked_at is not None

    def test_revoke_uses_supplied_timestamp(self):
        share = PaymentLinkShareFactory()
        revoked_at = timezone.now() - timedelta(minutes=30)

        share.revoke(revoked_at=revoked_at)

        assert share.revoked_at == revoked_at
        assert share.status == PaymentLinkShare.Status.REVOKED

    def test_revoke_can_skip_database_save(self):
        share = PaymentLinkShareFactory()
        original_status = share.status
        revoked_at = timezone.now()

        share.revoke(revoked_at=revoked_at, save=False)

        assert share.status == PaymentLinkShare.Status.REVOKED
        assert share.revoked_at == revoked_at

        share.refresh_from_db()
        assert share.status == original_status
        assert share.revoked_at is None

    def test_revoke_persists_updated_fields(self):
        share = PaymentLinkShareFactory()
        revoked_at = timezone.now()

        share.revoke(revoked_at=revoked_at)

        share.refresh_from_db()

        assert share.status == PaymentLinkShare.Status.REVOKED
        assert share.revoked_at == revoked_at

    def test_revoking_shared_share_preserves_shared_timestamp(self):
        shared_at = timezone.now() - timedelta(hours=1)
        share = PaymentLinkShareFactory(
            shared=True,
            shared_at=shared_at,
        )

        share.revoke()

        assert share.shared_at == shared_at
        assert share.status == PaymentLinkShare.Status.REVOKED
        assert share.revoked_at is not None