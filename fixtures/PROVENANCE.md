# Where these fixtures come from

Regenerate converter-output fixtures with `make fixtures`, which runs
`build_fixtures.py`. Published vocabulary and shape extracts come from the
semantic assets listed below, not from converter output.

Everything in `base.trig` is a real quad from a real conversion. Only the selection
is ours. That matters more than it sounds: the package this one replaces tested 15
templates against a hand-written sample using a vocabulary that did not exist, and
every template passed.

Extraction is necessary but it is **not sufficient**, and this file used to claim
otherwise. Extraction guarantees a fixture was true of *some* build; it says nothing
about *which*, and a fixture extracted from stale output is stale no matter how
faithfully it was extracted. What closes that gap is asserting the shape:
`tests/test_fixtures.py` pins what each fixture must contain, so a regenerated
fixture that quietly changes layout fails a test instead of silently redefining what
the suite is testing against.

## Alignment snapshot — 2026-11-19

Converter fixtures were regenerated with JDK 25 from the local converter checkout at
`1e3e315` (`1.3.0-SNAPSHOT`: the DD-41 IRI change, with the names after a view's `#`
joined with `-`), after building all five converter shadow JARs from it. The inputs were the committed
example-architecture-project tree at `6a00bb43419fd7cbe15d1bc77c9b9f51e6932811`, extracted
into a temporary workspace, and the playground's ArchiSurance conversion, made by the same
build from the converter checkout's committed ArchiSurance XML. This deliberately excludes
unrelated uncommitted edits to the example project's LeanIX input. The partitioned Backstage
fixture was rebuilt with the documented source-map recipe as well.

What the conversions changed since the previous snapshot (converter `2de154d`):

- **DD-41.** Each model is `{ns}model`, and its former IRI, the bare namespace, is recorded
  in `graph/provenance`: `owl:sameAs` and `dct:isReplacedBy` to `{ns}model`, `dct:replaces`
  back. `graph/model` declares the namespace with `vann:preferredNamespaceUri`. A node or a
  link is named in its view, `{view}#node-{id}`, and its parts after it: a style,
  `{view}#node-{id}-style`, or a route point. Any other part is under its owner,
  `{owner}/{part}`: a LeanIX lifecycle phase, tag or subscription. No fixture holds a blank
  node any more.
- **The converters' own changes.** LeanIX relations carry the v4 names (`lmm:uses`,
  `lmm:runs`, …), and the ArchiMate converter reads ArchiSurance's legacy `UsedBy` as
  `am:Serving`.
- **The extraction.** A kept resource keeps its parts, so LeanIX's lifecycle phases, tags
  and subscriptions are in `base.trig` now; see the selection rules below.

The bundled question sets and expected answers, `vocabulary.ttl`, `shapes.ttl` and
`unqualified-forms.json` come from the local linked-archi-meta checkout at `0836518`, whose
`core/`, `modelingLanguages/` and `examples/` are unchanged through `f467e53`, and every
statement in `semantic-schemes.ttl` is still in it; the question sets match
la-gram's bundled sets at `306fd6a`. The presentation fixture is
`examples/labels-per-presentation.ttl`, refreshed by `make questions`. Counts below
describe the bundled fixture shapes, not a moving converter version label.

## The version stamp proves nothing

Every `.trig` file here is stamped:

```
schema:softwareVersion "1.3.0-SNAPSHOT"
```

`-SNAPSHOT` is a moving label: it names a development line, not a build. That one string
has been attached to at least three different output shapes, all verified:

| Build | What it emits |
|---|---|
| The build the first fixtures came from | no `arch:partOfModel`, no `graph/model` |
| A build in the field (converter commit `052dbc9b`) | provenance nodes under `{base}graph/provenance/source/…` |
| The current source tree | provenance nodes under `{base}provenance/source/…` |

So the stamp cannot tell you what a graph contains. `base.trig` and
`converter-1.3.trig` carry the same stamp today and still differ in whether the semantic
graph is partitioned — which decides whether a suffix selector matches anything.

Consequences, all of which the tests encode:

- **Fixtures are identified by shape, never by stamp.** `tests/test_fixtures.py`
  asserts the markers each fixture must and must not have, and asserts that both share one
  stamp — so the hazard is a pinned fact rather than a footnote.
- **`--rebuild-13` verifies before it overwrites.** A conversion that does not carry
  all three markers is refused with the missing ones named.
- **Nothing reads a provenance node's IRI.** Templates address provenance by predicate, so
  the three shapes above are queryably equivalent and the differences above cost nothing.
  Keep it that way: parsing those IRIs would make the stamp matter again.
- **Do not infer a dataset's layout from its version string** in a profile, a
  template, or a bug report. Detect the graphs.

## Files

| File | Quads | Graphs | What it is |
|---|---|---|---|
| `base.trig` | 3559 | 17 | Real converter output at default flags, trimmed. The default case. |
| `augmented.trig` | 3616 | 19 | `base` plus what converters never emit. |
| `flat.ttl` | 3559 | 0 | `base` with graph identity discarded. |
| `converter-1.3.trig` | 313 | 4 | Real converter output, **verbatim**. The one PARTITIONED fixture. |
| `vocabulary.ttl` | 1061 | 0 | Published vocabulary: BPMN taxonomy, plus the core property axioms. |
| `semantic-schemes.ttl` | 30 | 0 | Selected statements from the published ArchiMate 4 taxonomy and viewpoint catalog. |
| `shapes.ttl` | 4681 | 0 | Published SHACL: which relationship may connect which types. |
| `unqualified-forms.json` | 104 pairs | — | Extracted `arch:unqualifiedForm` mappings. Not RDF. |

Output written without the direct triples - by a converter from before they became its
default, or with `--no-emit-direct-rel-triples` - is not committed: `support.qualified_only()`
derives it from `base.trig` when a test needs it, by leaving out each `rdf:reifies` bridge
and the direct triple it names, which is exactly what that flag leaves out. The
`linked-archi-qualified` profile describes it.

Those quad counts are asserted, not annotated: `tests/test_fixtures.py` reads this table and
fails when a fixture stops matching it. They were wrong before that existed — three of them
still said what the fixtures held two thousand quads ago.

All of them carry the layout the converters emit today: `arch:Model` and its folder tree
in `graph/model`, membership as a direct `arch:inModel` edge. What still differs
between them is whether the semantic graph is **partitioned** — and that cannot be read
off a version stamp either, since every `.trig` here says
`schema:softwareVersion "1.3.0-SNAPSHOT"`. See
[The version stamp proves nothing](#the-version-stamp-proves-nothing).

All 46 catalogued templates return rows against `augmented.trig` under the
`curated-store` profile committed at
`skills/linked-archi-profile/assets/profiles/examples/curated-store.yaml` — with one
pairing: vocabulary-backed templates read published vocabulary, which no conversion
emits, so the suite loads `vocabulary.ttl` beside the dataset exactly as an operator
would (`la-connect` takes several files). The test also attaches
`semantic-schemes.ttl` for the published viewpoint entries and
`questions/archimate3.2-onto.ttl` for layer membership. See
[vocabulary.ttl](#vocabularyttl-published-not-converted) and
[semantic-schemes.ttl](#semantic-schemesttl-published-taxonomy-and-viewpoints) below. That is
the bar the selection rules below
are tuned to: a fixture on which a template returns nothing is a template the test
suite cannot distinguish from a broken one.

## base.trig

Four graph roles per model — `graph/model`, `graph/semantic`, `graph/provenance`, and
`graph/views` where the notation has diagrams — with `arch:inModel` on every concept,
`arch:inView` on every concept a diagram presents,
and an **unpartitioned** semantic graph. That last point is why `converter-1.3.trig` exists
separately: every conversion below has a single input, and the semantic graph is only split
where a model has more than one.

Extracted from output produced by the converters at their default flags:

| Notation | Source file |
|---|---|
| BPMN | `tools/converters/example-architecture-project/out/bpmn.trig` |
| C4 / Structurizr | `tools/converters/example-architecture-project/out/structurizr.trig` |
| Backstage | `tools/converters/example-architecture-project/out/backstage.trig` |
| LeanIX | `tools/converters/example-architecture-project/out/leanix.trig` |
| ArchiMate | `tools/converters/linked-archi-converters/playground/out/archisurance.trig` |

Those `out/` directories are gitignored in the converter repos, so the sources are
not committed anywhere and these extracts are the only durable record.

**Regenerate them from the JARS, not from `convert-all.sh`.** Those scripts run a Docker
image, and a stale image is what produced the drift this file documents: it emitted output
with no `graph/model` and no `arch:partOfModel` while stamping it with the current version
and a fresh timestamp. The source tree and the fat JARs built from it are the reference.

```bash
export PATH=/path/to/jdk-25/bin:$PATH   # the JARs are class file 69; JRE 21 refuses them
L=tools/converters/linked-archi-converters
cd tools/converters/example-architecture-project
java -jar $L/converter-bpmn/build/libs/bpmn2linkedarchi.jar convert models/bpmn/*.bpmn \
    --base-iri https://example.org/la/ --include-di \
    --diagrams-root models/bpmn/ --diagrams-index models/bpmn/diagram-index.yaml \
    -o out/bpmn.trig
```

…and likewise for structurizr, backstage and leanix, mirroring each `convert-*.sh`'s flags.
ArchiMate comes from the playground: `bash run-archisurance.sh`, which `run-all.sh` skips
because its glob is `run-archimate*.sh`.

Selection rules, all in `build_fixtures.py`:

- **Relationships decide which elements survive.** Elements are kept because a
  relationship reaches them, up to `ELEMENT_BUDGET` per model. An element with no
  relationship makes every traversal template vacuous, so a fixture full of them
  would pass tests while proving nothing.
- **The model resource is always kept.** `core/provenance` finds a model by
  co-location in the semantic graph, and `core/models` needs one to have rows.
- **Provenance is kept verbatim.** It is a dozen quads per model and trimming it
  would defeat the point.
- **Relationships joining different element types are preferred.** A fixture whose
  every edge connects two things of the same kind cannot exercise a cross-layer
  question, and `notation/archimate/layer-crossing` returned nothing until this
  ordering was added.
- **Containers are kept.** A BPMN Process owning its flows, a C4 system owning its
  containers. They are reached by a predicate rather than a relationship resource,
  so the relationship pass never sees them, and `notation/bpmn/process-flow` had no
  process to ask about until they were.
- **Two deliberately unconnected elements per model.** Otherwise `core/orphans`
  finds nothing, because selecting only well-connected elements makes the fixture
  tidier than any real model and leaves the model-quality templates untested.
- **The `arch:View` resources are kept from the semantic graph**, not just the nodes
  from the views graph. A view's label, viewpoint and model membership live with the
  model; without them `core/views` returns nothing while the views graph is visibly
  populated.
- **Views are trimmed hard**, to `VIEW_NODE_BUDGET` nodes per graph, preferring
  nodes that reference a kept element. One ArchiMate model otherwise contributes
  over a thousand nodes, each with geometry and a style. A fixture nobody can read
  is a fixture that drifts.
- **A kept resource keeps its parts.** A node's style and a link's route are joined to
  the shape's name with `-` (DD-41), and a `-` is in ids too, so they are found by the
  properties that lead to them: `arch-vis:style`, `arch-vis:points` and the route's
  cells, `arch-vis:label`. A LeanIX fact sheet's lifecycle phases, tags and
  subscriptions are named under their owner, `{owner}/{part}`. Each goes wherever its
  owner goes. Kept without them, a resource points at something the fixture does not
  have, which is what LeanIX's subscriptions and tags did while they were blank nodes.

What the mix deliberately preserves:

- Four graph roles, and models that have only three. Backstage and LeanIX output
  carries no views graph, which is why `capabilities.views_graph` is `partial` and
  why `core/view-usage` returning nothing can mean "this notation has no diagrams".
- Both native-id spellings of its time: `skos:notation` for most notations, `bpmn:id` for
  BPMN. The converters write `dcterms:identifier` in place of the first since 1.4.0.
  `support.with_identifiers()` derives that output from `base.trig` when a test needs it.
- Language-tagged labels in more than one language (`@en`, and `@fr` from
  Archisurance).
- Views with geometry and views without it. Both notations draw `archvis:ArchNode`s
  with `archvis:archElement`; ArchiMate's carry bounds and a style, Structurizr's
  nothing more, which is why `capabilities.view_geometry` is `partial`.
- Two `prov:generatedAtTime` values on the LeanIX model: the author-declared export
  date and the conversion run. A staleness signal, kept on purpose.

### Direct triples and the RDF 1.2 bridge

Written by the converters at default flags, so extracted like everything else. Each
relationship whose class publishes an unqualified predicate has its direct triple beside
the qualified resource, and an `rdf:reifies` bridge on that resource whose triple term
names the predicate *and* both endpoints - every one of the 36 relationships here. The
triple term is what lets `verify` tell a genuine unqualified form from an unrelated edge
between the same two resources.

**A direct triple is kept with the relationship that reifies it.** Kept for its source
element alone, it would point at an element the extract may not have, with no qualified
resource to account for it - a pairing no conversion writes.

Current BPMN sequence flows carry `bpmn:sequenceFlow`, the matching `rdf:reifies`
bridge and `bpmn:qualifiedSequenceFlow`. Bridge coverage can still be partial in other
output: a legacy `am:UsedBy`, which the ArchiMate converter now writes as `am:Serving`, has
no published unqualified form and so no bridge. The default profile's
`rdf_reifies: partial` holds either way; `verify` reports full coverage as observed under
it. A missing bridge needs the vocabulary context before it is called a defect; the
model-question audit reads that mapping.

The augmented fixture deliberately removes one C4 bridge while retaining its direct triple
and qualified source link. This is an integrity defect, not a potential derivation, and
keeps the nonempty audit test independent of old converters omitting BPMN bridges.

The `subject-disagrees` and `object-disagrees` branches of the audit have no rows here, by
design: a disagreeing bridge is a corruption, and putting one in a shared fixture would
make every other template's results suspect. Those branches are covered by a purpose-built
store in `tests/test_reifies.py` instead.

**What this fixture cannot show: that a triple term is not a triple.** `?s am:serves ?o`
matches here because the direct triples are asserted too, so an empty result would have
two possible causes. The claim is about RDF semantics rather than about this fixture, so it
is asserted against a bridge-only store in `tests/test_reifies.py` - bridge present, direct
edge absent, the one configuration that can show it. Property paths do not traverse triple
terms there either.

`unqualified-forms.json` holds the class-to-predicate pairs from `arch:unqualifiedForm` in
the linked-archi-meta ontologies (`build_fixtures.py --refresh-forms`, 104 pairs from 125
ontology files). The mapping is irregular - `am:Serving` → `am:serves`, `am:Flow` →
`am:flowsTo`, `am:Composition` → `am:composedOf` - and `tests/test_reifies.py` keeps it so,
because a lowercase-first-letter rule would invent `am:serving` and `am:flow`.

## augmented.trig

`base.trig` plus curated assertions, an audience name, and one deliberate integrity
defect. These exercise templates whose enabled paths need more than raw converter
output - and a gated template with no test for its enabled path is a template
nobody has run.

| Added | Count | Why it cannot be extracted | Template it enables |
|---|---|---|---|
| Taxonomy classification | 15 assertions + 4 concept quads | Converters classify nothing against a scheme | `core/classified-by` |
| `skos:exactMatch` in a reconciliation graph | 2 | Cross-source identity is authored and human-reviewed, never derived | `core/identity-audit` |
| `arch:conceptOwner` | 4 | Ownership arrives as a `bs:Ownership` relationship; the core predicate is never emitted | `core/coverage-gaps` against ownership |
| `sh:ValidationReport` in its own graph | 11 | `validate` writes a document, not a graph | `core/validation-summary` |
| SKOS-XL audience name and plain alias | 5 | Context names are authored enrichment | `core/context-names` |
| Missing C4 bridge | 1 removed quad | Deliberate defect on an asserted relationship | `core/reifies-audit` |

One of these is **derived** rather than invented, so its shape follows the data even
though its presence does not. `arch:conceptOwner` is promoted from Backstage's
`bs:Ownership` relationships, which is the enrichment a curated pipeline actually
performs — it is what makes "who owns this" answerable without knowing which notation
the answer came from.

The identity assertion is `skos:exactMatch` and not `owl:sameAs`, in both
directions, in a graph of its own. That follows design decision DD-11: prefer
correspondence between records over a claim that two resources are one thing.

Use it with the `curated-store` profile at
`skills/linked-archi-profile/assets/profiles/examples/curated-store.yaml`, which is
the profile these additions describe. All 46 templates are available under it, and none
are refused — which is the point of the additions.

## converter-1.3.trig

Real converter output, **committed verbatim**: no trimming, no selection, no
additions. 313 quads is small enough to read whole, so there was nothing to gain by
cutting it and a provenance claim to lose.

Four named graphs, and the layout is the whole point:

```
.../backstage/usl-api-registry/graph/model
.../backstage/usl-api-registry/graph/provenance
.../backstage/usl-api-registry/graph/semantic/group-order-service/catalog-info-yaml
.../backstage/usl-api-registry/graph/semantic/group-payment-service/catalog-info-yaml
```

Three markers make it the final 1.3 layout, and `build_fixtures.py --rebuild-13`
refuses to install a file missing any of them. `base.trig` has the first two as well;
the partitioned semantic graph is what only this fixture shows:

| Marker | Count here | Why it matters |
|---|---|---|
| `arch:inModel` | 13 | Model membership is a direct one-hop edge, not co-location in a graph |
| a `graph/model` graph | 1 | `arch:Model` moved out of the semantic graph |
| a partitioned semantic graph | 2 | `graph/semantic/{repo}/{path}`, one per input |

**No graph in this file ends with `graph/semantic`.** That is not a detail: a
selector written as `STRENDS(STR(?g), "graph/semantic")` matches nothing here, which
is why a profile can report "no graph matching `graph/semantic`" against a dataset
whose semantic content is plainly present.

### Why a multi-input conversion

`IriMinting` partitions the semantic graph *by input, where a model has more than
one*. A single-file conversion emits a plain `graph/semantic` and therefore cannot
demonstrate the partitioned shape, however current the converter is — verified, and
that exact case is one of the two the `--rebuild-13` gate rejects.

So the input is the converter project's own Backstage catalog, distributed across two
synthetic repositories. The descriptors are copied unchanged; only which directory
each one lands in is ours, and `--source-map` supplies the repository, ref, commit
and blob URL that a real pull would have recorded. Regenerate with:

```
python3 fixtures/build_fixtures.py --emit-13-inputs /tmp/r13     # writes the layout
# convert it (see the printed recipe), then:
python3 fixtures/build_fixtures.py --rebuild-13 /tmp/converter-1.3.trig
```

The recipe is executable rather than prose, and it has been round-tripped: emitting
the inputs and re-converting reproduces this fixture's 313 quads and identical graph
set.

`make fixtures` does **not** rebuild it. Producing it needs the converter jars and a
JDK matching the one they were built with (the jars are class file 69, so a Java 21
runtime refuses them), which is more than the default extraction needs. The default
run reports the fixture's state and says it left it alone.

### Provenance terms here are conditional on the invocation

Worth knowing before treating this fixture as the definition of "1.3 provenance". Some
terms appear only because of *how* the converter was called, not because the version
emits them unconditionally:

| Term | Present | Requires |
|---|---|---|
| `arch:inModel`, `prov:qualifiedDerivation`, `prov:wasDerivedFrom`, `schema:name`, `dct:isPartOf` | yes | nothing beyond 1.3 |
| `schema:sha256`, `prov:alternateOf`, `schema:url` | yes | `--source-map` |
| `dct:identifier` on the agent | yes | `--image-ref` |
| `schema:email` | **no** | an owner with an email in the source descriptors |

A profile that binds these as unconditionally-present roles will be wrong about
conversions run without a source map. They are optional in practice.

## flat.ttl

`base.trig` with every quad moved to the default graph, which is what the
converters' `TURTLE` output collapses to and what happens when a TriG file is
renamed `.ttl`.

It exists because this is the shape in which a graph-scoped query returns nothing
while looking correct - the defect this package was built to remove. Use it with a
profile whose `graphs.layout` is `single`; `la-kg connect` reports the shape, and
`la-kg profile verify` refuses a graph-scoping profile when pointed at it.

## Deliberate non-goal: byte stability

The converters no longer write blank nodes: every part is named after its owner
(DD-41). So two conversions of one input differ only in their conversion run: its IRI,
`{base}provenance/run/{id}`, and its timestamps. Rebuilding from the same conversion
output gives byte-identical fixtures; rebuilding from a fresh conversion changes those
lines in each provenance graph and nothing else. Measured: a rebuild from the same
conversions was byte-identical, and fresh conversions of the BPMN and LeanIX inputs
differed from the first only in those lines. Assert on shape and counts all the same,
never on bytes: a new timestamp is not a regression.


## `vocabulary.ttl`: published, not converted

One of the fixtures here that is not converter output, and the distinction matters more than
its size suggests. Converter-output files answer "what does a conversion emit". This one answers
"what does the vocabulary those instances conform to actually say" — and a conversion emits
none of it. That is not an omission in the converters: instances and schema are different
artifacts with different lifecycles, and the converter's job is the former.

The consequence for this package was a template that could not do its job. Asked what is in
a BPMN model grouped by kind, `notation/bpmn/process-components` had nothing to consult, so
it carried a hand-written table of 17 classes — against the 49 element classes the BPMN
ontology declares, omitting every gateway and every sub-process — and invented its own
category names because the standard ones were out of reach. With the vocabulary present,
`core/elements-by-category` derives both the membership and the categories, because the
taxonomy states them:

```turtle
bpmn-tax:Gateways skos:broader bpmn-tax:FlowObjects ;
    skos:prefLabel "Gateways"@en ;
    skos:narrower bpmn:ExclusiveGateway, bpmn:ParallelGateway, bpmn:InclusiveGateway,
                  bpmn:EventBasedGateway, bpmn:ComplexGateway .
```

**Source.** `linked-archi-meta/modelingLanguages/bpmn/bpmn-tax.ttl` and
`linkedarchi-bpmn-onto.ttl`, published at `https://meta.linked.archi/`. Nothing is authored;
only the selection is ours, on the same terms as every other fixture here.

**Selection rule**, so a regeneration is reproducible:

- every `skos:Concept` in the BPMN taxonomy, with its `prefLabel`, `definition`, `broader`,
  `narrower` and `inScheme`;
- every `bpmn:` class a concept names through `skos:narrower`, with its `rdf:type`,
  `skos:prefLabel` and `rdfs:subClassOf` chain — so a query can walk the hierarchy rather
  than trust a flat list.

1061 triples of Turtle in the **default graph**, and both halves of that matter. Turtle
because that is what is published: `meta.linked.archi` serves every ontology, taxonomy and
shape set as `text/turtle`. The default graph because that is where a Turtle file goes —
`la-connect` loads one without naming a graph — so this is the shape an operator pairs.

It was a named-graph `.trig` first, which made the fixture easier than the real artifact.
Measured on this dataset: the same triples returned five rows from a named graph and
**none** from the default graph, with no error either way, because the profile bound the
role to a suffix that a graphless file cannot match. A fixture that passes where the
published file fails is exactly the defect the top of this document describes. The role is
bound to `default` now, and `test_profiles.py` asserts the pairing works in the shape a
fetch delivers.

**It also carries the whole `arch:unqualifiedForm` mapping**, all 104 pairs, because that is
the only thing constraining a direct triple outside ArchiMate. Backstage, LeanIX and C4
publish shapes for the qualified form alone, so the rule for `bs:ownedBy` has to be derived
— follow `arch:unqualifiedForm` from `bs:Ownership` to its predicate and reuse the qualified
shape's classes. The fixture had none of these pairs, which left that derivation with
nothing to walk and the only code path constraining a non-ArchiMate direct triple untested.
All of them rather than a selection: one triple each, so the complete published mapping
costs less than the paragraph justifying a subset would.

**Keeping it out of the semantic graph is load-bearing, not tidiness.** Ontology classes
carry `skos:prefLabel`. Merged into the semantic graph they would surface as candidates from
`core/resolve-element` and as collisions from `core/label-collisions`: a class offered as
an answer to "which element did you mean". The default graph gives that separation for free,
because every instance template is graph-scoped — verified rather than assumed: a lookup for
"Task" against this fixture returns three instances and no class. The exception is `layout:
single`, where instances are flattened into the default graph too and share it with the
schema; flattening gives the separation up and nothing here recovers it. Attaching this file
changes no other answer, which is why the suite loads it beside `augmented.trig` without
adjusting any other floor.

**What it does not add.** Axioms, not entailment. `?e a bpmn:Task` still does not match a
`bpmn:UserTask` instance; a query walks `rdfs:subClassOf*` itself. Materialising supertypes
onto instances would change what every type count in `core/inventory` means, so it is
deliberately not done.

**Versioning is the operator's risk**, and the reason to say so here: pairing a dataset with
the wrong vocabulary version derives from the wrong hierarchy, silently. The data records
what it conforms to in `arch:modelConformsToMetamodel`; the vocabulary attached beside it
should be that version. Checking the pairing is verification work this package has not done
yet — recorded in `PROPOSAL.md` B5.

## `semantic-schemes.ttl`: published taxonomy and viewpoints

**Source.** `linked-archi-meta/modelingLanguages/archimate/4.0/archimate4-tax.ttl`
and `archimate4-viewpoints.ttl`, published at `https://meta.linked.archi/`.
This is an excerpt of those RDF assets, not converter output or a synthetic
taxonomy. Its 30 statements are in the default graph, as they are when the
published Turtle is loaded by `la-connect`.

**Selection rule.** From the taxonomy, take the scheme resource and
`StrategyDomain`; from the viewpoint library, take `ViewpointCatalog`,
`StrategyViewpoints`, and `CapabilityMapViewpoint`. For those subjects, select only the
`rdf:type`, `skos:prefLabel`, `skos:inScheme`, and `skos:narrower` statements
needed to navigate the schemes, plus the published `CapabilityMapViewpoint` definition,
broader category, included concepts, stakeholders, purposes, and view types.
Links run between the selected subjects only: the viewpoint's other broader concept
(`StrategyDomainOnly`, its scope) and the other narrower concepts of
`StrategyDomain` and `StrategyViewpoints` are left out, so nothing in the extract
points at a concept it does not describe.
The literal wording and IRIs remain those of the source files. This bounded
extract tests scheme-aware queries; it is not a complete ArchiMate 4 catalog,
so missing entries in this fixture do not imply missing published viewpoints.

## `shapes.ttl`: what says a relationship is allowed

Published, not converted, like `vocabulary.ttl` — and it exists because the vocabulary
cannot answer this. `rdfs:domain` and `rdfs:range` say that `arch:source` starts at a
`QualifiedRelationship` and ends at a `ModelConcept`. They cannot say that a Serving from a
Business Actor to a Value is not a thing the metamodel allows. For the **unqualified**
(direct triple) forms they say nothing at all: `am:flowsTo`, `bs:ownedBy` and every other
notation predicate in `unqualified-forms.json` carry no domain and no range anywhere in the
ontologies. Core's generic three, `arch:associatedWith`, `arch:hasPart` and `arch:refines`,
say `arch:ModelConcept` at both ends, which rules out nothing.

Which relationship may connect which element types is declared **only as SHACL**. That is
what makes reading it new work rather than a configuration change: an Ontology-Based Query
Check as published (Allemang & Sequeda, [arXiv:2405.11706](https://arxiv.org/abs/2405.11706))
walks `rdfs:domain`, `rdfs:range` and `rdfs:subClassOf`, and on this data three of those six
rules would find nothing to check on the form most estates query most.

**Two shapes of the same fact.** The published shapes state it twice, in two vocabularies:

```turtle
# qualified: per relationship class, source pinned and targets enumerated
amsh:AggregationShape sh:targetClass am:Aggregation ; sh:or (
    [ sh:and ( [ sh:property [ sh:path arch:source ; sh:class am:ApplicationComponent ] ]
               [ sh:property [ sh:path arch:target ; sh:or ( [ sh:class am:ApplicationComponent ] … ) ] ] ) ] … ) .

# unqualified: per source class, one sh:property per direct predicate
amsh:BusinessRoleRelShape sh:targetClass am:BusinessRole ; sh:property
    [ sh:path am:flowsTo ; sh:or ( [ sh:class am:BusinessActor ] … ) ] .
```

Both reduce to the same `(source, predicate, target)` table a query check needs. Measured on
this fixture: **365** valid pairs out of the qualified shape and 213 out of the unqualified
one.

An earlier version of this paragraph said 361 and called it confirmed, because the shape's
own header comment said 361 too. Both were wrong in the same way, which is why they agreed.
Four of the pairs in every ArchiMate relationship shape are the junction rules —
`Junction_And`/`Junction_Or` to `arch:ModelConcept` and back — and because each has exactly
one permitted target it is written as a bare `sh:class` rather than a one-element `sh:or`.
A query that only walked `sh:or` missed them, and so did the generator that wrote the
comment. Fixed upstream in `.scripts/generate-archimate-shapes.py` and its ArchiMate 4
counterpart, where `pair_count` was summed from the matrix before the junction pairs were
appended; all 21 shape comments across the two files were understated by exactly 4. The
SHACL itself was correct throughout — it was the count that lied, and it read like a
verified figure, which is how it got quoted here.

**Only ArchiMate publishes the unqualified form.** Backstage, LeanIX and C4 constrain
`arch:source` and `arch:target` and stop there; their other `sh:path` shapes are attribute
constraints — lifecycle state, API visibility — not relationship rules. BPMN publishes none.
So for every notation except ArchiMate the unqualified constraint has to be **derived**, by
following `arch:unqualifiedForm` from the relationship class to its direct predicate and
reusing the qualified shape's classes. `bs:Ownership` allowing `Element → Group | User`
becomes the constraint on `bs:ownedBy`. A checker that finds no shape for a class must report
that it has **no constraint**, never that the query is fine.

**Source.** `linked-archi-meta/modelingLanguages/archimate/3.2/archimate3.2-relationship-shapes.ttl`
(itself generated from the ArchiMate relationship validity matrix), plus
`backstage/backstage-shapes.ttl`, `leanIX/leanIX-shapes.ttl`, `c4/c4-shapes.ttl` and
`core/core-shapes.ttl`. Refresh with
`python3 fixtures/build_fixtures.py --refresh-shapes`, which needs a `linked-archi-meta`
checkout — `LINKED_ARCHI_META` if it is not a sibling.

**Selection rule**, so a regeneration is reproducible:

- **Whole node shapes, never a slice of one.** This is the one place where trimming is not
  the same operation it is everywhere else in this file. Dropping quads from instance data
  leaves true quads; dropping alternatives from an `sh:or` list makes something the
  metamodel *permits* look *forbidden*. So a shape is carried complete or left out.
- **Four shapes, named in `SHAPE_SELECTION`, one per SHACL construct a reader must handle:**
  the unqualified form as published, the qualified form's `sh:or` over `sh:and` nesting, a
  qualified shape whose unqualified form must be derived, and the core shape every
  relationship is subject to. Selecting by "every class the data uses" was tried first: it
  returned 45 shapes, mostly attribute constraints, in a 586 kB file.
- Named rather than matched, so a shape that moves upstream is a **refusal**, not a quietly
  smaller fixture with a construct no longer covered.

**Why it is 112 kB and not 411 kB.** A node shape is almost all blank nodes, and pyoxigraph's
serialiser writes each as explicit `rdf:first`/`rdf:rest` statements: the same 4681 quads come
to 411 kB that way, 47% list plumbing, 2495 of 2587 subjects a generated label. Correct RDF
that no reviewer could check against the published source. `_write_nested_turtle` serialises through
rdflib so blank nodes nest and lists print as collections, then parses the result back and
compares quad for quad, because the graph wrapper around it is text assembly. Blank-node
names are content hashes — without that, two runs over identical shapes differed by 34 lines
of reordered constraints, and a rebuild that cannot diff clean hides real changes in noise.

## `questions/`: what meta's question check runs on

`tests/test_questions.py` asks every case of linked-archi-meta's two question examples
through this skill and requires the answers meta's own question check expects. So this
directory holds what that check loads, refreshed by `make questions`:

- `archimate4-questions-example.ttl`, `archimate3.2-questions-example.ttl` and their
  `.expected.tsv` files, copied as they are;
- `labels-per-presentation.ttl`, copied verbatim to exercise audience names and aliases;
- `core-onto.ttl` and each ArchiMate version's `-onto.ttl` and `-viewpoints.ttl`, with every
  statement but those naming a host outside meta.linked.archi and the W3C: the
  `dcterms:source`, `rdfs:seeAlso` and `prov:wasQuotedFrom` citations of the
  specifications they transcribe. No question reads a citation, and the package names no
  host it does not document. Each file's first line says how many were left out.

The test asks each example twice: flattened, as meta checks it, and with the model moved
into converter-style named graphs, read as one graph the way `query run` reads converter
output.

The ontologies also say which predicates are dependencies: each ArchiMate version's `serves`
is `rdfs:subPropertyOf arch:dependencyOf` (meta DD-44). The dependency templates read that
from them twice over - `questions/archimate3.2-onto.ttl` attached beside `augmented.trig`,
where an ArchiSurance channel serves a client, and each example's ontologies beside its model
in converter graphs, not read as one graph, where the templates must give the answers the
expected files hold for the questions of the same name. Refreshed on 2026-11-22 from the
linked-archi-meta checkout at `66591c8`, which adds the dependency alignment and questions;
`vocabulary.ttl`, `shapes.ttl` and `unqualified-forms.json` were not refreshed.

