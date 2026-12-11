from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from core.finance.payment_links.models.checkout.payment_link_checkout_customization import (
    PaymentLinkCheckoutCustomization,
)
from core.finance.payment_links.selectors.checkout.payment_link_checkout_customization_selector import (
    PaymentLinkCheckoutCustomizationSelector,
)


class PaymentLinkCheckoutCustomizationService:
    """
    Handles creation, retrieval, updates, and lifecycle management of
    payment link checkout customizations.

    Checkout customization operations are scoped by organization and,
    where supplied, context. Checkout behavior and customer information
    requirements remain the responsibility of PaymentLinkCheckout.
    """

    model = PaymentLinkCheckoutCustomization
    selector = PaymentLinkCheckoutCustomizationSelector

    @staticmethod
    def _validate_required(value, field_name):
        if value is None or value == "":
            raise ValidationError(
                {field_name: f"{field_name.replace('_', ' ').capitalize()} is required."}
            )

    @staticmethod
    def _validate_scope(
        customization,
        organization_id=None,
        context_id=None,
    ):
        if (
            organization_id is not None
            and customization.organization_id != organization_id
        ):
            raise ValidationError(
                "The customization does not belong to the specified organization."
            )

        if (
            context_id is not None
            and customization.context_id != context_id
        ):
            raise ValidationError(
                "The customization does not belong to the specified context."
            )

        return customization

    @classmethod
    def _get_customization(
        cls,
        customization_id,
        organization_id=None,
        context_id=None,
        *,
        required=True,
    ):
        cls._validate_required(customization_id, "customization_id")

        customization = cls.selector.get_by_id(
            customization_id=customization_id,
            organization_id=organization_id,
            context_id=context_id,
        )

        if customization is None and required:
            raise ValidationError(
                "Payment link checkout customization was not found."
            )

        return customization

    @classmethod
    def _validate_checkout_scope(
        cls,
        checkout,
        organization_id=None,
        context_id=None,
    ):
        cls._validate_required(checkout, "checkout")

        if not getattr(checkout, "pk", None):
            raise ValidationError(
                {"checkout": "A saved checkout configuration is required."}
            )

        if organization_id is not None:
            if checkout.organization_id != organization_id:
                raise ValidationError(
                    {
                        "checkout": (
                            "The checkout does not belong to the specified "
                            "organization."
                        )
                    }
                )

        if context_id is not None:
            if checkout.context_id != context_id:
                raise ValidationError(
                    {
                        "checkout": (
                            "The checkout does not belong to the specified "
                            "context."
                        )
                    }
                )

        return checkout

    @classmethod
    def _validate_customization(cls, customization):
        customization.full_clean()
        return customization

    @classmethod
    def _save_customization(cls, customization, *, update_fields=None):
        cls._validate_customization(customization)

        try:
            if update_fields is None:
                customization.save()
            else:
                customization.save(update_fields=update_fields)
        except IntegrityError as exc:
            raise ValidationError(
                "The checkout customization could not be saved because "
                "it conflicts with an existing record."
            ) from exc

        return customization

    @classmethod
    @transaction.atomic
    def create_customization(
        cls,
        checkout,
        *,
        organization_id=None,
        context_id=None,
        created_by=None,
        **attributes,
    ):
        """
        Create the customization associated with a checkout.

        The model derives organization_id and context_id from the checkout
        when saved. Optional scope arguments are checked before creation.
        """

        cls._validate_checkout_scope(
            checkout,
            organization_id=organization_id,
            context_id=context_id,
        )

        existing = cls.selector.get_by_checkout(
            checkout_id=checkout.pk,
            organization_id=organization_id,
            context_id=context_id,
        )
        if existing is not None:
            raise ValidationError(
                {
                    "checkout": (
                        "A customization already exists for this checkout."
                    )
                }
            )

        attributes.pop("checkout", None)
        attributes.pop("organization_id", None)
        attributes.pop("context_id", None)
        attributes.pop("id", None)
        attributes.pop("created_at", None)
        attributes.pop("updated_at", None)

        customization = cls.model(
            checkout=checkout,
            organization_id=checkout.organization_id,
            context_id=checkout.context_id,
            **attributes,
        )

        cls._save_customization(customization)
        return customization

    @classmethod
    @transaction.atomic
    def get_or_create_customization(
        cls,
        checkout,
        *,
        organization_id=None,
        context_id=None,
        defaults=None,
    ):
        """
        Return the checkout customization or create it when absent.

        The defaults mapping is used only when a new customization is
        created. Existing customizations are not modified.
        """

        cls._validate_checkout_scope(
            checkout,
            organization_id=organization_id,
            context_id=context_id,
        )

        customization = cls.selector.get_by_checkout(
            checkout_id=checkout.pk,
            organization_id=organization_id,
            context_id=context_id,
        )

        if customization is not None:
            return customization, False

        customization = cls.create_customization(
            checkout,
            organization_id=organization_id,
            context_id=context_id,
            **(defaults or {}),
        )
        return customization, True

    @classmethod
    def get_by_id(
        cls,
        customization_id,
        organization_id=None,
        context_id=None,
    ):
        return cls._get_customization(
            customization_id,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_by_checkout(
        cls,
        checkout_id,
        organization_id=None,
        context_id=None,
    ):
        cls._validate_required(checkout_id, "checkout_id")

        customization = cls.selector.get_by_checkout(
            checkout_id=checkout_id,
            organization_id=organization_id,
            context_id=context_id,
        )

        if customization is None:
            raise ValidationError(
                "No checkout customization was found for this checkout."
            )

        return customization

    @classmethod
    def get_by_payment_link(
        cls,
        payment_link_id,
        organization_id=None,
        context_id=None,
    ):
        cls._validate_required(payment_link_id, "payment_link_id")

        customization = cls.selector.get_by_payment_link(
            payment_link_id=payment_link_id,
            organization_id=organization_id,
            context_id=context_id,
        )

        if customization is None:
            raise ValidationError(
                "No checkout customization was found for this payment link."
            )

        return customization

    @classmethod
    def get_all(
        cls,
        organization_id=None,
        context_id=None,
    ):
        return cls.selector.get_all(
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_by_organization(
        cls,
        organization_id,
        context_id=None,
    ):
        cls._validate_required(organization_id, "organization_id")

        return cls.selector.get_by_organization(
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_by_context(
        cls,
        organization_id,
        context_id,
    ):
        cls._validate_required(organization_id, "organization_id")
        cls._validate_required(context_id, "context_id")

        return cls.selector.get_by_context(
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_without_context(cls, organization_id):
        cls._validate_required(organization_id, "organization_id")

        return cls.selector.get_without_context(
            organization_id=organization_id,
        )

    @classmethod
    def filter_customizations(cls, **filters):
        return cls.selector.filter_customizations(**filters)

    @classmethod
    def get_enabled(
        cls,
        organization_id=None,
        context_id=None,
    ):
        return cls.selector.get_enabled(
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_disabled(
        cls,
        organization_id=None,
        context_id=None,
    ):
        return cls.selector.get_disabled(
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_available(
        cls,
        organization_id=None,
        context_id=None,
    ):
        return cls.selector.get_available(
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_unavailable(
        cls,
        organization_id=None,
        context_id=None,
    ):
        return cls.selector.get_unavailable(
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_by_theme_mode(
        cls,
        theme_mode,
        organization_id=None,
        context_id=None,
    ):
        cls._validate_required(theme_mode, "theme_mode")

        return cls.selector.get_by_theme_mode(
            theme_mode=theme_mode,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_by_font_family(
        cls,
        font_family,
        organization_id=None,
        context_id=None,
    ):
        cls._validate_required(font_family, "font_family")

        return cls.selector.get_by_font_family(
            font_family=font_family,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_using_custom_theme(
        cls,
        organization_id=None,
        context_id=None,
    ):
        return cls.selector.get_using_custom_theme(
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_with_branding(
        cls,
        organization_id=None,
        context_id=None,
    ):
        return cls.selector.get_with_branding(
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_with_logo(
        cls,
        organization_id=None,
        context_id=None,
    ):
        return cls.selector.get_with_logo(
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_with_cover_image(
        cls,
        organization_id=None,
        context_id=None,
    ):
        return cls.selector.get_with_cover_image(
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_with_custom_css(
        cls,
        organization_id=None,
        context_id=None,
    ):
        return cls.selector.get_with_custom_css(
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_recent(
        cls,
        organization_id=None,
        context_id=None,
        limit=20,
    ):
        return cls.selector.get_recent(
            organization_id=organization_id,
            context_id=context_id,
            limit=limit,
        )

    @classmethod
    def get_recent_enabled(
        cls,
        organization_id=None,
        context_id=None,
        limit=20,
    ):
        return cls.selector.get_recent_enabled(
            organization_id=organization_id,
            context_id=context_id,
            limit=limit,
        )

    @classmethod
    def get_recent_for_checkout(
        cls,
        checkout_id,
        organization_id=None,
        context_id=None,
        limit=20,
    ):
        cls._validate_required(checkout_id, "checkout_id")

        return cls.selector.get_recent_for_checkout(
            checkout_id=checkout_id,
            organization_id=organization_id,
            context_id=context_id,
            limit=limit,
        )

    @classmethod
    def get_recent_for_payment_link(
        cls,
        payment_link_id,
        organization_id=None,
        context_id=None,
        limit=20,
    ):
        cls._validate_required(payment_link_id, "payment_link_id")

        return cls.selector.get_recent_for_payment_link(
            payment_link_id=payment_link_id,
            organization_id=organization_id,
            context_id=context_id,
            limit=limit,
        )

    @classmethod
    def get_with_custom_footer(
        cls,
        organization_id=None,
        context_id=None,
    ):
        return cls.selector.get_with_custom_footer(
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_with_secure_payment_badge(
        cls,
        organization_id=None,
        context_id=None,
    ):
        return cls.selector.get_with_secure_payment_badge(
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_with_powered_by(
        cls,
        organization_id=None,
        context_id=None,
    ):
        return cls.selector.get_with_powered_by(
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_created_between(
        cls,
        start,
        end,
        organization_id=None,
        context_id=None,
    ):
        return cls.selector.get_created_between(
            start=start,
            end=end,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_created_on_date(
        cls,
        target_date,
        organization_id=None,
        context_id=None,
    ):
        return cls.selector.get_created_on_date(
            target_date=target_date,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_created_today(
        cls,
        organization_id=None,
        context_id=None,
    ):
        return cls.selector.get_created_today(
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_for_checkout_ids(
        cls,
        checkout_ids,
        organization_id=None,
        context_id=None,
    ):
        return cls.selector.get_for_checkout_ids(
            checkout_ids=checkout_ids,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_for_payment_link_ids(
        cls,
        payment_link_ids,
        organization_id=None,
        context_id=None,
    ):
        return cls.selector.get_for_payment_link_ids(
            payment_link_ids=payment_link_ids,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_latest_for_checkouts(
        cls,
        checkout_ids,
        organization_id=None,
        context_id=None,
    ):
        return cls.selector.get_latest_for_checkouts(
            checkout_ids=checkout_ids,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def update_customization(
        cls,
        customization_id,
        *,
        organization_id=None,
        context_id=None,
        updated_by=None,
        **attributes,
    ):
        """
        Update customization fields after validating the complete instance.

        Relationship, identity, and timestamp fields cannot be reassigned
        through this method.
        """

        protected_fields = {
            "id",
            "pk",
            "checkout",
            "checkout_id",
            "organization_id",
            "context_id",
            "created_at",
            "updated_at",
        }

        invalid_fields = protected_fields.intersection(attributes)
        if invalid_fields:
            raise ValidationError(
                {
                    field: "This field cannot be changed through the update service."
                    for field in invalid_fields
                }
            )

        customization = cls._get_customization(
            customization_id,
            organization_id=organization_id,
            context_id=context_id,
        )

        valid_fields = {
            field.name
            for field in cls.model._meta.concrete_fields
            if not field.primary_key
        }

        unknown_fields = set(attributes) - valid_fields
        if unknown_fields:
            raise ValidationError(
                {
                    field: "This is not a valid customization field."
                    for field in unknown_fields
                }
            )

        for field_name, value in attributes.items():
            setattr(customization, field_name, value)

        return cls._save_customization(customization)

    @classmethod
    @transaction.atomic
    def replace_customization_settings(
        cls,
        customization_id,
        settings,
        *,
        organization_id=None,
        context_id=None,
    ):
        """
        Replace the editable customization settings using a mapping.

        Fields omitted from the mapping retain their existing values.
        """

        if not isinstance(settings, dict):
            raise ValidationError(
                {"settings": "Customization settings must be a dictionary."}
            )

        return cls.update_customization(
            customization_id,
            organization_id=organization_id,
            context_id=context_id,
            **settings,
        )

    @classmethod
    @transaction.atomic
    def enable_customization(
        cls,
        customization_id,
        organization_id=None,
        context_id=None,
    ):
        customization = cls._get_customization(
            customization_id,
            organization_id=organization_id,
            context_id=context_id,
        )

        if customization.is_enabled:
            return customization

        customization.is_enabled = True
        return cls._save_customization(
            customization,
            update_fields=["is_enabled", "updated_at"],
        )

    @classmethod
    @transaction.atomic
    def disable_customization(
        cls,
        customization_id,
        organization_id=None,
        context_id=None,
    ):
        customization = cls._get_customization(
            customization_id,
            organization_id=organization_id,
            context_id=context_id,
        )

        if not customization.is_enabled:
            return customization

        customization.is_enabled = False
        return cls._save_customization(
            customization,
            update_fields=["is_enabled", "updated_at"],
        )

    @classmethod
    @transaction.atomic
    def toggle_customization(
        cls,
        customization_id,
        organization_id=None,
        context_id=None,
    ):
        customization = cls._get_customization(
            customization_id,
            organization_id=organization_id,
            context_id=context_id,
        )

        customization.is_enabled = not customization.is_enabled
        return cls._save_customization(
            customization,
            update_fields=["is_enabled", "updated_at"],
        )

    @classmethod
    @transaction.atomic
    def set_theme_mode(
        cls,
        customization_id,
        theme_mode,
        organization_id=None,
        context_id=None,
    ):
        cls._validate_required(theme_mode, "theme_mode")

        return cls.update_customization(
            customization_id,
            organization_id=organization_id,
            context_id=context_id,
            theme_mode=theme_mode,
        )

    @classmethod
    @transaction.atomic
    def set_color_palette(
        cls,
        customization_id,
        palette,
        organization_id=None,
        context_id=None,
    ):
        if not isinstance(palette, dict):
            raise ValidationError(
                {"palette": "The color palette must be a dictionary."}
            )

        field_mapping = {
            "primary": "primary_color",
            "secondary": "secondary_color",
            "accent": "accent_color",
            "background": "page_background_color",
            "surface": "surface_color",
            "heading": "heading_color",
            "text": "body_text_color",
            "muted_text": "muted_text_color",
            "border": "border_color",
            "button_background": "button_background_color",
            "button_text": "button_text_color",
        }

        unknown_colors = set(palette) - set(field_mapping)
        if unknown_colors:
            raise ValidationError(
                {
                    "palette": (
                        "Unsupported color keys: "
                        + ", ".join(sorted(unknown_colors))
                    )
                }
            )

        attributes = {
            field_mapping[key]: value
            for key, value in palette.items()
        }

        return cls.update_customization(
            customization_id,
            organization_id=organization_id,
            context_id=context_id,
            **attributes,
        )

    @classmethod
    @transaction.atomic
    def set_typography(
        cls,
        customization_id,
        *,
        font_family=None,
        base_font_size=None,
        heading_font_size=None,
        organization_id=None,
        context_id=None,
    ):
        attributes = {}

        if font_family is not None:
            attributes["font_family"] = font_family

        if base_font_size is not None:
            attributes["base_font_size"] = base_font_size

        if heading_font_size is not None:
            attributes["heading_font_size"] = heading_font_size

        if not attributes:
            return cls._get_customization(
                customization_id,
                organization_id=organization_id,
                context_id=context_id,
            )

        return cls.update_customization(
            customization_id,
            organization_id=organization_id,
            context_id=context_id,
            **attributes,
        )

    @classmethod
    @transaction.atomic
    def set_branding(
        cls,
        customization_id,
        *,
        brand_name=None,
        show_brand_name=None,
        logo_url=None,
        logo_alt_text=None,
        logo_position=None,
        logo_width=None,
        show_logo=None,
        cover_image_url=None,
        show_cover_image=None,
        organization_id=None,
        context_id=None,
    ):
        attributes = {
            key: value
            for key, value in {
                "brand_name": brand_name,
                "show_brand_name": show_brand_name,
                "logo_url": logo_url,
                "logo_alt_text": logo_alt_text,
                "logo_position": logo_position,
                "logo_width": logo_width,
                "show_logo": show_logo,
                "cover_image_url": cover_image_url,
                "show_cover_image": show_cover_image,
            }.items()
            if value is not None
        }

        if not attributes:
            return cls._get_customization(
                customization_id,
                organization_id=organization_id,
                context_id=context_id,
            )

        return cls.update_customization(
            customization_id,
            organization_id=organization_id,
            context_id=context_id,
            **attributes,
        )

    @classmethod
    @transaction.atomic
    def set_presentation(
        cls,
        customization_id,
        *,
        button_style=None,
        button_border_radius=None,
        card_border_radius=None,
        input_border_radius=None,
        content_width=None,
        show_secure_payment_badge=None,
        show_powered_by=None,
        custom_footer_text=None,
        organization_id=None,
        context_id=None,
    ):
        attributes = {
            key: value
            for key, value in {
                "button_style": button_style,
                "button_border_radius": button_border_radius,
                "card_border_radius": card_border_radius,
                "input_border_radius": input_border_radius,
                "content_width": content_width,
                "show_secure_payment_badge": show_secure_payment_badge,
                "show_powered_by": show_powered_by,
                "custom_footer_text": custom_footer_text,
            }.items()
            if value is not None
        }

        if not attributes:
            return cls._get_customization(
                customization_id,
                organization_id=organization_id,
                context_id=context_id,
            )

        return cls.update_customization(
            customization_id,
            organization_id=organization_id,
            context_id=context_id,
            **attributes,
        )

    @classmethod
    @transaction.atomic
    def set_custom_css_variables(
        cls,
        customization_id,
        css_variables,
        organization_id=None,
        context_id=None,
    ):
        if not isinstance(css_variables, dict):
            raise ValidationError(
                {
                    "custom_css_variables": (
                        "Custom CSS variables must be a dictionary."
                    )
                }
            )

        return cls.update_customization(
            customization_id,
            organization_id=organization_id,
            context_id=context_id,
            custom_css_variables=css_variables,
        )

    @classmethod
    @transaction.atomic
    def set_metadata(
        cls,
        customization_id,
        metadata,
        organization_id=None,
        context_id=None,
    ):
        if not isinstance(metadata, dict):
            raise ValidationError(
                {"metadata": "Metadata must be a dictionary."}
            )

        return cls.update_customization(
            customization_id,
            organization_id=organization_id,
            context_id=context_id,
            metadata=metadata,
        )

    @classmethod
    @transaction.atomic
    def update_metadata(
        cls,
        customization_id,
        metadata,
        organization_id=None,
        context_id=None,
    ):
        if not isinstance(metadata, dict):
            raise ValidationError(
                {"metadata": "Metadata updates must be a dictionary."}
            )

        customization = cls._get_customization(
            customization_id,
            organization_id=organization_id,
            context_id=context_id,
        )

        updated_metadata = dict(customization.metadata or {})
        updated_metadata.update(metadata)

        customization.metadata = updated_metadata
        return cls._save_customization(
            customization,
            update_fields=["metadata", "updated_at"],
        )

    @classmethod
    @transaction.atomic
    def delete_customization(
        cls,
        customization_id,
        organization_id=None,
        context_id=None,
    ):
        customization = cls._get_customization(
            customization_id,
            organization_id=organization_id,
            context_id=context_id,
        )

        customization.delete()
        return True

    @classmethod
    @transaction.atomic
    def delete_for_checkout(
        cls,
        checkout_id,
        organization_id=None,
        context_id=None,
    ):
        customization = cls.selector.get_by_checkout(
            checkout_id=checkout_id,
            organization_id=organization_id,
            context_id=context_id,
        )

        if customization is None:
            return False

        customization.delete()
        return True

    @classmethod
    def is_available(
        cls,
        customization_id,
        organization_id=None,
        context_id=None,
    ):
        customization = cls._get_customization(
            customization_id,
            organization_id=organization_id,
            context_id=context_id,
        )
        return customization.is_available()

    @classmethod
    def get_customization_settings(
        cls,
        customization_id,
        organization_id=None,
        context_id=None,
    ):
        customization = cls._get_customization(
            customization_id,
            organization_id=organization_id,
            context_id=context_id,
        )
        return customization.get_customization_settings()

    @classmethod
    def get_branding_settings(
        cls,
        customization_id,
        organization_id=None,
        context_id=None,
    ):
        customization = cls._get_customization(
            customization_id,
            organization_id=organization_id,
            context_id=context_id,
        )
        return customization.get_branding_settings()

    @classmethod
    def get_color_palette(
        cls,
        customization_id,
        organization_id=None,
        context_id=None,
    ):
        customization = cls._get_customization(
            customization_id,
            organization_id=organization_id,
            context_id=context_id,
        )
        return customization.get_color_palette()

    @classmethod
    def get_typography_settings(
        cls,
        customization_id,
        organization_id=None,
        context_id=None,
    ):
        customization = cls._get_customization(
            customization_id,
            organization_id=organization_id,
            context_id=context_id,
        )
        return customization.get_typography_settings()

    @classmethod
    def get_presentation_settings(
        cls,
        customization_id,
        organization_id=None,
        context_id=None,
    ):
        customization = cls._get_customization(
            customization_id,
            organization_id=organization_id,
            context_id=context_id,
        )
        return customization.get_presentation_settings()

    @classmethod
    def count_by_theme_mode(
        cls,
        organization_id=None,
        context_id=None,
    ):
        return cls.selector.count_by_theme_mode(
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def count_by_font_family(
        cls,
        organization_id=None,
        context_id=None,
    ):
        return cls.selector.count_by_font_family(
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def count_by_button_style(
        cls,
        organization_id=None,
        context_id=None,
    ):
        return cls.selector.count_by_button_style(
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def count_by_logo_position(
        cls,
        organization_id=None,
        context_id=None,
    ):
        return cls.selector.count_by_logo_position(
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def count_by_content_width(
        cls,
        organization_id=None,
        context_id=None,
    ):
        return cls.selector.count_by_content_width(
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_distinct_theme_modes(
        cls,
        organization_id=None,
        context_id=None,
    ):
        return cls.selector.get_distinct_theme_modes(
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_distinct_font_families(
        cls,
        organization_id=None,
        context_id=None,
    ):
        return cls.selector.get_distinct_font_families(
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_distinct_button_styles(
        cls,
        organization_id=None,
        context_id=None,
    ):
        return cls.selector.get_distinct_button_styles(
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_queryset_for_export(
        cls,
        organization_id,
        context_id=None,
        created_after=None,
        created_before=None,
        theme_modes=None,
        include_disabled=True,
    ):
        cls._validate_required(organization_id, "organization_id")

        return cls.selector.get_queryset_for_export(
            organization_id=organization_id,
            context_id=context_id,
            created_after=created_after,
            created_before=created_before,
            theme_modes=theme_modes,
            include_disabled=include_disabled,
        )

    @classmethod
    def get_activity_summary(
        cls,
        organization_id,
        context_id=None,
        created_after=None,
        created_before=None,
    ):
        cls._validate_required(organization_id, "organization_id")

        return cls.selector.get_activity_summary(
            organization_id=organization_id,
            context_id=context_id,
            created_after=created_after,
            created_before=created_before,
        )

    @classmethod
    def get_queryset_for_enabled_review(
        cls,
        organization_id,
        context_id=None,
    ):
        cls._validate_required(organization_id, "organization_id")

        return cls.selector.get_queryset_for_enabled_review(
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_queryset_for_custom_theme_review(
        cls,
        organization_id,
        context_id=None,
    ):
        cls._validate_required(organization_id, "organization_id")

        return cls.selector.get_queryset_for_custom_theme_review(
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_queryset_for_branding_review(
        cls,
        organization_id,
        context_id=None,
    ):
        cls._validate_required(organization_id, "organization_id")

        return cls.selector.get_queryset_for_branding_review(
            organization_id=organization_id,
            context_id=context_id,
        )