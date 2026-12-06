Configuration
=============

.. module:: pkgcore.config
    :no-index:

Configuration in pkgcore, is abstracted from the actual configuration
format; configurable sections (chunks of configuration data),
configurable objects (repositories, caches, syncers, etc) which state
what settings they require and the typing to create the thing, and readers/translators 
like portage configuration (see :class:`~pkgcore.ebuild.portage_conf.PortageConfig` ) 
which create configurable sections.

Translators aren't required- one can specify pkgcore configuration directly via its
built in ini support.  Translators define configuration snippets, and the manager
flattens the configuration sections into a finalized object, which it exposes.

The command :doc:`pconfig </man/pconfig>` can be used for introspecting this entire
subsystem, including the configurables that can be used, 
what the current pkgcore view of the configuration is, and documentation for each
configurable.


API users quick start
---------------------
:func:`~pkgcore.config.load_config` creates the manager. It reads the first
``pkgcore.conf`` it finds: the location passed in, then the user's, then the
system one. If there is none, it reads the portage configuration instead.

.. code-block:: python

    from pkgcore.config import load_config

    config = load_config()
    domain = config.get_default("domain")
    repo = config.objects.repo["gentoo"]

Objects are accessed by typename. ``config.objects.<typename>`` maps section
names to the objects of that type.
:meth:`~pkgcore.config.central.ConfigManager.get_default` returns the type's
default object which is mostly only relevant for domains.  Pkgcore domains are
effectively configuration domains to manage- this could be a remote host,
an isolated set of builds in $HOME that chains from the root domain, etc.

For any pkgcore API consumers, just start with `.get_default("domain")`.  It's
the effective equivalent to portage behavior.

Internals
---------

Sections
~~~~~~~~

A section is the configurable data that results in a usable pkgcore object.
``class`` names the callable that creates the python object, and all other
KV are the configuration data.  The following keys are special:

``class``
    The python namespaced path to instantiate.

``inherit``
    Sections to inherit settings from. Naming the section itself inherits the
    same-named section from a config source added earlier.

``inherit-only``
    The section can only be inherited from, not instantiated.  Templates, in effect.

``default``
    This is something of a deep internal- `load_config()` from above demonstrates
    how it's internally used to find the domain to use.  This can be used for things
    like overlay repos that don't state their master, instead using whatever the
    'default' master is- that said, this sort of pattern is explicitly wrong.

    If you're implementing a config translator, use this only for a domain.  For
    every other type of object, this should be ignored.

Section references
~~~~~~~~~~~~~~~~~~

Configuration is fundamentally a tree of objects, and section references are
how things are assembled.  A repository may have a configured cache it uses-
that is a section reference.

There are 2 types of references that control instantiation of the section; immediate,
vs lazy.

A ``ref:<typename>`` (single object) or ``refs:<typenames>`` (list of things sections
used) state that the named object must be instantiated prior.

Lazy instantiation states that the section must exist, be valid in definition, but
can be thunked when it's actually needed.  This is defined as ``lazy_ref:<typename>``
or ``lazy_refs:<typenames>``.

Lazy should primarily be used for things like remote access, objects that have
a heavy instantiation cost (loading many things from disk), and objects that are
rarely used like syncers.


Configurables
~~~~~~~~~~~~~

Any callable can be a section's ``class``.
:class:`~pkgcore.config.basics.ConfigType` describes what it accepts, built
from its :class:`~pkgcore.config.hint.ConfigHint` plus introspection of its
signature. Introspection makes arguments without a default required strings,
and types the others from a ``bool``, ``tuple``, ``str`` or ``int`` default.
Anything else needs a hint, which also gives the typename the objects are
available under.

Note: the mechanism for configurable definition was built for py2k, and isn't
currently annotation aware, but will move to relying on annotations by
default rather than duplicative type definitions.

.. code-block:: python

    from pkgcore.config.hint import ConfigHint

    class CacheThing:
        pkgcore_config_type = ConfigHint(
            types={"cache": "ref:cache"},
            typename="cache",
        )

        def __init__(self, location, cache, paths=()):
            ...

Here ``location`` (not hinted, thus defaulted to ``str``) and ``cache`` are required.
``cache`` is the instantiated cache section, ``paths`` has no hint, but via the
default will be evaluated as a list of strings if supplied.

This object, via its ``typename``, would be accessible via ``config.objects.cache``.

It's possible to use functions directly as a configurable via decorators:
:func:`~pkgcore.config.hint.configurable`.

.. autoclass:: pkgcore.config.hint.ConfigHint
    :no-index:

.. autofunction:: pkgcore.config.hint.configurable
    :no-index:

.. autoclass:: pkgcore.config.basics.ConfigType
    :no-index:

Collapsing and instantiation
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Internally, there are 2 steps for the reification of an object, and they're
lazily executed based on API access.

The first step is 'collapsing' the configuration down, rendering inherits,
reifying any ``ref(s):`` that the object requires, etc.  Think of it as
preparing and instantiating all parameters that would be passed to the
python callable.  This step can only enforce basic type validation, that
what it references exists and was reified, etc.  This step returns a 
:class:`~pkgcore.config.central.CollapsedConfig`.

.. autoclass:: pkgcore.config.central.CollapsedConfig
    :members: instantiate
    :no-index:

The second step is to to instantiate the object (`.instantiate()` of the collapsed config).

The callable- the python class- can do it's own final checks of what it was passed, and reject that
configuration as invalid.  For example, stating "VDB already exists at `/blah`",
when no VDB exists at `/blah`.

It's potentially worth reviewing the API shape of ConfigManager for understanding
this flow better.

.. autoclass:: pkgcore.config.central.ConfigManager
    :members: get_default, collapse_named_section, collapse_section, sections
    :no-index:


Configuration translators
~~~~~~~~~~~~~~~~~~~~~~~~~

Configuration translators is a verbose name for something that reads one
config format, and maps it into pkgcore configuration definitions.

See the following for examples:
* :mod:`pkgcore.config.cparser` reads ``pkgcore.conf``.
* :class:`~pkgcore.ebuild.portage_conf.PortageConfig` reads the portage
configuration.
* ``basics.HardCodedConfigSection`` holds Python objects as values, with inline
sections as references, and ``basics.ConfigSectionFromStringDict`` holds
strings as a ``pkgcore.conf`` would. Tests should use them to build a manager
directly:

.. code-block:: python

    from pkgcore.cache.flat_hash import database
    from pkgcore.config import basics, central

    config = central.ConfigManager([{
        "spork": basics.HardCodedConfigSection({
            "class": Spork,
            "location": "/srv/spork",
            "cache": basics.HardCodedConfigSection(
                {"class": database, "location": "/var/cache/edb/dep"}
            ),
        }),
    }])
    spork = config.objects.spork["spork"]

.. autoclass:: pkgcore.config.basics.ConfigSection
    :members: render_value
    :no-index:

.. autofunction:: pkgcore.config.cparser.config_from_file
    :no-index:

.. autoclass:: pkgcore.ebuild.portage_conf.PortageConfig
    :no-members:
    :no-index:

Errors
~~~~~~

Failures in 'instantiating' or parsing things w/in the config subsystem
will raise exceptions that inherit from :class:`~pkgcore.config.errors.ConfigurationError`.

The target configurable *can* still throw it's own exceptions which must derive from
:class:`~pkgcore.config.errors.InstantiationError`.  For example,
if a cache is stated to be writable at a directory non-writable; an `__init__` check
could detect this and fail; if it can't write to that directory, it's a misconfiguration.

All exceptions thrown must be chained to the original cause.  Please file bugs if
you encounter otherwise.

.. autoexception:: pkgcore.config.errors.ConfigurationError
    :no-index:

.. autoexception:: pkgcore.config.errors.InstantiationError
