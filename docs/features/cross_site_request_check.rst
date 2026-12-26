Cross-Site Request Check
========================

The forms of BYCEPS carry no CSRF token. What protects a logged-in user
against another website sending requests in their name is the session
cookie, which is set with ``SameSite=Lax``, so browsers do not send it
along with form submissions from other sites.

On top of that, the site and admin applications refuse writing requests
that come from another site. This second line of defense also holds if
the cookie attribute is not honored, for example by an outdated
browser.

The check is always active. There is nothing to configure.


How It Works
------------

Every request to a site or the admin application with the method
``POST``, ``PUT``, ``PATCH`` or ``DELETE`` is checked before it reaches
a view:

#. The source of the request is taken from the ``Origin`` header or, if
   that is missing, from the ``Referer`` header. Browsers set at least
   one of them on such requests.

#. If the hostname of the source is the hostname the request was sent
   to (the ``Host`` header), the request passes.

#. If it is a different hostname, or the source is ``null`` or cannot
   be read, the request is answered with status ``403 Forbidden``.

#. If neither header is present, the request passes. That is the case
   for requests that do not come from a browser, such as the
   server-to-server callbacks of payment providers.

Requests with other methods (``GET``, ``HEAD``, ``OPTIONS``) are not
checked. The API application is not affected: it authenticates
requests with tokens, not with cookies.

Only hostnames are compared, not schemes or ports.


Behind a Reverse Proxy
----------------------

The comparison uses the ``Host`` header as BYCEPS receives it. A
reverse proxy in front of BYCEPS therefore has to pass on the hostname
the browser used. The nginx configuration that comes with BYCEPS does
that.

If the proxy replaces the hostname (for example with the name of an
internal upstream), every form submission is refused. The log entry
described below then shows two different hostnames.


Refused Requests in the Log
---------------------------

Each refused request is logged as a warning with the event
``origin_check_refused`` and these fields:

``path``
    the path of the request

``source``
    the value of the ``Origin`` or ``Referer`` header (the first 200
    characters)

``host``
    the ``Host`` header of the request

A few of these entries are normal on a public site. Many entries with
the hostname of your own site in ``source`` point to a proxy that does
not pass on the hostname.
