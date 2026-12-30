"""Execute every catalogued template against the committed fixtures.

**The suite fails when a catalogued template has no case**, so the catalogue cannot drift
untested. That single rule is what keeps the template library honest, and it is the reason
`CASES` below has to be edited whenever a template is added.

Expected row counts are **floors**, not assertions about anyone's data. A template that
returns nothing against the fixtures is a fixture gap rather than a count to lower: the
suite cannot tell an empty-by-design template from a broken one.
"""

from __future__ import annotations

import unittest
import tempfile
from pathlib import Path

import support
from support import AUGMENTED, BASE, FLAT, SEMANTIC_SCHEMES, VOCABULARY, requires_pyoxigraph

from linked_archi_connect.adapters.base import AdapterError
from linked_archi_query import load_catalog, render
from linked_archi_query.render import UnsupportedTemplate
from linked_archi_query.validate import split_comments

load_profile = support.load_resolved_profile

BPMN_TASK = support.BPMN_TASK
CORE = support.CORE
SKOS = support.SKOS
BPMN = "https://meta.linked.archi/bpmn/onto#"
C4 = "https://meta.linked.archi/c4/onto#"
LEANIX = "https://meta.linked.archi/leanix/onto#"

#: template -> (parameters, minimum rows against fixtures/augmented.trig)
CASES: dict[str, tuple[dict, int]] = {
    "core/inventory": ({"LIMIT": 50}, 8),
    # Needs published vocabulary attached beside the data, which is why this
    # class loads two files. Refused under linked-archi-default, by design.
    "core/elements-by-category": ({"MODEL_IRI": support.BPMN_MODEL}, 1),
    "core/inventory-summary": ({}, 4),
    "core/models": ({}, 5),
    "core/resolve-element": ({"TERM": "order"}, 2),
    "core/resolve-concept": ({"TERM": "Arch component"}, 1),
    "core/resolve-vocabulary-concept": ({"TERM": "Capability Map Viewpoint"}, 1),
    # Same term as resolve-element on purpose: the two populations are different, and
    # "order" hits both a BPMN model and several concepts inside it.
    "core/resolve-model": ({"TERM": "order"}, 2),
    # A genuinely ambiguous term in the fixture: a Backstage System and a C4
    # SoftwareSystem both called "Commerce Platform".
    "core/define-term": ({"TERM": "Commerce Platform"}, 5),
    "core/element-detail": ({"FOCUS_IRI": BPMN_TASK}, 4),
    "core/elements-by-type": (
        {"TYPE_IRI": "https://meta.linked.archi/backstage/onto#Component"}, 1),
    "core/discover-relationship-types": ({}, 3),
    "core/discover-predicates": ({}, 10),
    "core/neighbours-qualified": ({"FOCUS_IRI": BPMN_TASK}, 2),
    "core/dependents-qualified": ({"FOCUS_IRI": BPMN_TASK}, 1),
    "core/reified-predicates": ({}, 10),
    # Current BPMN conversion carries the published sequenceFlow bridge.
    "core/neighbours-reified": ({"FOCUS_IRI": BPMN_TASK}, 2),
    "core/reifies-audit": ({}, 1),
    "core/context-names": ({"FOCUS_IRI": support.C4_CONTAINER}, 1),
    # Every named graph the conversion described. 13 bundles in the fixture, one per
    # graph it wrote, so a floor of 4 is comfortably under what the data holds while
    # still failing if the bundles stop being extracted.
    "core/graph-provenance": ({}, 4),
    # An asserted ArchiMate flow path in the converter output.
    "core/dependents-direct": (
        {"FOCUS_IRI": support.ARCHIMATE_FLOW_SOURCE,
         "PREDICATE_PATH": support.ARCHIMATE_FLOWS_TO}, 1),
    # An asserted am:serves, read through the ArchiMate 3.2 ontology attached beside the
    # data: serving is a subproperty of arch:dependencyOf, so the served depends on it.
    "core/what-depends-on-it": ({"FOCUS_IRI": support.ARCHIMATE_SERVING_SOURCE}, 1),
    "core/what-it-depends-on": ({"FOCUS_IRI": support.ARCHIMATE_SERVED}, 1),
    "core/traceability": (
        {"SOURCE_TYPE": "https://meta.linked.archi/bpmn/onto#UserTask",
         "TARGET_TYPE": "https://meta.linked.archi/bpmn/onto#ServiceTask"}, 1),
    "core/classified-by": ({"CONCEPT_IRI": support.TAX_ROOT}, 3),
    "core/lifecycle": ({}, 1),
    "core/provenance": ({"FOCUS_IRI": BPMN_TASK}, 1),
    "core/coverage-gaps": (
        {"RESOURCE_TYPE": f"{CORE}Element",
         "EXPECTED_PREDICATE": f"{CORE}conceptOwner"}, 1),
    "core/orphans": ({}, 1),
    "core/identity-audit": ({}, 2),
    "core/validation-summary": ({}, 1),
    "core/views": ({}, 2),
    "core/viewpoint-catalog": ({}, 1),
    "core/viewpoint-detail": ({"VIEWPOINT_IRI": "https://meta.linked.archi/archimate4/viewpoints#CapabilityMapViewpoint"}, 1),
    "core/view-contents": ({"VIEW_IRI": support.C4_VIEW}, 3),
    # The semantic route to the same three. arch:inView reaches four subjects on this
    # view - the three elements and one relationship drawn between two of them - so a
    # floor of 3 is also the assertion that the relationship is excluded.
    "core/view-contents-semantic": ({"VIEW_IRI": support.C4_VIEW}, 3),
    # Two C4 views of the same model: Containers places 3 elements, Context places 2,
    # and they share one. So the symmetric difference is 2 + 1.
    "core/view-diff": (
        {"VIEW_A_IRI": support.C4_VIEW, "VIEW_B_IRI": support.C4_CONTEXT_VIEW}, 3),
    # "Commerce Platform" is a Backstage System and a C4 SoftwareSystem: two candidates.
    "core/label-collisions": ({}, 2),
    "core/view-usage": ({"FOCUS_IRI": support.C4_CONTAINER}, 1),
    "core/view-usage-semantic": ({"FOCUS_IRI": support.C4_CONTAINER}, 1),
    "notation/archimate/layer-crossing": ({}, 1),
    "notation/bpmn/process-components": ({"MODEL_IRI": support.BPMN_MODEL}, 5),
    "notation/bpmn/process-flow": ({"PROCESS_IRI": support.BPMN_PROCESS}, 3),
    "notation/c4/containers": ({}, 2),
    "notation/backstage/ownership": ({}, 2),
    "notation/leanix/factsheets": ({}, 2),
}


class TestEveryTemplateIsTested(unittest.TestCase):
    def test_no_catalogued_template_lacks_a_case(self):
        # Templates; the model questions are asked in tests/test_questions.py.
        catalogued = {entry.name for entry in load_catalog() if entry.file}
        untested = catalogued - set(CASES)
        self.assertEqual(
            untested, set(),
            "add a case to CASES for: " + ", ".join(sorted(untested)),
        )

    def test_no_case_names_a_template_that_is_gone(self):
        catalogued = set(load_catalog().names)
        stale = set(CASES) - catalogued
        self.assertEqual(stale, set(), f"CASES references missing templates: {stale}")


class TestAgainstAugmentedFixture(unittest.TestCase):
    """The curated profile supports everything, so every template must run."""

    @classmethod
    def setUpClass(cls):
        try:
            import pyoxigraph  # noqa: F401
        except ModuleNotFoundError:  # pragma: no cover
            raise unittest.SkipTest("pyoxigraph is not installed")
        cls.catalog = load_catalog()
        cls.profile = load_profile("curated-store")
        cls.adapter = support.load_fixture(AUGMENTED, VOCABULARY, SEMANTIC_SCHEMES, support.FIXTURES / "questions/archimate3.2-onto.ttl")

    def test_every_template_returns_at_least_its_floor(self):
        for name, (params, minimum) in sorted(CASES.items()):
            with self.subTest(name):
                rendered = render(name, self.profile, params, catalog=self.catalog)
                envelope = self.adapter.execute(
                    rendered.query, template=name, profile_id=self.profile.name,
                    profile_version=self.profile.profile_version, limit=200,
                )
                self.assertGreaterEqual(
                    envelope.row_count, minimum,
                    f"{name}: {envelope.row_count} rows, expected at least {minimum}. "
                    "A template returning nothing is one the suite cannot tell from "
                    "broken - fix the fixture rather than the floor.",
                )

    def test_a_serving_is_a_dependency_read_the_other_way(self):
        """``am:serves`` runs from what serves to what is served; the dependency the other way.

        The ontology says which way: serving is a subproperty of ``arch:dependencyOf``, so the
        client the channel serves depends on the channel, and the channel on nothing here.
        """
        serves = "https://meta.linked.archi/archimate3/onto#serves"
        for name, focus, column, expected in (
            ("core/what-depends-on-it", support.ARCHIMATE_SERVING_SOURCE, "dependent",
             support.ARCHIMATE_SERVED),
            ("core/what-it-depends-on", support.ARCHIMATE_SERVED, "dependency",
             support.ARCHIMATE_SERVING_SOURCE),
        ):
            with self.subTest(name):
                rendered = render(name, self.profile, {"FOCUS_IRI": focus}, catalog=self.catalog)
                self.assertEqual(rendered.implementation, "template")
                envelope = self.adapter.execute(
                    rendered.query, template=name, profile_id=self.profile.name,
                    profile_version=self.profile.profile_version, limit=200,
                )
                self.assertEqual(
                    [(row["hops"], row[column], row["firstPredicate"]) for row in envelope.rows],
                    [("1", expected, serves)],
                )
        rendered = render("core/what-it-depends-on", self.profile,
                          {"FOCUS_IRI": support.ARCHIMATE_SERVING_SOURCE}, catalog=self.catalog)
        envelope = self.adapter.execute(rendered.query, profile_id=self.profile.name, limit=200)
        self.assertEqual(envelope.rows, [], "the serving channel was read as depending on its client")

    def test_qualified_traversal_finds_the_expected_neighbours(self):
        """A concrete assertion about real converter output, not just a count."""
        rendered = render("core/neighbours-qualified", self.profile,
                          {"FOCUS_IRI": BPMN_TASK}, catalog=self.catalog)
        envelope = self.adapter.execute(
            rendered.query, profile_id=self.profile.name,
            profile_version=self.profile.profile_version, limit=200,
        )
        directions = {row["direction"] for row in envelope.rows}
        self.assertEqual(directions, {"incoming", "outgoing"})
        for row in envelope.rows:
            self.assertEqual(
                row["relType"], "https://meta.linked.archi/bpmn/onto#SequenceFlow"
            )

    def test_concept_resolution_returns_a_scheme_not_an_element(self):
        rendered = render("core/resolve-concept", self.profile,
                          {"TERM": "Arch component"}, catalog=self.catalog)
        envelope = self.adapter.execute(
            rendered.query, template="core/resolve-concept", profile_id=self.profile.name,
            profile_version=self.profile.profile_version, limit=200,
        )
        self.assertEqual({row["concept"] for row in envelope.rows}, {support.TAX_ROOT})
        self.assertEqual({row["scheme"] for row in envelope.rows},
                         {"https://meta.linked.archi/core-tax"})

    def test_same_label_in_two_schemes_remains_ambiguous(self):
        from linked_archi_connect.adapters import open_adapter

        graph = """@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
<https://example.org/test/graph/semantic> {
  <https://example.org/scheme-a#Software> skos:inScheme <https://example.org/scheme-a> ;
    skos:prefLabel "Software"@en .
  <https://example.org/scheme-b#Software> skos:inScheme <https://example.org/scheme-b> ;
    skos:altLabel "Software"@en .
}
"""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "ambiguous.trig"
            path.write_text(graph, encoding="utf-8")
            adapter = open_adapter(data=[path])
            rendered = render("core/resolve-concept", self.profile,
                              {"TERM": "Software"}, catalog=self.catalog)
            envelope = adapter.execute(
                rendered.query, template="core/resolve-concept", profile_id=self.profile.name,
                profile_version=self.profile.profile_version, limit=200,
            )
        self.assertEqual([row["matched"] for row in envelope.rows], ["1 name", "2 alias"])
        self.assertEqual({row["scheme"] for row in envelope.rows},
                         {"https://example.org/scheme-a", "https://example.org/scheme-b"})

    def _traceability(self, source_type, target_type):
        rendered = render("core/traceability", self.profile,
                          {"SOURCE_TYPE": source_type, "TARGET_TYPE": target_type},
                          catalog=self.catalog)
        return self.adapter.execute(
            rendered.query, template="core/traceability", profile_id=self.profile.name,
            profile_version=self.profile.profile_version, limit=200,
        )

    def test_traceability_follows_the_second_hop_in_both_directions(self):
        """A pair joined through a shared intermediate is connected, not unconnected.

        The two-hop branch once matched source->mid->target only, while the header
        claimed both directions. In this fixture these two types have no direct
        relationship and no forward-forward path: their ONLY connection is one
        IT component that both requires and supports, so `source<-mid->target`. The
        forward-only formulation returned nothing here and that read as "no path
        exists", which is the one answer this template must never get wrong.
        """
        envelope = self._traceability(f"{LEANIX}ITComponent", f"{LEANIX}BusinessCapability")
        self.assertTrue(
            envelope.rows,
            "no path found: the second hop is not being followed in both directions",
        )
        for row in envelope.rows:
            self.assertEqual(row["hops"], "2")
            self.assertEqual(row["direction"], "mid-to-source, mid-to-target")
            self.assertTrue(
                row["relType2"], "a two-hop row must name the second hop's type"
            )

    def test_traceability_names_the_type_of_each_hop(self):
        """Two hops, two relationship types. One column described half the path."""
        envelope = self._traceability(f"{BPMN}UserTask", f"{BPMN}ServiceTask")
        two_hop = [row for row in envelope.rows if row["hops"] == "2"]
        self.assertTrue(two_hop, "the forward-forward path must still be found")
        for row in two_hop:
            self.assertEqual(row["direction"], "source-to-mid, mid-to-target")
            self.assertEqual(row["relType"], f"{BPMN}SequenceFlow")
            self.assertEqual(row["relType2"], f"{BPMN}SequenceFlow")

    def test_the_model_column_names_a_model(self):
        """`dct:isPartOf` is the folder edge. Model membership is a different edge.

        Five templates hardcoded a single `dct:isPartOf` hop for their `?model` column.
        Appendix A7 records why that cannot work uniformly: the folder chain reaches the
        model for BPMN and stops at `folder/Elements` for C4. Because the lookup is
        OPTIONAL the mismatch never raised - the column simply arrived unbound. Measured
        on this fixture before the change: 0 of 2 C4 containers, 0 of 1 BPMN user task,
        0 of 10 lifecycle rows and 2 of 5 orphans named a model.

        Through {{MEMBERSHIP}} the profile decides how membership is expressed, so this
        asserts the invariant that survives any of the three modes: whatever lands in
        the column is a model. core/coverage-gaps is excluded on purpose - its
        RESOURCE_TYPE is caller-chosen and may itself be a model, for which membership
        is meaningless and unbound is the right answer.
        """
        models = {
            row["m"] for row in self.adapter.execute(
                f"SELECT ?m WHERE {{ GRAPH ?g {{ ?m a <{CORE}Model> }} }}").rows
        }
        self.assertTrue(models, "the fixture must contain models at all")
        cases = (
            ("core/elements-by-type", {"TYPE_IRI": f"{C4}Container"}),
            ("core/elements-by-type", {"TYPE_IRI": f"{BPMN}UserTask"}),
            ("core/orphans", {}),
            ("core/views", {}),
            ("core/lifecycle", {}),
        )
        for name, params in cases:
            with self.subTest(f"{name} {sorted(params.values())}"):
                rendered = render(name, self.profile, params, catalog=self.catalog)
                envelope = self.adapter.execute(
                    rendered.query, template=name, profile_id=self.profile.name,
                    profile_version=self.profile.profile_version, limit=200,
                )
                self.assertTrue(envelope.rows, f"{name} returned nothing to check")
                for row in envelope.rows:
                    self.assertIn(
                        row["model"], models,
                        f"{name} put a non-model in the model column: {row['model']!r}",
                    )

    def test_categories_come_from_the_taxonomy_not_from_the_query(self):
        """The point of attaching vocabulary: the grouping is a published fact.

        `notation/bpmn/process-components` answers the same question from a table written
        into the template - 17 of the 49 element classes the BPMN ontology declares, under
        category names ("2 automated", "3 human") invented because the standard ones were
        not reachable. With the taxonomy in the dataset the standard names are reachable,
        so this asserts they are what comes back, and that each row carries the branch
        above it so a caller can roll up without a second query.
        """
        rendered = render("core/elements-by-category", self.profile,
                          {"MODEL_IRI": support.BPMN_MODEL}, catalog=self.catalog)
        envelope = self.adapter.execute(
            rendered.query, template="core/elements-by-category",
            profile_id=self.profile.name,
            profile_version=self.profile.profile_version, limit=200,
        )
        self.assertTrue(envelope.rows)
        labels = {row["categoryLabel"] for row in envelope.rows}
        self.assertEqual(
            labels, {"Activities", "Events"},
            "categories must be the taxonomy's own, for the types this model uses",
        )
        for row in envelope.rows:
            self.assertEqual(row["scheme"], "https://meta.linked.archi/bpmn/tax#")
            self.assertTrue(row["categoryLabel"], f"unlabelled category for {row['type']}")
            self.assertTrue(
                row["parentCategory"].endswith("FlowObjects"),
                f"the branch above the category is missing: {row['parentCategory']!r}",
            )

    def test_published_concept_resolution_keeps_schemes_separate(self):
        rendered = render("core/resolve-vocabulary-concept", self.profile,
                          {"TERM": "Capability Map Viewpoint"}, catalog=self.catalog)
        envelope = self.adapter.execute(
            rendered.query, template="core/resolve-vocabulary-concept",
            profile_id=self.profile.name, profile_version=self.profile.profile_version,
            limit=200,
        )
        self.assertEqual({row["concept"] for row in envelope.rows},
                         {"https://meta.linked.archi/archimate4/viewpoints#CapabilityMapViewpoint"})
        self.assertEqual({row["scheme"] for row in envelope.rows},
                         {"https://meta.linked.archi/archimate4/viewpoints#ViewpointCatalog"})

    def test_viewpoint_library_is_not_a_model_view(self):
        catalog = render("core/viewpoint-catalog", self.profile, {}, catalog=self.catalog)
        catalog_rows = self.adapter.execute(
            catalog.query, template="core/viewpoint-catalog", profile_id=self.profile.name,
            profile_version=self.profile.profile_version, limit=300,
        ).rows
        viewpoint = "https://meta.linked.archi/archimate4/viewpoints#CapabilityMapViewpoint"
        self.assertEqual({row["viewpoint"] for row in catalog_rows}, {viewpoint})
        self.assertEqual({row["scheme"] for row in catalog_rows},
                         {"https://meta.linked.archi/archimate4/viewpoints#ViewpointCatalog"})
        detail = render("core/viewpoint-detail", self.profile,
                        {"VIEWPOINT_IRI": viewpoint}, catalog=self.catalog)
        detail_rows = self.adapter.execute(
            detail.query, template="core/viewpoint-detail", profile_id=self.profile.name,
            profile_version=self.profile.profile_version, limit=300,
        ).rows
        self.assertIn("https://meta.linked.archi/archimate4/onto#Capability",
                      {row["value"] for row in detail_rows
                       if row["facet"] == "included type"})
        self.assertIn("https://meta.linked.archi/core#Catalog",
                      {row["value"] for row in detail_rows
                       if row["facet"] == "view type"})
        self.assertEqual(len(detail_rows), 13)

    def test_the_derived_template_names_no_notation_term(self):
        """What makes it notation-agnostic, stated as a check rather than a claim.

        The template it replaces has to name `bpmn:UserTask` and sixteen siblings, so it
        serves one notation and drifts as that ontology grows. This one names roles only:
        any vocabulary whose taxonomy declares `skos:narrower` to its classes works, which
        is the same argument the classification templates make for taxonomies.
        """
        text = load_catalog().get("core/elements-by-category").text()
        code = "".join(
            "" if is_comment else chunk for is_comment, chunk in split_comments(text)
        )
        for prefix in ("bpmn:", "c4:", "am:", "am4:", "bs:", "lmm:", "uml:"):
            self.assertNotIn(
                prefix, code,
                f"{prefix} in a core template: the vocabulary belongs in the profile",
            )

    def test_multi_valued_columns_do_not_multiply_rows(self):
        """One row per subject, for the templates whose optional columns are one-to-many.

        Each of these counted something once per value of a column rather than once per
        subject: a relationship's several types, a fact sheet's several lifecycle phases,
        an identity assertion repeated across graphs. The result reads as a population -
        how many broken bridges, how large the inventory, how well reconciled the estate -
        so inflation there is not cosmetic, it changes the finding.

        A contract guard rather than a reproduction, and the distinction is worth stating:
        the committed fixtures hold no multi-typed relationship, no multi-phase fact sheet
        and no cross-graph duplicate assertion, so these passed before the change too. The
        measurements that motivated it came from a large export (215 rows from 4 identity
        assertions). Extracting a fixture with those shapes is what would turn this into a
        real reproduction - recorded in PROPOSAL.md B5 item 7.
        """
        for name, key in (
            ("core/identity-audit", "element"),
            ("core/reifies-audit", "rel"),
            ("notation/leanix/factsheets", "factSheet"),
        ):
            with self.subTest(name):
                rendered = render(name, self.profile, {}, catalog=self.catalog)
                envelope = self.adapter.execute(
                    rendered.query, template=name, profile_id=self.profile.name,
                    profile_version=self.profile.profile_version, limit=500,
                )
                self.assertTrue(envelope.rows, f"{name} returned nothing to check")
                subjects = [row[key] for row in envelope.rows]
                self.assertEqual(
                    len(subjects), len(set(subjects)),
                    f"{name} returns more rows than {key} values, so its count reads as "
                    "more than it found",
                )

    def test_orphans_reports_each_element_once_with_its_types(self):
        """One row per element, and the types column actually populated.

        Two failure modes at once. A row per type reads as several elements - measured
        on a large export, 1,530 rows described 1,009 elements - and GROUP_CONCAT over
        IRIs without STR() is a type error that yields unbound, so the column arrives
        empty while the count still looks right.

        The fixtures hold no multi-typed orphan, so this pins the contract rather than
        reproducing the inflation; the types assertion is what would catch the
        aggregate breaking.
        """
        rendered = render("core/orphans", self.profile, {}, catalog=self.catalog)
        envelope = self.adapter.execute(
            rendered.query, template="core/orphans", profile_id=self.profile.name,
            profile_version=self.profile.profile_version, limit=200,
        )
        self.assertTrue(envelope.rows)
        elements = [row["element"] for row in envelope.rows]
        self.assertEqual(
            len(elements), len(set(elements)),
            "one row per element: a row per type reads as several elements",
        )
        self.assertTrue(
            any(row["types"] for row in envelope.rows),
            "the types column is empty on every row - GROUP_CONCAT needs STR()",
        )

    def test_orphans_ignores_a_relationship_in_another_semantic_graph(self):
        """An orphan is an element no relationship reaches, in any semantic graph.

        The absence test used to run inside the element's own graph, so under the
        partitioned 1.3 layout it asked whether a relationship sat in the same input
        file - a boundary the converter chose, not the architecture. Every element
        reported here must be unreferenced dataset-wide, or an orphan list becomes a
        list of things that are in fact used.

        This is an invariant guard rather than a reproduction: no committed fixture
        splits a relationship from its endpoints, so it also passed before the fix. It
        fails the moment one does - which is exactly when the old scoping would have
        started lying.
        """
        rendered = render("core/orphans", self.profile, {}, catalog=self.catalog)
        envelope = self.adapter.execute(
            rendered.query, template="core/orphans", profile_id=self.profile.name,
            profile_version=self.profile.profile_version, limit=200,
        )
        referenced = self.adapter.execute(f"""
            SELECT DISTINCT ?e WHERE {{ GRAPH ?g {{
              ?rel a <{CORE}QualifiedRelationship> .
              {{ ?rel <{CORE}source> ?e }} UNION {{ ?rel <{CORE}target> ?e }} }} }}""")
        endpoints = {row["e"] for row in referenced.rows}
        self.assertTrue(endpoints, "the fixture must contain relationships at all")
        wrongly_reported = sorted({row["element"] for row in envelope.rows} & endpoints)
        self.assertEqual(
            wrongly_reported, [],
            "reported as orphans while a relationship references them",
        )

    def test_coverage_gaps_sees_a_type_outside_the_semantic_graph(self):
        """The count here tells three implementations apart, which is why it is exact.

        Five models in this fixture are typed in `graph/model`; four carry `dct:source`
        in `graph/provenance` and one carries it nowhere. So a semantic-scoped query
        returns 0 and calls that perfect coverage, a query that widens the type search
        but keeps the absence test graph-local returns 5 and calls four recorded
        sources a gap, and only a dataset-wide reading of both returns the 1 real gap.
        """
        rendered = render("core/coverage-gaps", self.profile,
                          {"RESOURCE_TYPE": f"{CORE}Model",
                           "EXPECTED_PREDICATE": "http://purl.org/dc/terms/source"},
                          catalog=self.catalog)
        envelope = self.adapter.execute(
            rendered.query, template="core/coverage-gaps", profile_id=self.profile.name,
            profile_version=self.profile.profile_version, limit=200,
        )
        self.assertEqual(
            [row["element"] for row in envelope.rows],
            ["https://example.org/la/model/archisurance/model"],
            "expected exactly the one model with no dct:source anywhere",
        )

    def test_resolve_element_reports_the_graph_it_matched_in(self):
        """The promised graph column has to be the variable the scope binds.

        This projected a hand-spelled ?g while the scope binds ?g_semantic. SPARQL
        projects an unbound variable without complaint, so the template advertised
        "the graph they came from" and returned that column empty on every row.
        """
        rendered = render("core/resolve-element", self.profile,
                          {"TERM": "order"}, catalog=self.catalog)
        envelope = self.adapter.execute(
            rendered.query, template="core/resolve-element", profile_id=self.profile.name,
            profile_version=self.profile.profile_version, limit=200,
        )
        self.assertIn("g_semantic", envelope.variables)
        self.assertTrue(envelope.rows)
        for row in envelope.rows:
            self.assertTrue(
                row["g_semantic"], f"no graph reported for {row['element']}"
            )

    def test_provenance_names_the_source_and_the_converter(self):
        rendered = render("core/provenance", self.profile,
                          {"FOCUS_IRI": BPMN_TASK}, catalog=self.catalog)
        envelope = self.adapter.execute(
            rendered.query, profile_id=self.profile.name,
            profile_version=self.profile.profile_version, limit=50,
        )
        row = envelope.rows[0]
        self.assertEqual(row["source"], "order-fulfillment.bpmn")
        self.assertEqual(row["agentName"], "bpmn2linkedarchi")

    def test_models_reports_provenance_for_every_model_that_has_it(self):
        """A false negative found while writing core/resolve-model.

        Grouping the provenance fields as OPTIONALs inside one GRAPH block dropped the
        ArchiMate model's conversion timestamp, which is in its provenance graph and was
        never reported. Each field now carries its own triple pattern and its own scope.
        A row count could not have caught this: the count was right and a cell was empty.

        The row-shape assertion below used to tolerate exactly one duplicate row, for the
        model carrying two timestamps. It is now the stronger statement: one row per model,
        with the second timestamp in the same cell. An orientation template that answers
        "how many models are loaded" must not return more rows than models - measured on a
        large export, 263 rows for 55 models - and A8 records why two timestamps are
        history rather than duplication.
        """
        rendered = render("core/models", self.profile, {}, catalog=self.catalog)
        envelope = self.adapter.execute(
            rendered.query, profile_id=self.profile.name,
            profile_version=self.profile.profile_version, limit=100,
        )
        generated = {
            row["model"]: row["generated"] for row in envelope.rows if row["generated"]
        }
        self.assertIn("https://example.org/la/model/archisurance/model", generated)
        models = [row["model"] for row in envelope.rows]
        self.assertEqual(
            len(models), len(set(models)),
            "one row per model: repetition here reads as more models than exist",
        )
        self.assertIn(
            ", ", generated.get("https://example.org/la/leanix/leanix-inventory/model", ""),
            "the export and conversion timestamps belong in one cell, not two rows",
        )

    def _resolve_model(self, term):
        rendered = render("core/resolve-model", self.profile, {"TERM": term},
                          catalog=self.catalog)
        return self.adapter.execute(
            rendered.query, profile_id=self.profile.name,
            profile_version=self.profile.profile_version, limit=100,
        )

    def test_resolve_model_returns_models_not_the_concepts_inside_them(self):
        """The boundary against core/resolve-element, as a fact about the rows.

        "order" matches BPMN tasks by label and the BPMN model by title. Only the
        model may come back here, or the two templates have merged.
        """
        envelope = self._resolve_model("order")
        self.assertTrue(envelope.rows)
        for row in envelope.rows:
            self.assertEqual(row["model"], support.BPMN_MODEL, row)

    def test_resolve_model_ranks_an_exact_match_above_a_substring(self):
        exact = self._resolve_model("archisurance")
        self.assertTrue(exact.rows)
        self.assertTrue(all(row["rank"].startswith("1") for row in exact.rows), exact.rows)

        # "order" appears at the start of a title and inside a filename: prefix, never
        # exact, and the title outranks the filename.
        prefixed = self._resolve_model("order")
        self.assertEqual([row["rank"] for row in prefixed.rows],
                         ["2 prefix"] * len(prefixed.rows))
        self.assertEqual(prefixed.rows[0]["matched"], "1 title")

    def _resolve_element(self, term, limit=200):
        rendered = render("core/resolve-element", self.profile,
                          {"TERM": term, "LIMIT": limit}, catalog=self.catalog)
        return self.adapter.execute(
            rendered.query, profile_id=self.profile.name,
            profile_version=self.profile.profile_version, limit=limit,
        )

    def _graph_provenance(self, **params):
        rendered = render("core/graph-provenance", self.profile, params,
                          catalog=self.catalog)
        return self.adapter.execute(
            rendered.query, profile_id=self.profile.name,
            profile_version=self.profile.profile_version, limit=200,
        )

    def test_graph_provenance_defaults_to_every_graph(self):
        """The default has to stay the unfiltered question, or attaching provenance to
        an answer changes meaning depending on which version is installed."""
        unfiltered = self._graph_provenance()
        self.assertGreater(unfiltered.row_count, 4)
        notations = {row["graph"].split("/la/")[1].split("/")[0]
                     for row in unfiltered.rows}
        self.assertGreater(len(notations), 1, notations)

    def test_graph_provenance_narrows_to_a_notation(self):
        """"Where did this model come from" should not return every other notation too.

        Unfiltered, one downstream dataset answered it with 100 rows of which 97 were
        per-catalog-file partitions of a notation nobody asked about.
        """
        filtered = self._graph_provenance(GRAPH_MATCH="bpmn")
        self.assertTrue(filtered.rows)
        for row in filtered.rows:
            self.assertIn("bpmn", row["graph"])
        self.assertLess(filtered.row_count, self._graph_provenance().row_count)

    def test_graph_provenance_narrows_to_a_graph_role(self):
        """The same parameter reaches a role, which a notation-only filter could not."""
        filtered = self._graph_provenance(GRAPH_MATCH="graph/semantic")
        self.assertTrue(filtered.rows)
        for row in filtered.rows:
            self.assertTrue(row["graph"].endswith("graph/semantic"), row)

    def test_graph_provenance_reports_no_rows_for_a_notation_that_is_absent(self):
        """A filter matching nothing is an empty finding, not every graph."""
        self.assertEqual(self._graph_provenance(GRAPH_MATCH="no-such-notation").row_count, 0)

    def test_resolve_element_ranks_a_name_above_a_native_id(self):
        """The sibling's idiom, which this template did not have.

        It ORDERED BY the role name alone, and those names sorted alphabetically:
        altLabel, nativeId, prefLabel. Names came LAST, so a small LIMIT threw away the
        candidates a human meant and kept the ids. Measured on fixtures/base.trig before
        the fix: TERM="e" at the default LIMIT 25 returned 23 id hits, 2 alias hits and
        none of the 63 available name matches.
        """
        rows = self._resolve_element("order").rows
        self.assertTrue(rows)
        kinds = [row["matched"] for row in rows]
        self.assertIn("1 name", kinds)
        self.assertIn("3 id", kinds)
        self.assertLess(
            kinds.index("1 name"), kinds.index("3 id"),
            "a name match must outrank an id match: " + str(kinds),
        )

    def test_resolve_element_ranks_an_exact_match_first(self):
        """Exactness dominates the kind of match, as it does in core/resolve-model.

        "Order Service" is a whole label in this fixture and a fragment of several
        native ids, so the exact hit has real competition to outrank.
        """
        rows = self._resolve_element("Order Service").rows
        self.assertTrue(rows)
        self.assertEqual(rows[0]["rank"], "1 exact")
        self.assertEqual(rows[0]["matched"], "1 name")
        ranks = [row["rank"] for row in rows]
        self.assertEqual(ranks, sorted(ranks), "rank must be the primary sort key")

    def test_resolve_element_orders_by_rank_then_kind(self):
        """The full key, checked as a sort rather than by naming expected rows."""
        rows = self._resolve_element("e").rows
        self.assertTrue(rows)
        keys = [(row["rank"], row["matched"]) for row in rows]
        self.assertEqual(keys, sorted(keys))

    def test_resolve_element_no_longer_buries_names_under_a_small_limit(self):
        """The defect, as a property of the first page rather than of the whole result.

        "e" is deliberately a term that matches far more native ids than names in this
        fixture, which is exactly the shape that produced a name-free resolution.
        """
        first_page = self._resolve_element("e", limit=25).rows
        self.assertEqual(len(first_page), 25)
        self.assertIn(
            "1 name", {row["matched"] for row in first_page},
            "the first page of a resolution must contain name matches when any exist",
        )

    def test_resolve_model_surfaces_status_on_every_row(self):
        """A model whose conversion did not complete has to be visible before use."""
        for row in self._resolve_model("order").rows:
            self.assertTrue(row["status"], row)

    def test_resolve_model_does_not_multiply_rows_per_provenance_graph(self):
        """The C4 model has a provenance graph with neither title nor status.

        An all-OPTIONAL group inside GRAPH leaves ?model unbound and duplicates every
        row once per provenance graph. Measured at 3x before each projection OPTIONAL
        was given its own triple pattern, so this asserts the fix rather than a style.
        """
        rows = self._resolve_model("order").rows
        keys = [(row["matched"], row["value"]) for row in rows]
        self.assertEqual(len(keys), len(set(keys)), rows)

    def _view_diff(self, direction):
        rendered = render(
            "core/view-diff", self.profile,
            {"VIEW_A_IRI": support.C4_VIEW, "VIEW_B_IRI": support.C4_CONTEXT_VIEW,
             "DIRECTION": direction},
            catalog=self.catalog,
        )
        return self.adapter.execute(
            rendered.query, profile_id=self.profile.name,
            profile_version=self.profile.profile_version, limit=100,
        )

    def test_view_diff_is_a_difference_and_never_the_shared_elements(self):
        """Containers places 3, Context places 2, and "Customer" is on both.

        The shared element is the assertion that matters: a diff that leaks it would read
        as "this was added" for something that was always there.
        """
        symmetric = {row["element"] for row in self._view_diff("symmetric").rows}
        shared = "https://example.org/la/c4/commerce-platform/element/1"  # Customer
        self.assertNotIn(shared, symmetric)
        self.assertEqual(len(symmetric), 3)

    def test_view_diff_directions_partition_the_symmetric_difference(self):
        a_only = {row["element"] for row in self._view_diff("a-only").rows}
        b_only = {row["element"] for row in self._view_diff("b-only").rows}
        symmetric = {row["element"] for row in self._view_diff("symmetric").rows}
        self.assertEqual(a_only | b_only, symmetric)
        self.assertEqual(a_only & b_only, set())
        self.assertEqual(len(a_only), 2)
        self.assertEqual(len(b_only), 1)

    def test_view_diff_labels_each_side(self):
        for row in self._view_diff("a-only").rows:
            self.assertEqual(row["side"], "a-only")
            self.assertTrue(row["label"], row)
            self.assertTrue(row["types"], "GROUP_CONCAT over IRIs needs STR()")

    def test_label_collisions_finds_the_cross_notation_pair(self):
        rendered = render("core/label-collisions", self.profile, {}, catalog=self.catalog)
        envelope = self.adapter.execute(
            rendered.query, profile_id=self.profile.name,
            profile_version=self.profile.profile_version, limit=100,
        )
        by_label: dict[str, set[str]] = {}
        for row in envelope.rows:
            by_label.setdefault(row["normalised"], set()).add(row["model"])
        self.assertIn("commerce platform", by_label)
        self.assertEqual(len(by_label["commerce platform"]), 2, "two models, not one")
        for row in envelope.rows:
            self.assertEqual(row["models"], str(len(by_label[row["normalised"]])))
            self.assertTrue(row["type"], "the notation type is what tells the sides apart")

    def test_label_collisions_carries_its_caveat_into_the_result(self):
        """The caveat has to travel with the rows, not sit in the documentation.

        A table of label matches read as identity assertions is the exact mistake every
        other part of this package refuses to make.
        """
        rendered = render("core/label-collisions", self.profile, {}, catalog=self.catalog)
        self.assertTrue(rendered.warnings)
        first = rendered.warnings[0]
        self.assertIn("CANDIDATES", first)
        self.assertIn("not identity assertions", first)

    def test_only_a_template_that_asks_for_a_caveat_gets_one(self):
        """Opt-in: a caveat on all 35 templates would train a reader to skip the line."""
        plain = render("core/models", self.profile, {}, catalog=self.catalog)
        self.assertNotIn("CANDIDATES", " ".join(plain.warnings))

    def _define_term(self, term):
        rendered = render("core/define-term", self.profile, {"TERM": term},
                          catalog=self.catalog)
        return self.adapter.execute(
            rendered.query, profile_id=self.profile.name,
            profile_version=self.profile.profile_version, limit=100,
        )

    def test_define_term_counts_the_candidates_so_ambiguity_is_visible(self):
        """Two resources really are called "Commerce Platform" here, in two notations.

        The count has to be on the rows. An agent that cannot see the term was
        ambiguous will describe the first row as the answer.
        """
        ambiguous = self._define_term("Commerce Platform")
        self.assertTrue(ambiguous.rows)
        self.assertEqual({row["candidates"] for row in ambiguous.rows}, {"2"})
        self.assertEqual(len({row["resource"] for row in ambiguous.rows}), 2)

        unambiguous = self._define_term("Ship Order")
        self.assertEqual({row["candidates"] for row in unambiguous.rows}, {"1"})

    def test_define_term_matches_definition_text_not_only_labels(self):
        """"A shopper." is the definition of an element labelled "Customer"."""
        rows = self._define_term("shopper").rows
        self.assertTrue(rows)
        for row in rows:
            self.assertEqual(row["label"], "Customer")
            self.assertEqual(row["definition"], "A shopper.")

    def test_define_term_names_the_owning_model_and_its_source(self):
        """Membership through the profile directive, plus the model's own provenance."""
        for row in self._define_term("Ship Order").rows:
            self.assertEqual(row["model"], support.BPMN_MODEL, row)
            self.assertEqual(row["source"], "order-fulfillment.bpmn", row)

    def test_define_term_reports_the_notation_type_not_the_structural_one(self):
        for row in self._define_term("Ship Order").rows:
            self.assertEqual(row["type"], "https://meta.linked.archi/bpmn/onto#ServiceTask")
            self.assertEqual(row["relType"],
                             "https://meta.linked.archi/bpmn/onto#SequenceFlow")

    def test_define_term_gives_both_directions_one_hop_out(self):
        rows = self._define_term("Ship Order").rows
        self.assertEqual({row["direction"] for row in rows}, {"incoming", "outgoing"})
        self.assertEqual({row["relatedLabel"] for row in rows},
                         {"Process Payment", "Order Complete"})

    def test_identity_audit_resolves_labels_on_both_sides(self):
        """Both elements come from different models, so different semantic graphs."""
        rendered = render("core/identity-audit", self.profile, {}, catalog=self.catalog)
        envelope = self.adapter.execute(
            rendered.query, profile_id=self.profile.name,
            profile_version=self.profile.profile_version, limit=50,
        )
        self.assertTrue(envelope.rows)
        for row in envelope.rows:
            self.assertTrue(row["elementLabel"], row)
            self.assertTrue(row["counterpartLabel"], row)
            self.assertIn("exactMatch", row["kind"])


class TestAgainstBaseFixture(unittest.TestCase):
    """Converter output at default flags: the gated templates must be refused, not empty."""

    @classmethod
    def setUpClass(cls):
        try:
            import pyoxigraph  # noqa: F401
        except ModuleNotFoundError:  # pragma: no cover
            raise unittest.SkipTest("pyoxigraph is not installed")
        cls.catalog = load_catalog()
        cls.profile = load_profile("linked-archi-default")
        cls.adapter = support.load_fixture(BASE)

    GATED = {
        "core/identity-audit", "core/validation-summary",
        # Converter output carries instances, not the ontologies and taxonomies
        # they conform to, so there is no class hierarchy here to group by.
        "core/elements-by-category",
        "core/resolve-vocabulary-concept", "core/viewpoint-catalog", "core/viewpoint-detail",
    }

    def test_gated_templates_are_refused(self):
        for name in sorted(self.GATED):
            with self.subTest(name):
                with self.assertRaises(UnsupportedTemplate):
                    render(name, self.profile, CASES[name][0], catalog=self.catalog)

    def test_everything_else_runs(self):
        for name, (params, _) in sorted(CASES.items()):
            if name in self.GATED:
                continue
            with self.subTest(name):
                rendered = render(name, self.profile, params, catalog=self.catalog)
                self.adapter.execute(
                    rendered.query, template=name, profile_id=self.profile.name,
                    profile_version=self.profile.profile_version, limit=200,
                )

    def test_the_graph_scoping_defect_is_measurable(self):
        """The defect this package exists to remove, as a number.

        Identical patterns: unscoped matches the default graph, which converter TriG
        leaves empty. Scoped through the profile, it finds the data.
        """
        from linked_archi_query.render import render_literal

        unscoped = render_literal(
            "{{PREFIXES}}\nSELECT ?r WHERE { ?r a {{ROLE:relationship_class}} }",
            self.profile,
        )
        scoped = render_literal(
            "{{PREFIXES}}\nSELECT ?r WHERE { {{GRAPH_OPEN:semantic}} "
            "?r a {{ROLE:relationship_class}} . {{GRAPH_CLOSE}} }",
            self.profile,
        )
        empty = self.adapter.execute(unscoped.query, profile_id=self.profile.name)
        found = self.adapter.execute(scoped.query, profile_id=self.profile.name)
        self.assertEqual(empty.row_count, 0)
        self.assertGreater(found.row_count, 0)

    def test_direct_triples_are_present_in_default_output(self):
        """The behavioural fact the default profile's claim rests on."""
        from linked_archi_query.render import render_literal

        probe = render_literal(
            "{{PREFIXES}}\nASK { {{GRAPH_OPEN:semantic}} "
            "?r a {{ROLE:relationship_class}} ; {{ROLE:rel_source}} ?s ; "
            "{{ROLE:rel_target}} ?t . ?s ?direct ?t . "
            "FILTER(?direct != {{ROLE:rel_source}} && ?direct != {{ROLE:rel_target}}) "
            "{{GRAPH_CLOSE}} }",
            self.profile,
        )
        self.assertTrue(self.adapter.ask(probe.query))


class TestAgainstOutputWithoutDirectTriples(unittest.TestCase):
    """Written without the direct triples: what follows them is refused, not empty."""

    @classmethod
    def setUpClass(cls):
        try:
            import pyoxigraph  # noqa: F401
        except ModuleNotFoundError:  # pragma: no cover
            raise unittest.SkipTest("pyoxigraph is not installed")
        cls.catalog = load_catalog()
        cls.profile = load_profile("linked-archi-qualified")
        cls.adapter = support.load_fixture(support.qualified_only())

    GATED = TestAgainstBaseFixture.GATED | {
        "core/dependents-direct", "notation/archimate/layer-crossing",
        # The RDF 1.2 bridge, written with the direct triple and left out with it.
        "core/reified-predicates", "core/neighbours-reified", "core/reifies-audit",
        # Both implementations follow direct triples: the question as the template does.
        "core/what-depends-on-it", "core/what-it-depends-on",
    }

    def test_gated_templates_are_refused(self):
        for name in sorted(self.GATED):
            with self.subTest(name):
                with self.assertRaises(UnsupportedTemplate):
                    render(name, self.profile, CASES[name][0], catalog=self.catalog)

    def test_everything_else_runs(self):
        for name, (params, _) in sorted(CASES.items()):
            if name in self.GATED:
                continue
            with self.subTest(name):
                rendered = render(name, self.profile, params, catalog=self.catalog)
                self.adapter.execute(
                    rendered.query, template=name, profile_id=self.profile.name,
                    profile_version=self.profile.profile_version, limit=200,
                )

    def test_there_are_no_direct_triples(self):
        from linked_archi_query.render import render_literal

        probe = render_literal(
            "{{PREFIXES}}\nASK { {{GRAPH_OPEN:semantic}} "
            "?r a {{ROLE:relationship_class}} ; {{ROLE:rel_source}} ?s ; "
            "{{ROLE:rel_target}} ?t . ?s ?direct ?t . "
            "FILTER(?direct != {{ROLE:rel_source}} && ?direct != {{ROLE:rel_target}}) "
            "{{GRAPH_CLOSE}} }",
            self.profile,
        )
        self.assertFalse(self.adapter.ask(probe.query))


class TestAgainstFlatFixture(unittest.TestCase):
    """Flattened Turtle: the same templates, no GRAPH clause, with caveats."""

    @classmethod
    def setUpClass(cls):
        try:
            import pyoxigraph  # noqa: F401
        except ModuleNotFoundError:  # pragma: no cover
            raise unittest.SkipTest("pyoxigraph is not installed")
        cls.catalog = load_catalog()
        cls.profile = load_profile("flattened-turtle")
        cls.adapter = support.load_fixture(FLAT)

    def test_scoped_templates_run_unscoped_with_a_caveat(self):
        rendered = render("core/neighbours-qualified", self.profile,
                          {"FOCUS_IRI": BPMN_TASK}, catalog=self.catalog,
                          implementation="template")
        self.assertNotIn("GRAPH ?g", rendered.query)
        self.assertTrue(rendered.warnings)
        raw = self.adapter.execute(rendered.query)
        self.assertGreaterEqual(raw.row_count, 2)
        self.assertTrue(rendered.warnings)

    def test_no_named_graphs_present(self):
        self.assertFalse(self.adapter.named_graphs_present)


if __name__ == "__main__":
    unittest.main()


class TestViewContents(unittest.TestCase):
    """The inverse of core/view-usage, and the aggregate that silently failed once.

    A row-count floor cannot catch a column that arrives empty, and that is exactly what
    happened here: GROUP_CONCAT over IRIs is a type error, an erroring aggregate yields
    unbound rather than failing, so every row looked right with no types in it. These
    tests assert on the content, not the count.
    """

    @classmethod
    def setUpClass(cls):
        support.requires_pyoxigraph(cls)
        cls.profile = support.load_resolved_profile("curated-store")
        cls.catalog = load_catalog()
        cls.adapter = support.load_fixture(AUGMENTED)

    def _rows(self, name: str, params: dict) -> list[dict]:
        rendered = render(name, self.profile, params, catalog=self.catalog)
        return list(self.adapter.execute(rendered.query).rows or [])

    def test_it_names_the_elements_the_view_places(self):
        rows = self._rows("core/view-contents", {"VIEW_IRI": support.C4_VIEW})
        labels = {row["label"] for row in rows}
        self.assertEqual(labels, {"Customer", "Inventory Service", "Orders DB"})

    def test_every_element_reports_its_types(self):
        rows = self._rows("core/view-contents", {"VIEW_IRI": support.C4_VIEW})
        for row in rows:
            with self.subTest(row["element"]):
                self.assertTrue(
                    row["types"],
                    "types came back empty - GROUP_CONCAT needs STR() over IRIs",
                )
                self.assertIn("meta.linked.archi", row["types"])

    def test_the_notation_and_core_classes_both_appear(self):
        # Multi-typing is a fact about converter output, and collapsing it to one row
        # per element is the reason this template concatenates rather than joins.
        rows = self._rows("core/view-contents", {"VIEW_IRI": support.C4_VIEW})
        service = next(row for row in rows if row["label"] == "Inventory Service")
        self.assertIn("c4/onto#Container", service["types"])
        self.assertIn("core#Element", service["types"])

    def test_one_row_per_element_despite_several_types(self):
        rows = self._rows("core/view-contents", {"VIEW_IRI": support.C4_VIEW})
        self.assertEqual(len(rows), len({row["element"] for row in rows}))

    def test_it_is_the_exact_inverse_of_view_usage(self):
        """Each element on the view must report the view, and vice versa."""
        contents = self._rows("core/view-contents", {"VIEW_IRI": support.C4_VIEW})
        for row in contents:
            with self.subTest(row["element"]):
                usage = self._rows("core/view-usage", {"FOCUS_IRI": row["element"]})
                self.assertIn(support.C4_VIEW, {seen["view"] for seen in usage})

    def test_an_unknown_view_returns_nothing_rather_than_everything(self):
        rows = self._rows(
            "core/view-contents",
            {"VIEW_IRI": "https://example.org/la/c4/commerce-platform/view/DoesNotExist"},
        )
        self.assertEqual(rows, [])


class TestSourceIds(unittest.TestCase):
    """An element is found by the id it has in its source, whichever term holds that id.

    The converters write ``dcterms:identifier`` since 1.4.0 and wrote ``skos:notation``
    before. With only the older term in the profile, a search by id found nothing in newer
    output, and an empty answer reads as "there is no such element".
    """

    @classmethod
    def setUpClass(cls):
        support.requires_pyoxigraph(cls)
        cls.profile = load_profile("linked-archi-default")
        cls.catalog = load_catalog()
        cls.older = support.load_fixture(BASE)
        cls.current = support.load_fixture(support.with_identifiers())

    def _rows(self, adapter, name: str, params: dict) -> list[dict]:
        rendered = render(name, self.profile, params, catalog=self.catalog)
        return list(adapter.execute(rendered.query).rows or [])

    def test_an_element_is_found_by_its_id_in_older_and_in_current_output(self):
        ids = {
            "ArchiMate": "id-528",
            "Backstage": "orders-api",
            "BPMN": "Task_Payment",
            "LeanIX": "a1000000-0000-4000-8000-000000000001",
            "Structurizr": "2",
        }
        for notation, term in ids.items():
            for output, adapter in (("older", self.older), ("current", self.current)):
                with self.subTest(notation, output=output):
                    rows = self._rows(adapter, "core/resolve-element", {"TERM": term})
                    exact = [row for row in rows if row["rank"] == "1 exact"]
                    self.assertTrue(exact, f"{term} not found: {rows[:3]}")
                    self.assertEqual({row["matched"] for row in exact}, {"3 id"})

    def test_a_structurizr_element_is_found_by_the_name_its_author_gave_it(self):
        rows = self._rows(self.current, "core/resolve-element", {"TERM": "InventoryService"})
        self.assertEqual({(row["rank"], row["matched"]) for row in rows}, {("1 exact", "3 id")})

    def test_an_element_with_two_ids_has_one_row_with_the_first_that_the_profile_lists(self):
        other = support.C4_CONTEXT_VIEW
        cases = {
            "core/elements-by-type": {"TYPE_IRI": C4 + "Container"},
            "core/view-contents": {"VIEW_IRI": support.C4_VIEW},
            "core/view-contents-semantic": {"VIEW_IRI": support.C4_VIEW},
            "core/view-diff": {"VIEW_A_IRI": support.C4_VIEW, "VIEW_B_IRI": other},
        }
        for name, params in cases.items():
            with self.subTest(name):
                older = self._rows(self.older, name, params)
                current = self._rows(self.current, name, params)
                self.assertTrue(current)
                self.assertEqual(
                    [row["element"] for row in current], [row["element"] for row in older]
                )
                for row in older:
                    self.assertEqual(row["nativeId"], row["element"].rsplit("/", 1)[1])
                for row in current:
                    self.assertEqual(row["nativeId"], row["label"].replace(" ", ""))


class TestTheTwoViewRoutesAgree(unittest.TestCase):
    """Converter output states view membership twice, and the two must not disagree.

    ``archvis:archElement`` on a node in the views graph is the precise route: it carries
    geometry and tells two drawings of one element apart. ``arch:inView`` on the concept in
    the semantic graph is the coarse one, and the only one that survives a publication made
    with ``--views-profile no-views``. Both are emitted since core 0.4.0.

    Agreement is what makes them interchangeable for the question a reader actually asks,
    so it is asserted rather than assumed. Two ways they could silently drift:

    ``arch:inView`` has domain ``arch:ModelConcept``, so a qualified relationship drawn on a
    view carries it too - this fixture has three elements and one relationship pointing at
    ``C4_VIEW``. The archvis route never sees that relationship, because it reaches elements
    through ``archvis:archElement`` while a relationship is reached through
    ``archvis:archRelationship``. Without the ``element_class`` narrowing in the semantic
    template it would return four rows against the other's three, and the extra row would
    look like an element.

    And a converter could stop emitting one route without any existing test noticing, since
    every other view test exercises exactly one of them.
    """

    @classmethod
    def setUpClass(cls):
        support.requires_pyoxigraph(cls)
        cls.profile = support.load_resolved_profile("curated-store")
        cls.catalog = load_catalog()
        cls.adapter = support.load_fixture(AUGMENTED)

    def _rows(self, name: str, params: dict) -> list[dict]:
        rendered = render(name, self.profile, params, catalog=self.catalog)
        return list(self.adapter.execute(rendered.query).rows or [])

    def _elements(self, name: str, view: str) -> set:
        return {row["element"] for row in self._rows(name, {"VIEW_IRI": view})}

    def test_both_routes_name_the_same_elements(self):
        for view in (support.C4_VIEW, support.C4_CONTEXT_VIEW):
            with self.subTest(view):
                self.assertEqual(
                    self._elements("core/view-contents", view),
                    self._elements("core/view-contents-semantic", view),
                    "the visual and semantic routes disagree about what this view places",
                )

    def test_the_semantic_route_excludes_relationships_drawn_on_the_view(self):
        """The narrowing that keeps the two routes comparable.

        Asserted on its own because the equality above would also pass if both routes
        broke in the same direction.
        """
        elements = self._elements("core/view-contents-semantic", support.C4_VIEW)
        self.assertTrue(elements, "fixture no longer places anything on this view")
        for iri in elements:
            with self.subTest(iri):
                self.assertNotIn(
                    "/relationship/", iri,
                    "a qualified relationship carries arch:inView too and must not be "
                    "reported as an element - see element_class in the template",
                )

    def test_both_routes_agree_on_which_views_show_an_element(self):
        def views(name):
            return {row["view"] for row in self._rows(
                name, {"FOCUS_IRI": support.C4_CONTAINER})}

        self.assertEqual(views("core/view-usage"), views("core/view-usage-semantic"))

    def test_the_semantic_pair_are_inverses_of_each_other(self):
        for row in self._rows("core/view-contents-semantic", {"VIEW_IRI": support.C4_VIEW}):
            with self.subTest(row["element"]):
                seen = {r["view"] for r in self._rows(
                    "core/view-usage-semantic", {"FOCUS_IRI": row["element"]})}
                self.assertIn(support.C4_VIEW, seen)

    def test_the_semantic_route_needs_no_views_graph(self):
        """The whole reason it exists: it must not depend on what a profile may drop.

        `core/view-contents` declares graph role `views` and capability `views_graph`.
        Its sibling declares neither, which is what lets it answer for a dataset published
        without geometry.
        """
        visual = self.catalog.get("core/view-contents").requires
        semantic = self.catalog.get("core/view-contents-semantic").requires
        self.assertIn("views", visual.graph_roles)
        self.assertNotIn("views", semantic.graph_roles)
        self.assertIn("views_graph", visual.capabilities)
        self.assertEqual(dict(semantic.capabilities), {})

    def test_each_route_points_at_the_other(self):
        """A reader refused one must be told where else to look."""
        pairs = [
            ("core/view-contents", "core/view-contents-semantic"),
            ("core/view-usage", "core/view-usage-semantic"),
        ]
        for visual, semantic in pairs:
            with self.subTest(f"{visual} <-> {semantic}"):
                self.assertIn(semantic, self.catalog.get(visual).alternatives)
                self.assertIn(visual, self.catalog.get(semantic).alternatives)


class TestOrientationAgainstThe13Fixture(unittest.TestCase):
    """The orientation templates must not return zero rows on a PARTITIONED dataset.

    Every case in ``CASES`` runs against ``augmented.trig``, whose semantic graph is not
    partitioned - every conversion it is extracted from has a single input. So
    ``converter-1.3.trig`` was committed and verified as a PROFILE fixture and no template
    was ever executed against it, which is how ``core/inventory-summary`` came to return
    zero rows on a partitioned dataset without any test noticing. It declared the model
    inside the semantic graph and counted concepts by co-location; the model now lives in
    ``graph/model`` and the semantic graph is split per input, so nothing matched.

    Zero rows is the specific failure worth pinning here rather than a rich assertion:
    an empty result from an orientation template reads as "the dataset is empty", and
    these are the templates whose whole job is to tell that apart from "nothing matched".
    """

    #: Orientation only. A template that is genuinely empty-by-design on this fixture
    #: does not belong here - the point is templates that MUST see something.
    MUST_NOT_BE_EMPTY = {
        "core/inventory-summary": {},
        "core/inventory": {"LIMIT": 50},
        "core/models": {},
        "core/discover-predicates": {},
    }

    @classmethod
    def setUpClass(cls):
        try:
            import pyoxigraph  # noqa: F401
        except ModuleNotFoundError:  # pragma: no cover
            raise unittest.SkipTest("pyoxigraph is not installed")
        cls.catalog = load_catalog()
        cls.profile = load_profile("linked-archi-default")
        cls.adapter = support.load_fixture(support.CONVERTER_13)

    def _rows(self, name, params):
        rendered = render(name, self.profile, params, catalog=self.catalog)
        return self.adapter.execute(
            rendered.query, template=name, profile_id=self.profile.name,
            profile_version=self.profile.profile_version, limit=200,
        ).rows

    def test_orientation_templates_see_the_dataset(self):
        for name, params in sorted(self.MUST_NOT_BE_EMPTY.items()):
            with self.subTest(name):
                self.assertTrue(
                    self._rows(name, params),
                    f"{name} returned no rows against the 1.3 fixture. On this layout "
                    "that reads as an empty dataset, which is the failure the "
                    "orientation templates exist to prevent.",
                )

    def test_inventory_summary_counts_concepts_through_part_of_model(self):
        """Not just non-empty: the concepts have to actually be joined to the model.

        A query that binds the model but drops the concept join still returns a row,
        with 0 concepts - indistinguishable from a notation that arrived with none.
        """
        rows = self._rows("core/inventory-summary", {})
        self.assertTrue(
            any(int(row["concepts"]) > 0 for row in rows),
            f"every notation reported 0 concepts: {rows}",
        )

    def test_inventory_summary_sees_the_partitioned_semantic_graphs(self):
        """The 1.3 shape a suffix selector cannot reach.

        This fixture partitions one model's semantic graph across two inputs, so a
        template that only matched ``graph/semantic`` exactly would report one graph.
        """
        rows = self._rows("core/inventory-summary", {})
        self.assertTrue(
            any(int(row["graphs"]) > 1 for row in rows),
            f"no notation reported more than one semantic graph: {rows}",
        )
