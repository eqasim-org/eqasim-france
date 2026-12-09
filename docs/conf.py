# Configuration file for the Sphinx documentation builder.
#
# For the full list of built-in configuration values, see the documentation:
# https://www.sphinx-doc.org/en/master/usage/configuration.html

import datetime
import os
import sys

# Local extensions, in docs/_ext/
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "_ext"))

# -- Project information -----------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#project-information

project = 'Eqasim'
copyright = f'2024-{datetime.date.today().year}, Eqasim contributors'
author = 'Eqasim contributors'

# fetch version from version file
with open("../version.txt", "r") as f:
    release = version = f.readline()

# -- General configuration ---------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#general-configuration

# reference_generator generates docs/references/ from the code at every build
extensions = ['myst_parser', 'sphinx_copybutton', 'reference_generator']

# Set to True to report the inconsistencies between the code and config_full.yml as warnings
eqasim_reference_warnings = False

myst_enable_extensions = [
    "attrs_inline",
    "colon_fence",
    "fieldlist",  # used by the generated reference pages
    "html_admonition"
]

# Generates anchors for the headings of levels 1 to 3, so that links such as
# [text](page.md#heading-slug) can target a section of a page
myst_heading_anchors = 3

source_suffix = ['.rst', '.md']

templates_path = ['_templates']
exclude_patterns = ['_build', '_ext', 'Thumbs.db', '.DS_Store']

# The master toctree document.
master_doc = "contents"

# -- Options for HTML output -------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#options-for-html-output

html_title = "Eqasim"
html_short_title = "Eqasim documentation"

html_baseurl = "https://eqasim-org.github.io/eqasim-france/"
# html_theme_options = {
#     "collapse_navigation": True,
#     "navigation_depth": 2,
#     "icon_links": [
#         {"name": "Home Page", "url": html_baseurl, "icon": "fas fa-home"},
#         {
#             "name": "GitHub",
#             "url": "https://github.com/eqasim-org/eqasim-france",
#             "icon": "fab fa-github-square",
#         },
#     ],
#     "navbar_end": ["theme-switcher", "navbar-icon-links"],
#     "secondary_sidebar_items": ["page-toc", "edit-this-page"],
#     "header_links_before_dropdown": 7,
# }

html_theme = 'sphinx_rtd_theme'
html_static_path = ['_static']
html_css_files = ['custom.css', 'hts.css']  # custom.css lets the text of the table cells wrap
# On the pages of the outputs, shows the columns and lineages of one household travel survey
html_js_files = ['hts.js']

html_show_sourcelink = False
