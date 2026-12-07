Avatar Upload Errors
====================

Users upload their avatar image in their settings on a site. Not every
file they pick is usable: some have a type that is not supported,
others are damaged or were only renamed to look like an image.

In these cases the user is sent back to the upload form with a message
that says what is wrong and which types are allowed, instead of ending
up on a bare error page.

.. figure:: avatar_upload_errors.png
   :alt: The avatar upload form with the message "The image could not
         be read. Please save it as one of these types and try again:
         JPEG, PNG, WEBP"
   :width: 600px

   The upload form after a file that could not be read as an image


Messages
--------

.. list-table::
   :header-rows: 1
   :widths: 50 50

   * - Message
     - Cause
   * - This file type is not supported. Allowed types: JPEG, PNG, WEBP
     - The file is not one of the allowed image types (for example a
       GIF or a PDF).
   * - The image could not be read. Please save it as one of these
       types and try again: JPEG, PNG, WEBP
     - The file looks like an allowed type at first, but its content
       cannot be read as an image: it is incomplete or damaged, or its
       dimensions are implausibly large.

The list of types in the messages is taken from the types the avatar
upload allows, so it stays correct if those change.

After either message, the user is on the upload form again and can
pick another file right away.

There is nothing to configure.
