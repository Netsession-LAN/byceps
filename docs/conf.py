# Configuration file for the Sphinx documentation builder.
#
# This file only contains a selection of the most common options. For a full
# list see the documentation:
# https://www.sphinx-doc.org/en/master/usage/configuration.html

# -- Path setup --------------------------------------------------------------

# If extensions (or modules to document with autodoc) are in another directory,
# add these directories to sys.path here. If the directory is relative to the
# documentation root, use os.path.abspath to make it absolute, like shown here.
#
# import os
# import sys
# sys.path.insert(0, os.path.abspath('.'))


# -- Project information -----------------------------------------------------

project = 'BYCEPS'
copyright = '2014-2026 Jochen Kupperschmidt'
author = 'Jochen Kupperschmidt'


# -- General configuration ---------------------------------------------------

# Add any Sphinx extension module names here, as strings. They can be
# extensions coming with Sphinx (named 'sphinx.ext.*') or your custom
# ones.
extensions = [
    'sphinx.ext.autodoc',
    'sphinx.ext.autosectionlabel',
]

# Add any paths that contain templates here, relative to this directory.
templates_path = ['_templates']

# List of patterns, relative to source directory, that match files and
# directories to ignore when looking for source files.
# This pattern also affects html_static_path and html_extra_path.
exclude_patterns = ['_build']

suppress_warnings = ['autosectionlabel.*']

# -- Options for HTML output -------------------------------------------------

# The theme to use for HTML and HTML Help pages.  See the documentation for
# a list of builtin themes.
#
html_theme = 'furo'

# Add any paths that contain custom static files (such as style sheets) here,
# relative to this directory. They are copied after the builtin static files,
# so a file named "default.css" will overwrite the builtin "default.css".
html_static_path = ['_static']

html_css_files = ['fork.css']

html_theme_options = {
    'announcement': (
        'This is the documentation of the '
        '<a href="https://github.com/Netsession-LAN/byceps">Netsession fork</a>'
        ' of BYCEPS: the original BYCEPS documentation plus the '
        "fork's features. The official BYCEPS documentation is at "
        '<a href="https://byceps.readthedocs.io/">byceps.readthedocs.io</a>.'
    ),
    'dark_css_variables': {
        'color-brand-primary': '#33aa88',
        'color-brand-content': '#33aa88',
    },
    'light_css_variables': {
        'color-brand-primary': '#33aa88',
        'color-brand-content': '#33aa88',
    },
}

html_title = 'BYCEPS (Netsession fork)'

html_logo = 'logo.svg'

pygments_style = 'trac'
pygments_dark_style = 'gruvbox-dark'


# -- Fork note ---------------------------------------------------------------

# The feature branches share a "Features" section. Its note that the
# section comes from this fork is added here, so the feature branches
# carry nothing that is specific to the fork.

FORK_NOTE = """\
This section comes from the `Netsession fork`_ of BYCEPS. Everything
else in this documentation is the original `BYCEPS documentation`_,
with thanks to Jochen Kupperschmidt and the contributors of BYCEPS.
Each feature lives in a branch of its own and can be merged onto the
original on its own.

.. _Netsession fork: https://github.com/Netsession-LAN/byceps
.. _BYCEPS documentation: https://byceps.readthedocs.io/

"""

FORK_NOTE_ANCHOR = 'Guides to individual features:'


def add_fork_note(app, docname, source):
    """Put the fork note in front of the introduction of the features
    section; fail if the introduction is missing, so the note cannot
    disappear silently."""
    if docname != 'features/index':
        return

    if FORK_NOTE_ANCHOR not in source[0]:
        raise ValueError(
            f'features/index lacks "{FORK_NOTE_ANCHOR}", '
            'so the fork note cannot be added'
        )

    source[0] = source[0].replace(
        FORK_NOTE_ANCHOR, FORK_NOTE + FORK_NOTE_ANCHOR, 1
    )


def setup(app):
    app.connect('source-read', add_fork_note)
