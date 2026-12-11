Tickets on Order
================

By default, the tickets of a ticket product are created when the order
is paid. For events where attendees pay at the venue (for example in
cash at the check-in), tickets may be needed before that, for example
because only users with a ticket can sign up for a tournament.

For this, a ticket product can be set to issue its tickets as soon as
the order is placed. The order stays open, so it is still listed among
the open (or overdue) orders until the payment is recorded as usual.

The setting is optional and off by default. Products without it behave
as before.

.. figure:: shop_ticket_on_order.png
   :alt: The box "Tickets are issued" on the admin page of a ticket
         product
   :width: 600px

   The setting on the admin page of a ticket product


Setup
-----

#. In the admin area, open the shop's ticket product.

#. In the box *Tickets are issued*, check *Issue tickets as soon as the
   order is placed* and click *Save*.

The box shows whether tickets are issued "when the order is paid" (the
default) or "when the order is placed". The setting is available for
ticket products, not for ticket bundles. It requires the permission
``shop_product.administrate``.


Behavior
--------

- **Order placed:** The tickets are created for the orderer right away,
  just as they are otherwise created on payment. The order's payment
  state stays *open*.

- **Order paid:** Recording the payment (or an online payment) does not
  create further tickets.

- **Order canceled before payment:** The tickets issued with the order
  are revoked, and the quantity becomes available again. This is how to
  take back a ticket that was not paid for at the venue.

- **Order canceled after payment:** The tickets are revoked, as before.

.. note:: A ticket issued this way is no proof of payment. Check the
   list of open orders at the venue to collect outstanding payments.
