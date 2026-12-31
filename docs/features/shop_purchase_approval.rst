Purchase Requests
=================

A shop product can be restricted so that only users whose request has
been accepted can buy it. This is useful when places are limited and the
organizers want to choose who gets one, for example tickets for players
of a tournament with a fixed number of starting places, or invitation
sales.

The user first requests to buy the product and tells who they are. An
organizer accepts or denies the request. After the acceptance, exactly
this user buys the product through the usual order form, with the
payment methods of the storefront. Payment, order emails, cancellation
and stock work as for any other product.

The restriction is optional and set per product. Products without it are
not affected.

.. figure:: shop_purchase_approval_admin.png
   :alt: The list of purchase requests of a shop in the admin area
   :width: 600px

   Purchase requests in the admin area


Setup
-----

#. Create the product as usual and check *must be ordered separately*.
   This keeps it out of the list of products; it can only be ordered on
   its own.

#. In the admin area, open the shop and go to *Purchase requests*.
   Under *Products that require approval*, click *Require approval for a
   product* and select the product. Only products that must be ordered
   separately are offered.

#. Optionally, enter email addresses (one per line) to notify about new
   requests. Without addresses, no notification is sent.

#. Link to the request page of the product, for example from a page of
   the site: ``/shop/purchase_requests/for_product/<product ID>``. As
   the ID differs between installations, a page can link by the name of
   the product instead (names are unique per shop, regardless of case):
   ``/shop/purchase_requests/for_product_named/<product name>``, for
   example ``/shop/purchase_requests/for_product_named/Player%20ticket``.

*No approval required* in the same list lifts the restriction again.
Existing requests are kept.


Permissions
-----------

The permissions belong to the group ``shop_purchase_request``:

- ``shop_purchase_request.view`` – see the requests of all shops.
- ``shop_purchase_request.decide`` – accept, deny, reopen and delete
  requests.

The role ``shop_purchase_request_admin`` has both. Which products
require approval is set by users with ``shop_product.administrate``.

.. note:: As all BYCEPS permissions, these apply to all shops of the
   installation.


Requesting
----------

The request page requires the user to be logged in. It shows the
product, its price and a form with three required fields:

- *Name*,
- *Reference*, for example a club, a team or a person who can vouch for
  the user,
- *Message*.

After submitting, the page shows the request as open. An open request
can be withdrawn; after that, the user can request again.

New requests are accepted only while the product is available: not
archived, not sold out, and within its availability period (*available
from*/*available until*). Otherwise the page says so instead of showing
the form. An existing request stays visible, and an open one can still
be withdrawn.

Once the request has been accepted, the page offers *Buy now*, which
leads to the order form of the product. A denied request shows the note
of the organizer, if any.

Ordering the product directly (through its order URL) without an
accepted request leads to the request page instead. As a safeguard,
placing an order through any other way is refused as well.


Deciding
--------

The list of purchase requests shows, per product that requires
approval, the numbers of open and accepted requests, how many of the
accepted users have ordered, and the available quantity. If more
requests have been accepted than items are available, a note says so;
nothing is blocked, buying just fails once the product is sold out.

Below, the requests are listed, open ones first, oldest first. They can
be filtered by state and product. Per request:

- *Accept* – the user may buy the product now.
- *Deny* – asks for an optional note that is sent to the user with the
  denial.
- *Reopen* – puts an accepted or denied request back to the open ones.
  An acceptance can only be revoked as long as the user has not ordered
  the product.
- *Delete* – removes a request that has not been accepted, for example
  after the event to comply with data retention rules.


Emails
------

- A new request is sent to the notification addresses of the product,
  with name, reference and message.
- The user is notified when the request has been accepted (with a link
  to buy the product) or denied (with the note, if any).

Emails are sent with the sender and footer of the brand that the shop
belongs to, in the language of the user.
