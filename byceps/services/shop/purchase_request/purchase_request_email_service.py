"""
byceps.services.shop.purchase_request.purchase_request_email_service
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Emails to users about the decision on their purchase request

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from collections.abc import Callable
from dataclasses import dataclass

from flask_babel import force_locale, gettext
import structlog

from byceps.services.brand import brand_service
from byceps.services.email import (
    email_config_service,
    email_footer_service,
    email_service,
)
from byceps.services.email.models import Message
from byceps.services.shop.product import product_service
from byceps.services.shop.shop import shop_service
from byceps.services.site import site_service
from byceps.services.user import user_service
from byceps.util.l10n import get_default_locale

from .models import PurchaseRequest


log = structlog.get_logger()


@dataclass(frozen=True, kw_only=True)
class PurchaseRequestEmailText:
    subject: str
    body_main_part: str


def send_email_for_accepted_request(request: PurchaseRequest) -> None:
    """Tell the user that they may buy the product now."""
    _send_email(request, assemble_text_for_accepted_request)


def send_email_for_denied_request(request: PurchaseRequest) -> None:
    """Tell the user that their request has been denied."""
    _send_email(request, assemble_text_for_denied_request)


def assemble_text_for_accepted_request(
    request: PurchaseRequest, product_name: str, url: str | None
) -> PurchaseRequestEmailText:
    subject = '✅ ' + gettext(
        'Your purchase request for "%(product_name)s" has been accepted.',
        product_name=product_name,
    )

    paragraphs = [
        gettext(
            'your request to buy "%(product_name)s" has been accepted. You can buy the product now.',
            product_name=product_name,
        )
    ]
    if url:
        paragraphs.append(url)

    return PurchaseRequestEmailText(
        subject=subject, body_main_part='\n\n'.join(paragraphs)
    )


def assemble_text_for_denied_request(
    request: PurchaseRequest, product_name: str, url: str | None
) -> PurchaseRequestEmailText:
    subject = gettext(
        'Your purchase request for "%(product_name)s" has been denied.',
        product_name=product_name,
    )

    paragraphs = [
        gettext(
            'unfortunately, your request to buy "%(product_name)s" has been denied.',
            product_name=product_name,
        )
    ]
    if request.decision_note:
        paragraphs.append(request.decision_note)

    return PurchaseRequestEmailText(
        subject=subject, body_main_part='\n\n'.join(paragraphs)
    )


def get_request_url(request: PurchaseRequest) -> str | None:
    """Return the URL of the request page on the site the request was
    made on, if known.
    """
    if request.site_id is None:
        return None

    site = site_service.find_site(request.site_id)
    if site is None:
        return None

    return f'https://{site.server_name}/shop/purchase_requests/for_product/{request.product_id}'


def _send_email(
    request: PurchaseRequest,
    assemble_text: Callable[
        [PurchaseRequest, str, str | None], PurchaseRequestEmailText
    ],
) -> None:
    shop = shop_service.get_shop(request.shop_id)
    brand = brand_service.get_brand(shop.brand_id)
    user = user_service.get_user(request.user_id)
    locale = user_service.find_locale(user.id) or get_default_locale()

    footer_result = email_footer_service.get_footer(brand, locale.language)
    if footer_result.is_err():
        log.error(
            'Assembling purchase request email failed',
            error=footer_result.unwrap_err(),
        )
        return

    footer = footer_result.unwrap()

    product = product_service.get_product(request.product_id)
    url = get_request_url(request)

    with force_locale(locale):
        text = assemble_text(request, product.name, url)
        salutation = gettext(
            'Hello %(screen_name)s,', screen_name=user.screen_name
        )

    email_service.enqueue_message(
        Message(
            sender=email_config_service.get_config(brand.id).sender,
            recipients=[user_service.get_email_address(user.id)],
            subject=text.subject,
            body='\n\n'.join([salutation, text.body_main_part, footer]),
        )
    )
