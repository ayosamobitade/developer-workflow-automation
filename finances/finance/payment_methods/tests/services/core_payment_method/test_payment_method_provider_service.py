import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from core.finance.payment_methods.models.core_payment_method.payment_method_provider import (
    PaymentMethodProvider,
)
from core.finance.payment_methods.models.core_payment_method.payment_method_type import (
    PaymentMethodType,
)
from core.finance.payment_methods.services.core_payment_method.payment_method_provider_service import (
    activate_payment_method_provider,
    add_payment_method_provider_supported_payment_method_types,
    bulk_update_payment_method_provider_active_status,
    bulk_update_payment_method_provider_verified_status,
    create_payment_method_provider,
    deactivate_payment_method_provider,
    delete_payment_method_provider,
    deprecate_payment_method_provider,
    get_or_create_payment_method_provider,
    remove_payment_method_provider_supported_payment_method_types,
    reorder_payment_method_providers,
    set_payment_method_provider_active_status,
    set_payment_method_provider_display_order,
    set_payment_method_provider_status,
    set_payment_method_provider_supported_payment_method_types,
    set_payment_method_provider_verified_status,
    suspend_payment_method_provider,
    unverify_payment_method_provider,
    update_payment_method_provider,
    verify_payment_method_provider,
)
from core.finance.payment_methods.tests.factories.payment_method_category_factory import (
    PaymentMethodCategoryFactory,
)
from core.finance.payment_methods.tests.factories.payment_method_provider_factory import (
    PaymentMethodProviderFactory,
)


pytestmark = pytest.mark.django_db


def create_payment_method_type(
    *,
    name="Test Payment Method Type",
    code="test_payment_method_type",
    category=None,
    is_active=True,
):
    category = category or PaymentMethodCategoryFactory()

    return PaymentMethodType.objects.create(
        category=category,
        name=name,
        code=code,
        is_active=is_active,
    )


class TestCreatePaymentMethodProvider:
    def test_creates_provider_with_required_fields(self):
        provider = create_payment_method_provider(
            name="Example Payment Provider",
            code="example_payment_provider",
        )

        assert provider.pk is not None
        assert provider.name == "Example Payment Provider"
        assert provider.code == "example_payment_provider"
        assert provider.slug == "example-payment-provider"
        assert provider.display_name == "Example Payment Provider"
        assert provider.category == (
            PaymentMethodProvider.ProviderCategory.PAYMENT_GATEWAY
        )
        assert provider.status == PaymentMethodProvider.Status.ACTIVE
        assert provider.supported_countries == []
        assert provider.supported_currencies == []
        assert provider.capabilities == []
        assert provider.metadata == {}
        assert provider.display_order == 0
        assert provider.is_active is True
        assert provider.is_verified is False

    def test_creates_provider_with_all_supported_fields(self):
        payment_type = create_payment_method_type()

        provider = create_payment_method_provider(
            name="Complete Provider",
            code="complete_provider",
            slug="complete-provider",
            display_name="Complete Provider Display",
            description="A complete provider description.",
            category=PaymentMethodProvider.ProviderCategory.BANK,
            status=PaymentMethodProvider.Status.INACTIVE,
            website_url="https://provider.example.com",
            logo_url="https://provider.example.com/logo.png",
            supported_payment_method_types=[payment_type],
            supported_countries=["NG", "GH"],
            supported_currencies=["NGN", "GHS"],
            capabilities=["refunds", "recurring_payments"],
            metadata={"region": "west_africa"},
            display_order=12,
            is_active=False,
            is_verified=True,
        )

        assert provider.slug == "complete-provider"
        assert provider.display_name == "Complete Provider Display"
        assert provider.description == "A complete provider description."
        assert provider.category == PaymentMethodProvider.ProviderCategory.BANK
        assert provider.status == PaymentMethodProvider.Status.INACTIVE
        assert provider.website_url == "https://provider.example.com"
        assert provider.logo_url == "https://provider.example.com/logo.png"
        assert list(provider.supported_payment_method_types.all()) == [
            payment_type
        ]
        assert provider.supported_countries == ["NG", "GH"]
        assert provider.supported_currencies == ["NGN", "GHS"]
        assert provider.capabilities == [
            "refunds",
            "recurring_payments",
        ]
        assert provider.metadata == {"region": "west_africa"}
        assert provider.display_order == 12
        assert provider.is_active is False
        assert provider.is_verified is True

    def test_uses_independent_defaults_for_json_fields(self):
        first_provider = create_payment_method_provider(
            name="First Default Provider",
            code="first_default_provider",
        )
        second_provider = create_payment_method_provider(
            name="Second Default Provider",
            code="second_default_provider",
        )

        first_provider.supported_countries.append("NG")
        first_provider.supported_currencies.append("NGN")
        first_provider.capabilities.append("refunds")
        first_provider.metadata["region"] = "west_africa"

        first_provider.save()

        second_provider.refresh_from_db()

        assert second_provider.supported_countries == []
        assert second_provider.supported_currencies == []
        assert second_provider.capabilities == []
        assert second_provider.metadata == {}

    def test_assigns_supported_types_when_supplied(self):
        first_type = create_payment_method_type(
            name="First Type",
            code="first_type",
        )
        second_type = create_payment_method_type(
            name="Second Type",
            code="second_type",
        )

        provider = create_payment_method_provider(
            name="Provider With Types",
            code="provider_with_types",
            supported_payment_method_types=[
                first_type,
                second_type,
            ],
        )

        assert set(provider.supported_payment_method_types.all()) == {
            first_type,
            second_type,
        }

    def test_leaves_supported_types_empty_when_not_supplied(self):
        provider = create_payment_method_provider(
            name="Provider Without Types",
            code="provider_without_types",
        )

        assert not provider.supported_payment_method_types.exists()

    def test_rejects_invalid_provider_code(self):
        with pytest.raises(ValidationError):
            create_payment_method_provider(
                name="Invalid Code Provider",
                code="Invalid-Code",
            )

        assert not PaymentMethodProvider.objects.filter(
            name="Invalid Code Provider"
        ).exists()

    def test_rejects_duplicate_provider_code(self):
        PaymentMethodProviderFactory(code="duplicate_provider")

        with pytest.raises(ValidationError):
            create_payment_method_provider(
                name="Duplicate Code Provider",
                code="duplicate_provider",
            )

    def test_rejects_duplicate_name_within_same_category(self):
        PaymentMethodProviderFactory(
            name="Duplicate Provider Name",
            category=PaymentMethodProvider.ProviderCategory.BANK,
        )

        with pytest.raises(ValidationError):
            create_payment_method_provider(
                name="Duplicate Provider Name",
                code="another_duplicate_provider",
                category=PaymentMethodProvider.ProviderCategory.BANK,
            )

    def test_allows_same_name_in_different_categories(self):
        first_provider = create_payment_method_provider(
            name="Shared Provider Name",
            code="shared_provider_gateway",
            category=PaymentMethodProvider.ProviderCategory.PAYMENT_GATEWAY,
        )
        second_provider = create_payment_method_provider(
            name="Shared Provider Name",
            code="shared_provider_bank",
            category=PaymentMethodProvider.ProviderCategory.BANK,
        )

        assert first_provider.pk != second_provider.pk

    def test_rejects_negative_display_order(self):
        with pytest.raises(ValidationError):
            create_payment_method_provider(
                name="Negative Order Provider",
                code="negative_order_provider",
                display_order=-1,
            )

    def test_rejects_invalid_website_url(self):
        with pytest.raises(ValidationError):
            create_payment_method_provider(
                name="Invalid Website Provider",
                code="invalid_website_provider",
                website_url="not-a-valid-url",
            )

    def test_rejects_invalid_logo_url(self):
        with pytest.raises(ValidationError):
            create_payment_method_provider(
                name="Invalid Logo Provider",
                code="invalid_logo_provider",
                logo_url="not-a-valid-url",
            )

    def test_does_not_persist_provider_when_validation_fails(self):
        with pytest.raises(ValidationError):
            create_payment_method_provider(
                name="Invalid Provider",
                code="INVALID_CODE",
            )

        assert not PaymentMethodProvider.objects.filter(
            name="Invalid Provider"
        ).exists()


class TestUpdatePaymentMethodProvider:
    def test_updates_multiple_scalar_fields(self):
        provider = PaymentMethodProviderFactory()

        updated_provider = update_payment_method_provider(
            provider.pk,
            name="Updated Provider Name",
            code="updated_provider_code",
            display_name="Updated Display Name",
            description="Updated description.",
            category=PaymentMethodProvider.ProviderCategory.DIGITAL_WALLET,
            status=PaymentMethodProvider.Status.SUSPENDED,
            website_url="https://updated.example.com",
            logo_url="https://updated.example.com/logo.png",
            supported_countries=["NG", "KE"],
            supported_currencies=["NGN", "KES"],
            capabilities=["refunds"],
            metadata={"source": "updated"},
            display_order=15,
            is_active=False,
            is_verified=True,
        )

        provider.refresh_from_db()

        assert updated_provider.pk == provider.pk
        assert provider.name == "Updated Provider Name"
        assert provider.code == "updated_provider_code"
        assert provider.display_name == "Updated Display Name"
        assert provider.description == "Updated description."
        assert provider.category == (
            PaymentMethodProvider.ProviderCategory.DIGITAL_WALLET
        )
        assert provider.status == PaymentMethodProvider.Status.SUSPENDED
        assert provider.website_url == "https://updated.example.com"
        assert provider.logo_url == "https://updated.example.com/logo.png"
        assert provider.supported_countries == ["NG", "KE"]
        assert provider.supported_currencies == ["NGN", "KES"]
        assert provider.capabilities == ["refunds"]
        assert provider.metadata == {"source": "updated"}
        assert provider.display_order == 15
        assert provider.is_active is False
        assert provider.is_verified is True

    def test_updates_supported_payment_method_types(self):
        provider = PaymentMethodProviderFactory()
        first_type = create_payment_method_type(
            name="Update First Type",
            code="update_first_type",
        )
        second_type = create_payment_method_type(
            name="Update Second Type",
            code="update_second_type",
        )

        updated_provider = update_payment_method_provider(
            provider.pk,
            supported_payment_method_types=[
                first_type,
                second_type,
            ],
        )

        assert updated_provider.pk == provider.pk
        assert set(provider.supported_payment_method_types.all()) == {
            first_type,
            second_type,
        }

    def test_replaces_supported_payment_method_types(self):
        provider = PaymentMethodProviderFactory()
        first_type = create_payment_method_type(
            name="Existing Type",
            code="existing_type",
        )
        replacement_type = create_payment_method_type(
            name="Replacement Type",
            code="replacement_type",
        )
        provider.supported_payment_method_types.add(first_type)

        update_payment_method_provider(
            provider.pk,
            supported_payment_method_types=[replacement_type],
        )

        assert list(provider.supported_payment_method_types.all()) == [
            replacement_type
        ]

    def test_none_values_leave_fields_unchanged(self):
        provider = PaymentMethodProviderFactory(
            supported_countries=["NG"],
            supported_currencies=["NGN"],
            capabilities=["refunds"],
            metadata={"region": "west_africa"},
        )
        original_values = {
            "name": provider.name,
            "code": provider.code,
            "slug": provider.slug,
            "display_name": provider.display_name,
            "description": provider.description,
            "category": provider.category,
            "status": provider.status,
            "website_url": provider.website_url,
            "logo_url": provider.logo_url,
            "supported_countries": provider.supported_countries,
            "supported_currencies": provider.supported_currencies,
            "capabilities": provider.capabilities,
            "metadata": provider.metadata,
            "display_order": provider.display_order,
            "is_active": provider.is_active,
            "is_verified": provider.is_verified,
        }

        returned_provider = update_payment_method_provider(provider.pk)

        provider.refresh_from_db()

        assert returned_provider.pk == provider.pk

        for field_name, value in original_values.items():
            assert getattr(provider, field_name) == value

    def test_explicit_empty_values_are_applied(self):
        provider = PaymentMethodProviderFactory(
            display_name="Existing Display Name",
            description="Existing description",
            website_url="https://existing.example.com",
            logo_url="https://existing.example.com/logo.png",
            supported_countries=["NG"],
            supported_currencies=["NGN"],
            capabilities=["refunds"],
            metadata={"region": "west_africa"},
        )

        update_payment_method_provider(
            provider.pk,
            display_name="",
            description="",
            website_url="",
            logo_url="",
            supported_countries=[],
            supported_currencies=[],
            capabilities=[],
            metadata={},
        )

        provider.refresh_from_db()

        assert provider.display_name == provider.name
        assert provider.description == ""
        assert provider.website_url == ""
        assert provider.logo_url == ""
        assert provider.supported_countries == []
        assert provider.supported_currencies == []
        assert provider.capabilities == []
        assert provider.metadata == {}

    def test_returns_same_record_when_nothing_changes(self):
        provider = PaymentMethodProviderFactory()

        returned_provider = update_payment_method_provider(provider.pk)

        assert returned_provider.pk == provider.pk
        assert PaymentMethodProvider.objects.filter(
            pk=provider.pk
        ).count() == 1

    def test_returns_same_record_when_values_are_unchanged(self):
        provider = PaymentMethodProviderFactory()

        returned_provider = update_payment_method_provider(
            provider.pk,
            name=provider.name,
            code=provider.code,
            slug=provider.slug,
            display_name=provider.display_name,
            description=provider.description,
            category=provider.category,
            status=provider.status,
            website_url=provider.website_url,
            logo_url=provider.logo_url,
            supported_countries=provider.supported_countries,
            supported_currencies=provider.supported_currencies,
            capabilities=provider.capabilities,
            metadata=provider.metadata,
            display_order=provider.display_order,
            is_active=provider.is_active,
            is_verified=provider.is_verified,
        )

        assert returned_provider.pk == provider.pk

    def test_updates_slug_when_explicitly_supplied(self):
        provider = PaymentMethodProviderFactory()

        update_payment_method_provider(
            provider.pk,
            slug="custom-provider-slug",
        )

        provider.refresh_from_db()

        assert provider.slug == "custom-provider-slug"

    def test_rejects_invalid_updated_code(self):
        provider = PaymentMethodProviderFactory()
        original_code = provider.code

        with pytest.raises(ValidationError):
            update_payment_method_provider(
                provider.pk,
                code="INVALID-CODE",
            )

        provider.refresh_from_db()

        assert provider.code == original_code

    def test_rejects_duplicate_updated_code(self):
        first_provider = PaymentMethodProviderFactory()
        second_provider = PaymentMethodProviderFactory()

        with pytest.raises(ValidationError):
            update_payment_method_provider(
                second_provider.pk,
                code=first_provider.code,
            )

        second_provider.refresh_from_db()

        assert second_provider.code != first_provider.code

    def test_rejects_duplicate_name_and_category(self):
        first_provider = PaymentMethodProviderFactory(
            name="Existing Bank Provider",
            category=PaymentMethodProvider.ProviderCategory.BANK,
        )
        second_provider = PaymentMethodProviderFactory(
            category=PaymentMethodProvider.ProviderCategory.BANK,
        )
        original_name = second_provider.name

        with pytest.raises(ValidationError):
            update_payment_method_provider(
                second_provider.pk,
                name=first_provider.name,
            )

        second_provider.refresh_from_db()

        assert second_provider.name == original_name

    def test_rejects_negative_updated_display_order(self):
        provider = PaymentMethodProviderFactory()
        original_order = provider.display_order

        with pytest.raises(ValidationError):
            update_payment_method_provider(
                provider.pk,
                display_order=-1,
            )

        provider.refresh_from_db()

        assert provider.display_order == original_order

    def test_raises_does_not_exist_for_unknown_provider(self):
        with pytest.raises(PaymentMethodProvider.DoesNotExist):
            update_payment_method_provider(
                "00000000-0000-0000-0000-000000000001",
                name="Missing Provider",
            )


class TestPaymentMethodProviderLifecycleStatus:
    @pytest.mark.parametrize(
        "status",
        [
            PaymentMethodProvider.Status.ACTIVE,
            PaymentMethodProvider.Status.INACTIVE,
            PaymentMethodProvider.Status.SUSPENDED,
            PaymentMethodProvider.Status.DEPRECATED,
        ],
    )
    def test_sets_provider_status(self, status):
        provider = PaymentMethodProviderFactory(
            status=PaymentMethodProvider.Status.ACTIVE,
        )

        returned_provider = set_payment_method_provider_status(
            provider.pk,
            status=status,
        )

        provider.refresh_from_db()

        assert returned_provider.pk == provider.pk
        assert provider.status == status

    def test_returns_provider_when_status_is_unchanged(self):
        provider = PaymentMethodProviderFactory(
            status=PaymentMethodProvider.Status.ACTIVE,
        )

        returned_provider = set_payment_method_provider_status(
            provider.pk,
            status=PaymentMethodProvider.Status.ACTIVE,
        )

        assert returned_provider.pk == provider.pk
        assert provider.status == PaymentMethodProvider.Status.ACTIVE

    def test_rejects_invalid_status(self):
        provider = PaymentMethodProviderFactory()
        original_status = provider.status

        with pytest.raises(ValidationError):
            set_payment_method_provider_status(
                provider.pk,
                status="INVALID_STATUS",
            )

        provider.refresh_from_db()

        assert provider.status == original_status

    def test_activate_provider(self):
        provider = PaymentMethodProviderFactory(
            status=PaymentMethodProvider.Status.SUSPENDED,
        )

        returned_provider = activate_payment_method_provider(provider.pk)

        provider.refresh_from_db()

        assert returned_provider.pk == provider.pk
        assert provider.status == PaymentMethodProvider.Status.ACTIVE

    def test_deactivate_provider(self):
        provider = PaymentMethodProviderFactory(
            status=PaymentMethodProvider.Status.ACTIVE,
        )

        deactivate_payment_method_provider(provider.pk)

        provider.refresh_from_db()

        assert provider.status == PaymentMethodProvider.Status.INACTIVE

    def test_suspend_provider(self):
        provider = PaymentMethodProviderFactory(
            status=PaymentMethodProvider.Status.ACTIVE,
        )

        suspend_payment_method_provider(provider.pk)

        provider.refresh_from_db()

        assert provider.status == PaymentMethodProvider.Status.SUSPENDED

    def test_deprecate_provider(self):
        provider = PaymentMethodProviderFactory(
            status=PaymentMethodProvider.Status.ACTIVE,
        )

        deprecate_payment_method_provider(provider.pk)

        provider.refresh_from_db()

        assert provider.status == PaymentMethodProvider.Status.DEPRECATED

    def test_lifecycle_status_does_not_change_active_flag(self):
        provider = PaymentMethodProviderFactory(is_active=True)

        suspend_payment_method_provider(provider.pk)

        provider.refresh_from_db()

        assert provider.status == PaymentMethodProvider.Status.SUSPENDED
        assert provider.is_active is True

    def test_raises_does_not_exist_for_unknown_provider(self):
        with pytest.raises(PaymentMethodProvider.DoesNotExist):
            set_payment_method_provider_status(
                "00000000-0000-0000-0000-000000000001",
                status=PaymentMethodProvider.Status.SUSPENDED,
            )


class TestPaymentMethodProviderActiveStatus:
    @pytest.mark.parametrize("is_active", [True, False])
    def test_sets_active_flag(self, is_active):
        provider = PaymentMethodProviderFactory(
            is_active=not is_active,
        )

        returned_provider = set_payment_method_provider_active_status(
            provider.pk,
            is_active=is_active,
        )

        provider.refresh_from_db()

        assert returned_provider.pk == provider.pk
        assert provider.is_active is is_active

    def test_returns_provider_when_active_flag_is_unchanged(self):
        provider = PaymentMethodProviderFactory(is_active=True)

        returned_provider = set_payment_method_provider_active_status(
            provider.pk,
            is_active=True,
        )

        assert returned_provider.pk == provider.pk
        assert provider.is_active is True

    def test_active_flag_is_independent_of_lifecycle_status(self):
        provider = PaymentMethodProviderFactory(
            status=PaymentMethodProvider.Status.SUSPENDED,
            is_active=False,
        )

        set_payment_method_provider_active_status(
            provider.pk,
            is_active=True,
        )

        provider.refresh_from_db()

        assert provider.is_active is True
        assert provider.status == PaymentMethodProvider.Status.SUSPENDED

    def test_raises_does_not_exist_for_unknown_provider(self):
        with pytest.raises(PaymentMethodProvider.DoesNotExist):
            set_payment_method_provider_active_status(
                "00000000-0000-0000-0000-000000000001",
                is_active=True,
            )


class TestPaymentMethodProviderVerification:
    @pytest.mark.parametrize("is_verified", [True, False])
    def test_sets_verified_flag(self, is_verified):
        provider = PaymentMethodProviderFactory(
            is_verified=not is_verified,
        )

        returned_provider = set_payment_method_provider_verified_status(
            provider.pk,
            is_verified=is_verified,
        )

        provider.refresh_from_db()

        assert returned_provider.pk == provider.pk
        assert provider.is_verified is is_verified

    def test_returns_provider_when_verified_flag_is_unchanged(self):
        provider = PaymentMethodProviderFactory(is_verified=True)

        returned_provider = set_payment_method_provider_verified_status(
            provider.pk,
            is_verified=True,
        )

        assert returned_provider.pk == provider.pk
        assert provider.is_verified is True

    def test_verify_provider(self):
        provider = PaymentMethodProviderFactory(is_verified=False)

        returned_provider = verify_payment_method_provider(provider.pk)

        provider.refresh_from_db()

        assert returned_provider.pk == provider.pk
        assert provider.is_verified is True

    def test_unverify_provider(self):
        provider = PaymentMethodProviderFactory(is_verified=True)

        returned_provider = unverify_payment_method_provider(provider.pk)

        provider.refresh_from_db()

        assert returned_provider.pk == provider.pk
        assert provider.is_verified is False

    def test_verification_does_not_change_other_availability_fields(self):
        provider = PaymentMethodProviderFactory(
            status=PaymentMethodProvider.Status.SUSPENDED,
            is_active=False,
            is_verified=False,
        )

        verify_payment_method_provider(provider.pk)

        provider.refresh_from_db()

        assert provider.is_verified is True
        assert provider.status == PaymentMethodProvider.Status.SUSPENDED
        assert provider.is_active is False

    def test_raises_does_not_exist_for_unknown_provider(self):
        with pytest.raises(PaymentMethodProvider.DoesNotExist):
            set_payment_method_provider_verified_status(
                "00000000-0000-0000-0000-000000000001",
                is_verified=True,
            )


class TestPaymentMethodProviderDisplayOrder:
    def test_updates_display_order(self):
        provider = PaymentMethodProviderFactory(display_order=1)

        returned_provider = set_payment_method_provider_display_order(
            provider.pk,
            display_order=8,
        )

        provider.refresh_from_db()

        assert returned_provider.pk == provider.pk
        assert provider.display_order == 8

    def test_returns_provider_when_display_order_is_unchanged(self):
        provider = PaymentMethodProviderFactory(display_order=4)

        returned_provider = set_payment_method_provider_display_order(
            provider.pk,
            display_order=4,
        )

        assert returned_provider.pk == provider.pk
        assert provider.display_order == 4

    def test_rejects_negative_display_order(self):
        provider = PaymentMethodProviderFactory(display_order=3)

        with pytest.raises(ValidationError):
            set_payment_method_provider_display_order(
                provider.pk,
                display_order=-1,
            )

        provider.refresh_from_db()

        assert provider.display_order == 3

    def test_raises_does_not_exist_for_unknown_provider(self):
        with pytest.raises(PaymentMethodProvider.DoesNotExist):
            set_payment_method_provider_display_order(
                "00000000-0000-0000-0000-000000000001",
                display_order=2,
            )


class TestPaymentMethodProviderSupportedTypes:
    def test_replaces_supported_payment_method_types(self):
        provider = PaymentMethodProviderFactory()
        first_type = create_payment_method_type(
            name="First Supported Type",
            code="first_supported_type",
        )
        second_type = create_payment_method_type(
            name="Second Supported Type",
            code="second_supported_type",
        )
        replacement_type = create_payment_method_type(
            name="Replacement Supported Type",
            code="replacement_supported_type",
        )
        provider.supported_payment_method_types.add(
            first_type,
            second_type,
        )

        returned_provider = (
            set_payment_method_provider_supported_payment_method_types(
                provider.pk,
                payment_method_type_ids=[replacement_type.pk],
            )
        )

        assert returned_provider.pk == provider.pk
        assert list(provider.supported_payment_method_types.all()) == [
            replacement_type
        ]

    def test_can_clear_supported_payment_method_types(self):
        provider = PaymentMethodProviderFactory()
        payment_type = create_payment_method_type(
            name="Clear Supported Type",
            code="clear_supported_type",
        )
        provider.supported_payment_method_types.add(payment_type)

        set_payment_method_provider_supported_payment_method_types(
            provider.pk,
            payment_method_type_ids=[],
        )

        assert not provider.supported_payment_method_types.exists()

    def test_adds_supported_payment_method_types_without_removing_existing(self):
        provider = PaymentMethodProviderFactory()
        first_type = create_payment_method_type(
            name="Existing Supported Type",
            code="existing_supported_type",
        )
        second_type = create_payment_method_type(
            name="New Supported Type",
            code="new_supported_type",
        )
        provider.supported_payment_method_types.add(first_type)

        returned_provider = (
            add_payment_method_provider_supported_payment_method_types(
                provider.pk,
                payment_method_type_ids=[second_type.pk],
            )
        )

        assert returned_provider.pk == provider.pk
        assert set(provider.supported_payment_method_types.all()) == {
            first_type,
            second_type,
        }

    def test_adding_existing_type_does_not_create_duplicate_relation(self):
        provider = PaymentMethodProviderFactory()
        payment_type = create_payment_method_type(
            name="Already Supported Type",
            code="already_supported_type",
        )
        provider.supported_payment_method_types.add(payment_type)

        add_payment_method_provider_supported_payment_method_types(
            provider.pk,
            payment_method_type_ids=[
                payment_type.pk,
                payment_type.pk,
            ],
        )

        assert provider.supported_payment_method_types.count() == 1

    def test_adds_multiple_types(self):
        provider = PaymentMethodProviderFactory()
        first_type = create_payment_method_type(
            name="Multiple First Type",
            code="multiple_first_type",
        )
        second_type = create_payment_method_type(
            name="Multiple Second Type",
            code="multiple_second_type",
        )

        add_payment_method_provider_supported_payment_method_types(
            provider.pk,
            payment_method_type_ids=[
                first_type.pk,
                second_type.pk,
            ],
        )

        assert set(provider.supported_payment_method_types.all()) == {
            first_type,
            second_type,
        }

    def test_removes_selected_supported_payment_method_types(self):
        provider = PaymentMethodProviderFactory()
        first_type = create_payment_method_type(
            name="Remove First Type",
            code="remove_first_type",
        )
        second_type = create_payment_method_type(
            name="Remove Second Type",
            code="remove_second_type",
        )
        provider.supported_payment_method_types.add(
            first_type,
            second_type,
        )

        returned_provider = (
            remove_payment_method_provider_supported_payment_method_types(
                provider.pk,
                payment_method_type_ids=[first_type.pk],
            )
        )

        assert returned_provider.pk == provider.pk
        assert list(provider.supported_payment_method_types.all()) == [
            second_type
        ]

    def test_removing_unrelated_type_leaves_existing_relations_unchanged(self):
        provider = PaymentMethodProviderFactory()
        existing_type = create_payment_method_type(
            name="Keep Supported Type",
            code="keep_supported_type",
        )
        unrelated_type = create_payment_method_type(
            name="Unrelated Supported Type",
            code="unrelated_supported_type",
        )
        provider.supported_payment_method_types.add(existing_type)

        remove_payment_method_provider_supported_payment_method_types(
            provider.pk,
            payment_method_type_ids=[unrelated_type.pk],
        )

        assert list(provider.supported_payment_method_types.all()) == [
            existing_type
        ]

    def test_raises_does_not_exist_when_replacing_types_for_missing_provider(self):
        with pytest.raises(PaymentMethodProvider.DoesNotExist):
            set_payment_method_provider_supported_payment_method_types(
                "00000000-0000-0000-0000-000000000001",
                payment_method_type_ids=[],
            )

    def test_raises_does_not_exist_when_adding_types_for_missing_provider(self):
        with pytest.raises(PaymentMethodProvider.DoesNotExist):
            add_payment_method_provider_supported_payment_method_types(
                "00000000-0000-0000-0000-000000000001",
                payment_method_type_ids=[],
            )

    def test_raises_does_not_exist_when_removing_types_for_missing_provider(self):
        with pytest.raises(PaymentMethodProvider.DoesNotExist):
            remove_payment_method_provider_supported_payment_method_types(
                "00000000-0000-0000-0000-000000000001",
                payment_method_type_ids=[],
            )


class TestDeletePaymentMethodProvider:
    def test_deletes_existing_provider(self):
        provider = PaymentMethodProviderFactory()
        provider_id = provider.pk

        delete_payment_method_provider(provider_id)

        assert not PaymentMethodProvider.objects.filter(
            pk=provider_id
        ).exists()

    def test_deletes_provider_and_its_many_to_many_relationships(self):
        provider = PaymentMethodProviderFactory()
        payment_type = create_payment_method_type(
            name="Delete Related Type",
            code="delete_related_type",
        )
        provider.supported_payment_method_types.add(payment_type)

        delete_payment_method_provider(provider.pk)

        assert not PaymentMethodProvider.objects.filter(
            pk=provider.pk
        ).exists()
        assert not payment_type.providers.exists()
        assert PaymentMethodType.objects.filter(pk=payment_type.pk).exists()

    def test_raises_does_not_exist_for_unknown_provider(self):
        with pytest.raises(PaymentMethodProvider.DoesNotExist):
            delete_payment_method_provider(
                "00000000-0000-0000-0000-000000000001"
            )


class TestGetOrCreatePaymentMethodProvider:
    def test_creates_provider_when_code_does_not_exist(self):
        provider, created = get_or_create_payment_method_provider(
            name="Get Or Create Provider",
            code="get_or_create_provider",
        )

        assert created is True
        assert provider.pk is not None
        assert provider.name == "Get Or Create Provider"
        assert provider.code == "get_or_create_provider"
        assert provider.slug == "get-or-create-provider"

    def test_returns_existing_provider_when_code_matches(self):
        existing_provider = PaymentMethodProviderFactory(
            name="Existing Get Or Create Provider",
            code="existing_get_or_create",
        )

        provider, created = get_or_create_payment_method_provider(
            name="Different Provider Name",
            code="existing_get_or_create",
        )

        assert created is False
        assert provider.pk == existing_provider.pk
        assert provider.name == "Existing Get Or Create Provider"

    def test_supplied_name_and_code_override_defaults(self):
        provider, created = get_or_create_payment_method_provider(
            name="Explicit Provider Name",
            code="explicit_provider_code",
            defaults={
                "name": "Default Provider Name",
                "code": "default_provider_code",
                "description": "Default description.",
                "category": PaymentMethodProvider.ProviderCategory.BANK,
                "is_verified": True,
            },
        )

        assert created is True
        assert provider.name == "Explicit Provider Name"
        assert provider.code == "explicit_provider_code"
        assert provider.description == "Default description."
        assert provider.category == PaymentMethodProvider.ProviderCategory.BANK
        assert provider.is_verified is True

    def test_applies_other_defaults_when_creating(self):
        provider, created = get_or_create_payment_method_provider(
            name="Provider With Defaults",
            code="provider_with_defaults",
            defaults={
                "display_name": "Provider Defaults Display",
                "description": "Created using defaults.",
                "status": PaymentMethodProvider.Status.SUSPENDED,
                "supported_countries": ["NG"],
                "supported_currencies": ["NGN"],
                "capabilities": ["refunds"],
                "metadata": {"source": "defaults"},
                "display_order": 9,
                "is_active": False,
                "is_verified": True,
            },
        )

        assert created is True
        assert provider.display_name == "Provider Defaults Display"
        assert provider.description == "Created using defaults."
        assert provider.status == PaymentMethodProvider.Status.SUSPENDED
        assert provider.supported_countries == ["NG"]
        assert provider.supported_currencies == ["NGN"]
        assert provider.capabilities == ["refunds"]
        assert provider.metadata == {"source": "defaults"}
        assert provider.display_order == 9
        assert provider.is_active is False
        assert provider.is_verified is True

    def test_uses_empty_defaults_when_none_are_supplied(self):
        provider, created = get_or_create_payment_method_provider(
            name="Provider Without Defaults",
            code="provider_without_defaults",
            defaults=None,
        )

        assert created is True
        assert provider.description == ""
        assert provider.supported_countries == []
        assert provider.supported_currencies == []
        assert provider.capabilities == []
        assert provider.metadata == {}

    def test_rejects_invalid_creation_values(self):
        with pytest.raises(ValidationError):
            get_or_create_payment_method_provider(
                name="Invalid Get Or Create Provider",
                code="INVALID_CODE",
            )

        assert not PaymentMethodProvider.objects.filter(
            name="Invalid Get Or Create Provider"
        ).exists()

    def test_rejects_duplicate_name_and_category(self):
        PaymentMethodProviderFactory(
            name="Existing Get Or Create Name",
            category=PaymentMethodProvider.ProviderCategory.BANK,
        )

        with pytest.raises(ValidationError):
            get_or_create_payment_method_provider(
                name="Existing Get Or Create Name",
                code="new_get_or_create_code",
                defaults={
                    "category": PaymentMethodProvider.ProviderCategory.BANK,
                },
            )


class TestBulkUpdatePaymentMethodProviderActiveStatus:
    def test_updates_active_status_for_multiple_providers(self):
        first_provider = PaymentMethodProviderFactory(is_active=False)
        second_provider = PaymentMethodProviderFactory(is_active=False)
        third_provider = PaymentMethodProviderFactory(is_active=True)

        updated_count = bulk_update_payment_method_provider_active_status(
            [
                first_provider.pk,
                second_provider.pk,
                third_provider.pk,
            ],
            is_active=True,
        )

        first_provider.refresh_from_db()
        second_provider.refresh_from_db()
        third_provider.refresh_from_db()

        assert updated_count == 2
        assert first_provider.is_active is True
        assert second_provider.is_active is True
        assert third_provider.is_active is True

    def test_updates_active_status_to_false(self):
        first_provider = PaymentMethodProviderFactory(is_active=True)
        second_provider = PaymentMethodProviderFactory(is_active=True)

        updated_count = bulk_update_payment_method_provider_active_status(
            [first_provider.pk, second_provider.pk],
            is_active=False,
        )

        first_provider.refresh_from_db()
        second_provider.refresh_from_db()

        assert updated_count == 2
        assert first_provider.is_active is False
        assert second_provider.is_active is False

    def test_ignores_duplicate_provider_ids(self):
        provider = PaymentMethodProviderFactory(is_active=False)

        updated_count = bulk_update_payment_method_provider_active_status(
            [provider.pk, provider.pk, provider.pk],
            is_active=True,
        )

        assert updated_count == 1
        provider.refresh_from_db()
        assert provider.is_active is True

    def test_returns_zero_for_empty_provider_ids(self):
        assert bulk_update_payment_method_provider_active_status(
            [],
            is_active=True,
        ) == 0

    def test_returns_zero_when_no_values_need_updating(self):
        provider = PaymentMethodProviderFactory(is_active=True)

        updated_count = bulk_update_payment_method_provider_active_status(
            [provider.pk],
            is_active=True,
        )

        assert updated_count == 0

    def test_ignores_unknown_provider_ids(self):
        provider = PaymentMethodProviderFactory(is_active=False)

        updated_count = bulk_update_payment_method_provider_active_status(
            [
                provider.pk,
                "00000000-0000-0000-0000-000000000001",
            ],
            is_active=True,
        )

        assert updated_count == 1
        provider.refresh_from_db()
        assert provider.is_active is True

    def test_does_not_update_updated_at(self):
        provider = PaymentMethodProviderFactory(is_active=False)
        original_updated_at = provider.updated_at

        updated_count = bulk_update_payment_method_provider_active_status(
            [provider.pk],
            is_active=True,
        )

        provider.refresh_from_db()

        assert updated_count == 1
        assert provider.is_active is True
        assert provider.updated_at == original_updated_at


class TestBulkUpdatePaymentMethodProviderVerifiedStatus:
    def test_updates_verified_status_for_multiple_providers(self):
        first_provider = PaymentMethodProviderFactory(is_verified=False)
        second_provider = PaymentMethodProviderFactory(is_verified=False)
        third_provider = PaymentMethodProviderFactory(is_verified=True)

        updated_count = bulk_update_payment_method_provider_verified_status(
            [
                first_provider.pk,
                second_provider.pk,
                third_provider.pk,
            ],
            is_verified=True,
        )

        first_provider.refresh_from_db()
        second_provider.refresh_from_db()
        third_provider.refresh_from_db()

        assert updated_count == 2
        assert first_provider.is_verified is True
        assert second_provider.is_verified is True
        assert third_provider.is_verified is True

    def test_updates_verified_status_to_false(self):
        first_provider = PaymentMethodProviderFactory(is_verified=True)
        second_provider = PaymentMethodProviderFactory(is_verified=True)

        updated_count = bulk_update_payment_method_provider_verified_status(
            [first_provider.pk, second_provider.pk],
            is_verified=False,
        )

        first_provider.refresh_from_db()
        second_provider.refresh_from_db()

        assert updated_count == 2
        assert first_provider.is_verified is False
        assert second_provider.is_verified is False

    def test_ignores_duplicate_provider_ids(self):
        provider = PaymentMethodProviderFactory(is_verified=False)

        updated_count = bulk_update_payment_method_provider_verified_status(
            [provider.pk, provider.pk],
            is_verified=True,
        )

        assert updated_count == 1
        provider.refresh_from_db()
        assert provider.is_verified is True

    def test_returns_zero_for_empty_provider_ids(self):
        assert bulk_update_payment_method_provider_verified_status(
            [],
            is_verified=True,
        ) == 0

    def test_returns_zero_when_no_values_need_updating(self):
        provider = PaymentMethodProviderFactory(is_verified=True)

        updated_count = bulk_update_payment_method_provider_verified_status(
            [provider.pk],
            is_verified=True,
        )

        assert updated_count == 0

    def test_ignores_unknown_provider_ids(self):
        provider = PaymentMethodProviderFactory(is_verified=False)

        updated_count = bulk_update_payment_method_provider_verified_status(
            [
                provider.pk,
                "00000000-0000-0000-0000-000000000001",
            ],
            is_verified=True,
        )

        assert updated_count == 1
        provider.refresh_from_db()
        assert provider.is_verified is True

    def test_does_not_update_updated_at(self):
        provider = PaymentMethodProviderFactory(is_verified=False)
        original_updated_at = provider.updated_at

        updated_count = bulk_update_payment_method_provider_verified_status(
            [provider.pk],
            is_verified=True,
        )

        provider.refresh_from_db()

        assert updated_count == 1
        assert provider.is_verified is True
        assert provider.updated_at == original_updated_at


class TestReorderPaymentMethodProviders:
    def test_reorders_providers_in_supplied_sequence(self):
        first_provider = PaymentMethodProviderFactory(display_order=10)
        second_provider = PaymentMethodProviderFactory(display_order=20)
        third_provider = PaymentMethodProviderFactory(display_order=30)

        changed_count = reorder_payment_method_providers(
            [
                second_provider.pk,
                third_provider.pk,
                first_provider.pk,
            ]
        )

        first_provider.refresh_from_db()
        second_provider.refresh_from_db()
        third_provider.refresh_from_db()

        assert changed_count == 3
        assert second_provider.display_order == 0
        assert third_provider.display_order == 1
        assert first_provider.display_order == 2

    def test_ignores_duplicate_ids_in_order(self):
        first_provider = PaymentMethodProviderFactory(display_order=5)
        second_provider = PaymentMethodProviderFactory(display_order=6)

        changed_count = reorder_payment_method_providers(
            [
                first_provider.pk,
                first_provider.pk,
                second_provider.pk,
            ]
        )

        first_provider.refresh_from_db()
        second_provider.refresh_from_db()

        assert changed_count == 2
        assert first_provider.display_order == 0
        assert second_provider.display_order == 1

    def test_leaves_providers_not_in_sequence_unchanged(self):
        included_provider = PaymentMethodProviderFactory(display_order=5)
        excluded_provider = PaymentMethodProviderFactory(display_order=12)

        changed_count = reorder_payment_method_providers(
            [included_provider.pk]
        )

        included_provider.refresh_from_db()
        excluded_provider.refresh_from_db()

        assert changed_count == 1
        assert included_provider.display_order == 0
        assert excluded_provider.display_order == 12

    def test_returns_zero_for_empty_sequence(self):
        assert reorder_payment_method_providers([]) == 0

    def test_returns_zero_when_order_is_already_correct(self):
        first_provider = PaymentMethodProviderFactory(display_order=0)
        second_provider = PaymentMethodProviderFactory(display_order=1)

        changed_count = reorder_payment_method_providers(
            [first_provider.pk, second_provider.pk]
        )

        assert changed_count == 0

    def test_raises_does_not_exist_when_any_provider_is_missing(self):
        first_provider = PaymentMethodProviderFactory(display_order=5)
        missing_id = "00000000-0000-0000-0000-000000000001"

        with pytest.raises(PaymentMethodProvider.DoesNotExist):
            reorder_payment_method_providers(
                [first_provider.pk, missing_id]
            )

        first_provider.refresh_from_db()

        assert first_provider.display_order == 5

    def test_error_message_lists_missing_provider_ids(self):
        missing_id = "00000000-0000-0000-0000-000000000001"

        with pytest.raises(
            PaymentMethodProvider.DoesNotExist,
            match=missing_id,
        ):
            reorder_payment_method_providers([missing_id])

    def test_only_updates_display_order(self):
        provider = PaymentMethodProviderFactory(
            display_order=10,
            name="Reorder Preservation Provider",
            is_active=False,
            is_verified=True,
        )

        reorder_payment_method_providers([provider.pk])

        provider.refresh_from_db()

        assert provider.display_order == 0
        assert provider.name == "Reorder Preservation Provider"
        assert provider.is_active is False
        assert provider.is_verified is True


class TestPaymentMethodProviderServicePersistence:
    def test_create_returns_persisted_provider(self):
        provider = create_payment_method_provider(
            name="Persisted Provider",
            code="persisted_provider",
        )

        assert PaymentMethodProvider.objects.filter(
            pk=provider.pk
        ).exists()

    def test_update_persists_changes(self):
        provider = PaymentMethodProviderFactory()

        update_payment_method_provider(
            provider.pk,
            description="Persisted updated description.",
        )

        provider.refresh_from_db()

        assert provider.description == "Persisted updated description."

    def test_status_change_updates_timestamp_field(self):
        provider = PaymentMethodProviderFactory(
            status=PaymentMethodProvider.Status.SUSPENDED,
        )
        original_updated_at = provider.updated_at

        set_payment_method_provider_status(
            provider.pk,
            status=PaymentMethodProvider.Status.ACTIVE,
        )

        provider.refresh_from_db()

        assert provider.status == PaymentMethodProvider.Status.ACTIVE
        assert provider.updated_at >= original_updated_at

    def test_active_flag_change_updates_timestamp_field(self):
        provider = PaymentMethodProviderFactory(is_active=False)
        original_updated_at = provider.updated_at

        set_payment_method_provider_active_status(
            provider.pk,
            is_active=True,
        )

        provider.refresh_from_db()

        assert provider.is_active is True
        assert provider.updated_at >= original_updated_at

    def test_verification_change_updates_timestamp_field(self):
        provider = PaymentMethodProviderFactory(is_verified=False)
        original_updated_at = provider.updated_at

        set_payment_method_provider_verified_status(
            provider.pk,
            is_verified=True,
        )

        provider.refresh_from_db()

        assert provider.is_verified is True
        assert provider.updated_at >= original_updated_at

    def test_display_order_change_updates_timestamp_field(self):
        provider = PaymentMethodProviderFactory(display_order=2)
        original_updated_at = provider.updated_at

        set_payment_method_provider_display_order(
            provider.pk,
            display_order=3,
        )

        provider.refresh_from_db()

        assert provider.display_order == 3
        assert provider.updated_at >= original_updated_at

    def test_model_availability_reflects_service_lifecycle_changes(self):
        provider = PaymentMethodProviderFactory(
            status=PaymentMethodProvider.Status.ACTIVE,
            is_active=True,
            is_verified=False,
        )

        assert provider.is_available is False

        verify_payment_method_provider(provider.pk)

        provider.refresh_from_db()

        assert provider.is_available is True

        suspend_payment_method_provider(provider.pk)

        provider.refresh_from_db()

        assert provider.is_available is False

    def test_service_operations_preserve_created_at(self):
        provider = PaymentMethodProviderFactory()
        original_created_at = provider.created_at

        update_payment_method_provider(
            provider.pk,
            description="Updated without replacing the record.",
        )

        provider.refresh_from_db()

        assert provider.created_at == original_created_at

    def test_provider_can_be_loaded_after_service_update(self):
        provider = PaymentMethodProviderFactory()

        update_payment_method_provider(
            provider.pk,
            description="Reloaded provider description.",
        )

        reloaded_provider = PaymentMethodProvider.objects.get(
            pk=provider.pk
        )

        assert reloaded_provider.description == (
            "Reloaded provider description."
        )