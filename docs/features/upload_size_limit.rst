Upload Size Limit
=================

BYCEPS limits the size of incoming requests, which in practice means
the size of uploads: avatar images, images for news items and so on.
The limit can be set in the configuration file, and a user who exceeds
it is told what the limit is.

.. figure:: upload_size_limit.png
   :alt: The avatar upload form with the message "The uploaded data is
         too large. At most 3.8 MB are allowed."
   :width: 600px

   After an upload that was too large, the user is back on the form and
   sees the limit.


Configuration
-------------

The limit is set at the top level of the :doc:`configuration file
</configuration_file/index>`, in bytes:

.. code-block:: toml

    max_content_length = 10000000

See :confval:`max_content_length`. The default is ``4000000`` (four
million bytes).

The value limits the whole body of a request, not a single file. A
form that sends several files, or a file along with other fields, has
to stay below the limit in total.

Some forms have their own, lower limits on top (the avatar form, for
example, names a maximum file size and maximum image dimensions).
Those are not changed by this setting.


What Users See
--------------

If a request exceeds the limit, BYCEPS does not process it.

- Usually the user is sent back to the page they came from, which is
  the form, and sees the message "The uploaded data is too large. At
  most 3.8 MB are allowed." What they entered in the form is gone,
  because the request was not read.

- If the browser did not say which page the request came from (or
  named a page on another host), an error page titled *Upload Too
  Large* with the same message is shown instead, with status ``413``.

The message gives the limit in units of 1024 × 1024 bytes with one
decimal place, so the default of four million bytes appears as
"3.8 MB".


Reverse Proxy
-------------

A reverse proxy in front of BYCEPS usually has its own limit, and the
lower of the two applies. If the proxy rejects a request, BYCEPS never
sees it, and the user gets the error page of the proxy instead of the
message above.

nginx, for example, accepts request bodies of up to one megabyte unless
``client_max_body_size`` says otherwise. To let BYCEPS handle the
limit, set the proxy's limit higher than ``max_content_length``:

.. code-block:: nginx

    client_max_body_size 20m;
