Connected Accounts on the User Profile
======================================

At a LAN party, people want to find each other outside of the party
website, too: to add a team mate as a friend on Steam, or to write to
an opponent on Discord. The profile page of a user on a site therefore
shows the external accounts the user has connected.

.. figure:: external_accounts_on_profile.png
   :alt: A user profile with the block "Accounts" that lists the Steam
         account of the user
   :width: 600px

   The block *Accounts* on a user profile


What Is Shown
-------------

The block *Accounts* is part of every user profile on a site, for
visitors who are logged in (see `Visibility`_).

Discord
    The name of the connected Discord account, as text. Discord offers
    no public profile address that could be linked.

Steam
    The name of the connected :doc:`Steam account <steam>`, linked to
    the account's profile page in the Steam community
    (``https://steamcommunity.com/profiles/<Steam ID>``). The link opens
    in a new tab.

Only services the user has connected an account for are listed. If
there are none, the block says "No accounts connected."

Users connect and disconnect their accounts in their settings, in the
box *Connected Accounts*. There is nothing to configure for the
profile block itself.


Visibility
----------

A connected account links the user to an identity on another
platform; a Steam ID even leads to the account's profile permanently.
The block is therefore shown to logged-in visitors only. For visitors
who are not logged in, the accounts are not even loaded, and the
profile page shows no trace of the block.

There is no separate setting to hide the block from logged-in users: a
user who does not want an account to be shown has to disconnect it.

Tell your users about this, for example in the privacy policy of the
site.
