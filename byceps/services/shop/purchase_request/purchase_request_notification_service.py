"""
byceps.services.shop.purchase_request.purchase_request_notification_service
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Emails to organizers about new purchase requests

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from flask_babel import force_locale, format_datetime, gettext
import structlog

from byceps.services.email import email_config_service, email_service
from byceps.services.email.models import Message
from byceps.services.shop.product import product_service
from byceps.services.shop.shop import shop_service
from byceps.services.user import user_service
from byceps.util.l10n import get_default_locale

from . import purchase_approval_service
from .purchase_request_email_service import PurchaseRequestEmailText
from .models import PurchaseRequest


log = structlog.get_logger()


def send_email_for_new_request(request: PurchaseRequest) -> None:
    """Announce a new request to the notification addresses configured
    for the product, if any.
    """
    approval = purchase_approval_service.find_approval(request.product_id)
    if approval is None or not approval.notification_email_addresses:
        log.info(
            'No addresses to notify about purchase request',
            purchase_request_id=str(request.id),
        )
        return

    shop = shop_service.get_shop(request.shop_id)
    sender = email_config_service.get_config(shop.brand_id).sender
    product = product_service.get_product(request.product_id)
    user = user_service.get_user(request.user_id)

    with force_locale(get_default_locale()):
        text = assemble_text_for_new_request(
            request, product.name, user.screen_name or ''
        )

    for address in approval.notification_email_addresses:
        email_service.enqueue_message(
            Message(
                sender=sender,
                recipients=[address],
                subject=text.subject,
                body=text.body_main_part,
            )
        )


def assemble_text_for_new_request(
    request: PurchaseRequest, product_name: str, screen_name: str
) -> PurchaseRequestEmailText:
    subject = gettext(
        'New purchase request for "%(product_name)s"',
        product_name=product_name,
    )

    paragraphs = [
        gettext(
            '%(screen_name)s has requested to buy "%(product_name)s" on %(created_at)s.',
            screen_name=screen_name,
            product_name=product_name,
            created_at=format_datetime(request.created_at, 'short'),
        ),
        '\n'.join(
            [
                gettext('Name') + ': ' + request.full_name,
                gettext('Reference') + ': ' + request.reference,
                gettext('Message') + ':',
                request.message,
            ]
        ),
        gettext(
            'Please decide on the request in the admin area of the shop, under "Purchase requests".'
        ),
    ]

    return PurchaseRequestEmailText(
        subject=subject, body_main_part='\n\n'.join(paragraphs)
    )
