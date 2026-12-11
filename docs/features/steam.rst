Steam Accounts
==============

Users can connect their Steam_ account to their BYCEPS user account,
just like they can connect a Discord account. They prove that the Steam
account is theirs by signing in through Steam; BYCEPS never sees their
Steam password.

A connected Steam account is stored with its Steam ID (SteamID64) and a
name. Other parts of BYCEPS can build on that, for example to show a
link to the player's Steam profile.

The integration is optional and turned off by default.

.. _Steam: https://store.steampowered.com/

.. figure:: steam_settings.png
   :alt: The "Connected Accounts" box of the user settings with a
         connected Steam account
   :width: 600px

   The connected accounts in the user settings of a site


Setup
-----

#. Add the section to the :doc:`configuration file
   </configuration_file/index>`:

   .. code-block:: toml

       [steam]
       enabled = true
       api_key = "your-steam-web-api-key"

   See :confval:`steam.enabled` and :confval:`steam.api_key`.

#. Restart the BYCEPS applications.

Signing in through Steam (OpenID 2.0) works without registering
anything at Steam. The Steam Web API key is optional and only used to
look up the public name of the account:

- With an API key, the connection is stored under the account's
  current Steam name (the "persona name").

- Without an API key, or if the name cannot be obtained, the Steam ID
  is stored as the name instead.

A Steam Web API key can be requested at
https://steamcommunity.com/dev/apikey.

.. note:: After signing in, Steam sends the user's browser back to the
   site they came from. Steam itself does not need to reach the site,
   so this also works for a site that is only available in a local
   network. The BYCEPS server, however, has to be able to reach
   ``steamcommunity.com`` (and ``api.steampowered.com`` if an API key
   is set).


Connecting an Account
---------------------

#. The user opens their settings on a site. The box *Connected
   Accounts* shows a *Steam* row with the state "not connected".

#. A click on the button next to it leads to Steam, where the user
   signs in (if they are not already) and confirms.

#. Steam sends the user back to the site. BYCEPS has Steam confirm
   that the sign-in is genuine, stores the connection and shows
   "Steam account connected successfully." The row now reads
   "connected as" followed by the name.

The button with the red cross disconnects the account again, after the
confirmation "Disconnect Steam account?".

Rules for connections:

- A user can connect one Steam account.

- A Steam account can be connected to one user only.

- The name of a connection is unique. Steam names are not, so if
  another connection already uses the same name, the Steam ID is
  stored as the name instead.

The name is stored at the time of connecting. It is not updated when
the user renames their Steam account; to update it, the user
disconnects and connects the account again.


Messages
--------

.. list-table::
   :header-rows: 1
   :widths: 45 55

   * - Message
     - Meaning
   * - Steam account connected successfully.
     - The connection has been stored.
   * - Steam account is already connected.
     - The user signed in with the Steam account they have already
       connected. Nothing changes.
   * - Another Steam account is already connected.
     - The user has a different Steam account connected. They have to
       disconnect it first.
   * - This Steam account is already connected to another user.
     - Somebody else has connected this Steam account.
   * - Sign in through Steam has been cancelled.
     - The user did not complete the sign-in at Steam.
   * - Verification by Steam currently unavailable.
     - Steam could not be reached to confirm the sign-in. Trying again
       later should work.
   * - Verification by Steam failed.
     - The data that came back does not belong to the sign-in the user
       started (for example because the page was called a second time
       or from a different browser session), or Steam did not confirm
       it.
   * - Invalid Steam ID.
     - Steam returned an identifier that is not a Steam ID.
   * - Steam account could not be connected.
     - The connection could not be stored.
   * - Connection to Steam currently unavailable.
     - The integration is disabled.


Disabling the Integration
-------------------------

If the integration is disabled (or the section is removed), no new
connections can be made. Users who have connected a Steam account
still see the row in their settings and can disconnect the account.
Existing connections are kept.


For Developers
--------------

The connection is stored as a connected external account with the
service name ``steam``, the Steam ID as ``external_id`` and the name as
``external_name``. Look it up with
``external_accounts_service.find_connected_external_account_for_user_and_service(user_id, 'steam')``.

Connecting and disconnecting emit the :doc:`signals </concepts/signals>`
``external_account_connected`` and ``external_account_disconnected``
from ``byceps.services.external_accounts.signals``, like the Discord
integration does.

The sign-in is protected against forgery: a random value kept in the
user's session ties the return from Steam to the attempt the same user
started, and BYCEPS asks Steam to confirm every sign-in before it
trusts the Steam ID.
