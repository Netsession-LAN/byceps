Cloudflare Turnstile
====================

Public forms attract bots: they try out passwords, register accounts in
bulk and trigger password reset emails. BYCEPS can protect its public
forms with `Cloudflare Turnstile`_, a CAPTCHA alternative that usually
confirms a visitor without making them solve a puzzle.

The protection is optional and turned off by default.

.. _Cloudflare Turnstile: https://developers.cloudflare.com/turnstile/

.. figure:: turnstile_login.png
   :alt: The login form of a site with the Turnstile widget above the
         submit button
   :width: 600px

   The login form of a site with the Turnstile widget. The red note
   appears only because this screenshot uses one of Cloudflare's test
   keys.


Protected Forms
---------------

If the protection is enabled, the Turnstile widget is shown on these
forms, and the token it produces is verified with Cloudflare when the
form is submitted:

.. list-table::
   :header-rows: 1
   :widths: 40 20 40

   * - Form
     - Application
     - Turnstile action
   * - Log in
     - site
     - ``login``
   * - Create user account
     - site
     - ``user_create``
   * - Request a password reset
     - site and admin
     - ``password_reset_request``
   * - Set a new password (via the link from the password reset email)
     - site and admin
     - ``password_reset``
   * - Request the email address confirmation email again
     - site
     - ``email_confirmation_request``

The action is a name that the widget is rendered with and that
Cloudflare returns on verification. BYCEPS rejects a token that was
issued for a different action, so a token obtained on one form cannot
be used on another one. The actions also show up in the analytics of
the Turnstile widget in the Cloudflare dashboard.

Not protected are the login form of the admin application and forms
that require a logged-in user (for example changing the password in the
user settings).


Setup
-----

#. In the Cloudflare dashboard, add a Turnstile widget for the
   hostnames of your sites (and of the admin application, as its
   password reset forms are protected, too). Cloudflare shows a *site
   key* and a *secret key* for the widget.

#. Add the section to the :doc:`configuration file
   </configuration_file/index>`:

   .. code-block:: toml

       [cloudflare_turnstile]
       enabled = true
       sitekey = "your-site-key"
       secret_key = "your-secret-key"

   See :confval:`cloudflare_turnstile.enabled`,
   :confval:`cloudflare_turnstile.sitekey` and
   :confval:`cloudflare_turnstile.secret_key`.

#. Restart the BYCEPS applications.

To turn the protection off again, set ``enabled = false`` or remove the
section, then restart.

.. tip:: For a local installation, Cloudflare offers `test keys`_ that
   work on any hostname, for example a pair that always passes.

.. _test keys: https://developers.cloudflare.com/turnstile/troubleshooting/testing/


What Visitors See
-----------------

The widget appears above the submit button. In most cases it confirms
the visitor on its own within a moment.

If the verification fails:

- On the login form, the usual "login failed" notice is shown. The
  widget is reset, so the next attempt gets a fresh token (a token is
  valid only once).

- On the other forms, the form is shown again with the message
  "Turnstile verification failed. Please try again."


Behavior and Limits
-------------------

Outages do not lock users out
    If Cloudflare cannot be reached when a token is to be verified
    (network error, timeout after three seconds, or an unusable
    response), the submission is let through and the warning
    ``turnstile_cloudflare_unreachable_letting_through`` is logged.
    Cloudflare is asked even if a form arrives without a token, so
    leaving out the token does not get a bot past the check while
    Cloudflare is available.

A missing secret key rejects everything
    If the protection is enabled but :confval:`cloudflare_turnstile.secret_key`
    is empty, all submissions of the protected forms are rejected and
    the warning ``turnstile_secret_key_missing`` is logged.

Data sent to Cloudflare
    The widget is loaded by the visitor's browser from
    ``challenges.cloudflare.com``. On verification, BYCEPS sends the
    token and the visitor's IP address to Cloudflare. Mention this in
    your privacy policy. If you use a Content Security Policy, it has
    to allow scripts and frames from ``challenges.cloudflare.com``.

Sites with their own form templates
    A site that overrides the template of one of the protected forms
    has to render the widget itself, otherwise all submissions of that
    form are rejected:

    .. code-block:: html+jinja

        {% from 'macros/turnstile.html' import render_turnstile %}

        <form method="post">
          <!-- the fields of the form -->
          {{ render_turnstile('login') }}
          <button type="submit">Log in</button>
        </form>

    Pass the action of the form from the table above. The macro renders
    nothing while the protection is disabled, so the template works in
    both cases. It accepts an optional second argument, ``theme``
    (default: ``'auto'``), which is passed on to the widget.
