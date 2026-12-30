"""Shared test helpers: paths, fixture loading, and the real IRIs tests assert on."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for scripts in (
    ROOT / "skills" / "linked-archi-source" / "scripts",
    ROOT / "skills" / "linked-archi-profile" / "scripts",
    ROOT / "skills" / "linked-archi-connect" / "scripts",
    ROOT / "skills" / "linked-archi-query" / "scripts",
    ROOT / "skills" / "linked-archi-validate" / "scripts",
    ROOT / "skills" / "linked-archi-analyse" / "scripts",
):
    sys.path.insert(0, str(scripts))

FIXTURES = ROOT / "fixtures"
BASE = FIXTURES / "base.trig"
AUGMENTED = FIXTURES / "augmented.trig"
FLAT = FIXTURES / "flat.ttl"
#: The final 1.3 graph layout, from a real multi-input conversion. A different shape
#: from BASE, not a newer version of it: model resources in ``graph/model``,
#: membership as ``arch:inModel``, and a semantic graph partitioned per input.
#: Both files carry the same ``schema:softwareVersion``, which is why fixtures are
#: told apart by shape - see ``tests/test_fixtures.py`` and ``fixtures/PROVENANCE.md``.
CONVERTER_13 = FIXTURES / "converter-1.3.trig"
#: Published vocabulary - the BPMN taxonomy and the classes it groups, plus the core
#: property axioms. Not converter output: the converters emit no ontology, which is why a
#: template that needs the class hierarchy has to be given it.
#:
#: Turtle, deliberately, because that is what `meta.linked.archi` serves and therefore
#: what an operator actually pairs. It was a named-graph `.trig` first, which made the
#: fixture easier than reality: the same triples returned five rows from a named graph and
#: none from the default graph a Turtle file loads into, with no error either way.
VOCABULARY = FIXTURES / "vocabulary.ttl"
SEMANTIC_SCHEMES = FIXTURES / "semantic-schemes.ttl"
#: Published SHACL: which relationship may connect which element types. No conversion
#: emits it, and `rdfs:domain`/`rdfs:range` cannot express it for the unqualified (direct
#: triple) forms - those carry neither. See ``fixtures/PROVENANCE.md``.
SHAPES = FIXTURES / "shapes.ttl"

#: Real IRIs from real converter output, present in the committed fixtures. Tests
#: assert against these rather than inventing IRIs, so a test that passes is
#: evidence about the actual graph shape.
BPMN_TASK = "https://example.org/la/bpmn/order-fulfillment/element/Task_Payment"
BPMN_LAST_TASK = "https://example.org/la/bpmn/order-fulfillment/element/Task_Ship"
BPMN_PROCESS = "https://example.org/la/bpmn/order-fulfillment/element/OrderFulfillment"
#: The BPMN *model*, not the process inside it. Membership queries anchor on the model,
#: which is what core/models and core/resolve-model return. Named `{ns}model` since
#: DD-41; the bare namespace it had before is a former name, aliased in `graph/provenance`.
BPMN_MODEL = "https://example.org/la/bpmn/order-fulfillment/model"
ARCHIMATE_ELEMENT = "https://example.org/la/model/archisurance/element/id-861"
C4_CONTAINER = "https://example.org/la/c4/commerce-platform/element/2"
#: A view that really places three elements in the augmented fixture, so a floor of 3
#: is a fact about converter output rather than a number chosen to make a test pass.
C4_VIEW = "https://example.org/la/c4/commerce-platform/view/Containers"
#: A second view of the same model, so a diff between two views is a real difference
#: rather than a comparison with an empty set. It places 2 elements, one shared with
#: C4_VIEW.
C4_CONTEXT_VIEW = "https://example.org/la/c4/commerce-platform/view/Context"
BACKSTAGE_COMPONENT = (
    "https://example.org/la/backstage/commerce-catalog/element/component/default/"
    "order-service"
)

CORE = "https://meta.linked.archi/core#"
SKOS = "http://www.w3.org/2004/02/skos/core#"
TAX_ROOT = "https://meta.linked.archi/core-tax#ArchComponent"
#: An unqualified predicate the augmented fixture really asserts, with a chain to walk.
#: ``arch:unqualifiedForm`` declares it for ``am:Flow``, which is why a direct triple
#: exists for it at all - see fixtures/PROVENANCE.md on where direct predicates come from.
ARCHIMATE_FLOWS_TO = "https://meta.linked.archi/archimate3/onto#flowsTo"
#: An element with an outgoing ``am:flowsTo`` edge in the augmented fixture.
ARCHIMATE_FLOW_SOURCE = "https://example.org/la/model/archisurance/element/id-528"
#: An asserted ``am:serves`` in the augmented fixture - "Courriel" serves "Client" - which the
#: bundled ArchiMate 3.2 ontology aligns with ``arch:dependencyOf``: the client depends on it.
ARCHIMATE_SERVING_SOURCE = "https://example.org/la/model/archisurance/element/id-1538"
ARCHIMATE_SERVED = "https://example.org/la/model/archisurance/element/id-521"


def requires_pyshacl(test: unittest.TestCase) -> None:
    """Skip when the validate owner's dependencies are absent.

    Same reasoning as pyoxigraph below: validation is one owner's concern, and a
    contributor without it should still be able to run and trust the rest of the suite.
    """
    try:
        import pyshacl  # noqa: F401
        import rdflib  # noqa: F401
    except ModuleNotFoundError:  # pragma: no cover - environment dependent
        test.skipTest("pyshacl is not installed")


def requires_pyoxigraph(test: unittest.TestCase) -> None:
    """Skip a test when the local adapter's dependency is absent.

    Skipping is right rather than failing: the endpoint adapter needs nothing beyond
    the standard library, so a contributor without pyoxigraph can still run and trust
    most of the suite.
    """
    try:
        import pyoxigraph  # noqa: F401
    except ModuleNotFoundError:  # pragma: no cover - environment dependent
        test.skipTest("pyoxigraph is not installed")


_STORES: dict[Path, object] = {}


def load_fixture(*paths: Path):
    """Open one or more fixtures through the local adapter, once per combination.

    Parsing the same 900 quads for every test class is wasted time, and the adapter is
    read-only so sharing one is safe.

    Several paths is how a dataset is paired with published vocabulary at query time:
    the converters emit no ontology, so `vocabulary.ttl` is attached beside the data
    rather than baked into it. The adapter already accepted a list; only this helper
    insisted on one file.
    """
    key = paths if len(paths) > 1 else paths[0]
    if key not in _STORES:
        from linked_archi_connect.adapters import open_adapter
        _STORES[key] = open_adapter(data=list(paths))
    return _STORES[key]


_QUALIFIED: list = []


def qualified_only() -> Path:
    """``base.trig`` as the same conversions write it with --no-emit-direct-rel-triples.

    The converter writes a direct triple and the ``rdf:reifies`` bridge naming it in one
    branch, so leaving out every bridge and the triple it names is exactly what that flag
    leaves out. Derived once per run rather than committed: it is ``base.trig`` less those
    quads. The output a converter wrote before direct triples became its default has the
    same shape, and ``linked-archi-qualified`` describes it.
    """
    if not _QUALIFIED:
        import tempfile

        from pyoxigraph import RdfFormat, Store

        reifies = "http://www.w3.org/1999/02/22-rdf-syntax-ns#reifies"
        store = Store()
        store.bulk_load(path=str(BASE), format=RdfFormat.TRIG)
        for quad in [q for q in store if str(q.predicate.value) == reifies]:
            term = quad.object
            for direct in list(store.quads_for_pattern(
                term.subject, term.predicate, term.object, quad.graph_name
            )):
                store.remove(direct)
            store.remove(quad)
        directory = tempfile.TemporaryDirectory()
        path = Path(directory.name) / "qualified.trig"
        store.dump(str(path), RdfFormat.TRIG)
        _QUALIFIED.extend([path, directory])
    return _QUALIFIED[0]


_WITH_IDENTIFIERS: list = []


def with_identifiers() -> Path:
    """``base.trig`` with source ids as the converters write them since 1.4.0.

    Since that release an id that the source gives is a ``dcterms:identifier``. It was a
    ``skos:notation`` before, as in ``base.trig``. What stays a ``skos:notation``: the id of
    a model, the path of a folder, the name that a converter composes for a Backstage
    relationship, and the number that a Structurizr workspace gives an element or a
    relationship. BPMN keeps ``bpmn:id``.

    Each C4 element also gets the name that its author gave it, as an element of a
    workspace written in the Structurizr DSL has, so it has two ids. Here that name is the
    element's label without spaces: "Order Service" is ``OrderService``.
    """
    if not _WITH_IDENTIFIERS:
        import tempfile

        from pyoxigraph import Literal, NamedNode, Quad, RdfFormat, Store

        rdf_type = NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#type")
        identifier = NamedNode("http://purl.org/dc/terms/identifier")
        store = Store()
        store.bulk_load(path=str(BASE), format=RdfFormat.TRIG)

        def is_a(quad, name: str) -> bool:
            return Quad(quad.subject, rdf_type, NamedNode(CORE + name), quad.graph_name) in store

        for quad in list(store.quads_for_pattern(None, NamedNode(SKOS + "notation"), None)):
            notation, _, graph = quad.graph_name.value.split("/la/")[1].partition("/")
            composed = {
                "backstage": is_a(quad, "QualifiedRelationship"),
                "c4": not is_a(quad, "View"),
            }.get(notation, False)
            if graph.endswith("graph/model") or composed:
                continue
            store.remove(quad)
            store.add(Quad(quad.subject, identifier, quad.object, quad.graph_name))
        for quad in list(store.quads_for_pattern(None, NamedNode(SKOS + "prefLabel"), None)):
            if "/la/c4/" in quad.graph_name.value and is_a(quad, "Element"):
                name = Literal(quad.object.value.replace(" ", ""))
                store.add(Quad(quad.subject, identifier, name, quad.graph_name))
        directory = tempfile.TemporaryDirectory()
        path = Path(directory.name) / "identifiers.trig"
        store.dump(str(path), RdfFormat.TRIG)
        _WITH_IDENTIFIERS.extend([path, directory])
    return _WITH_IDENTIFIERS[0]


def load_resolved_profile(reference: str):
    """Resolve through the profile owner, then consume only the query contract."""
    from linked_archi_profile import load_profile
    from linked_archi_query import ResolvedProfile

    return ResolvedProfile(load_profile(reference).resolved_snapshot())
