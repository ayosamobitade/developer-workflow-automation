from __future__ import annotations

import uuid
from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from core.finance.payment_links.models.core.payment_link import PaymentLink
from core.finance.payment_links.models.core.payment_link_version import (
    PaymentLinkVersion,
)
from core.finance.payment_links.services.core.payment_link_version_service import (
    build_payment_link_version_snapshot,
    compare_payment_link_version_snapshots,
    create_payment_link_version,
    create_payment_link_version_from_instance,
    create_payment_link_version_if_changed,
    get_latest_payment_link_version_service,
    get_or_create_payment_link_version,
    get_payment_link_version_by_checksum_service,
    get_payment_link_version_by_id_service,
    get_payment_link_version_export_queryset,
    get_payment_link_version_service,
    list_payment_link_version_history_service,
    list_payment_link_versions_by_creator_service,
    list_payment_link_versions_for_organization_service,
    list_payment_link_versions_service,
    validate_payment_link_version_snapshot,
)


pytestmark = pytest.mark.django_db


def make_payment_link(**overrides) -> PaymentLink:
    """
    Create a valid payment link for service tests.

    Defaults use a fixed NGN amount and an active, public payment link.
    """
    values = {
        "organization_id": uuid.uuid4(),
        "name": "Test Payment Link",
        "title": "Test Payment",
        "amount": Decimal("25000.0000"),
        "currency": "NGN",
        "is_active": True,
        "is_public": True,
        "metadata": {},
    }
    values.update(overrides)

    return PaymentLink.objects.create(**values)


def make_snapshot(**overrides) -> dict:
    snapshot = {
        "name": "Test Payment Link",
        "title": "Test Payment",
        "amount": "25000.0000",
        "currency": "NGN",
        "is_active": True,
    }
    snapshot.update(overrides)
    return snapshot


def make_version(
    payment_link: PaymentLink,
    *,
    version_number: int = 1,
    snapshot: dict | None = None,
    changed_fields: list[str] | None = None,
    created_by_id: uuid.UUID | None = None,
    change_summary: str = "",
    change_reason: str = "",
) -> PaymentLinkVersion:
    version = PaymentLinkVersion(
        payment_link=payment_link,
        version_number=version_number,
        snapshot=(
            snapshot if snapshot is not None else make_snapshot()
        ),
        changed_fields=(
            changed_fields if changed_fields is not None else []
        ),
        created_by_id=created_by_id,
        change_summary=change_summary,
        change_reason=change_reason,
    )
    version.save()
    return version


class TestCreatePaymentLinkVersion:
    def test_creates_first_version(self):
        payment_link = make_payment_link()
        snapshot = make_snapshot()

        version = create_payment_link_version(
            payment_link_id=payment_link.pk,
            snapshot=snapshot,
        )

        assert version.pk is not None
        assert version.payment_link_id == payment_link.pk
        assert version.version_number == 1
        assert version.snapshot == snapshot
        assert version.changed_fields == []
        assert version.checksum == version.calculate_checksum()

    def test_creates_next_sequential_version(self):
        payment_link = make_payment_link()

        first = create_payment_link_version(
            payment_link_id=payment_link.pk,
            snapshot=make_snapshot(title="First"),
        )
        second = create_payment_link_version(
            payment_link_id=payment_link.pk,
            snapshot=make_snapshot(title="Second"),
        )
        third = create_payment_link_version(
            payment_link_id=payment_link.pk,
            snapshot=make_snapshot(title="Third"),
        )

        assert first.version_number == 1
        assert second.version_number == 2
        assert third.version_number == 3

    def test_versions_are_sequenced_independently_per_payment_link(self):
        first_link = make_payment_link()
        second_link = make_payment_link()

        first_version = create_payment_link_version(
            payment_link_id=first_link.pk,
            snapshot=make_snapshot(title="First link"),
        )
        second_version = create_payment_link_version(
            payment_link_id=second_link.pk,
            snapshot=make_snapshot(title="Second link"),
        )

        assert first_version.version_number == 1
        assert second_version.version_number == 1
        assert first_version.payment_link_id != second_version.payment_link_id

    def test_persists_all_optional_metadata(self):
        payment_link = make_payment_link()
        creator_id = uuid.uuid4()
        changed_fields = ["title", "amount"]
        snapshot = make_snapshot(title="Updated Payment")

        version = create_payment_link_version(
            payment_link_id=payment_link.pk,
            snapshot=snapshot,
            changed_fields=changed_fields,
            change_summary="Updated payment details",
            change_reason="The payment amount and title changed.",
            created_by_id=creator_id,
        )

        assert version.changed_fields == changed_fields
        assert version.change_summary == "Updated payment details"
        assert version.change_reason == (
            "The payment amount and title changed."
        )
        assert version.created_by_id == creator_id

    def test_calculates_checksum_from_snapshot(self):
        payment_link = make_payment_link()
        snapshot = make_snapshot()

        version = create_payment_link_version(
            payment_link_id=payment_link.pk,
            snapshot=snapshot,
        )

        expected = PaymentLinkVersion(snapshot=snapshot).calculate_checksum()

        assert version.checksum == expected

    def test_rejects_non_dictionary_snapshot(self):
        payment_link = make_payment_link()

        with pytest.raises(ValidationError) as exc_info:
            create_payment_link_version(
                payment_link_id=payment_link.pk,
                snapshot=["invalid"],
            )

        assert "snapshot" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "changed_fields",
        [
            "title",
            {"title": True},
            123,
            None,
        ],
    )
    def test_rejects_non_list_changed_fields(self, changed_fields):
        payment_link = make_payment_link()

        if changed_fields is None:
            pytest.skip(
                "None means use the service default empty changed-fields list."
            )

        with pytest.raises(ValidationError) as exc_info:
            create_payment_link_version(
                payment_link_id=payment_link.pk,
                snapshot=make_snapshot(),
                changed_fields=changed_fields,
            )

        assert "changed_fields" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "changed_fields",
        [
            [""],
            [None],
            [123],
            ["title", ""],
        ],
    )
    def test_rejects_invalid_changed_field_entries(self, changed_fields):
        payment_link = make_payment_link()

        with pytest.raises(ValidationError) as exc_info:
            create_payment_link_version(
                payment_link_id=payment_link.pk,
                snapshot=make_snapshot(),
                changed_fields=changed_fields,
            )

        assert "changed_fields" in exc_info.value.message_dict

    def test_rejects_nonexistent_payment_link(self):
        with pytest.raises(PaymentLink.DoesNotExist):
            create_payment_link_version(
                payment_link_id=uuid.uuid4(),
                snapshot=make_snapshot(),
            )

    def test_persists_version_in_database(self):
        payment_link = make_payment_link()

        version = create_payment_link_version(
            payment_link_id=payment_link.pk,
            snapshot=make_snapshot(),
        )

        assert PaymentLinkVersion.objects.filter(pk=version.pk).exists()


class TestGetOrCreatePaymentLinkVersion:
    def test_creates_version_when_snapshot_does_not_exist(self):
        payment_link = make_payment_link()
        snapshot = make_snapshot()

        version = get_or_create_payment_link_version(
            payment_link_id=payment_link.pk,
            snapshot=snapshot,
            changed_fields=["title"],
        )

        assert version.pk is not None
        assert version.version_number == 1
        assert version.snapshot == snapshot
        assert version.changed_fields == ["title"]

    def test_returns_existing_version_for_same_snapshot(self):
        payment_link = make_payment_link()
        snapshot = make_snapshot()

        original = get_or_create_payment_link_version(
            payment_link_id=payment_link.pk,
            snapshot=snapshot,
            change_summary="Original summary",
        )
        result = get_or_create_payment_link_version(
            payment_link_id=payment_link.pk,
            snapshot=snapshot,
            change_summary="Different summary",
        )

        assert result.pk == original.pk
        assert result.version_number == 1
        assert result.change_summary == "Original summary"
        assert PaymentLinkVersion.objects.filter(
            payment_link=payment_link,
        ).count() == 1

    def test_creates_new_version_for_different_snapshot(self):
        payment_link = make_payment_link()

        first = get_or_create_payment_link_version(
            payment_link_id=payment_link.pk,
            snapshot=make_snapshot(title="First"),
        )
        second = get_or_create_payment_link_version(
            payment_link_id=payment_link.pk,
            snapshot=make_snapshot(title="Second"),
        )

        assert first.version_number == 1
        assert second.version_number == 2
        assert first.pk != second.pk

    def test_checksum_matching_is_scoped_to_payment_link(self):
        first_link = make_payment_link()
        second_link = make_payment_link()
        snapshot = make_snapshot()

        first = get_or_create_payment_link_version(
            payment_link_id=first_link.pk,
            snapshot=snapshot,
        )
        second = get_or_create_payment_link_version(
            payment_link_id=second_link.pk,
            snapshot=snapshot,
        )

        assert first.pk != second.pk
        assert first.version_number == 1
        assert second.version_number == 1

    def test_rejects_non_dictionary_snapshot(self):
        payment_link = make_payment_link()

        with pytest.raises(ValidationError) as exc_info:
            get_or_create_payment_link_version(
                payment_link_id=payment_link.pk,
                snapshot="invalid",
            )

        assert "snapshot" in exc_info.value.message_dict

    def test_rejects_invalid_changed_fields(self):
        payment_link = make_payment_link()

        with pytest.raises(ValidationError) as exc_info:
            get_or_create_payment_link_version(
                payment_link_id=payment_link.pk,
                snapshot=make_snapshot(),
                changed_fields=[""],
            )

        assert "changed_fields" in exc_info.value.message_dict


class TestPaymentLinkVersionRetrieval:
    def test_gets_version_by_payment_link_and_version_number(self):
        payment_link = make_payment_link()
        version = make_version(payment_link, version_number=1)

        result = get_payment_link_version_service(
            payment_link_id=payment_link.pk,
            version_number=1,
        )

        assert result.pk == version.pk

    def test_returns_none_for_missing_payment_link_version(self):
        payment_link = make_payment_link()

        result = get_payment_link_version_service(
            payment_link_id=payment_link.pk,
            version_number=99,
        )

        assert result is None

    def test_gets_version_by_primary_key(self):
        payment_link = make_payment_link()
        version = make_version(payment_link)

        result = get_payment_link_version_by_id_service(version.pk)

        assert result.pk == version.pk

    def test_returns_none_for_missing_primary_key(self):
        assert get_payment_link_version_by_id_service(999999) is None

    def test_gets_latest_version(self):
        payment_link = make_payment_link()
        make_version(payment_link, version_number=1)
        latest = make_version(payment_link, version_number=2)

        result = get_latest_payment_link_version_service(payment_link.pk)

        assert result.pk == latest.pk
        assert result.version_number == 2

    def test_returns_none_when_no_latest_version_exists(self):
        payment_link = make_payment_link()

        assert (
            get_latest_payment_link_version_service(payment_link.pk)
            is None
        )

    def test_gets_version_by_checksum(self):
        payment_link = make_payment_link()
        version = make_version(
            payment_link,
            snapshot=make_snapshot(title="Checksum lookup"),
        )

        result = get_payment_link_version_by_checksum_service(
            version.checksum,
        )

        assert result.pk == version.pk

    def test_checksum_lookup_can_be_scoped_to_payment_link(self):
        first_link = make_payment_link()
        second_link = make_payment_link()
        first = make_version(
            first_link,
            snapshot=make_snapshot(title="Shared snapshot"),
        )
        second = make_version(
            second_link,
            snapshot=make_snapshot(title="Shared snapshot"),
        )

        result = get_payment_link_version_by_checksum_service(
            first.checksum,
            payment_link_id=second_link.pk,
        )

        assert result.pk == second.pk
        assert result.pk != first.pk

    def test_returns_none_for_unknown_checksum(self):
        assert (
            get_payment_link_version_by_checksum_service("0" * 64)
            is None
        )


class TestPaymentLinkVersionListing:
    def test_lists_complete_history_in_chronological_order(self):
        payment_link = make_payment_link()
        third = make_version(
            payment_link,
            version_number=3,
            snapshot=make_snapshot(title="Third"),
        )
        first = make_version(
            payment_link,
            version_number=1,
            snapshot=make_snapshot(title="First"),
        )
        second = make_version(
            payment_link,
            version_number=2,
            snapshot=make_snapshot(title="Second"),
        )

        result = list_payment_link_version_history_service(
            payment_link.pk,
        )

        assert list(result) == [first, second, third]

    def test_lists_versions_using_default_descending_order(self):
        payment_link = make_payment_link()
        first = make_version(
            payment_link,
            version_number=1,
            snapshot=make_snapshot(title="First"),
        )
        third = make_version(
            payment_link,
            version_number=3,
            snapshot=make_snapshot(title="Third"),
        )
        second = make_version(
            payment_link,
            version_number=2,
            snapshot=make_snapshot(title="Second"),
        )

        result = list_payment_link_versions_service(
            payment_link_id=payment_link.pk,
        )

        assert list(result) == [third, second, first]

    def test_filters_by_creator(self):
        payment_link = make_payment_link()
        creator_id = uuid.uuid4()
        other_creator_id = uuid.uuid4()

        matching = make_version(
            payment_link,
            version_number=1,
            created_by_id=creator_id,
        )
        make_version(
            payment_link,
            version_number=2,
            created_by_id=other_creator_id,
        )

        result = list_payment_link_versions_service(
            payment_link_id=payment_link.pk,
            created_by_id=creator_id,
        )

        assert list(result) == [matching]

    def test_filters_by_checksum(self):
        payment_link = make_payment_link()
        matching = make_version(
            payment_link,
            version_number=1,
            snapshot=make_snapshot(title="Matching"),
        )
        make_version(
            payment_link,
            version_number=2,
            snapshot=make_snapshot(title="Other"),
        )

        result = list_payment_link_versions_service(
            payment_link_id=payment_link.pk,
            checksum=matching.checksum,
        )

        assert list(result) == [matching]

    def test_filters_by_version_number_range(self):
        payment_link = make_payment_link()
        versions = [
            make_version(
                payment_link,
                version_number=number,
                snapshot=make_snapshot(title=f"Version {number}"),
            )
            for number in range(1, 6)
        ]

        result = list_payment_link_versions_service(
            payment_link_id=payment_link.pk,
            version_number_min=2,
            version_number_max=4,
        )

        assert list(result) == list(reversed(versions[1:4]))

    def test_filters_by_minimum_version_number(self):
        payment_link = make_payment_link()
        versions = [
            make_version(
                payment_link,
                version_number=number,
                snapshot=make_snapshot(title=f"Version {number}"),
            )
            for number in range(1, 4)
        ]

        result = list_payment_link_versions_service(
            payment_link_id=payment_link.pk,
            version_number_min=2,
        )

        assert list(result) == [versions[2], versions[1]]

    def test_filters_by_maximum_version_number(self):
        payment_link = make_payment_link()
        versions = [
            make_version(
                payment_link,
                version_number=number,
                snapshot=make_snapshot(title=f"Version {number}"),
            )
            for number in range(1, 4)
        ]

        result = list_payment_link_versions_service(
            payment_link_id=payment_link.pk,
            version_number_max=2,
        )

        assert list(result) == [versions[1], versions[0]]

    def test_filters_by_changed_field(self):
        payment_link = make_payment_link()
        matching = make_version(
            payment_link,
            version_number=1,
            changed_fields=["title", "amount"],
        )
        make_version(
            payment_link,
            version_number=2,
            changed_fields=["description"],
        )

        result = list_payment_link_versions_service(
            payment_link_id=payment_link.pk,
            changed_field="amount",
        )

        assert list(result) == [matching]

    def test_search_matches_change_summary(self):
        payment_link = make_payment_link()
        matching = make_version(
            payment_link,
            change_summary="Updated subscription amount",
        )
        make_version(
            payment_link,
            version_number=2,
            change_summary="Updated payment title",
        )

        result = list_payment_link_versions_service(
            payment_link_id=payment_link.pk,
            search="subscription",
        )

        assert list(result) == [matching]

    def test_search_matches_change_reason(self):
        payment_link = make_payment_link()
        matching = make_version(
            payment_link,
            change_reason="Customer requested a revised payment schedule.",
        )
        make_version(
            payment_link,
            version_number=2,
            change_reason="Updated the payment title.",
        )

        result = list_payment_link_versions_service(
            payment_link_id=payment_link.pk,
            search="revised payment schedule",
        )

        assert list(result) == [matching]

    def test_search_is_case_insensitive(self):
        payment_link = make_payment_link()
        matching = make_version(
            payment_link,
            change_summary="Updated PAYMENT details",
        )

        result = list_payment_link_versions_service(
            payment_link_id=payment_link.pk,
            search="payment",
        )

        assert matching in result

    def test_filters_by_created_datetime_range(self):
        payment_link = make_payment_link()
        first = make_version(
            payment_link,
            version_number=1,
        )
        second = make_version(
            payment_link,
            version_number=2,
        )
        third = make_version(
            payment_link,
            version_number=3,
        )

        result = list_payment_link_versions_service(
            payment_link_id=payment_link.pk,
            created_after=second.created_at,
            created_before=third.created_at,
        )

        assert set(result) == {second, third}
        assert first not in result

    def test_combines_multiple_filters(self):
        payment_link = make_payment_link()
        creator_id = uuid.uuid4()

        matching = make_version(
            payment_link,
            version_number=2,
            created_by_id=creator_id,
            changed_fields=["title", "amount"],
            change_summary="Updated amount",
        )
        make_version(
            payment_link,
            version_number=1,
            created_by_id=creator_id,
            changed_fields=["title"],
            change_summary="Updated title",
        )
        make_version(
            payment_link,
            version_number=3,
            created_by_id=uuid.uuid4(),
            changed_fields=["amount"],
            change_summary="Updated amount",
        )

        result = list_payment_link_versions_service(
            payment_link_id=payment_link.pk,
            created_by_id=creator_id,
            version_number_min=2,
            changed_field="amount",
            search="amount",
        )

        assert list(result) == [matching]

    def test_does_not_return_versions_from_other_payment_links(self):
        payment_link = make_payment_link()
        other_link = make_payment_link()
        matching = make_version(payment_link)
        make_version(other_link)

        result = list_payment_link_versions_service(
            payment_link_id=payment_link.pk,
        )

        assert list(result) == [matching]


class TestListPaymentLinkVersionsByCreator:
    def test_lists_versions_created_by_actor(self):
        payment_link = make_payment_link()
        creator_id = uuid.uuid4()
        matching_first = make_version(
            payment_link,
            version_number=1,
            created_by_id=creator_id,
        )
        matching_second = make_version(
            payment_link,
            version_number=2,
            created_by_id=creator_id,
        )
        make_version(
            payment_link,
            version_number=3,
            created_by_id=uuid.uuid4(),
        )

        result = list_payment_link_versions_by_creator_service(
            creator_id,
        )

        assert set(result) == {matching_first, matching_second}

    def test_can_scope_creator_results_to_payment_link(self):
        first_link = make_payment_link()
        second_link = make_payment_link()
        creator_id = uuid.uuid4()

        matching = make_version(
            first_link,
            created_by_id=creator_id,
        )
        make_version(
            second_link,
            created_by_id=creator_id,
        )

        result = list_payment_link_versions_by_creator_service(
            creator_id,
            payment_link_id=first_link.pk,
        )

        assert list(result) == [matching]

    def test_orders_creator_results_by_creation_time_descending(self):
        payment_link = make_payment_link()
        creator_id = uuid.uuid4()

        first = make_version(
            payment_link,
            version_number=1,
            created_by_id=creator_id,
        )
        second = make_version(
            payment_link,
            version_number=2,
            created_by_id=creator_id,
        )

        result = list(
            list_payment_link_versions_by_creator_service(creator_id)
        )

        assert result == [second, first]


class TestListPaymentLinkVersionsForOrganization:
    def test_lists_versions_for_organization(self):
        organization_id = uuid.uuid4()
        payment_link = make_payment_link(
            organization_id=organization_id,
        )
        matching = make_version(payment_link)

        other_link = make_payment_link()
        make_version(other_link)

        result = list_payment_link_versions_for_organization_service(
            organization_id,
        )

        assert list(result) == [matching]

    def test_filters_organization_versions_by_context(self):
        organization_id = uuid.uuid4()
        context_id = uuid.uuid4()
        matching_link = make_payment_link(
            organization_id=organization_id,
            context_id=context_id,
        )
        other_context_link = make_payment_link(
            organization_id=organization_id,
            context_id=uuid.uuid4(),
        )

        matching = make_version(matching_link)
        make_version(other_context_link)

        result = list_payment_link_versions_for_organization_service(
            organization_id,
            context_id=context_id,
        )

        assert list(result) == [matching]

    def test_can_filter_organization_versions_by_payment_link(self):
        organization_id = uuid.uuid4()
        first_link = make_payment_link(
            organization_id=organization_id,
        )
        second_link = make_payment_link(
            organization_id=organization_id,
        )

        matching = make_version(first_link)
        make_version(second_link)

        result = list_payment_link_versions_for_organization_service(
            organization_id,
            payment_link_id=first_link.pk,
        )

        assert list(result) == [matching]

    def test_can_filter_organization_versions_by_creator(self):
        organization_id = uuid.uuid4()
        creator_id = uuid.uuid4()
        payment_link = make_payment_link(
            organization_id=organization_id,
        )

        matching = make_version(
            payment_link,
            created_by_id=creator_id,
        )
        make_version(
            payment_link,
            version_number=2,
            created_by_id=uuid.uuid4(),
        )

        result = list_payment_link_versions_for_organization_service(
            organization_id,
            created_by_id=creator_id,
        )

        assert list(result) == [matching]


class TestBuildPaymentLinkVersionSnapshot:
    def test_builds_snapshot_from_payment_link_configuration(self):
        payment_link = make_payment_link(
            name="Monthly Subscription",
            title="Monthly Plan",
            description="Monthly subscription payment",
            amount=Decimal("15000.0000"),
            currency="NGN",
            is_active=True,
            is_public=True,
            metadata={"plan": "monthly"},
        )

        snapshot = build_payment_link_version_snapshot(payment_link)

        assert snapshot["name"] == payment_link.name
        assert snapshot["title"] == payment_link.title
        assert snapshot["description"] == payment_link.description
        assert snapshot["amount"] == str(payment_link.amount)
        assert snapshot["currency"] == payment_link.currency
        assert snapshot["is_active"] is True
        assert snapshot["is_public"] is True
        assert snapshot["metadata"] == {"plan": "monthly"}

    def test_includes_available_configuration_fields(self):
        payment_link = make_payment_link()

        snapshot = build_payment_link_version_snapshot(payment_link)

        expected_fields = {
            "name",
            "title",
            "description",
            "slug",
            "public_token",
            "link_type",
            "purpose",
            "amount_type",
            "amount",
            "minimum_amount",
            "maximum_amount",
            "currency",
            "status",
            "is_active",
            "is_public",
            "requires_authentication",
            "allow_partial_payment",
            "allow_overpayment",
            "payment_limit",
            "per_customer_limit",
            "starts_at",
            "expires_at",
            "metadata",
        }

        assert expected_fields.issubset(snapshot)

    def test_excludes_internal_and_ownership_fields(self):
        payment_link = make_payment_link()

        snapshot = build_payment_link_version_snapshot(payment_link)

        assert "organization_id" not in snapshot
        assert "context_id" not in snapshot
        assert "internal_notes" not in snapshot
        assert "created_at" not in snapshot
        assert "updated_at" not in snapshot

    def test_converts_decimal_values_to_strings(self):
        payment_link = make_payment_link(
            amount=Decimal("25000.5000"),
        )

        snapshot = build_payment_link_version_snapshot(payment_link)

        assert snapshot["amount"] == "25000.5000"
        assert isinstance(snapshot["amount"], str)

    def test_converts_datetime_values_to_isoformat(self):
        starts_at = timezone.now()
        payment_link = make_payment_link(starts_at=starts_at)

        snapshot = build_payment_link_version_snapshot(payment_link)

        assert snapshot["starts_at"] == starts_at.isoformat()

    def test_preserves_json_metadata(self):
        metadata = {
            "plan": "annual",
            "features": ["reports", "analytics"],
            "enabled": True,
        }
        payment_link = make_payment_link(metadata=metadata)

        snapshot = build_payment_link_version_snapshot(payment_link)

        assert snapshot["metadata"] == metadata


class TestCreatePaymentLinkVersionFromInstance:
    def test_creates_version_from_persisted_payment_link(self):
        payment_link = make_payment_link(
            title="Original title",
            amount=Decimal("12000.0000"),
        )

        version = create_payment_link_version_from_instance(
            payment_link=payment_link,
        )

        assert version.payment_link_id == payment_link.pk
        assert version.version_number == 1
        assert version.snapshot["title"] == "Original title"
        assert version.snapshot["amount"] == "12000.0000"

    def test_persists_changed_fields_and_audit_metadata(self):
        payment_link = make_payment_link()
        creator_id = uuid.uuid4()

        version = create_payment_link_version_from_instance(
            payment_link=payment_link,
            changed_fields=["title", "amount"],
            change_summary="Updated payment details",
            change_reason="Requested by the account owner.",
            created_by_id=creator_id,
        )

        assert version.changed_fields == ["title", "amount"]
        assert version.change_summary == "Updated payment details"
        assert version.change_reason == (
            "Requested by the account owner."
        )
        assert version.created_by_id == creator_id

    def test_rejects_unsaved_payment_link(self):
        payment_link = PaymentLink(
            organization_id=uuid.uuid4(),
            name="Unsaved Payment Link",
            title="Unsaved Payment",
        )

        with pytest.raises(ValidationError) as exc_info:
            create_payment_link_version_from_instance(
                payment_link=payment_link,
            )

        assert "payment_link" in exc_info.value.message_dict


class TestValidatePaymentLinkVersionSnapshot:
    def test_returns_checksum_for_valid_snapshot(self):
        snapshot = make_snapshot()

        checksum = validate_payment_link_version_snapshot(snapshot)

        expected = PaymentLinkVersion(
            snapshot=snapshot,
        ).calculate_checksum()

        assert checksum == expected
        assert len(checksum) == 64

    def test_does_not_persist_a_version(self):
        snapshot = make_snapshot()
        initial_count = PaymentLinkVersion.objects.count()

        validate_payment_link_version_snapshot(snapshot)

        assert PaymentLinkVersion.objects.count() == initial_count

    def test_equivalent_snapshots_have_same_checksum(self):
        first_snapshot = {
            "title": "Payment",
            "amount": "100.00",
            "currency": "NGN",
        }
        second_snapshot = {
            "currency": "NGN",
            "amount": "100.00",
            "title": "Payment",
        }

        first_checksum = validate_payment_link_version_snapshot(
            first_snapshot,
        )
        second_checksum = validate_payment_link_version_snapshot(
            second_snapshot,
        )

        assert first_checksum == second_checksum

    def test_rejects_non_dictionary_snapshot(self):
        with pytest.raises(ValidationError):
            validate_payment_link_version_snapshot(["invalid"])

    def test_rejects_snapshot_with_invalid_json_value(self):
        with pytest.raises((ValidationError, TypeError, ValueError)):
            validate_payment_link_version_snapshot(
                {"invalid": object()},
            )


class TestComparePaymentLinkVersionSnapshots:
    def test_returns_empty_list_for_identical_snapshots(self):
        snapshot = make_snapshot()

        result = compare_payment_link_version_snapshots(
            previous_snapshot=snapshot,
            current_snapshot=snapshot.copy(),
        )

        assert result == []

    def test_detects_changed_values(self):
        previous = make_snapshot(
            title="Original title",
            amount="100.00",
        )
        current = make_snapshot(
            title="Updated title",
            amount="200.00",
        )

        result = compare_payment_link_version_snapshots(
            previous_snapshot=previous,
            current_snapshot=current,
        )

        assert result == ["amount", "title"]

    def test_detects_added_fields(self):
        previous = make_snapshot()
        current = make_snapshot(new_setting=True)

        result = compare_payment_link_version_snapshots(
            previous_snapshot=previous,
            current_snapshot=current,
        )

        assert result == ["new_setting"]

    def test_detects_removed_fields(self):
        previous = make_snapshot(legacy_setting=True)
        current = make_snapshot()

        result = compare_payment_link_version_snapshots(
            previous_snapshot=previous,
            current_snapshot=current,
        )

        assert result == ["legacy_setting"]

    def test_returns_sorted_field_names(self):
        previous = {
            "zeta": 1,
            "alpha": 1,
            "middle": 1,
        }
        current = {
            "zeta": 2,
            "alpha": 2,
            "middle": 2,
        }

        result = compare_payment_link_version_snapshots(
            previous_snapshot=previous,
            current_snapshot=current,
        )

        assert result == ["alpha", "middle", "zeta"]

    def test_compares_nested_values(self):
        previous = {
            "settings": {
                "notifications": True,
                "limits": {"daily": 10},
            },
        }
        current = {
            "settings": {
                "notifications": False,
                "limits": {"daily": 10},
            },
        }

        result = compare_payment_link_version_snapshots(
            previous_snapshot=previous,
            current_snapshot=current,
        )

        assert result == ["settings"]

    @pytest.mark.parametrize(
        ("previous_snapshot", "current_snapshot"),
        [
            ([], {}),
            ("invalid", {}),
            ({}, None),
            ({}, ["invalid"]),
        ],
    )
    def test_rejects_non_dictionary_inputs(
        self,
        previous_snapshot,
        current_snapshot,
    ):
        with pytest.raises(ValidationError):
            compare_payment_link_version_snapshots(
                previous_snapshot=previous_snapshot,
                current_snapshot=current_snapshot,
            )


class TestCreatePaymentLinkVersionIfChanged:
    def test_creates_first_version_when_no_history_exists(self):
        payment_link = make_payment_link()
        snapshot = make_snapshot()

        version = create_payment_link_version_if_changed(
            payment_link_id=payment_link.pk,
            snapshot=snapshot,
        )

        assert version is not None
        assert version.version_number == 1
        assert version.snapshot == snapshot
        assert version.changed_fields == sorted(snapshot.keys())

    def test_creates_new_version_when_snapshot_changes(self):
        payment_link = make_payment_link()
        first_snapshot = make_snapshot(title="Original")
        second_snapshot = make_snapshot(title="Updated")

        first = create_payment_link_version_if_changed(
            payment_link_id=payment_link.pk,
            snapshot=first_snapshot,
        )
        second = create_payment_link_version_if_changed(
            payment_link_id=payment_link.pk,
            snapshot=second_snapshot,
        )

        assert first.version_number == 1
        assert second.version_number == 2
        assert second.changed_fields == ["title"]

    def test_returns_none_when_snapshot_is_unchanged(self):
        payment_link = make_payment_link()
        snapshot = make_snapshot()

        first = create_payment_link_version_if_changed(
            payment_link_id=payment_link.pk,
            snapshot=snapshot,
        )
        result = create_payment_link_version_if_changed(
            payment_link_id=payment_link.pk,
            snapshot=snapshot.copy(),
        )

        assert first is not None
        assert result is None
        assert PaymentLinkVersion.objects.filter(
            payment_link=payment_link,
        ).count() == 1

    def test_does_not_create_duplicate_for_unchanged_nested_snapshot(self):
        payment_link = make_payment_link()
        snapshot = make_snapshot(
            metadata={
                "features": ["reports", "analytics"],
                "settings": {"enabled": True},
            },
        )

        first = create_payment_link_version_if_changed(
            payment_link_id=payment_link.pk,
            snapshot=snapshot,
        )
        result = create_payment_link_version_if_changed(
            payment_link_id=payment_link.pk,
            snapshot={
                "metadata": {
                    "settings": {"enabled": True},
                    "features": ["reports", "analytics"],
                },
                "is_active": True,
                "currency": "NGN",
                "amount": "25000.0000",
                "title": "Test Payment",
                "name": "Test Payment Link",
            },
        )

        assert first is not None
        assert result is None

    def test_records_added_and_removed_fields(self):
        payment_link = make_payment_link()

        first = create_payment_link_version_if_changed(
            payment_link_id=payment_link.pk,
            snapshot=make_snapshot(legacy_setting=True),
        )
        second = create_payment_link_version_if_changed(
            payment_link_id=payment_link.pk,
            snapshot=make_snapshot(new_setting=True),
        )

        assert first.version_number == 1
        assert second.version_number == 2
        assert second.changed_fields == [
            "legacy_setting",
            "new_setting",
        ]

    def test_persists_change_metadata(self):
        payment_link = make_payment_link()
        creator_id = uuid.uuid4()

        version = create_payment_link_version_if_changed(
            payment_link_id=payment_link.pk,
            snapshot=make_snapshot(),
            change_summary="Initial configuration",
            change_reason="Payment link created.",
            created_by_id=creator_id,
        )

        assert version.change_summary == "Initial configuration"
        assert version.change_reason == "Payment link created."
        assert version.created_by_id == creator_id

    def test_rejects_non_dictionary_snapshot(self):
        payment_link = make_payment_link()

        with pytest.raises(ValidationError) as exc_info:
            create_payment_link_version_if_changed(
                payment_link_id=payment_link.pk,
                snapshot=["invalid"],
            )

        assert "snapshot" in exc_info.value.message_dict

    def test_rejects_nonexistent_payment_link(self):
        with pytest.raises(PaymentLink.DoesNotExist):
            create_payment_link_version_if_changed(
                payment_link_id=uuid.uuid4(),
                snapshot=make_snapshot(),
            )


class TestPaymentLinkVersionExport:
    def test_returns_all_versions_when_no_filters_are_supplied(self):
        first_link = make_payment_link()
        second_link = make_payment_link()

        first_version = make_version(first_link)
        second_version = make_version(second_link)

        result = get_payment_link_version_export_queryset()

        assert set(result) == {first_version, second_version}

    def test_filters_export_by_payment_link(self):
        payment_link = make_payment_link()
        other_link = make_payment_link()

        matching = make_version(payment_link)
        make_version(other_link)

        result = get_payment_link_version_export_queryset(
            payment_link_id=payment_link.pk,
        )

        assert list(result) == [matching]

    def test_filters_export_by_organization(self):
        organization_id = uuid.uuid4()
        payment_link = make_payment_link(
            organization_id=organization_id,
        )
        other_link = make_payment_link()

        matching = make_version(payment_link)
        make_version(other_link)

        result = get_payment_link_version_export_queryset(
            organization_id=organization_id,
        )

        assert list(result) == [matching]

    def test_orders_export_by_payment_link_and_version_number(self):
        first_link = make_payment_link()
        second_link = make_payment_link()

        first_version = make_version(
            first_link,
            version_number=1,
        )
        second_version = make_version(
            first_link,
            version_number=2,
        )
        third_version = make_version(
            second_link,
            version_number=1,
        )

        result = list(get_payment_link_version_export_queryset())

        assert result == [
            first_version,
            second_version,
            third_version,
        ]

    def test_export_queryset_loads_related_payment_link(self):
        payment_link = make_payment_link()
        version = make_version(payment_link)

        queryset = get_payment_link_version_export_queryset(
            payment_link_id=payment_link.pk,
        )

        with pytest.raises(AssertionError):
            with pytest.raises(Exception):
                pass

        result = queryset.get(pk=version.pk)

        assert result._state.fields_cache.get("payment_link") is not None
        assert result.payment_link.name == payment_link.name


class TestPaymentLinkVersionServiceIsolation:
    def test_creating_version_does_not_modify_payment_link(self):
        payment_link = make_payment_link(
            title="Original title",
            amount=Decimal("10000.0000"),
        )
        original_title = payment_link.title
        original_amount = payment_link.amount

        create_payment_link_version(
            payment_link_id=payment_link.pk,
            snapshot=make_snapshot(
                title="Versioned title",
                amount="20000.0000",
            ),
        )

        payment_link.refresh_from_db()

        assert payment_link.title == original_title
        assert payment_link.amount == original_amount

    def test_snapshot_remains_independent_of_later_payment_link_changes(self):
        payment_link = make_payment_link(title="Original title")
        version = create_payment_link_version_from_instance(
            payment_link=payment_link,
        )

        payment_link.title = "Changed live title"
        payment_link.save()
        version.refresh_from_db()

        assert version.snapshot["title"] == "Original title"
        assert payment_link.title == "Changed live title"

    def test_version_is_immutable_after_creation(self):
        payment_link = make_payment_link()
        version = create_payment_link_version(
            payment_link_id=payment_link.pk,
            snapshot=make_snapshot(),
        )

        version.change_summary = "Attempted modification"

        with pytest.raises(ValidationError):
            version.save()

    def test_service_creation_does_not_reuse_existing_version_number(self):
        payment_link = make_payment_link()
        existing = make_version(
            payment_link,
            version_number=4,
        )

        new_version = create_payment_link_version(
            payment_link_id=payment_link.pk,
            snapshot=make_snapshot(title="Next version"),
        )

        assert existing.version_number == 4
        assert new_version.version_number == 5

    def test_service_returns_persisted_version_with_related_payment_link(self):
        payment_link = make_payment_link()
        version = create_payment_link_version(
            payment_link_id=payment_link.pk,
            snapshot=make_snapshot(),
        )

        result = get_payment_link_version_service(
            payment_link_id=payment_link.pk,
            version_number=version.version_number,
        )

        assert result.payment_link.pk == payment_link.pk
        assert result.payment_link.name == payment_link.name