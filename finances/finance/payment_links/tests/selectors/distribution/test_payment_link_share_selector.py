from __future__ import annotations

from datetime import timedelta

import pytest
from django.db import transaction
from django.utils import timezone

from core.finance.payment_links.models.distribution.payment_link_share import (
    PaymentLinkShare,
)
from core.finance.payment_links.selectors.distribution.payment_link_share_selector import (
    PaymentLinkShareSelector,
)
from core.finance.payment_links.tests.factories.payment_link_share_factory import (
    PaymentLinkShareFactory,
)


@pytest.mark.django_db
class TestPaymentLinkShareSelectorQuerysets:
    def test_get_queryset_returns_all_shares(self):
        shares = PaymentLinkShareFactory.create_batch(3)

        queryset = PaymentLinkShareSelector.get_queryset()

        assert queryset.count() == 3
        assert set(queryset.values_list("pk", flat=True)) == {
            share.pk for share in shares
        }

    def test_get_queryset_can_disable_optimization(self):
        share = PaymentLinkShareFactory()

        queryset = PaymentLinkShareSelector.get_queryset(optimize=False)

        assert queryset.get(pk=share.pk) == share
        assert queryset.query.select_related == False

    def test_get_share_queryset_returns_composable_queryset(self):
        share = PaymentLinkShareFactory(channel=PaymentLinkShare.Channel.EMAIL)

        queryset = PaymentLinkShareSelector.get_share_queryset().filter(
            channel=PaymentLinkShare.Channel.EMAIL
        )

        assert list(queryset) == [share]

    def test_get_share_queryset_can_disable_optimization(self):
        share = PaymentLinkShareFactory()

        queryset = PaymentLinkShareSelector.get_share_queryset(
            optimize=False
        )

        assert queryset.get(pk=share.pk) == share
        assert queryset.query.select_related == False

    def test_get_share_queryset_for_update_can_filter_by_share(self):
        share = PaymentLinkShareFactory()
        PaymentLinkShareFactory()

        with transaction.atomic():
            queryset = PaymentLinkShareSelector.get_share_queryset_for_update(
                share_id=share.pk
            )

            assert list(queryset) == [share]

    def test_get_share_queryset_for_update_can_filter_by_payment_link(self):
        first = PaymentLinkShareFactory()
        second = PaymentLinkShareFactory(
            payment_link=first.payment_link
        )
        PaymentLinkShareFactory()

        with transaction.atomic():
            queryset = PaymentLinkShareSelector.get_share_queryset_for_update(
                payment_link_id=first.payment_link_id
            )

            assert set(queryset.values_list("pk", flat=True)) == {
                first.pk,
                second.pk,
            }

    def test_get_share_queryset_for_update_accepts_both_filters(self):
        first = PaymentLinkShareFactory()
        second = PaymentLinkShareFactory(
            payment_link=first.payment_link
        )
        PaymentLinkShareFactory()

        with transaction.atomic():
            queryset = PaymentLinkShareSelector.get_share_queryset_for_update(
                share_id=first.pk,
                payment_link_id=first.payment_link_id,
            )

            assert list(queryset) == [first]

    def test_get_share_queryset_for_update_without_filters_returns_all(self):
        first = PaymentLinkShareFactory()
        second = PaymentLinkShareFactory()

        with transaction.atomic():
            queryset = PaymentLinkShareSelector.get_share_queryset_for_update()

            assert set(queryset.values_list("pk", flat=True)) == {
                first.pk,
                second.pk,
            }


@pytest.mark.django_db
class TestPaymentLinkShareSelectorRetrieval:
    def test_get_share_returns_matching_share(self):
        share = PaymentLinkShareFactory()

        result = PaymentLinkShareSelector.get_share(share.pk)

        assert result == share

    def test_get_share_returns_none_for_unknown_id(self):
        result = PaymentLinkShareSelector.get_share(
            "00000000-0000-0000-0000-000000000001"
        )

        assert result is None

    def test_get_share_accepts_string_uuid(self):
        share = PaymentLinkShareFactory()

        result = PaymentLinkShareSelector.get_share(str(share.pk))

        assert result == share

    def test_get_share_can_disable_optimization(self):
        share = PaymentLinkShareFactory()

        result = PaymentLinkShareSelector.get_share(
            share.pk,
            optimize=False,
        )

        assert result == share

    def test_get_share_or_raise_returns_matching_share(self):
        share = PaymentLinkShareFactory()

        result = PaymentLinkShareSelector.get_share_or_raise(share.pk)

        assert result == share

    def test_get_share_or_raise_raises_for_unknown_id(self):
        with pytest.raises(PaymentLinkShare.DoesNotExist):
            PaymentLinkShareSelector.get_share_or_raise(
                "00000000-0000-0000-0000-000000000001"
            )

    def test_get_share_or_raise_can_disable_optimization(self):
        share = PaymentLinkShareFactory()

        result = PaymentLinkShareSelector.get_share_or_raise(
            share.pk,
            optimize=False,
        )

        assert result == share

    def test_get_share_by_token_returns_matching_share(self):
        share = PaymentLinkShareFactory()

        result = PaymentLinkShareSelector.get_share_by_token(
            share.share_token
        )

        assert result == share

    def test_get_share_by_token_returns_none_for_unknown_token(self):
        result = PaymentLinkShareSelector.get_share_by_token(
            "unknown-share-token"
        )

        assert result is None

    @pytest.mark.parametrize("token", ["", None])
    def test_get_share_by_token_returns_none_for_empty_token(self, token):
        assert PaymentLinkShareSelector.get_share_by_token(token) is None

    def test_get_share_by_token_can_disable_optimization(self):
        share = PaymentLinkShareFactory()

        result = PaymentLinkShareSelector.get_share_by_token(
            share.share_token,
            optimize=False,
        )

        assert result == share

    def test_get_share_by_reference_returns_matching_share(self):
        share = PaymentLinkShareFactory(reference="external-reference-1")

        result = PaymentLinkShareSelector.get_share_by_reference(
            "external-reference-1"
        )

        assert result == share

    def test_get_share_by_reference_returns_none_for_unknown_reference(self):
        result = PaymentLinkShareSelector.get_share_by_reference(
            "unknown-reference"
        )

        assert result is None

    @pytest.mark.parametrize("reference", ["", None])
    def test_get_share_by_reference_returns_none_for_empty_reference(
        self,
        reference,
    ):
        assert (
            PaymentLinkShareSelector.get_share_by_reference(reference)
            is None
        )

    def test_get_share_by_reference_can_scope_to_payment_link(self):
        first = PaymentLinkShareFactory(reference="shared-reference")
        second = PaymentLinkShareFactory(reference="shared-reference")

        result = PaymentLinkShareSelector.get_share_by_reference(
            "shared-reference",
            payment_link_id=second.payment_link_id,
        )

        assert result == second
        assert result.payment_link_id != first.payment_link_id

    def test_get_share_by_reference_returns_none_for_wrong_payment_link(self):
        first = PaymentLinkShareFactory(reference="shared-reference")
        other = PaymentLinkShareFactory()

        result = PaymentLinkShareSelector.get_share_by_reference(
            "shared-reference",
            payment_link_id=other.payment_link_id,
        )

        assert result is None
        assert first.payment_link_id != other.payment_link_id

    def test_get_share_by_reference_can_disable_optimization(self):
        share = PaymentLinkShareFactory(reference="external-reference")

        result = PaymentLinkShareSelector.get_share_by_reference(
            "external-reference",
            optimize=False,
        )

        assert result == share


@pytest.mark.django_db
class TestPaymentLinkShareSelectorListShares:
    def test_list_shares_returns_all_shares(self):
        shares = PaymentLinkShareFactory.create_batch(3)

        result = PaymentLinkShareSelector.list_shares()

        assert result.count() == 3
        assert set(result.values_list("pk", flat=True)) == {
            share.pk for share in shares
        }

    def test_list_shares_filters_by_payment_link(self):
        first = PaymentLinkShareFactory()
        second = PaymentLinkShareFactory(
            payment_link=first.payment_link
        )
        PaymentLinkShareFactory()

        result = PaymentLinkShareSelector.list_shares(
            payment_link_id=first.payment_link_id
        )

        assert set(result.values_list("pk", flat=True)) == {
            first.pk,
            second.pk,
        }

    def test_list_shares_filters_by_creator(self):
        creator_id = PaymentLinkShareFactory().created_by_id
        matching = PaymentLinkShareFactory(created_by_id=creator_id)
        PaymentLinkShareFactory()

        result = PaymentLinkShareSelector.list_shares(
            created_by_id=creator_id
        )

        assert list(result) == [matching]

    def test_list_shares_filters_by_channel(self):
        matching = PaymentLinkShareFactory(
            channel=PaymentLinkShare.Channel.EMAIL
        )
        PaymentLinkShareFactory(channel=PaymentLinkShare.Channel.SMS)

        result = PaymentLinkShareSelector.list_shares(
            channel=PaymentLinkShare.Channel.EMAIL
        )

        assert list(result) == [matching]

    def test_list_shares_filters_by_status(self):
        matching = PaymentLinkShareFactory(shared=True)
        PaymentLinkShareFactory()

        result = PaymentLinkShareSelector.list_shares(
            status=PaymentLinkShare.Status.SHARED
        )

        assert list(result) == [matching]

    def test_list_shares_filters_by_recipient_email_case_insensitively(self):
        matching = PaymentLinkShareFactory(
            recipient_email="Jane.Doe@example.com"
        )
        PaymentLinkShareFactory(
            recipient_email="other@example.com"
        )

        result = PaymentLinkShareSelector.list_shares(
            recipient_email="  jane.doe@EXAMPLE.com  "
        )

        assert list(result) == [matching]

    def test_list_shares_filters_by_recipient_phone(self):
        matching = PaymentLinkShareFactory(
            recipient_phone=" +15551234567 "
        )
        PaymentLinkShareFactory(recipient_phone="+15550000000")

        result = PaymentLinkShareSelector.list_shares(
            recipient_phone=" +15551234567 "
        )

        assert list(result) == [matching]

    def test_list_shares_filters_by_recipient_identifier(self):
        matching = PaymentLinkShareFactory(
            recipient_identifier=" customer-123 "
        )
        PaymentLinkShareFactory(
            recipient_identifier="customer-456"
        )

        result = PaymentLinkShareSelector.list_shares(
            recipient_identifier=" customer-123 "
        )

        assert list(result) == [matching]

    def test_list_shares_filters_by_reference(self):
        matching = PaymentLinkShareFactory(reference=" ref-123 ")
        PaymentLinkShareFactory(reference="ref-456")

        result = PaymentLinkShareSelector.list_shares(
            reference=" ref-123 "
        )

        assert list(result) == [matching]

    def test_list_shares_filters_by_shared_date_range(self):
        start = timezone.now() - timedelta(days=3)
        end = timezone.now() - timedelta(days=1)

        matching = PaymentLinkShareFactory(
            shared=True,
            shared_at=start + timedelta(hours=12),
        )
        PaymentLinkShareFactory(
            shared=True,
            shared_at=start - timedelta(hours=1),
        )
        PaymentLinkShareFactory(
            shared=True,
            shared_at=end + timedelta(hours=1),
        )

        result = PaymentLinkShareSelector.list_shares(
            shared_from=start,
            shared_to=end,
        )

        assert list(result) == [matching]

    def test_list_shares_includes_shared_from_boundary(self):
        shared_at = timezone.now()
        matching = PaymentLinkShareFactory(
            shared=True,
            shared_at=shared_at,
        )

        result = PaymentLinkShareSelector.list_shares(
            shared_from=shared_at
        )

        assert matching in result

    def test_list_shares_includes_shared_to_boundary(self):
        shared_at = timezone.now()
        matching = PaymentLinkShareFactory(
            shared=True,
            shared_at=shared_at,
        )

        result = PaymentLinkShareSelector.list_shares(
            shared_to=shared_at
        )

        assert matching in result

    def test_list_shares_filters_by_created_date_range(self):
        start = timezone.now() - timedelta(days=1)
        end = timezone.now() + timedelta(days=1)

        matching = PaymentLinkShareFactory()
        PaymentLinkShareFactory()

        result = PaymentLinkShareSelector.list_shares(
            created_from=start,
            created_to=end,
        )

        assert matching in result
        assert result.count() == 2

    def test_list_shares_filters_expiring_before_timestamp(self):
        boundary = timezone.now()
        matching = PaymentLinkShareFactory(
            expires_at=boundary - timedelta(hours=1)
        )
        PaymentLinkShareFactory(
            expires_at=boundary + timedelta(hours=1)
        )
        PaymentLinkShareFactory(expires_at=None)

        result = PaymentLinkShareSelector.list_shares(
            expires_before=boundary
        )

        assert list(result) == [matching]

    def test_list_shares_filters_expiring_after_timestamp(self):
        boundary = timezone.now()
        matching = PaymentLinkShareFactory(
            expires_at=boundary + timedelta(hours=1)
        )
        PaymentLinkShareFactory(
            expires_at=boundary - timedelta(hours=1)
        )
        PaymentLinkShareFactory(expires_at=None)

        result = PaymentLinkShareSelector.list_shares(
            expires_after=boundary
        )

        assert list(result) == [matching]

    def test_list_shares_filters_expired_status_or_past_expiration(self):
        past = timezone.now() - timedelta(days=1)
        expired_by_status = PaymentLinkShareFactory(
            status=PaymentLinkShare.Status.EXPIRED
        )
        expired_by_timestamp = PaymentLinkShareFactory(
            expires_at=past
        )
        PaymentLinkShareFactory()
        PaymentLinkShareFactory(
            expires_at=timezone.now() + timedelta(days=1)
        )

        result = PaymentLinkShareSelector.list_shares(is_expired=True)

        assert set(result.values_list("pk", flat=True)) == {
            expired_by_status.pk,
            expired_by_timestamp.pk,
        }

    def test_list_shares_excludes_expired_shares_when_is_expired_false(self):
        active = PaymentLinkShareFactory(
            shared=True,
            expires_at=timezone.now() + timedelta(days=1),
        )
        never_expires = PaymentLinkShareFactory(
            shared=True,
            expires_at=None,
        )
        PaymentLinkShareFactory(
            status=PaymentLinkShare.Status.EXPIRED
        )
        PaymentLinkShareFactory(
            expires_at=timezone.now() - timedelta(days=1)
        )

        result = PaymentLinkShareSelector.list_shares(is_expired=False)

        assert set(result.values_list("pk", flat=True)) == {
            active.pk,
            never_expires.pk,
        }

    def test_list_shares_filters_shares_with_recipient(self):
        email_share = PaymentLinkShareFactory(
            recipient_email="jane@example.com"
        )
        phone_share = PaymentLinkShareFactory(
            recipient_phone="+15551234567"
        )
        identifier_share = PaymentLinkShareFactory(
            recipient_identifier="customer-123"
        )
        PaymentLinkShareFactory()

        result = PaymentLinkShareSelector.list_shares(
            has_recipient=True
        )

        assert set(result.values_list("pk", flat=True)) == {
            email_share.pk,
            phone_share.pk,
            identifier_share.pk,
        }

    def test_list_shares_filters_shares_without_recipient(self):
        matching = PaymentLinkShareFactory(
            recipient_email="",
            recipient_phone="",
            recipient_identifier="",
        )
        PaymentLinkShareFactory(
            recipient_email="jane@example.com"
        )
        PaymentLinkShareFactory(
            recipient_phone="+15551234567"
        )

        result = PaymentLinkShareSelector.list_shares(
            has_recipient=False
        )

        assert list(result) == [matching]

    def test_list_shares_searches_recipient_name(self):
        matching = PaymentLinkShareFactory(
            recipient_name="Jane Doe"
        )
        PaymentLinkShareFactory(recipient_name="John Smith")

        result = PaymentLinkShareSelector.list_shares(search="jane")

        assert list(result) == [matching]

    def test_list_shares_searches_recipient_email(self):
        matching = PaymentLinkShareFactory(
            recipient_email="jane@example.com"
        )
        PaymentLinkShareFactory(
            recipient_email="john@example.com"
        )

        result = PaymentLinkShareSelector.list_shares(
            search="JANE@EXAMPLE"
        )

        assert list(result) == [matching]

    def test_list_shares_searches_recipient_phone(self):
        matching = PaymentLinkShareFactory(
            recipient_phone="+15551234567"
        )
        PaymentLinkShareFactory(
            recipient_phone="+15550000000"
        )

        result = PaymentLinkShareSelector.list_shares(
            search="1234567"
        )

        assert list(result) == [matching]

    def test_list_shares_searches_recipient_identifier(self):
        matching = PaymentLinkShareFactory(
            recipient_identifier="customer-abc"
        )
        PaymentLinkShareFactory(
            recipient_identifier="customer-xyz"
        )

        result = PaymentLinkShareSelector.list_shares(
            search="customer-abc"
        )

        assert list(result) == [matching]

    def test_list_shares_searches_reference(self):
        matching = PaymentLinkShareFactory(reference="invoice-ref-123")
        PaymentLinkShareFactory(reference="invoice-ref-456")

        result = PaymentLinkShareSelector.list_shares(
            search="ref-123"
        )

        assert list(result) == [matching]

    def test_list_shares_searches_message(self):
        matching = PaymentLinkShareFactory(
            message="Your outstanding invoice is ready."
        )
        PaymentLinkShareFactory(message="A different notification.")

        result = PaymentLinkShareSelector.list_shares(
            search="outstanding invoice"
        )

        assert list(result) == [matching]

    def test_list_shares_searches_share_token(self):
        matching = PaymentLinkShareFactory()
        PaymentLinkShareFactory()

        result = PaymentLinkShareSelector.list_shares(
            search=matching.share_token[-8:]
        )

        assert list(result) == [matching]

    def test_list_shares_searches_payment_link_name(self):
        matching = PaymentLinkShareFactory()
        PaymentLinkShareFactory()

        result = PaymentLinkShareSelector.list_shares(
            search=matching.payment_link.name
        )

        assert matching in result

    def test_list_shares_searches_payment_link_title(self):
        matching = PaymentLinkShareFactory()
        PaymentLinkShareFactory()

        result = PaymentLinkShareSelector.list_shares(
            search=matching.payment_link.title
        )

        assert matching in result

    def test_list_shares_ignores_blank_search_term(self):
        shares = PaymentLinkShareFactory.create_batch(2)

        result = PaymentLinkShareSelector.list_shares(search="   ")

        assert set(result.values_list("pk", flat=True)) == {
            share.pk for share in shares
        }

    def test_list_shares_applies_custom_ordering(self):
        first = PaymentLinkShareFactory(reference="first")
        second = PaymentLinkShareFactory(reference="second")
        third = PaymentLinkShareFactory(reference="third")

        result = PaymentLinkShareSelector.list_shares(
            ordering=("reference",)
        )

        assert list(result) == [first, second, third]

    def test_list_shares_can_disable_optimization(self):
        share = PaymentLinkShareFactory()

        result = PaymentLinkShareSelector.list_shares(
            optimize=False
        )

        assert list(result) == [share]

    def test_list_shares_combines_regular_filters_with_and_semantics(self):
        payment_link = PaymentLinkShareFactory().payment_link
        matching = PaymentLinkShareFactory(
            payment_link=payment_link,
            channel=PaymentLinkShare.Channel.EMAIL,
            status=PaymentLinkShare.Status.CREATED,
        )
        PaymentLinkShareFactory(
            payment_link=payment_link,
            channel=PaymentLinkShare.Channel.SMS,
            status=PaymentLinkShare.Status.CREATED,
        )
        PaymentLinkShareFactory(
            payment_link=payment_link,
            channel=PaymentLinkShare.Channel.EMAIL,
            status=PaymentLinkShare.Status.SHARED,
            shared_at=timezone.now(),
        )

        result = PaymentLinkShareSelector.list_shares(
            payment_link_id=payment_link.pk,
            channel=PaymentLinkShare.Channel.EMAIL,
            status=PaymentLinkShare.Status.CREATED,
        )

        assert list(result) == [matching]


@pytest.mark.django_db
class TestPaymentLinkShareSelectorScopedLists:
    def test_list_shares_for_payment_link_returns_all_link_shares(self):
        first = PaymentLinkShareFactory()
        second = PaymentLinkShareFactory(
            payment_link=first.payment_link
        )
        PaymentLinkShareFactory()

        result = PaymentLinkShareSelector.list_shares_for_payment_link(
            first.payment_link_id
        )

        assert set(result.values_list("pk", flat=True)) == {
            first.pk,
            second.pk,
        }

    def test_list_shares_for_payment_link_filters_by_status(self):
        payment_link = PaymentLinkShareFactory().payment_link
        matching = PaymentLinkShareFactory(
            payment_link=payment_link,
            status=PaymentLinkShare.Status.CREATED,
        )
        PaymentLinkShareFactory(
            payment_link=payment_link,
            shared=True,
        )

        result = PaymentLinkShareSelector.list_shares_for_payment_link(
            payment_link.pk,
            status=PaymentLinkShare.Status.CREATED,
        )

        assert list(result) == [matching]

    def test_list_shares_for_payment_link_filters_by_channel(self):
        payment_link = PaymentLinkShareFactory().payment_link
        matching = PaymentLinkShareFactory(
            payment_link=payment_link,
            channel=PaymentLinkShare.Channel.EMAIL,
        )
        PaymentLinkShareFactory(
            payment_link=payment_link,
            channel=PaymentLinkShare.Channel.SMS,
        )

        result = PaymentLinkShareSelector.list_shares_for_payment_link(
            payment_link.pk,
            channel=PaymentLinkShare.Channel.EMAIL,
        )

        assert list(result) == [matching]

    def test_list_shares_for_payment_link_combines_filters(self):
        payment_link = PaymentLinkShareFactory().payment_link
        matching = PaymentLinkShareFactory(
            payment_link=payment_link,
            status=PaymentLinkShare.Status.CREATED,
            channel=PaymentLinkShare.Channel.EMAIL,
        )
        PaymentLinkShareFactory(
            payment_link=payment_link,
            status=PaymentLinkShare.Status.CREATED,
            channel=PaymentLinkShare.Channel.SMS,
        )

        result = PaymentLinkShareSelector.list_shares_for_payment_link(
            payment_link.pk,
            status=PaymentLinkShare.Status.CREATED,
            channel=PaymentLinkShare.Channel.EMAIL,
        )

        assert list(result) == [matching]

    def test_list_shares_for_payment_link_can_disable_optimization(self):
        share = PaymentLinkShareFactory()

        result = PaymentLinkShareSelector.list_shares_for_payment_link(
            share.payment_link_id,
            optimize=False,
        )

        assert list(result) == [share]

    def test_list_shares_for_recipient_matches_email_case_insensitively(self):
        matching = PaymentLinkShareFactory(
            recipient_email="Jane@example.com"
        )
        PaymentLinkShareFactory(
            recipient_email="john@example.com"
        )

        result = PaymentLinkShareSelector.list_shares_for_recipient(
            email=" JANE@EXAMPLE.COM "
        )

        assert list(result) == [matching]

    def test_list_shares_for_recipient_matches_phone(self):
        matching = PaymentLinkShareFactory(
            recipient_phone="+15551234567"
        )
        PaymentLinkShareFactory(
            recipient_phone="+15550000000"
        )

        result = PaymentLinkShareSelector.list_shares_for_recipient(
            phone=" +15551234567 "
        )

        assert list(result) == [matching]

    def test_list_shares_for_recipient_matches_identifier(self):
        matching = PaymentLinkShareFactory(
            recipient_identifier="customer-123"
        )
        PaymentLinkShareFactory(
            recipient_identifier="customer-456"
        )

        result = PaymentLinkShareSelector.list_shares_for_recipient(
            identifier=" customer-123 "
        )

        assert list(result) == [matching]

    def test_list_shares_for_recipient_matches_any_supplied_identifier(self):
        email_match = PaymentLinkShareFactory(
            recipient_email="jane@example.com"
        )
        phone_match = PaymentLinkShareFactory(
            recipient_phone="+15551234567"
        )
        identifier_match = PaymentLinkShareFactory(
            recipient_identifier="customer-123"
        )
        PaymentLinkShareFactory()

        result = PaymentLinkShareSelector.list_shares_for_recipient(
            email="jane@example.com",
            phone="+15551234567",
            identifier="customer-123",
        )

        assert set(result.values_list("pk", flat=True)) == {
            email_match.pk,
            phone_match.pk,
            identifier_match.pk,
        }

    def test_list_shares_for_recipient_returns_empty_when_no_identifier_given(
        self,
    ):
        PaymentLinkShareFactory(recipient_email="jane@example.com")

        result = PaymentLinkShareSelector.list_shares_for_recipient()

        assert result.count() == 0

    def test_list_shares_for_recipient_returns_empty_for_nonmatching_values(
        self,
    ):
        PaymentLinkShareFactory(recipient_email="jane@example.com")

        result = PaymentLinkShareSelector.list_shares_for_recipient(
            email="unknown@example.com",
            phone="+15550000000",
        )

        assert result.count() == 0

    def test_list_shares_for_recipient_can_disable_optimization(self):
        share = PaymentLinkShareFactory(
            recipient_email="jane@example.com"
        )

        result = PaymentLinkShareSelector.list_shares_for_recipient(
            email="jane@example.com",
            optimize=False,
        )

        assert list(result) == [share]

    def test_list_active_shares_returns_shared_unexpired_shares(self):
        active = PaymentLinkShareFactory(
            shared=True,
            expires_at=timezone.now() + timedelta(days=1),
        )
        never_expires = PaymentLinkShareFactory(shared=True)
        PaymentLinkShareFactory()
        PaymentLinkShareFactory(revoked=True)
        PaymentLinkShareFactory(
            status=PaymentLinkShare.Status.EXPIRED
        )
        PaymentLinkShareFactory(
            shared=True,
            expires_at=timezone.now() - timedelta(days=1),
        )

        result = PaymentLinkShareSelector.list_active_shares()

        assert set(result.values_list("pk", flat=True)) == {
            active.pk,
            never_expires.pk,
        }

    def test_list_active_shares_filters_by_payment_link(self):
        first = PaymentLinkShareFactory(shared=True)
        second = PaymentLinkShareFactory(
            payment_link=first.payment_link,
            shared=True,
        )
        PaymentLinkShareFactory(shared=True)

        result = PaymentLinkShareSelector.list_active_shares(
            payment_link_id=first.payment_link_id
        )

        assert set(result.values_list("pk", flat=True)) == {
            first.pk,
            second.pk,
        }

    def test_list_active_shares_filters_by_channel(self):
        matching = PaymentLinkShareFactory(
            shared=True,
            channel=PaymentLinkShare.Channel.EMAIL,
        )
        PaymentLinkShareFactory(
            shared=True,
            channel=PaymentLinkShare.Channel.SMS,
        )

        result = PaymentLinkShareSelector.list_active_shares(
            channel=PaymentLinkShare.Channel.EMAIL
        )

        assert list(result) == [matching]

    def test_list_active_shares_combines_payment_link_and_channel(self):
        payment_link = PaymentLinkShareFactory().payment_link
        matching = PaymentLinkShareFactory(
            payment_link=payment_link,
            shared=True,
            channel=PaymentLinkShare.Channel.EMAIL,
        )
        PaymentLinkShareFactory(
            payment_link=payment_link,
            shared=True,
            channel=PaymentLinkShare.Channel.SMS,
        )
        PaymentLinkShareFactory(
            shared=True,
            channel=PaymentLinkShare.Channel.EMAIL,
        )

        result = PaymentLinkShareSelector.list_active_shares(
            payment_link_id=payment_link.pk,
            channel=PaymentLinkShare.Channel.EMAIL,
        )

        assert list(result) == [matching]

    def test_list_active_shares_can_disable_optimization(self):
        share = PaymentLinkShareFactory(shared=True)

        result = PaymentLinkShareSelector.list_active_shares(
            optimize=False
        )

        assert list(result) == [share]

    def test_list_expired_shares_returns_expired_status_or_past_expiration(
        self,
    ):
        expired_by_status = PaymentLinkShareFactory(
            status=PaymentLinkShare.Status.EXPIRED
        )
        expired_by_date = PaymentLinkShareFactory(
            expires_at=timezone.now() - timedelta(days=1)
        )
        PaymentLinkShareFactory()
        PaymentLinkShareFactory(
            expires_at=timezone.now() + timedelta(days=1)
        )

        result = PaymentLinkShareSelector.list_expired_shares()

        assert set(result.values_list("pk", flat=True)) == {
            expired_by_status.pk,
            expired_by_date.pk,
        }

    def test_list_expired_shares_filters_by_payment_link(self):
        first = PaymentLinkShareFactory(
            status=PaymentLinkShare.Status.EXPIRED
        )
        second = PaymentLinkShareFactory(
            payment_link=first.payment_link,
            expires_at=timezone.now() - timedelta(days=1),
        )
        PaymentLinkShareFactory(
            status=PaymentLinkShare.Status.EXPIRED
        )

        result = PaymentLinkShareSelector.list_expired_shares(
            payment_link_id=first.payment_link_id
        )

        assert set(result.values_list("pk", flat=True)) == {
            first.pk,
            second.pk,
        }

    def test_list_expired_shares_can_disable_optimization(self):
        share = PaymentLinkShareFactory(
            status=PaymentLinkShare.Status.EXPIRED
        )

        result = PaymentLinkShareSelector.list_expired_shares(
            optimize=False
        )

        assert list(result) == [share]

    def test_list_revoked_shares_returns_only_revoked_shares(self):
        revoked = PaymentLinkShareFactory(revoked=True)
        PaymentLinkShareFactory()
        PaymentLinkShareFactory(shared=True)

        result = PaymentLinkShareSelector.list_revoked_shares()

        assert list(result) == [revoked]

    def test_list_revoked_shares_filters_by_payment_link(self):
        first = PaymentLinkShareFactory(revoked=True)
        second = PaymentLinkShareFactory(
            payment_link=first.payment_link,
            revoked=True,
        )
        PaymentLinkShareFactory(revoked=True)

        result = PaymentLinkShareSelector.list_revoked_shares(
            payment_link_id=first.payment_link_id
        )

        assert set(result.values_list("pk", flat=True)) == {
            first.pk,
            second.pk,
        }

    def test_list_revoked_shares_can_disable_optimization(self):
        share = PaymentLinkShareFactory(revoked=True)

        result = PaymentLinkShareSelector.list_revoked_shares(
            optimize=False
        )

        assert list(result) == [share]

    def test_list_shares_by_channel_returns_matching_channel(self):
        matching = PaymentLinkShareFactory(
            channel=PaymentLinkShare.Channel.WHATSAPP
        )
        PaymentLinkShareFactory(channel=PaymentLinkShare.Channel.EMAIL)

        result = PaymentLinkShareSelector.list_shares_by_channel(
            PaymentLinkShare.Channel.WHATSAPP
        )

        assert list(result) == [matching]

    def test_list_shares_by_channel_filters_by_payment_link(self):
        first = PaymentLinkShareFactory(
            channel=PaymentLinkShare.Channel.EMAIL
        )
        second = PaymentLinkShareFactory(
            payment_link=first.payment_link,
            channel=PaymentLinkShare.Channel.EMAIL,
        )
        PaymentLinkShareFactory(
            channel=PaymentLinkShare.Channel.EMAIL
        )

        result = PaymentLinkShareSelector.list_shares_by_channel(
            PaymentLinkShare.Channel.EMAIL,
            payment_link_id=first.payment_link_id,
        )

        assert set(result.values_list("pk", flat=True)) == {
            first.pk,
            second.pk,
        }

    def test_list_shares_by_channel_can_disable_optimization(self):
        share = PaymentLinkShareFactory(
            channel=PaymentLinkShare.Channel.TELEGRAM
        )

        result = PaymentLinkShareSelector.list_shares_by_channel(
            PaymentLinkShare.Channel.TELEGRAM,
            optimize=False,
        )

        assert list(result) == [share]


@pytest.mark.django_db
class TestPaymentLinkShareSelectorCountsAndExistence:
    def test_count_shares_returns_total_count(self):
        PaymentLinkShareFactory.create_batch(3)

        assert PaymentLinkShareSelector.count_shares() == 3

    def test_count_shares_filters_by_payment_link(self):
        first = PaymentLinkShareFactory()
        PaymentLinkShareFactory(payment_link=first.payment_link)
        PaymentLinkShareFactory()

        assert (
            PaymentLinkShareSelector.count_shares(
                payment_link_id=first.payment_link_id
            )
            == 2
        )

    def test_count_shares_filters_by_creator(self):
        creator_id = PaymentLinkShareFactory().created_by_id
        PaymentLinkShareFactory(created_by_id=creator_id)
        PaymentLinkShareFactory(created_by_id=creator_id)
        PaymentLinkShareFactory()

        assert (
            PaymentLinkShareSelector.count_shares(
                created_by_id=creator_id
            )
            == 2
        )

    def test_count_shares_filters_by_channel(self):
        PaymentLinkShareFactory(channel=PaymentLinkShare.Channel.EMAIL)
        PaymentLinkShareFactory(channel=PaymentLinkShare.Channel.EMAIL)
        PaymentLinkShareFactory(channel=PaymentLinkShare.Channel.SMS)

        assert (
            PaymentLinkShareSelector.count_shares(
                channel=PaymentLinkShare.Channel.EMAIL
            )
            == 2
        )

    def test_count_shares_filters_by_status(self):
        PaymentLinkShareFactory(shared=True)
        PaymentLinkShareFactory(shared=True)
        PaymentLinkShareFactory()

        assert (
            PaymentLinkShareSelector.count_shares(
                status=PaymentLinkShare.Status.SHARED
            )
            == 2
        )

    def test_count_shares_filters_by_recipient_email(self):
        PaymentLinkShareFactory(recipient_email="jane@example.com")
        PaymentLinkShareFactory(recipient_email="john@example.com")

        assert (
            PaymentLinkShareSelector.count_shares(
                recipient_email="jane@example.com"
            )
            == 1
        )

    def test_count_shares_filters_by_recipient_phone(self):
        PaymentLinkShareFactory(recipient_phone="+15551234567")
        PaymentLinkShareFactory(recipient_phone="+15550000000")

        assert (
            PaymentLinkShareSelector.count_shares(
                recipient_phone="+15551234567"
            )
            == 1
        )

    def test_count_shares_filters_by_recipient_identifier(self):
        PaymentLinkShareFactory(
            recipient_identifier="customer-123"
        )
        PaymentLinkShareFactory(
            recipient_identifier="customer-456"
        )

        assert (
            PaymentLinkShareSelector.count_shares(
                recipient_identifier="customer-123"
            )
            == 1
        )

    def test_count_shares_filters_by_reference(self):
        PaymentLinkShareFactory(reference="reference-123")
        PaymentLinkShareFactory(reference="reference-456")

        assert (
            PaymentLinkShareSelector.count_shares(
                reference="reference-123"
            )
            == 1
        )

    def test_count_shares_combines_supported_filters(self):
        payment_link = PaymentLinkShareFactory().payment_link
        creator_id = PaymentLinkShareFactory().created_by_id
        PaymentLinkShareFactory(
            payment_link=payment_link,
            created_by_id=creator_id,
            channel=PaymentLinkShare.Channel.EMAIL,
            status=PaymentLinkShare.Status.CREATED,
            reference="matching-reference",
        )
        PaymentLinkShareFactory(
            payment_link=payment_link,
            created_by_id=creator_id,
            channel=PaymentLinkShare.Channel.SMS,
            status=PaymentLinkShare.Status.CREATED,
            reference="other-reference",
        )

        assert (
            PaymentLinkShareSelector.count_shares(
                payment_link_id=payment_link.pk,
                created_by_id=creator_id,
                channel=PaymentLinkShare.Channel.EMAIL,
                status=PaymentLinkShare.Status.CREATED,
                reference="matching-reference",
            )
            == 1
        )

    def test_count_shares_ignores_unsupported_filter_names(self):
        PaymentLinkShareFactory()
        PaymentLinkShareFactory()

        assert (
            PaymentLinkShareSelector.count_shares(
                unsupported_filter="does-not-match"
            )
            == 2
        )

    def test_share_exists_returns_true_for_share_id(self):
        share = PaymentLinkShareFactory()

        assert PaymentLinkShareSelector.share_exists(
            share_id=share.pk
        ) is True

    def test_share_exists_returns_false_for_unknown_share_id(self):
        assert PaymentLinkShareSelector.share_exists(
            share_id="00000000-0000-0000-0000-000000000001"
        ) is False

    def test_share_exists_returns_true_for_share_token(self):
        share = PaymentLinkShareFactory()

        assert PaymentLinkShareSelector.share_exists(
            share_token=share.share_token
        ) is True

    def test_share_exists_returns_false_for_unknown_share_token(self):
        assert PaymentLinkShareSelector.share_exists(
            share_token="unknown-token"
        ) is False

    def test_share_exists_returns_true_for_reference(self):
        share = PaymentLinkShareFactory(reference="known-reference")

        assert PaymentLinkShareSelector.share_exists(
            reference=share.reference
        ) is True

    def test_share_exists_returns_false_for_unknown_reference(self):
        assert PaymentLinkShareSelector.share_exists(
            reference="unknown-reference"
        ) is False

    def test_share_exists_returns_true_for_payment_link_with_shares(self):
        share = PaymentLinkShareFactory()

        assert PaymentLinkShareSelector.share_exists(
            payment_link_id=share.payment_link_id
        ) is True

    def test_share_exists_returns_false_for_payment_link_without_shares(self):
        payment_link = PaymentLinkShareFactory().payment_link
        PaymentLinkShare.objects.filter(
            payment_link=payment_link
        ).delete()

        assert PaymentLinkShareSelector.share_exists(
            payment_link_id=payment_link.pk
        ) is False

    def test_share_exists_returns_false_without_identifiers(self):
        PaymentLinkShareFactory()

        assert PaymentLinkShareSelector.share_exists() is False

    def test_share_exists_combines_multiple_identifiers_with_and_semantics(
        self,
    ):
        share = PaymentLinkShareFactory(reference="reference-123")

        assert PaymentLinkShareSelector.share_exists(
            share_id=share.pk,
            share_token=share.share_token,
            reference=share.reference,
            payment_link_id=share.payment_link_id,
        ) is True

        assert PaymentLinkShareSelector.share_exists(
            share_id=share.pk,
            reference="different-reference",
        ) is False

    def test_share_exists_can_match_partial_identifier_combination(self):
        share = PaymentLinkShareFactory(reference="reference-123")

        assert PaymentLinkShareSelector.share_exists(
            share_token=share.share_token,
            payment_link_id=share.payment_link_id,
        ) is True


@pytest.mark.django_db
class TestPaymentLinkShareSelectorLatest:
    def test_get_latest_share_for_payment_link_returns_newest_share(self):
        payment_link = PaymentLinkShareFactory().payment_link
        older = PaymentLinkShareFactory(
            payment_link=payment_link,
        )
        newer = PaymentLinkShareFactory(
            payment_link=payment_link,
        )

        PaymentLinkShare.objects.filter(pk=older.pk).update(
            created_at=timezone.now() - timedelta(days=2)
        )
        PaymentLinkShare.objects.filter(pk=newer.pk).update(
            created_at=timezone.now() - timedelta(days=1)
        )

        result = PaymentLinkShareSelector.get_latest_share_for_payment_link(
            payment_link.pk
        )

        assert result.pk == newer.pk

    def test_get_latest_share_for_payment_link_returns_none_when_empty(self):
        payment_link = PaymentLinkShareFactory().payment_link
        PaymentLinkShare.objects.filter(
            payment_link=payment_link
        ).delete()

        result = PaymentLinkShareSelector.get_latest_share_for_payment_link(
            payment_link.pk
        )

        assert result is None

    def test_get_latest_share_for_payment_link_filters_by_status(self):
        payment_link = PaymentLinkShareFactory().payment_link
        older = PaymentLinkShareFactory(
            payment_link=payment_link,
            status=PaymentLinkShare.Status.CREATED,
        )
        newer = PaymentLinkShareFactory(
            payment_link=payment_link,
            shared=True,
        )

        PaymentLinkShare.objects.filter(pk=older.pk).update(
            created_at=timezone.now() - timedelta(days=2)
        )
        PaymentLinkShare.objects.filter(pk=newer.pk).update(
            created_at=timezone.now() - timedelta(days=1)
        )

        result = PaymentLinkShareSelector.get_latest_share_for_payment_link(
            payment_link.pk,
            status=PaymentLinkShare.Status.CREATED,
        )

        assert result == older

    def test_get_latest_share_for_payment_link_filters_by_channel(self):
        payment_link = PaymentLinkShareFactory().payment_link
        older = PaymentLinkShareFactory(
            payment_link=payment_link,
            channel=PaymentLinkShare.Channel.EMAIL,
        )
        newer = PaymentLinkShareFactory(
            payment_link=payment_link,
            channel=PaymentLinkShare.Channel.SMS,
        )

        PaymentLinkShare.objects.filter(pk=older.pk).update(
            created_at=timezone.now() - timedelta(days=2)
        )
        PaymentLinkShare.objects.filter(pk=newer.pk).update(
            created_at=timezone.now() - timedelta(days=1)
        )

        result = PaymentLinkShareSelector.get_latest_share_for_payment_link(
            payment_link.pk,
            channel=PaymentLinkShare.Channel.EMAIL,
        )

        assert result == older

    def test_get_latest_share_for_payment_link_combines_status_and_channel(
        self,
    ):
        payment_link = PaymentLinkShareFactory().payment_link
        matching = PaymentLinkShareFactory(
            payment_link=payment_link,
            status=PaymentLinkShare.Status.CREATED,
            channel=PaymentLinkShare.Channel.EMAIL,
        )
        PaymentLinkShareFactory(
            payment_link=payment_link,
            status=PaymentLinkShare.Status.CREATED,
            channel=PaymentLinkShare.Channel.SMS,
        )
        PaymentLinkShareFactory(
            payment_link=payment_link,
            shared=True,
            channel=PaymentLinkShare.Channel.EMAIL,
        )

        result = PaymentLinkShareSelector.get_latest_share_for_payment_link(
            payment_link.pk,
            status=PaymentLinkShare.Status.CREATED,
            channel=PaymentLinkShare.Channel.EMAIL,
        )

        assert result == matching

    def test_get_latest_share_for_payment_link_can_disable_optimization(self):
        share = PaymentLinkShareFactory()

        result = PaymentLinkShareSelector.get_latest_share_for_payment_link(
            share.payment_link_id,
            optimize=False,
        )

        assert result == share

    def test_get_latest_share_uses_primary_key_as_tie_breaker(self):
        payment_link = PaymentLinkShareFactory().payment_link
        first = PaymentLinkShareFactory(payment_link=payment_link)
        second = PaymentLinkShareFactory(payment_link=payment_link)
        same_timestamp = timezone.now()

        PaymentLinkShare.objects.filter(
            pk__in=[first.pk, second.pk]
        ).update(created_at=same_timestamp)

        result = PaymentLinkShareSelector.get_latest_share_for_payment_link(
            payment_link.pk
        )

        expected = max([first, second], key=lambda share: str(share.pk))
        assert result.pk == expected.pk