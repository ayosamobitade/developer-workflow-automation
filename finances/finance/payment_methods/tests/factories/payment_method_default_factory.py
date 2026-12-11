import factory
from django.contrib.contenttypes.models import ContentType

from core.finance.payment_methods.models.core_payment_method.payment_method import (
    PaymentMethod,
)
from core.finance.payment_methods.models.lifecycle_and_management.payment_method_default import (
    PaymentMethodDefault,
)
from core.finance.payment_methods.models.ownership_and_access.payment_method_owner import (
    PaymentMethodOwner,
)
from core.finance.payment_methods.tests.factories.payment_method_factory import (
    PaymentMethodFactory,
)


class PaymentMethodDefaultFactory(factory.django.DjangoModelFactory):
    """
    Factory for creating valid PaymentMethodDefault instances.

    The generated generic owner is represented by the associated
    PaymentMethod instance. The ownership record is created with matching
    owner and payment method references so that the model's validation
    rules are satisfied.
    """

    class Meta:
        model = PaymentMethodDefault

    payment_method = factory.SubFactory(PaymentMethodFactory)

    owner_content_type = factory.LazyFunction(
        lambda: ContentType.objects.get_for_model(PaymentMethod)
    )

    owner_object_id = factory.LazyAttribute(
        lambda obj: str(obj.payment_method_id)
    )

    payment_method_owner = factory.LazyAttribute(
        lambda obj: PaymentMethodOwner.objects.create(
            payment_method=obj.payment_method,
            owner_content_type=obj.owner_content_type,
            owner_object_id=obj.owner_object_id,
            ownership_type=PaymentMethodOwner.OwnershipType.PERSONAL,
            status=PaymentMethodOwner.Status.ACTIVE,
            is_primary=False,
        )
    )

    is_active = True
    notes = factory.Faker("sentence")
    metadata = factory.Dict(
        {
            "source": "factory",
            "selection_reason": "default_payment_method",
        }
    )

    class Params:
        inactive = factory.Trait(
            is_active=False,
        )

        with_empty_notes = factory.Trait(
            notes="",
        )

        with_empty_metadata = factory.Trait(
            metadata=factory.LazyFunction(dict),
        )