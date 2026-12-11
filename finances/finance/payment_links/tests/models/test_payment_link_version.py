import hashlib
import json
import uuid

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from core.finance.payment_links.models.core.payment_link import PaymentLink
from core.finance.payment_links.models.core.payment_link_version import (
    PaymentLinkVersion,
)
from core.finance.payment_links.tests.factories.payment_link_version_factory import (
    PaymentLinkVersionFactory,
)


pytestmark = pytest.mark.django_db


def create_payment_link(**overrides):
    defaults = {
        "organization_id": uuid.uuid4(),
        "name": "Tuition Payment",
        "title": "Pay Tuition Fees",
        "amount_type": PaymentLink.AmountType.FIXED,
        "amount": "25000.0000",
        "currency": "NGN",
    }
    defaults.update(overrides)
    return PaymentLink.objects.create(**defaults)


class TestPaymentLinkVersionFactory:
    def test_factory_creates_persisted_version(self):
        version = PaymentLinkVersionFactory()

        assert isinstance(version, PaymentLinkVersion)
        assert version.pk is not None
        assert version.payment_link_id is not None
        assert version.version_number >= 1
        assert version.checksum
        assert version.created_at is not None

    def test_factory_creates_valid_checksum(self):
        version = PaymentLinkVersionFactory()

        expected = hashlib.sha256(
            json.dumps(
                version.snapshot,
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
            ).encode("utf-8")
        ).hexdigest()

        assert version.checksum == expected

    def test_factory_creates_independent_payment_links_by_default(self):
        first = PaymentLinkVersionFactory()
        second = PaymentLinkVersionFactory()

        assert first.payment_link_id != second.payment_link_id

    def test_factory_supports_overriding_payment_link(self):
        payment_link = create_payment_link()

        version = PaymentLinkVersionFactory(
            payment_link=payment_link,
            version_number=1,
        )

        assert version.payment_link == payment_link

    def test_factory_supports_overriding_snapshot(self):
        snapshot = {
            "title": "Updated Tuition",
            "amount": "30000.0000",
            "currency": "NGN",
        }

        version = PaymentLinkVersionFactory(snapshot=snapshot)

        assert version.snapshot == snapshot
        assert version.checksum == version.calculate_checksum()


class TestPaymentLinkVersionCreation:
    def test_creates_version_with_required_fields(self):
        payment_link = create_payment_link()

        version = PaymentLinkVersion.objects.create(
            payment_link=payment_link,
            version_number=1,
            snapshot={"title": "Pay Tuition Fees"},
        )

        assert version.pk is not None
        assert version.payment_link == payment_link
        assert version.version_number == 1
        assert version.snapshot == {"title": "Pay Tuition Fees"}
        assert version.changed_fields == []
        assert version.change_summary == ""
        assert version.change_reason == ""
        assert version.created_by_id is None
        assert version.checksum
        assert version.created_at is not None

    def test_calculates_checksum_when_saving(self):
        snapshot = {
            "title": "Pay Tuition Fees",
            "amount": "25000.0000",
        }

        version = PaymentLinkVersionFactory(snapshot=snapshot)

        expected = hashlib.sha256(
            json.dumps(
                snapshot,
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
            ).encode("utf-8")
        ).hexdigest()

        assert version.checksum == expected

    def test_generates_deterministic_checksum_for_equivalent_snapshots(self):
        first = PaymentLinkVersionFactory(
            snapshot={
                "title": "Tuition",
                "amount": "1000.0000",
            }
        )
        second = PaymentLinkVersionFactory(
            snapshot={
                "amount": "1000.0000",
                "title": "Tuition",
            }
        )

        assert first.checksum == second.checksum

    def test_checksum_changes_when_snapshot_changes(self):
        payment_link = create_payment_link()

        first = PaymentLinkVersionFactory(
            payment_link=payment_link,
            version_number=1,
            snapshot={"title": "Original"},
        )
        second = PaymentLinkVersionFactory(
            payment_link=payment_link,
            version_number=2,
            snapshot={"title": "Updated"},
        )

        assert first.checksum != second.checksum

    def test_checksum_supports_unicode_snapshot_values(self):
        snapshot = {
            "title": "Frais de scolarité",
            "description": "Paiement des frais scolaires",
        }

        version = PaymentLinkVersionFactory(snapshot=snapshot)

        assert version.checksum == version.calculate_checksum()

    def test_stores_change_metadata(self):
        actor_id = uuid.uuid4()

        version = PaymentLinkVersionFactory(
            changed_fields=["title", "amount", "currency"],
            change_summary="Updated payment details",
            change_reason="Annual tuition adjustment",
            created_by_id=actor_id,
        )

        assert version.changed_fields == [
            "title",
            "amount",
            "currency",
        ]
        assert version.change_summary == "Updated payment details"
        assert version.change_reason == "Annual tuition adjustment"
        assert version.created_by_id == actor_id

    def test_allows_empty_snapshot(self):
        version = PaymentLinkVersionFactory(snapshot={})

        assert version.snapshot == {}
        assert version.checksum == version.calculate_checksum()

    def test_allows_empty_change_metadata(self):
        version = PaymentLinkVersionFactory(
            changed_fields=[],
            change_summary="",
            change_reason="",
            created_by_id=None,
        )

        assert version.changed_fields == []
        assert version.change_summary == ""
        assert version.change_reason == ""
        assert version.created_by_id is None


class TestPaymentLinkVersionValidation:
    def test_full_clean_accepts_valid_version(self):
        version = PaymentLinkVersionFactory.build(
            payment_link=create_payment_link(),
            version_number=1,
            snapshot={"title": "Tuition"},
            changed_fields=["title"],
        )

        version.full_clean()

    def test_clean_rejects_missing_payment_link(self):
        version = PaymentLinkVersion(
            version_number=1,
            snapshot={},
        )

        with pytest.raises(ValidationError) as exc_info:
            version.full_clean()

        assert "payment_link" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "version_number",
        [0, -1],
    )
    def test_full_clean_rejects_non_positive_version_number(
        self,
        version_number,
    ):
        version = PaymentLinkVersionFactory.build(
            version_number=version_number,
        )

        with pytest.raises(ValidationError) as exc_info:
            version.full_clean()

        assert "version_number" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "snapshot",
        [
            [],
            ["title", "amount"],
            "invalid",
            123,
            True,
            None,
        ],
    )
    def test_clean_rejects_non_dictionary_snapshot(self, snapshot):
        version = PaymentLinkVersionFactory.build(
            snapshot=snapshot,
        )

        with pytest.raises(ValidationError) as exc_info:
            version.full_clean()

        assert "snapshot" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "changed_fields",
        [
            {},
            "title",
            123,
            None,
        ],
    )
    def test_clean_rejects_non_list_changed_fields(self, changed_fields):
        version = PaymentLinkVersionFactory.build(
            changed_fields=changed_fields,
        )

        with pytest.raises(ValidationError) as exc_info:
            version.full_clean()

        assert "changed_fields" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "changed_fields",
        [
            [""],
            ["title", ""],
            ["title", None],
            ["title", 123],
            [False],
        ],
    )
    def test_clean_rejects_invalid_changed_field_entries(
        self,
        changed_fields,
    ):
        version = PaymentLinkVersionFactory.build(
            changed_fields=changed_fields,
        )

        with pytest.raises(ValidationError) as exc_info:
            version.full_clean()

        assert "changed_fields" in exc_info.value.message_dict

    def test_clean_accepts_valid_changed_fields(self):
        version = PaymentLinkVersionFactory.build(
            changed_fields=[
                "title",
                "description",
                "amount",
                "currency",
            ],
        )

        version.full_clean()

    def test_clean_reports_multiple_invalid_fields(self):
        version = PaymentLinkVersion(
            version_number=1,
            snapshot=[],
            changed_fields=[""],
        )

        with pytest.raises(ValidationError) as exc_info:
            version.full_clean()

        errors = exc_info.value.message_dict

        assert "payment_link" in errors
        assert "snapshot" in errors
        assert "changed_fields" in errors


class TestPaymentLinkVersionConstraints:
    def test_version_number_must_be_unique_per_payment_link(self):
        payment_link = create_payment_link()

        PaymentLinkVersionFactory(
            payment_link=payment_link,
            version_number=1,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentLinkVersionFactory(
                    payment_link=payment_link,
                    version_number=1,
                )

    def test_same_version_number_is_allowed_for_different_payment_links(self):
        first_link = create_payment_link()
        second_link = create_payment_link()

        first = PaymentLinkVersionFactory(
            payment_link=first_link,
            version_number=1,
        )
        second = PaymentLinkVersionFactory(
            payment_link=second_link,
            version_number=1,
        )

        assert first.version_number == second.version_number
        assert first.payment_link_id != second.payment_link_id

    def test_sequential_versions_can_be_created_for_same_payment_link(self):
        payment_link = create_payment_link()

        first = PaymentLinkVersionFactory(
            payment_link=payment_link,
            version_number=1,
        )
        second = PaymentLinkVersionFactory(
            payment_link=payment_link,
            version_number=2,
        )
        third = PaymentLinkVersionFactory(
            payment_link=payment_link,
            version_number=3,
        )

        assert {
            first.version_number,
            second.version_number,
            third.version_number,
        } == {1, 2, 3}

    @pytest.mark.parametrize(
        "version_number",
        [0, -1],
    )
    def test_database_rejects_non_positive_version_number(
        self,
        version_number,
    ):
        payment_link = create_payment_link()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentLinkVersion.objects.create(
                    payment_link=payment_link,
                    version_number=version_number,
                    snapshot={},
                )


class TestPaymentLinkVersionImmutability:
    def test_existing_version_cannot_be_saved_again(self):
        version = PaymentLinkVersionFactory()
        original_snapshot = version.snapshot.copy()
        original_checksum = version.checksum

        version.snapshot = {"title": "Changed"}

        with pytest.raises(ValidationError, match="immutable"):
            version.save()

        version.refresh_from_db()

        assert version.snapshot == original_snapshot
        assert version.checksum == original_checksum

    def test_existing_version_cannot_be_saved_without_changes(self):
        version = PaymentLinkVersionFactory()

        with pytest.raises(ValidationError, match="immutable"):
            version.save()

    def test_existing_version_cannot_change_change_summary(self):
        version = PaymentLinkVersionFactory(
            change_summary="Original summary",
        )

        version.change_summary = "Updated summary"

        with pytest.raises(ValidationError, match="immutable"):
            version.save()

        version.refresh_from_db()

        assert version.change_summary == "Original summary"

    def test_existing_version_cannot_change_payment_link(self):
        version = PaymentLinkVersionFactory()
        another_link = create_payment_link()

        version.payment_link = another_link

        with pytest.raises(ValidationError, match="immutable"):
            version.save()

        version.refresh_from_db()

        assert version.payment_link_id != another_link.pk

    def test_existing_version_cannot_change_version_number(self):
        version = PaymentLinkVersionFactory(
            version_number=1,
        )

        version.version_number = 2

        with pytest.raises(ValidationError, match="immutable"):
            version.save()

        version.refresh_from_db()

        assert version.version_number == 1

    def test_creating_new_version_preserves_previous_version(self):
        payment_link = create_payment_link()

        first = PaymentLinkVersionFactory(
            payment_link=payment_link,
            version_number=1,
            snapshot={"title": "Original"},
        )
        second = PaymentLinkVersionFactory(
            payment_link=payment_link,
            version_number=2,
            snapshot={"title": "Updated"},
        )

        first.refresh_from_db()

        assert first.snapshot == {"title": "Original"}
        assert second.snapshot == {"title": "Updated"}
        assert first.pk != second.pk


class TestPaymentLinkVersionRelationships:
    def test_payment_link_exposes_versions_related_name(self):
        version = PaymentLinkVersionFactory()

        assert version in list(version.payment_link.versions.all())

    def test_payment_link_can_have_multiple_versions(self):
        payment_link = create_payment_link()

        first = PaymentLinkVersionFactory(
            payment_link=payment_link,
            version_number=1,
        )
        second = PaymentLinkVersionFactory(
            payment_link=payment_link,
            version_number=2,
        )

        assert payment_link.versions.count() == 2
        assert set(payment_link.versions.all()) == {first, second}

    def test_deleting_payment_link_deletes_its_versions(self):
        payment_link = create_payment_link()

        first = PaymentLinkVersionFactory(
            payment_link=payment_link,
            version_number=1,
        )
        second = PaymentLinkVersionFactory(
            payment_link=payment_link,
            version_number=2,
        )

        first_id = first.pk
        second_id = second.pk

        payment_link.delete()

        assert not PaymentLinkVersion.objects.filter(
            pk__in=[first_id, second_id]
        ).exists()

    def test_deleting_one_payment_link_does_not_delete_other_versions(self):
        first_link = create_payment_link()
        second_link = create_payment_link()

        first_version = PaymentLinkVersionFactory(
            payment_link=first_link,
            version_number=1,
        )
        second_version = PaymentLinkVersionFactory(
            payment_link=second_link,
            version_number=1,
        )

        first_link.delete()

        assert not PaymentLinkVersion.objects.filter(
            pk=first_version.pk
        ).exists()
        assert PaymentLinkVersion.objects.filter(
            pk=second_version.pk
        ).exists()


class TestPaymentLinkVersionMethods:
    def test_calculate_checksum_returns_sha256_hex_digest(self):
        snapshot = {
            "title": "Tuition",
            "amount": "25000.0000",
        }
        version = PaymentLinkVersionFactory.build(
            snapshot=snapshot,
        )

        checksum = version.calculate_checksum()

        assert len(checksum) == 64
        assert all(
            character in "0123456789abcdef"
            for character in checksum
        )

    def test_calculate_checksum_uses_sorted_keys(self):
        first = PaymentLinkVersionFactory.build(
            snapshot={
                "title": "Tuition",
                "amount": "25000.0000",
            },
        )
        second = PaymentLinkVersionFactory.build(
            snapshot={
                "amount": "25000.0000",
                "title": "Tuition",
            },
        )

        assert first.calculate_checksum() == second.calculate_checksum()

    def test_calculate_checksum_uses_compact_json_serialization(self):
        snapshot = {
            "title": "Tuition",
            "amount": "25000.0000",
        }
        version = PaymentLinkVersionFactory.build(
            snapshot=snapshot,
        )

        expected_serialized = json.dumps(
            snapshot,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        )
        expected = hashlib.sha256(
            expected_serialized.encode("utf-8")
        ).hexdigest()

        assert version.calculate_checksum() == expected

    def test_calculate_checksum_does_not_persist_version(self):
        version = PaymentLinkVersionFactory.build(
            snapshot={"title": "Tuition"},
        )

        version.calculate_checksum()

        assert version.pk is None


class TestPaymentLinkVersionStringRepresentation:
    def test_string_representation_includes_payment_link_name(self):
        payment_link = create_payment_link(
            name="School Fees",
        )
        version = PaymentLinkVersionFactory(
            payment_link=payment_link,
            version_number=3,
        )

        assert str(version) == "School Fees (Version 3)"

    def test_string_representation_includes_version_number(self):
        version = PaymentLinkVersionFactory(
            version_number=7,
        )

        assert f"Version {version.version_number}" in str(version)


class TestPaymentLinkVersionQueryOrdering:
    def test_default_ordering_is_descending_version_number(self):
        payment_link = create_payment_link()

        first = PaymentLinkVersionFactory(
            payment_link=payment_link,
            version_number=1,
        )
        third = PaymentLinkVersionFactory(
            payment_link=payment_link,
            version_number=3,
        )
        second = PaymentLinkVersionFactory(
            payment_link=payment_link,
            version_number=2,
        )

        versions = list(
            PaymentLinkVersion.objects.filter(
                payment_link=payment_link,
            )
        )

        assert versions == [third, second, first]

    def test_versions_can_be_filtered_by_creator(self):
        creator_id = uuid.uuid4()

        matching = PaymentLinkVersionFactory(
            created_by_id=creator_id,
        )
        PaymentLinkVersionFactory(
            created_by_id=uuid.uuid4(),
        )

        results = PaymentLinkVersion.objects.filter(
            created_by_id=creator_id,
        )

        assert list(results) == [matching]

    def test_versions_can_be_filtered_by_checksum(self):
        version = PaymentLinkVersionFactory(
            snapshot={"title": "Specific Snapshot"},
        )

        results = PaymentLinkVersion.objects.filter(
            checksum=version.checksum,
        )

        assert list(results) == [version]

    def test_versions_can_be_filtered_by_creation_time(self):
        version = PaymentLinkVersionFactory()

        results = PaymentLinkVersion.objects.filter(
            created_at__date=version.created_at.date(),
        )

        assert version in results