# SPDX-FileCopyrightText: Copyright 2018-2026 Arm Limited
# SPDX-FileCopyrightText: Copyright 2026 GlobalPlatform, Inc. and contributors
# SPDX-License-Identifier: Apache-2.0

# This is a common set of configuration options for using Sphinx to build
# PSA API specifications.
#
# This script is included and executed as part of conf.py, it is not a
# standalone python module or script.
#
# conf.py must have set up either:
# * a dictionary doc_info, with project specific information and
#   configuration; or
# * a path psa_api_config_path to a TOML file containing the doc_info values.
# * a string path psa_api_tool_path that defines the the path containing this
#   file, either relative to conf.py, or absolute.
#

import sys, os, re
from datetime import date
import importlib

def load_doc_info(path):
    try:
        import tomllib
    except ModuleNotFoundError as error:
        raise RuntimeError(
            'TOML document configuration requires Python 3.11 or later.') from error
    try:
        with open(path, 'rb') as config_file:
            return tomllib.load(config_file)
    except FileNotFoundError as error:
        raise RuntimeError(
            'Document configuration TOML file "{}" was not found.'.format(path)) from error
    except OSError as error:
        raise RuntimeError(
            'Cannot read document configuration TOML file "{}": {}.'.format(path, error)) from error
    except tomllib.TOMLDecodeError as error:
        raise RuntimeError(
            'Invalid TOML in document configuration file "{}": {}.'.format(path, error)) from error

if 'doc_info' not in globals():
    try:
        doc_info = load_doc_info(psa_api_config_path)
    except NameError as error:
        raise RuntimeError(
            'conf.py must define doc_info or psa_api_config_path.') from error

# If extensions (or modules to document with autodoc) are in another directory,
# add these directories to sys.path here. If the directory is relative to the
# documentation root, use os.path.abspath to make it absolute, like shown here.
sys.path.insert(0, os.path.abspath(psa_api_tool_path))

# When used within the extension, psa_api_tool_path must be a relative path
psa_api_tool_path = os.path.relpath(psa_api_tool_path)

# Templates and licenses are normally stored with the tool, but can be supplied
# from a separate resource directory for branded document builds.
resource_path_override = os.environ.get('PSA_API_RESOURCE_PATH')
psa_api_resource_path = os.path.relpath(resource_path_override or psa_api_tool_path)
if resource_path_override and not os.path.isdir(psa_api_resource_path):
    raise RuntimeError(
        'PSA_API_RESOURCE_PATH "{}" is not a directory.'.format(resource_path_override))

# Validate the selected document template, or use the default one
def template_path(template):
    return os.path.join(psa_api_resource_path, 'templates', template)

default_template = 'psa-api-2026'

template = doc_info.get('template', default_template)
template_variant = os.environ.get('PSA_API_TEMPLATE_VARIANT', '').strip()
if template_variant and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]*', template_variant) is None:
    raise RuntimeError(
        'PSA_API_TEMPLATE_VARIANT must be a template name prefix containing only '
        'letters, numbers, dots, underscores, and hyphens.')
if template_variant:
    template = '{}-{}'.format(template_variant, template)

psa_api_template_path = template_path(template)
if not os.path.isdir(psa_api_template_path):
    if resource_path_override or template_variant:
        raise RuntimeError(
            'Document template "{}" was not found under resource path "{}".'.format(
                template, psa_api_resource_path))
    print ('WARNING: Document template "{}" not found, falling back to "{}"'.format(template, default_template))
    psa_api_template_path = template_path(default_template)

# Process any template-specific configuration
# This must provide some required config, such as font info for html/latex
# This can also override, or fill in the doc_info dictionary

template_info = {}

template_conf_file = os.path.join(psa_api_template_path,'template-conf.py')
if os.path.exists(template_conf_file):
    exec(compile(open(template_conf_file, encoding='utf-8').read(), 'template-conf.py', 'exec'))

# -- helper functions

def subst_rst(item):
    if type(item) is str:
        return re.sub(r'(<<.+>>)',r'\ :issue:`\1`\ ',item)
    else:
        return item

def subst_latex(item):
    if type(item) is str:
        item = item.replace('_',r'\_')
        item = re.sub(r'(<<.+>>)',r'\\DUrole{issue}{\1}',item)
        return re.sub(r':(.+):`(.+)`',r'\\DUrole{\1}{\2}',item)
    else:
        return item

quality_map = {
    'DEV': 'Development',
    'ALP': 'Alpha',
    'BET': 'Beta',
    'REL': 'Final',
    }

def check_quality(quality):
    if not quality:
        return 'REL'    # Default to Final
    if quality.upper() in quality_map:
        return quality.upper()
    for q in quality_map.items():
        if q[1] == quality:
            return q[0]
    print("error: Invalid doc_info.quality value")
    return '<<Quality>>'

def full_quality(quality):
    return quality_map.get(quality, '<<Quality>>')

status_map = {
    'DFT': 'Draft',
    'CRV': 'Committee Review',
    'CPR': 'Post Committee Review',
    'MRV': 'Member Review',
    'MPR': 'Post Member Review',
    'MRC': 'Member Release Candidate',
    'MEM': 'Member Release',
    'PRV': 'Public Review',
    'PPR': 'Post Public Review',
    'PRC': 'Public Release Candidate',
    'PUB': 'Public Release',
    }

def check_status(status):
    if not status:
        return None
    if status.upper() in status_map:
        return status.upper()
    for s in status_map.items():
        if s[1] == status:
            return s[0]
    print("error: Invalid doc_info.status value")
    return '<<Status>>'

def full_status(status):
    return status_map.get(status, '<<Status>>')

def make_release(v, q, i, draft):
    release = f'{v}'
    release_full = release
    if q != 'REL':
        release += f'-{q.lower()}'
        release_full += f' {full_quality(q)}'
    issue = ''
    if i > 0 or draft:
        issue = f'{i}'
        if draft:
            issue += f'.{draft}'
    if issue:
        release += f'.{issue}'
        if q == 'REL':
            release_full += f'.{issue}'
        else:
            release_full += f' revision {issue}'
    return (release, release_full, issue)

def split_version(version):
    s = [int(x) for x in version.split('.')]
    if len(s) == 1:
        s.append(0)
    return s[0], s[1]

def api_version_parts(version):
    if not isinstance(version, str) or not re.fullmatch(r'[0-9]+\.[0-9]+', version):
        raise ValueError(
            'Invalid doc_info.api_version value {!r}; expected an API version in X.Y format.'
            .format(version))
    return tuple(int(x) for x in version.split('.'))

# -- Build PSA API specification configuration -----------------------------------

now = date.today()

# Extract and build the Sphinx configuration variables and document data
title = doc_info['title'].split('\n')
fulltitle = ' '.join(title)
rsttitle = ' |br| '.join(title)
htmltitle = '<br />'.join(title)
latextitle = '\\par '.join(title)
title = title[-1]

project = doc_info.get('project', fulltitle)
author = doc_info.get('author', 'Unattributed')
# The document version describes the published document lifecycle. The API
# version can differ for drafts that describe a future API release.
version = doc_info['version']
api_version_configured = 'api_version' in doc_info
owner = doc_info.get('owner')
copyright_date = doc_info.get('copyright_date', now.strftime('%Y'))
doc_id = doc_info.get('doc_id', '<<Document ID>>')
quality = check_quality(doc_info.get('quality'))
quality_full = full_quality(quality)
issue_no = doc_info.get('issue_no', '<<Issue Number>>')
status = check_status(doc_info.get('status'))
draft = doc_info.get('draft')
# Handle old-style draft/rc scheme
release_candidate = None if draft else doc_info.get('release_candidate')
if status:
    if type(draft) is bool:
        print("error: Mixing old-style doc_info.draft with doc_info.status")
        draft = '<<draft>>' if draft else 0
    if release_candidate is not None:
        print("error: Mixing old-style doc_info.release_candidate with doc_info.status. Ignoring rc")
        draft = '<<rc{}>>'.format(release_candidate)
else:
    # no new-style status has been set, determine from draft/rc
    if release_candidate:
        status = 'PRC'
        draft = release_candidate
    elif type(draft) is int:
        # Mixing new-style draft sequencing with no status!
        print("error: Document status value required")
        status = '<<Status>>'
    elif draft:
        status = 'DFT'
        draft = 1
    else:
        status = 'PUB'
        draft = 0
# Enforce draft revision provided when required by status
if status in ('MEM','PUB'):
    if type(draft) is int and draft > 0:
        print("error: Release status must not have draft revision number")
        draft = '<<{}>>'.format(draft)
else:
    if not draft:
        print("error: Non-release status must have draft revision number")
        draft = '<<draft>>'

status_full = full_status(status)

status_watermark = {
    'DFT': 'DRAFT',
    'CRV': 'Review',
    'CPR': 'Review',
    'MRV': 'Review',
    'MPR': 'Review',
    'MRC': 'Candidate',
    'PRV': 'Review',
    'PPR': 'Review',
    'PRC': 'Candidate',
}
quality_watermark = {
    'DEV': 'Development',
    'ALP': 'ALPHA',
    'BET': 'BETA'
}
watermark = doc_info.get('watermark',
                         status_watermark.get(status,
                                              quality_watermark.get(quality)))

feedback = doc_info.get('feedback')
nowdate = now.strftime('%B %Y' if status == 'MEM' or status == 'PUB' else '%d/%m/%Y')
docdate = nowdate if status == 'DFT' else doc_info.get('date', nowdate)

c_index = doc_info.get('identifier_index', True)
page_break = doc_info.get('page_break', template_info.get('page_break','appendix'))

document_majorversion, document_minorversion = split_version(version)
document_api_version = '{}.{}'.format(document_majorversion, document_minorversion)
if api_version_configured:
    majorversion, minorversion = api_version_parts(doc_info['api_version'])
    api_version = '{}.{}'.format(majorversion, minorversion)
else:
    majorversion, minorversion = document_majorversion, document_minorversion
    api_version = document_api_version

if status in ('MEM', 'PUB'):
    if api_version != document_api_version:
        raise ValueError(
            'Invalid doc_info.api_version value {}: a published document at version {} '
            'must describe API version {}.'.format(
                api_version, version, document_api_version))
elif api_version_configured:
    next_minor = (document_majorversion, document_minorversion + 1)
    next_major = (document_majorversion + 1, 0)
    if (majorversion, minorversion) not in (
            (document_majorversion, document_minorversion), next_minor, next_major):
        raise ValueError(
            'Invalid doc_info.api_version value {} for document version {}: a '
            'non-published document must describe the current API version {}, '
            'the next minor version {}.{}, or the next major version {}.0.'.format(
                api_version, version, document_api_version,
                *next_minor, next_major[0]))

extension = doc_info.get('extension_doc', None)
if extension:
    if extension == True:
        # Support previous syntax for this config item
        extension = 'Extension'
    version = '{} {}'.format(version, extension)

# The full version, including alpha/beta/rc tags.
release, release_full, issue = make_release(version, quality, issue_no, draft)

# Document filename
build_file = template_info.get('make_filename')
docname = build_file(doc_info, doc_id, fulltitle, release, status_full) if build_file else None
if not docname:
    docname = project.lower()
docname = docname.replace(' ','_')

# Build filename
filename = doc_info.get('filename', docname)

# Copyright notice, default to author
copyright_text = doc_info.get('copyright', author)
copyright = ' {} {}'.format(copyright_date, copyright_text)

# Create tags based on the content inclusion configuration

include_content = set(doc_info.get('include_content',[]))

if status == 'DFT':
    include_content.update(['rationale', 'todo', 'banner', 'comment'])
elif status in ('CRV','CPR','MRV','MPR','PRV','PPR'):
    include_content.update(['rationale', 'banner'])
elif status in ('MRC','PRC'):
    include_content.update(['banner'])

for option in include_content:
    tags.add('include_{}'.format(option))

# Substitutions for use in source and latex documents

doc_terms = {
    'docid': doc_id,                        # FPG
    'docfulltitle': fulltitle,              #  PG
    'docrsttitle': rsttitle,                #  P
    'dochtmltitle': htmltitle,              #  PG
    'doclatextitle': latextitle,            #  P
    'doctitle': title,                      # FPG
    'API': title,                           #AF
    'APIversion': api_version,              #A  P
    'docversion': version,                  # legacy usage
    'majorversion' : '``{}``'.format(majorversion), # F
    'minorversion' : '``{}``'.format(minorversion), # F
    'hexversion' : '``0x{:02X}{:02X}``'.format(majorversion, minorversion), # F
    'docquality': quality_full,             #  P
    'docissue': issue or str(issue_no),     #  P
    'docstatus': status_full,               #   G
    'docauthor': author,                    #  PG
    'docdate': docdate,                     #  P
    'docrelease': release,                  #   G
    'docreleasefull': release_full,         # FP
    'doccopyright': copyright,              #  PG
    'docowner': owner,                      #  P
    'docconfidentiality': 'Non-confidential',
    'docfeedback': feedback,                #  PG
    'docwatermark': watermark,              #  PG
    'docchapterbreak': ('1' if page_break == 'chapter' else ''),   #  PG
    'docappendixbreak': ('1' if page_break == 'appendix' else ''), #  PG
}
# Filter out any missing or empty items
doc_terms = dict((k,v) for k,v in doc_terms.items() if v is not None and v != '')
# Add any extra terms from the template
for fd in template_info.get('terms', {}).items():
    doc_terms[fd[0]] = fd[1].format(**doc_terms)
# Add any formatted terms from the template
for fd in template_info.get('formatted_terms', {}).items():
    tag = fd[0]
    data = fd[1]
    doc_terms[tag] = f':{tag}:`{data}`'.format(**doc_terms)

logo_file = template_info['logo_file']

# -- psa-api-tool extension configuration --

primary_domain = 'psa_c'

psa_api_license = doc_info.get('license', 'missing')

psa_api_api_version = api_version

psa_api_c_header = doc_info.get('header', filename)

psa_api_retval_order = doc_info.get('error_order',[])

psa_api_header_doxygen = doc_info.get('header_doxygen', 0)

psa_api_front_sections = template_info.get('front_sections',[])

# -- General configuration --

#needs_sphinx = '1.0'

# Sphinx extension module names
extensions = [
    'sphinx.ext.todo',
    'sphinx.ext.graphviz',
    'psa-api-tool'
]

try:
    if importlib.util.find_spec('sphinxext.opengraph') is not None:
        # Configuration for opengraph metadata
        ogp_site_url = '{{ site.url }}/'
        ogp_site_name = '{} {}'.format(fulltitle, version)
        extensions.append('sphinxext.opengraph')
except ModuleNotFoundError:
    pass

# Add any paths that contain templates here, relative to this directory.
templates_path = [os.path.join(psa_api_template_path,'sphinx-templates')]

source_suffix =  {'.rst': 'restructuredtext'}
#source_encoding = 'utf-8-sig'

# The master toctree document.
master_doc = 'index'

#language = None

# List of patterns, relative to source directory, that match files and
# directories to ignore
#exclude_patterns = []

# Custom roles for specifications
roles = ['sc', 'issue'] + [k for k in template_info.get('formatted_terms',{})]
# Additional common substitutions
terms = {
    'impdef': ':sc:`implementation defined`',
    }

prolog = ['.. |br| raw:: html','','   <br />']
prolog += ['.. role:: {}'.format(r) for r in roles]
prolog += ['.. |{}| replace:: {}'.format(k, v) for k,v in terms.items()]
prolog += ['.. |{}| replace:: {}'.format(k, subst_rst(v)) for k,v in doc_terms.items()]
prolog += ['.. include:: {}'.format(fn) for fn in doc_info.get('prolog_files',[])]
if watermark:
    prolog += ['.. only:: html','','  .. container:: watermark','','    |docwatermark|','']
rst_prolog = '\n'.join(prolog) + '\n\n'

# The reST default role
default_role = 'any'

# The name of the Pygments style to use.
pygments_style = 'sphinx'

# Keep warnings as "system message" paragraphs
keep_warnings = True

# Use a 'todo' in the include_content to indicate if TODOs are processed
todo_include_todos = ('todo' in include_content)
# Hide the source file name in the 'todolist'
todo_link_only = True

highlight_language = 'none'

# Number figures and tables
numfig = True
numfig_secnum_depth = template_info.get('numfig_sec_depth', 0)
numfig_format = {
    'figure': 'Figure %s',
    'table': 'Table %s',
    'code-block': 'Listing %s',
    'section': '§%s'
}

# -- Options for HTML output --

html_theme = template_info.get('html_theme', 'alabaster')
html_theme_options = {
    'fixed_sidebar': True,
}

html_title = '{} {}'.format(fulltitle, version)
#html_short_title = None
html_logo = os.path.join(psa_api_template_path,logo_file+'.svg')
html_css_files = template_info['html_css_files']
#html_favicon = None

# Path to template-specific static files
html_static_path = [os.path.join(psa_api_template_path, 'html-static')]

#html_extra_path = []
#html_last_updated_fmt = '%b %d, %Y'
#html_use_smartypants = True

# Custom sidebar templates
html_sidebars = {
   '**': ['toc.html', 'indextoc.html', 'searchbox.html'],
}

# A dictionary of values to pass into the template engine’s context
html_context = doc_terms

html_domain_indices = c_index
if not c_index:
    html_sidebars['**'].remove('indextoc.html')
html_use_index = True
html_split_index = False

html_copy_source = False

html_show_sourcelink = False
html_show_sphinx = False
html_show_copyright = True

#html_use_opensearch = ''
#html_file_suffix = None
#html_search_language = 'en'
#html_search_options = {'type': 'default'}
#html_search_scorer = 'scorer.js'

html_secnumber_suffix = ' '

# -- Options for LaTeX output --

latex_documents = [
    (master_doc, filename+'.tex', fulltitle, author, 'manual'),
]

# Appendices are indicated in PSA API specifications using the .. appendix:: toctree
latex_appendices = []

latex_additional_files = [os.path.join(psa_api_template_path, 'psa-api-tool.sty')]
if 'latex_files' in template_info:
    latex_additional_files += [os.path.join(psa_api_template_path, f) for f in template_info['latex_files']]

# Construct the latex preamble
# Define all the project info used for the title page and footer
latex_preamble = ['\\def\\{}{{{}}}'.format(k,subst_latex(v)).replace('&','\\&') for k,v in doc_terms.items()]
# Include the PSA API-specific styling and content
latex_preamble += [r'\input{psa-api-tool.sty}']
# Improve all the code blocks if sphinx version supports it
latex_preamble += [r'\useverbatimfortt']

latex_elements = {
    'papersize': 'a4paper',
    'maketitle': r'',
    'tableofcontents': r'',

    'pointsize': template_info['latex_pointsize'],
    'fontpkg': '\n'.join(template_info['latex_fonts']),
    'preamble': '\n'.join(latex_preamble),
    'figure_align': '!ht',
    'sphinxsetup': ','.join(template_info['latex_sphinxsetup']),
    'passoptionstopackages': '''
\\PassOptionsToPackage{linktocpage=true}{hyperref}
''',
    'extraclassoptions': 'openany,oneside',
    'fncychap': '',
}

latex_logo = os.path.join(psa_api_template_path, logo_file+'.pdf')

#latex_use_parts = False

#latex_show_pagerefs = False
#latex_show_urls = False

latex_domain_indices = c_index

# Set the default table format for specifications
latex_table_style = template_info['latex_table_style']

#-- Options for graphviz extension --

graphviz_output_format = 'svg'
graphviz_dot_args = template_info['graphviz_dot_args']

#-- Options for mathjax --

mathjax3_config = template_info['mathjax3_config']
