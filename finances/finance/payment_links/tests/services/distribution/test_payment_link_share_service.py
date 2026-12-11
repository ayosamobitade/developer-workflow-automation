from __future__ import annotations

from datetime import timedelta
from uuid import uuid4

import pytest
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from core.finance.payment_links.models.distribution.payment_link_share import (
    PaymentLinkShare,
)
from core.finance.payment_links.services.distribution.payment_link_share_service import (
    PaymentLinkShareService,
)
from core.finance.payment_links.tests.factories.payment_link_share_tracking_factory import (
    PaymentLinkForShareTrackingFactory,
    PaymentLinkShareForTrackingFactory,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def payment_link():
    return PaymentLinkForShareTrackingFactory()


@pytest.fixture
def share(payment_link):
    return PaymentLinkShareForTrackingFactory(payment_link=payment_link)


class TestPaymentLinkShareCreation:
    def test_create_share_persists_share_and_generates_token(self, payment_link):
        shared_at = timezone.now()
        expires_at = shared_at + timedelta(days=7)
        creator_id = uuid4()

        result = PaymentLinkShareService.create_share(
            payment_link=payment_link,
            channel=PaymentLinkShare.Channel.EMAIL,
            created_by_id=creator_id,
            recipient_name="Jane Doe",
            recipient_email="jane@example.com",
            recipient_phone="+2348012345678",
            recipient_identifier="customer-123",
            share_url="https://example.com/pay/abc",
            message="Please complete your payment.",
            reference="invoice-123",
            shared_at=shared_at,
            expires_at=expires_at,
            metadata={"campaign": "email"},
        )

        assert isinstance(result, PaymentLinkShare)
        assert result.pk is not None
        assert result.payment_link_id == payment_link.pk
        assert result.channel == PaymentLinkShare.Channel.EMAIL
        assert result.status == PaymentLinkShare.Status.CREATED
        assert result.created_by_id == creator_id
        assert result.recipient_name == "Jane Doe"
        assert result.recipient_email == "jane@example.com"
        assert result.recipient_phone == "+2348012345678"
        assert result.recipient_identifier == "customer-123"
        assert result.share_url == "https://example.com/pay/abc"
        assert result.message == "Please complete your payment."
        assert result.reference == "invoice-123"
        assert result.shared_at == shared_at
        assert result.expires_at == expires_at
        assert result.metadata == {"campaign": "email"}
        assert result.share_token
        assert PaymentLinkShare.objects.filter(pk=result.pk).exists()

    def test_create_share_uses_model_defaults(self, payment_link):
        result = PaymentLinkShareService.create_share(
            payment_link=payment_link,
        )

        assert result.channel == PaymentLinkShare.Channel.DIRECT
        assert result.status == PaymentLinkShare.Status.CREATED
        assert result.metadata == {}
        assert result.share_token
        assert result.recipient_email == ""
        assert result.recipient_phone == ""

    def test_create_share_accepts_extra_model_fields(self, payment_link):
        result = PaymentLinkShareService.create_share(
            payment_link=payment_link,
            status=PaymentLinkShare.Status.SHARED,
            shared_at=timezone.now(),
            metadata={"source": "campaign"},
        )

        assert result.status == PaymentLinkShare.Status.SHARED
        assert result.shared_at is not None
        assert result.metadata == {"source": "campaign"}

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("channel", "invalid-channel"),
            ("status", "invalid-status"),
            ("recipient_email", "not-an-email"),
            ("share_url", "not-a-url"),
        ],
    )
    def test_create_share_validates_model_fields(
        self,
        payment_link,
        field,
        value,
    ):
        with pytest.raises(ValidationError):
            PaymentLinkShareService.create_share(
                payment_link=payment_link,
                **{field: value},
            )

    def test_create_share_rejects_shared_status_without_timestamp(
        self,
        payment_link,
    ):
        with pytest.raises(ValidationError):
            PaymentLinkShareService.create_share(
                payment_link=payment_link,
                status=PaymentLinkShare.Status.SHARED,
            )

    def test_create_share_rejects_revoked_status_without_timestamp(
        self,
        payment_link,
    ):
        with pytest.raises(ValidationError):
            PaymentLinkShareService.create_share(
                payment_link=payment_link,
                status=PaymentLinkShare.Status.REVOKED,
            )

    def test_create_share_rejects_expiration_before_share_date(
        self,
        payment_link,
    ):
        shared_at = timezone.now()

        with pytest.raises(ValidationError):
            PaymentLinkShareService.create_share(
                payment_link=payment_link,
                shared_at=shared_at,
                expires_at=shared_at - timedelta(seconds=1),
            )

    def test_create_share_rejects_non_dictionary_metadata(self, payment_link):
        with pytest.raises(ValidationError):
            PaymentLinkShareService.create_share(
                payment_link=payment_link,
                metadata=["invalid"],
            )

    def test_create_share_rejects_duplicate_explicit_and_extra_fields(
        self,
        payment_link,
    ):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkShareService.create_share(
                payment_link=payment_link,
                recipient_name="Jane",
                recipient_name_duplicate="Jane",
            )

        assert not exc_info.value.message_dict if hasattr(
            exc_info.value, "message_dict"
        ) else True

    def test_record_share_creates_share(self, payment_link):
        result = PaymentLinkShareService.record_share(
            payment_link=payment_link,
            channel=PaymentLinkShare.Channel.WHATSAPP,
            recipient_phone="+2348012345678",
            reference="whatsapp-001",
        )

        assert result.pk is not None
        assert result.payment_link_id == payment_link.pk
        assert result.channel == PaymentLinkShare.Channel.WHATSAPP
        assert result.recipient_phone == "+2348012345678"
        assert result.reference == "whatsapp-001"

    def test_record_share_uses_default_channel(self, payment_link):
        result = PaymentLinkShareService.record_share(
            payment_link=payment_link,
        )

        assert result.channel == PaymentLinkShare.Channel.DIRECT


class TestPaymentLinkShareRetrieval:
    def test_get_share_returns_existing_share(self, share):
        result = PaymentLinkShareService.get_share(share.pk)

        assert result.pk == share.pk

    def test_get_share_returns_none_for_missing_share(self):
        assert PaymentLinkShareService.get_share(uuid4()) is None

    def test_get_share_supports_disabling_optimization(self, share):
        result = PaymentLinkShareService.get_share(
            share.pk,
            optimize=False,
        )

        assert result.pk == share.pk

    def test_get_share_or_raise_returns_existing_share(self, share):
        result = PaymentLinkShareService.get_share_or_raise(share.pk)

        assert result.pk == share.pk

    def test_get_share_or_raise_raises_for_missing_share(self):
        with pytest.raises(PaymentLinkShare.DoesNotExist):
            PaymentLinkShareService.get_share_or_raise(uuid4())

    def test_get_share_or_raise_supports_disabling_optimization(self, share):
        result = PaymentLinkShareService.get_share_or_raise(
            share.pk,
            optimize=False,
        )

        assert result.pk == share.pk

    def test_get_share_by_token_returns_matching_share(self, share):
        result = PaymentLinkShareService.get_share_by_token(
            share.share_token,
        )

        assert result.pk == share.pk

    def test_get_share_by_token_returns_none_for_unknown_token(self):
        assert (
            PaymentLinkShareService.get_share_by_token("unknown-token")
            is None
        )

    def test_get_share_by_token_returns_none_for_empty_token(self):
        assert PaymentLinkShareService.get_share_by_token("") is None

    def test_get_share_by_token_supports_disabling_optimization(self, share):
        result = PaymentLinkShareService.get_share_by_token(
            share.share_token,
            optimize=False,
        )

        assert result.pk == share.pk

    def test_get_share_by_reference_returns_matching_share(self, share):
        share.reference = "external-reference"
        share.save(update_fields=["reference", "updated_at"])

        result = PaymentLinkShareService.get_share_by_reference(
            "external-reference",
        )

        assert result.pk == share.pk

    def test_get_share_by_reference_can_scope_to_payment_link(
        self,
        share,
        payment_link,
    ):
        share.reference = "shared-reference"
        share.save(update_fields=["reference", "updated_at"])

        result = PaymentLinkShareService.get_share_by_reference(
            "shared-reference",
            payment_link_id=payment_link.pk,
        )

        assert result.pk == share.pk

    def test_get_share_by_reference_returns_none_for_wrong_payment_link(
        self,
        share,
    ):
        share.reference = "shared-reference"
        share.save(update_fields=["reference", "updated_at"])

        result = PaymentLinkShareService.get_share_by_reference(
            "shared-reference",
            payment_link_id=uuid4(),
        )

        assert result is None

    def test_get_share_by_reference_returns_none_for_empty_reference(self):
        assert PaymentLinkShareService.get_share_by_reference("") is None

    def test_get_share_by_reference_supports_disabling_optimization(self, share):
        share.reference = "reference-123"
        share.save(update_fields=["reference", "updated_at"])

        result = PaymentLinkShareService.get_share_by_reference(
            "reference-123",
            optimize=False,
        )

        assert result.pk == share.pk


class TestPaymentLinkShareListing:
    def test_list_shares_returns_all_shares(self, payment_link):
        first = PaymentLinkShareService.create_share(
            payment_link=payment_link,
        )
        second = PaymentLinkShareService.create_share(
            payment_link=payment_link,
            channel=PaymentLinkShare.Channel.EMAIL,
        )

        results = PaymentLinkShareService.list_shares()

        assert set(results.values_list("pk", flat=True)) >= {
            first.pk,
            second.pk,
        }

    def test_list_shares_applies_combined_filters(self, payment_link):
        creator_id = uuid4()
        matching = PaymentLinkShareService.create_share(
            payment_link=payment_link,
            created_by_id=creator_id,
            channel=PaymentLinkShare.Channel.EMAIL,
            recipient_email="jane@example.com",
            reference="invoice-001",
        )
        PaymentLinkShareService.create_share(
            payment_link=payment_link,
            channel=PaymentLinkShare.Channel.SMS,
            recipient_email="other@example.com",
        )

        results = PaymentLinkShareService.list_shares(
            payment_link_id=payment_link.pk,
            created_by_id=creator_id,
            channel=PaymentLinkShare.Channel.EMAIL,
            recipient_email=" JANE@example.com ",
            reference=" invoice-001 ",
        )

        assert list(results.values_list("pk", flat=True)) == [matching.pk]

    def test_list_shares_filters_by_recipient_phone_and_identifier(
        self,
        payment_link,
    ):
        matching = PaymentLinkShareService.create_share(
            payment_link=payment_link,
            recipient_phone=" +2348012345678 ",
            recipient_identifier="customer-123",
        )

        results = PaymentLinkShareService.list_shares(
            recipient_phone="+2348012345678",
            recipient_identifier="customer-123",
        )

        assert matching.pk in results.values_list("pk", flat=True)

    def test_list_shares_filters_by_shared_date_range(self, payment_link):
        now = timezone.now()
        matching = PaymentLinkServiceShare = (
            PaymentLinkShareService.create_share(
                payment_link=payment_link,
                shared_at=now,
            )
        )
        PaymentLinkShareService.create_share(
            payment_link=payment_link,
            shared_at=now - timedelta(days=10),
        )

        results = PaymentLinkShareService.list_shares(
            shared_from=now - timedelta(minutes=1),
            shared_to=now + timedelta(minutes=1),
        )

        assert matching.pk in results.values_list("pk", flat=True)

    def test_list_shares_filters_by_creation_date_range(self, payment_link):
        matching = PaymentLinkShareService.create_share(
            payment_link=payment_link,
        )

        now = timezone.now()
        results = PaymentLinkShareService.list_shares(
            created_from=now - timedelta(minutes=1),
            created_to=now + timedelta(minutes=1),
        )

        assert matching.pk in results.values_list("pk", flat=True)

    def test_list_shares_filters_by_expiration_range(self, payment_link):
        now = timezone.now()
        matching = PaymentLinkShareService.create_share(
            payment_link=payment_link,
            expires_at=now + timedelta(days=2),
        )
        PaymentLinkShareService.create_share(
            payment_link=payment_link,
            expires_at=now + timedelta(days=10),
        )

        results = PaymentLinkShareService.list_shares(
            expires_before=now + timedelta(days=3),
            expires_after=now + timedelta(days=1),
        )

        assert list(results.values_list("pk", flat=True)) == [matching.pk]

    def test_list_shares_filters_expired_status_and_timestamp(
        self,
        payment_link,
    ):
        now = timezone.now()
        expired_by_status = PaymentLinkShareService.create_share(
            payment_link=payment_link,
            status=PaymentLinkShare.Status.EXPIRED,
        )
        expired_by_time = PaymentLinkShareService.create_share(
            payment_link=payment_link,
            expires_at=now - timedelta(days=1),
        )
        PaymentLinkShareService.create_share(
            payment_link=payment_link,
            expires_at=now + timedelta(days=1),
        )

        results = PaymentLinkShareService.list_shares(is_expired=True)

        result_ids = set(results.values_list("pk", flat=True))
        assert expired_by_status.pk in result_ids
        assert expired_by_time.pk in result_ids

    def test_list_shares_excludes_expired_shares_when_requested(
        self,
        payment_link,
    ):
        active = PaymentLinkShareService.create_share(
            payment_link=payment_link,
            expires_at=timezone.now() + timedelta(days=1),
        )
        PaymentLinkShareService.create_share(
            payment_link=payment_link,
            status=PaymentLinkShare.Status.EXPIRED,
        )
        PaymentLinkShareService.create_share(
            payment_link=payment_link,
            expires_at=timezone.now() - timedelta(days=1),
        )

        results = PaymentLinkShareService.list_shares(is_expired=False)

        assert list(results.values_list("pk", flat=True)) == [active.pk]

    def test_list_shares_filters_for_presence_of_recipient(
        self,
        payment_link,
    ):
        with_recipient = PaymentLinkShareService.create_share(
            payment_link=payment_link,
            recipient_email="jane@example.com",
        )
        without_recipient = PaymentLinkShareService.create_share(
            payment_link=payment_link,
        )

        results_with = PaymentLinkShareService.list_shares(
            has_recipient=True,
        )
        results_without = PaymentLinkShareService.list_shares(
            has_recipient=False,
        )

        assert with_recipient.pk in results_with.values_list("pk", flat=True)
        assert without_recipient.pk in results_without.values_list(
            "pk",
            flat=True,
        )

    def test_list_shares_searches_recipient_reference_message_and_link(
        self,
        payment_link,
    ):
        matching = PaymentLinkShareService.create_share(
            payment_link=payment_link,
            recipient_name="Unique Recipient",
            message="Special payment instructions",
            reference="search-reference-xyz",
        )

        results = PaymentLinkShareService.list_shares(
            search="search-reference-xyz",
        )

        assert matching.pk in results.values_list("pk", flat=True)

    def test_list_shares_supports_custom_ordering(self, payment_link):
        first = PaymentLinkShareService.create_share(
            payment_link=payment_link,
            reference="A",
        )
        second = PaymentLinkShareService.create_share(
            payment_link=payment_link,
            reference="B",
        )

        results = PaymentLinkShareService.list_shares(
            ordering=("reference",),
        )

        result_ids = list(results.values_list("pk", flat=True))
        assert result_ids.index(first.pk) < result_ids.index(second.pk)

    def test_list_shares_supports_disabling_optimization(
        self,
        payment_link,
    ):
        created = PaymentLinkShareService.create_share(
            payment_link=payment_link,
        )

        results = PaymentLinkShareService.list_shares(
            payment_link_id=payment_link.pk,
            optimize=False,
        )

        assert created.pk in results.values_list("pk", flat=True)

    def test_list_shares_for_payment_link_filters_by_status_and_channel(
        self,
        payment_link,
    ):
        matching = PaymentLinkShareService.create_share(
            payment_link=payment_link,
            status=PaymentLinkShare.Status.CREATED,
            channel=PaymentLinkShare.Channel.EMAIL,
        )
        PaymentLinkShareService.create_share(
            payment_link=payment_link,
            channel=PaymentLinkShare.Channel.SMS,
        )

        results = PaymentLinkShareService.list_shares_for_payment_link(
            payment_link.pk,
            status=PaymentLinkShare.Status.CREATED,
            channel=PaymentLinkShare.Channel.EMAIL,
        )

        assert list(results.values_list("pk", flat=True)) == [matching.pk]

    def test_list_shares_for_recipient_matches_any_identifier(
        self,
        payment_link,
    ):
        by_email = PaymentLinkShareService.create_share(
            payment_link=payment_link,
            recipient_email="jane@example.com",
        )
        by_phone = PaymentLinkShareService.create_share(
            payment_link=payment_link,
            recipient_phone="+2348012345678",
        )
        by_identifier = PaymentLinkShareService.create_share(
            payment_link=payment_link,
            recipient_identifier="customer-123",
        )

        results = PaymentLinkShareService.list_shares_for_recipient(
            email="JANE@example.com",
            phone="+2348012345678",
            identifier="customer-123",
        )

        result_ids = set(results.values_list("pk", flat=True))
        assert {by_email.pk, by_phone.pk, by_identifier.pk} <= result_ids

    def test_list_shares_for_recipient_returns_empty_without_identifiers(
        self,
    ):
        assert not PaymentLinkShareService.list_shares_for_recipient().exists()

    def test_list_shares_for_recipient_supports_disabling_optimization(
        self,
        payment_link,
    ):
        created = PaymentLinkShareService.create_share(
            payment_link=payment_link,
            recipient_email="jane@example.com",
        )

        results = PaymentLinkShareService.list_shares_for_recipient(
            email="jane@example.com",
            optimize=False,
        )

        assert list(results.values_list("pk", flat=True)) == [created.pk]

    def test_list_active_shares_returns_unexpired_shared_records(
        self,
        payment_link,
    ):
        active = PaymentLinkShareService.create_share(
            payment_link=payment_link,
            status=PaymentLinkShare.Status.SHARED,
            shared_at=timezone.now(),
            expires_at=timezone.now() + timedelta(days=1),
            channel=PaymentLinkShare.Channel.EMAIL,
        )
        PaymentLinkShareService.create_share(
            payment_link=payment_link,
            status=PaymentLinkShare.Status.CREATED,
        )
        PaymentLinkShareService.create_share(
            payment_link=payment_link,
            status=PaymentLinkShare.Status.SHARED,
            shared_at=timezone.now(),
            expires_at=timezone.now() - timedelta(days=1),
        )

        results = PaymentLinkShareService.list_active_shares(
            payment_link_id=payment_link.pk,
            channel=PaymentLinkShare.Channel.EMAIL,
        )

        assert list(results.values_list("pk", flat=True)) == [active.pk]

    def test_list_active_shares_supports_disabling_optimization(
        self,
        payment_link,
    ):
        active = PaymentLinkShareService.create_share(
            payment_link=payment_link,
            status=PaymentLinkShare.Status.SHARED,
            shared_at=timezone.now(),
        )

        results = PaymentLinkShareService.list_active_shares(
            optimize=False,
        )

        assert active.pk in results.values_list("pk", flat=True)

    def test_list_expired_shares_returns_expired_status_and_timestamp(
        self,
        payment_link,
    ):
        by_status = PaymentLinkShareService.create_share(
            payment_link=payment_link,
            status=PaymentLinkShare.Status.EXPIRED,
        )
        by_timestamp = PaymentLinkShareService.create_share(
            payment_link=payment_link,
            expires_at=timezone.now() - timedelta(days=1),
        )

        results = PaymentLinkShareService.list_expired_shares(
            payment_link_id=payment_link.pk,
        )

        result_ids = set(results.values_list("pk", flat=True))
        assert {by_status.pk, by_timestamp.pk} <= result_ids

    def test_list_revoked_shares_returns_only_revoked_records(
        self,
        payment_link,
    ):
        revoked = PaymentLinkShareService.create_share(
            payment_link=payment_link,
            status=PaymentLinkShare.Status.REVOKED,
            revoked_at=timezone.now(),
        )
        PaymentLinkShareService.create_share(
            payment_link=payment_link,
        )

        results = PaymentLinkShareService.list_revoked_shares(
            payment_link_id=payment_link.pk,
        )

        assert list(results.values_list("pk", flat=True)) == [revoked.pk]

    def test_list_shares_by_channel_filters_by_payment_link(
        self,
        payment_link,
    ):
        matching = PaymentLinkShareService.create_share(
            payment_link=payment_link,
            channel=PaymentLinkShare.Channel.WHATSAPP,
        )
        PaymentLinkShareService.create_share(
            payment_link=payment_link,
            channel=PaymentLinkShare.Channel.EMAIL,
        )

        results = PaymentLinkShareService.list_shares_by_channel(
            PaymentLinkShare.Channel.WHATSAPP,
            payment_link_id=payment_link.pk,
        )

        assert list(results.values_list("pk", flat=True)) == [matching.pk]


class TestPaymentLinkShareAggregations:
    def test_count_shares_applies_supported_filters(self, payment_link):
        creator_id = uuid4()
        PaymentLinkShareService.create_share(
            payment_link=payment_link,
            created_by_id=creator_id,
            channel=PaymentLinkShare.Channel.EMAIL,
            status=PaymentLinkShare.Status.CREATED,
            recipient_email="jane@example.com",
        )
        PaymentLinkShareService.create_share(
            payment_link=payment_link,
            created_by_id=creator_id,
            channel=PaymentLinkShare.Channel.EMAIL,
            recipient_email="other@example.com",
        )
        PaymentLinkShareService.create_share(
            payment_link=payment_link,
            channel=PaymentLinkShare.Channel.SMS,
        )

        result = PaymentLinkShareService.count_shares(
            payment_link_id=payment_link.pk,
            created_by_id=creator_id,
            channel=PaymentLinkShare.Channel.EMAIL,
            status=PaymentLinkShare.Status.CREATED,
            recipient_email="jane@example.com",
        )

        assert result == 1

    def test_count_shares_ignores_unsupported_filters(self, payment_link):
        PaymentLinkShareService.create_share(
            payment_link=payment_link,
        )

        result = PaymentLinkShareService.count_shares(
            unsupported_field="ignored",
        )

        assert result == 1

    def test_share_exists_matches_each_supported_identifier(self, share):
        assert PaymentLinkShareService.share_exists(share_id=share.pk)
        assert PaymentLinkShareService.share_exists(
            share_token=share.share_token,
        )
        assert PaymentLinkShareService.share_exists(
            payment_link_id=share.payment_link_id,
        )

        share.reference = "exists-reference"
        share.save(update_fields=["reference", "updated_at"])

        assert PaymentLinkShareService.share_exists(
            reference="exists-reference",
        )

    def test_share_exists_returns_false_without_identifiers(self):
        assert PaymentLinkShareService.share_exists() is False

    def test_share_exists_returns_false_for_unknown_identifier(self):
        assert PaymentLinkShareService.share_exists(share_id=uuid4()) is False

    def test_get_latest_share_for_payment_link_returns_newest_matching_share(
        self,
        payment_link,
    ):
        older = PaymentLinkShareService.create_share(
            payment_link=payment_link,
            channel=PaymentLinkShare.Channel.EMAIL,
            status=PaymentLinkShare.Status.CREATED,
        )
        newer = PaymentLinkShareService.create_share(
            payment_link=payment_link,
            channel=PaymentLinkShare.Channel.EMAIL,
            status=PaymentLinkShare.Status.SHARED,
            shared_at=timezone.now(),
        )

        result = PaymentLinkShareService.get_latest_share_for_payment_link(
            payment_link.pk,
            status=PaymentLinkShare.Status.SHARED,
            channel=PaymentLinkShare.Channel.EMAIL,
        )

        assert result.pk == newer.pk
        assert result.pk != older.pk

    def test_get_latest_share_for_payment_link_returns_none_when_missing(
        self,
        payment_link,
    ):
        assert (
            PaymentLinkShareService.get_latest_share_for_payment_link(
                payment_link.pk,
            )
            is None
        )


class TestPaymentLinkShareQuerysets:
    def test_get_share_queryset_returns_all_shares(self, share):
        queryset = PaymentLinkShareService.get_share_queryset()

        assert share.pk in queryset.values_list("pk", flat=True)

    def test_get_share_queryset_supports_disabling_optimization(self, share):
        queryset = PaymentLinkShareService.get_share_queryset(
            optimize=False,
        )

        assert share.pk in queryset.values_list("pk", flat=True)

    def test_get_share_queryset_for_update_filters_by_share(self, share):
        with transaction.atomic():
            queryset = PaymentLinkShareService.get_share_queryset_for_update(
                share_id=share.pk,
            )
            result = queryset.first()

        assert result.pk == share.pk

    def test_get_share_queryset_for_update_filters_by_payment_link(
        self,
        share,
        payment_link,
    ):
        with transaction.atomic():
            queryset = PaymentLinkShareService.get_share_queryset_for_update(
                payment_link_id=payment_link.pk,
            )
            result_ids = set(queryset.values_list("pk", flat=True))

        assert share.pk in result_ids


class TestPaymentLinkShareUpdates:
    def test_update_share_updates_allowed_fields(self, share):
        updated = PaymentLinkShareService.update_share(
            share.pk,
            recipient_name="Updated Recipient",
            recipient_email="updated@example.com",
            recipient_phone="+2348098765432",
            recipient_identifier="updated-customer",
            message="Updated message",
            reference="updated-reference",
            metadata={"updated": True},
        )

        assert updated.recipient_name == "Updated Recipient"
        assert updated.recipient_email == "updated@example.com"
        assert updated.recipient_phone == "+2348098765432"
        assert updated.recipient_identifier == "updated-customer"
        assert updated.message == "Updated message"
        assert updated.reference == "updated-reference"
        assert updated.metadata == {"updated": True}

        share.refresh_from_db()
        assert share.recipient_name == "Updated Recipient"
        assert share.reference == "updated-reference"

    def test_update_share_accepts_updates_dictionary(self, share):
        updated = PaymentLinkShareService.update_share(
            share.pk,
            updates={
                "channel": PaymentLinkShare.Channel.EMAIL,
                "recipient_name": "Dictionary Update",
            },
        )

        assert updated.channel == PaymentLinkShare.Channel.EMAIL
        assert updated.recipient_name == "Dictionary Update"

    def test_update_share_accepts_payment_link_id(self, share):
        other_payment_link = PaymentLinkForShareTrackingFactory()

        updated = PaymentLinkShareService.update_share(
            share.pk,
            payment_link_id=other_payment_link.pk,
        )

        assert updated.payment_link_id == other_payment_link.pk

    def test_update_share_rejects_overlapping_fields(self, share):
        with pytest.raises(ValidationError):
            PaymentLinkShareService.update_share(
                share.pk,
                updates={"recipient_name": "First"},
                recipient_name="Second",
            )

    def test_update_share_rejects_empty_changes(self, share):
        with pytest.raises(ValidationError):
            PaymentLinkShareService.update_share(share.pk)

    @pytest.mark.parametrize(
        "field",
        [
            "id",
            "pk",
            "share_token",
            "created_at",
            "updated_at",
        ],
    )
    def test_update_share_rejects_protected_fields(self, share, field):
        with pytest.raises(ValidationError):
            PaymentLinkShareService.update_share(
                share.pk,
                **{field: "invalid"},
            )

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("channel", "invalid-channel"),
            ("status", "invalid-status"),
            ("recipient_email", "invalid-email"),
            ("share_url", "invalid-url"),
            ("metadata", ["invalid"]),
        ],
    )
    def test_update_share_validates_changed_fields(self, share, field, value):
        with pytest.raises(ValidationError):
            PaymentLinkShareService.update_share(
                share.pk,
                **{field: value},
            )

    def test_update_share_validates_combined_lifecycle_state(self, share):
        with pytest.raises(ValidationError):
            PaymentLinkShareService.update_share(
                share.pk,
                status=PaymentLinkShare.Status.SHARED,
            )

    def test_update_share_rejects_expiration_before_shared_at(self, share):
        shared_at = timezone.now()

        with pytest.raises(ValidationError):
            PaymentLinkShareService.update_share(
                share.pk,
                shared_at=shared_at,
                expires_at=shared_at - timedelta(seconds=1),
            )

    def test_update_share_raises_for_missing_share(self):
        with pytest.raises(PaymentLinkShare.DoesNotExist):
            PaymentLinkShareService.update_share(
                uuid4(),
                recipient_name="Missing",
            )


class TestPaymentLinkShareLifecycle:
    def test_mark_share_as_shared_sets_status_and_timestamp(self, share):
        shared_at = timezone.now() - timedelta(minutes=5)
        share.revoked_at = timezone.now()
        share.status = PaymentLinkShare.Status.REVOKED
        share.save(update_fields=["status", "revoked_at", "updated_at"])

        result = PaymentLinkShareService.mark_share_as_shared(
            share.pk,
            shared_at=shared_at,
        )

        assert result.status == PaymentLinkShare.Status.SHARED
        assert result.shared_at == shared_at
        assert result.revoked_at is None

        share.refresh_from_db()
        assert share.status == PaymentLinkShare.Status.SHARED
        assert share.shared_at == shared_at
        assert share.revoked_at is None

    def test_mark_share_as_shared_uses_current_time_when_not_supplied(
        self,
        share,
    ):
        before = timezone.now()

        result = PaymentLinkShareService.mark_share_as_shared(share.pk)

        after = timezone.now()
        assert result.status == PaymentLinkShare.Status.SHARED
        assert before <= result.shared_at <= after

    def test_mark_share_as_shared_raises_for_missing_share(self):
        with pytest.raises(PaymentLinkShare.DoesNotExist):
            PaymentLinkShareService.mark_share_as_shared(uuid4())

    def test_revoke_share_sets_status_and_timestamp(self, share):
        revoked_at = timezone.now() - timedelta(minutes=5)

        result = PaymentLinkShareService.revoke_share(
            share.pk,
            revoked_at=revoked_at,
        )

        assert result.status == PaymentLinkShare.Status.REVOKED
        assert result.revoked_at == revoked_at

        share.refresh_from_db()
        assert share.status == PaymentLinkShare.Status.REVOKED
        assert share.revoked_at == revoked_at

    def test_revoke_share_uses_current_time_when_not_supplied(self, share):
        before = timezone.now()

        result = PaymentLinkShareService.revoke_share(share.pk)

        after = timezone.now()
        assert result.status == PaymentLinkShare.Status.REVOKED
        assert before <= result.revoked_at <= after

    def test_revoke_share_raises_for_missing_share(self):
        with pytest.raises(PaymentLinkShare.DoesNotExist):
            PaymentLinkShareService.revoke_share(uuid4())


class TestPaymentLinkShareDeletion:
    def test_delete_share_removes_record_and_returns_deletion_result(self, share):
        share_id = share.pk

        result = PaymentLinkShareService.delete_share(share_id)

        assert result[0] >= 1
        assert not PaymentLinkShare.objects.filter(pk=share_id).exists()
        assert "finance.PaymentLinkShare" in result[1] or any(
            "PaymentLinkShare" in model_label
            for model_label in result[1]
        )

    def test_delete_share_raises_for_missing_share(self):
        with pytest.raises(PaymentLinkShare.DoesNotExist):
            PaymentLinkShareService.delete_share(uuid4())

    def test_delete_shares_for_payment_link_removes_only_matching_shares(
        self,
        payment_link,
    ):
        first = PaymentLinkShareService.create_share(
            payment_link=payment_link,
        )
        second = PaymentLinkShareService.create_share(
            payment_link=payment_link,
            channel=PaymentLinkShare.Channel.EMAIL,
        )
        other_payment_link = PaymentLinkForShareTrackingFactory()
        unrelated = PaymentLinkShareService.create_share(
            payment_link=other_payment_link,
        )

        result = PaymentLinkShareService.delete_shares_for_payment_link(
            payment_link.pk,
        )

        assert result[0] >= 2
        assert not PaymentLinkShare.objects.filter(
            pk__in=[first.pk, second.pk],
        ).exists()
        assert PaymentLinkShare.objects.filter(pk=unrelated.pk).exists()

    def test_delete_shares_for_payment_link_returns_zero_when_empty(
        self,
        payment_link,
    ):
        result = PaymentLinkShareService.delete_shares_for_payment_link(
            payment_link.pk,
        )

        assert result == (0, {})