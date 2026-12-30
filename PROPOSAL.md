# linked-archi-apm: proposal, design record, and progress tracker

**Status:** released, Apache-2.0, installable directly by APM (v0.12.0)
**Last updated:** 2026-11-08

One document, three jobs. It records **why** this package exists, **how** it is
designed and what evidence each decision rests on, and **where the work stands**.
Update the status table and the changelog as things change; treat the design
sections as the record of what was decided and why, and amend them rather than
silently contradicting them.

---

## 1. What this is

The first APM package for the linked.archi approach: an agent-usable way to ask
architecture questions of an RDF graph produced by the linked.archi converters.

The converters turn ArchiMate, BPMN, C4/Structurizr, Backstage and LeanIX models into RDF
against published ontologies. That output is queryable, but not *usefully* queryable by an
agent on its own, for three reasons this package exists to remove.

**An agent cannot know the vocabulary from the data.** The graph uses
`https://meta.linked.archi/core#` with `arch:source`, `arch:target`,
`arch:QualifiedRelationship`, `arch:modelConformsToMetamodel` and a per-notation namespace
alongside. Guessing any of it produces queries that return nothing, or worse, return rows
that mean something else. §2 records the terms that actually exist and how each was checked.

**The same question needs a different query per deployment.** Converter TriG has named
graphs; a curated triplestore has its own graph IRIs; flattened Turtle has none. A query
hardcoded for one returns zero rows against the others, silently.

**Nothing tells an agent which questions the dataset can answer.** Direct relationship
triples, the RDF 1.2 bridge, view geometry and validation reports are each present or absent
depending on converter flags and pipeline. Without a way to know, an agent runs a query that
cannot work and reads the empty result as a finding.

The answer to all three is the **graph profile** in §3: one artifact that names the
vocabulary, describes the graph layout, and declares what the dataset supports — verifiable
against the data rather than asserted. Templates are written against roles, so they are
portable; capabilities are gated, so an unanswerable question is refused with a reason
instead of answered with nothing.

Six Agent Skills sit on top of it, listed in §5. Everything is verified against fixtures
extracted from real converter output, recorded in
[Appendix A](#appendix-a-verification-evidence).

---

## 2. Four facts the design rests on

Each was measured against real converter output rather than taken from documentation, and
each now has a regression test that fails if it stops being true. They are stated here
because every one of them is a way a plausible-looking query returns nothing, or returns
rows that mean something else. Evidence in
[Appendix A](#appendix-a-verification-evidence).

### F1. The vocabulary is published, and nearby guesses are wrong

The terms that exist, against the ones an author reasonably reaches for first:

| Plausible guess | What the graph actually uses |
|---|---|
| `la:` under an `/ontology/core#` path | `arch: https://meta.linked.archi/core#` |
| one `am:` ArchiMate namespace | `am: .../archimate3/onto#` and `am4: .../archimate4/onto#`, versioned separately |
| `relSource` / `relTarget` | `arch:source` / `arch:target`. The others belong to a withdrawn `rdf:Statement` design the converters dropped |
| a `relType` property | `rdf:type` on the qualified relationship. There is no `arch:relType` |
| a single native-id property | `dcterms:identifier` since the converters' 1.4.0 and `skos:notation` before, except BPMN which uses `bpmn:id` |
| a `sourceNotation` property | `arch:modelConformsToMetamodel`, pointing at an `arch:Metamodel` |
| one lifecycle property | `adms:status` at model level, about the *conversion*, plus notation-specific element lifecycle |
| short graph names like `g:semantic` | `{base}{notation}/{modelId}/graph/{semantic,views,provenance}` — and **no validation graph exists**, see F4 |

**How it is enforced:** no template names a vocabulary term at all. Templates name roles, and
`skills/linked-archi-profile/assets/profiles/linked-archi-default.yaml` binds each role to a
verified term. `tests/test_render.py::test_no_template_carries_its_own_prefixes` asserts it
across all 46 templates, so a term cannot creep back into one.

### F2. Graph scoping has to be a profile decision, not a constant

An unscoped pattern returns nothing against converter TriG. A hardcoded `GRAPH` clause
returns nothing against the converters' own flattened Turtle. Both are real deployments, so
neither can be the built-in choice.

Templates wrap patterns in `{{GRAPH_OPEN:role}}` / `{{GRAPH_CLOSE}}` and the **profile
decides what that becomes** — a `GRAPH` clause with a suffix filter, a `VALUES` restriction,
or a plain group. One template therefore serves TriG, a curated store with literal graph
IRIs, and flattened Turtle.

**Regression test:** `tests/test_templates.py::test_the_graph_scoping_defect_is_measurable`
runs identical patterns scoped and unscoped and asserts 0 versus non-zero.

### F3. Direct assertions and qualified resources answer different questions

Every relationship is an `arch:QualifiedRelationship` resource with `arch:source` and
`arch:target`, reached from its source element by a qualified predicate. The direct
`{src} {pred} {tgt}` shortcut, with the `rdf:reifies` bridge naming it, is written by
default only where the notation publishes the predicate, and not at all by a converter
older than that default or run with `--no-emit-direct-rel-triples`. A potential derivation
describes a relationship resource without asserting its triple or qualified source link.
Inspecting that resource and traversing asserted relationships therefore have different meanings.

**How it is enforced:** `core/neighbours` and `core/dependents` traverse direct assertions
and require the metamodel. The default profile describes current converter output and
allows direct-triple queries. `linked-archi-qualified` describes older or explicitly
qualified-only output and refuses those queries with a remedy. The `*-qualified`
templates remain separate resource-level readings, with proposal caveats; see D34.

**Regression tests:** `tests/test_alignment.py::TestRelationshipRequirements` checks
the direct-triple requirements and qualified alternatives;
`tests/test_reifies.py::TestGating` checks bridge availability at current default flags.

### F4. There is no validation graph

The converters' `validate` subcommand writes a SHACL report to stdout or to `-r file`. It is
a document, not a graph, so nothing loads it into the dataset unless a pipeline chooses to.

**How it is enforced:** `graphs.validation: null` in the default profile, so
`core/validation-summary` is refused with that reason rather than returning an empty table.
The template still exists for stores that *do* load their report; the `curated-store` profile
at `skills/linked-archi-profile/assets/profiles/examples/curated-store.yaml` enables it.

---

## 3. The load-bearing idea: the graph profile

Vocabulary knowledge wants to spread itself across prose, template text (`PREFIX` lines),
fixtures and runner code. Four places to change means four places to drift, and drift here is
silent: the queries still run.

A profile collapses them into one declarative artifact that everything resolves
through. It answers three questions a template cannot answer for itself:

- **What is this called here?** `roles` maps a semantic role onto this dataset's term.
- **Where does it live?** `graphs` describes the named-graph layout.
- **Is it actually present?** `capabilities` records what the dataset *contains*, as
  against what the vocabulary permits.

### Capability gating is the behaviour this package exists to add

The third question earns the whole abstraction. Each template declares its
`requires`; a template whose dependency is absent is **refused with a reason and an
alternative** rather than run:

```
Template 'core/dependents-direct' cannot run against profile 'linked-archi-default':
  - capability 'direct_rel_triples' is False but this template needs True
Try instead: core/dependents-qualified, core/neighbours-qualified
This is a refusal, not an empty result: running it anyway would return no rows and
read as 'nothing exists'.
```

Without gating, a query runs, returns nothing, and is wrong — and zero rows read as a
finding. Each of F1 to F4 is a way that happens. Gating converts the failure mode into an
explicit refusal.

Three states, deliberately: `true`, `false`, and `partial`. `partial` means present
for some models and absent for others — true of the views graph, which exists only
where a source had diagrams — and a template requiring it runs **with a caveat**,
because a thin result may reflect coverage rather than absence.

### A profile is verifiable, not just declarative

`la-kg profile verify --profile P --data F` probes the dataset for every claim and
reports drift. This is what stops a profile becoming the stale prose it replaced.

| Finding | Meaning |
|---|---|
| **error** | Claimed true, absent. A template will run and return nothing while looking correct. Exit code 1. |
| **warning** | Claimed false but present — templates are being refused unnecessarily. Or a bound role is unused. |
| **ok** | Confirmed against the data. |

The asymmetry is intentional: over-caution costs you a template, over-confidence
costs you a wrong answer.

### A profile is derivable

Adapting to a custom ontology should not mean editing templates. It means producing
a profile, and a profile can largely be derived from artifacts that already exist:

```bash
la-kg profile derive acme --type-mapping config/type-mapping-acme.yml -o profiles/acme.yaml
la-kg profile derive cp   --metamodel cloudplatform-metamodel.ttl --notation cp -o profiles/cp.yaml
```

Deriving from the converter's `--type-mapping` closes a loop worth closing: the file
that told the converter to emit `cp:Microservice` is the same information a query
needs to find it again, so the graph and the queries cannot disagree.

Output is a **draft**, and two things are never guessed:

- **Optional roles** (ownership, lifecycle, identity) — a mapping says what *may* be
  emitted, not what was.
- **`direct_rel_triples`** — a mapping declaring direct predicates does not mean the
  converter ran with the flag that emits them.

---

## 4. Repository layout

```
apm.yml  README.md  PROPOSAL.md  USAGE.md  ADAPTING.md  Makefile
bin/la-kg                         repository convenience dispatcher only
skills/linked-archi-source/       linked_archi_source, la-source, source contract
skills/linked-archi-profile/      linked_archi_profile, la-profile, assets/profiles
skills/linked-archi-connect/      linked_archi_connect, la-connect, raw adapters
skills/linked-archi-query/        linked_archi_query, la-query, assets/templates
skills/linked-archi-analyse/      orchestration instructions; no Python runtime
skills/linked-archi-validate/     SHACL/query orchestration; no Python runtime
fixtures/                         extracted real converter output
tests/                            behavior and ownership tests
```

Ownership is physical, not conventional. There is no authoritative root library and
no compatibility copy. A skill imports only its own package. Profile resolution and
raw execution cross skill boundaries through `schema_version=1` JSON subprocess
contracts, so installed siblings cooperate without sharing Python code. SPARQL safety
remains query-owned: connect delegates every raw execution to `la-query lint` before a
local store or endpoint sees the text.

---

## 5. The six skills

Method is separated from mechanism on purpose. Bundling both into one skill would make a user
who wants a catalogued query pay for the whole investigation protocol, and would put
execution inside the skill that decides what to investigate.

| Skill | Owns |
|---|---|
| `linked-archi-source` | Remote source resolution, credentials, policy, RDF verification, immutable cache and acquisition manifest. |
| `linked-archi-profile` | Discover, derive, verify, adapt. Custom ontology and taxonomy onboarding. |
| `linked-archi-connect` | Attach a dataset or endpoint; report what actually loaded through profile-agnostic raw transport. |
| `linked-archi-query` | Render, validate, execute, present. The template catalogue and the graph's traps. |
| `linked-archi-analyse` | Investigation method: framing, routing, budgets, evidence classes, output contract. |
| `linked-archi-validate` | SHACL through the converters; coverage-with-verdict; the quality questions SHACL does not answer. |

`linked-archi-analyse` delegates all execution to `linked-archi-query` and says so
in its `compatibility` field: on its own it can plan but not execute.

---

## 6. Standing contracts

The guarantees the package holds itself to, each enforced by tests rather than convention.

| Contract | What it means |
|---|---|
| Read-only enforcement | Every query is checked for update forms before execution, in the query owner and nowhere else. The checker's word-boundary patterns are IRI-aware — see A9 for why that is not obvious. |
| Typed parameters | User input is validated and quoted per declared type. Bare IRIs are accepted; `iri_path` exists for path-shaped values. No raw string substitution anywhere. |
| Reproducibility envelope | Every result carries the query, the dataset identity, the profile identity and version, and the caveats that applied. |
| Evidence model, output contract, analysis patterns, safety | An investigation states what class of evidence each claim rests on, and what the graph cannot tell you. |
| A test case per template, or the build fails | A catalogued template with no fixture case fails the suite, and a gated template must also declare `requires:` and name an alternative. |
| Frontmatter validation | All six skills are checked in CI for a valid Agent Skills manifest. |
| Show the query; attach provenance; empty is a finding; the graph is not the enterprise | The answering rules. An empty result is reported as a measurement with its scope, never as an absence of fact. |

Adding `profile_id` to the envelope is small and load-bearing: a result produced
under one vocabulary binding and read under another looks reproducible and is not.

---

## 7. Fixtures: extracted, not authored

`fixtures/base.trig` contains only real quads from real conversions; only the
*selection* is ours. That matters more than it sounds. A hand-written sample is written to
match the queries, so a template suite passing against one proves the author was
self-consistent and nothing about the graph — which is exactly how a wrong vocabulary
survives a green build.

Four converter-data fixtures: `base.trig` (3559 quads, 17 graphs, default converter flags),
`augmented.trig` (3616 quads, 19 graphs, plus enrichment and one deliberate bridge defect),
`flat.ttl` (3559 triples, no graph identity — what Turtle output collapses to, and
the shape in which a scoped query silently returns nothing), and
`converter-1.3.trig` (313 quads, 4 graphs, real output committed verbatim).

The last one is a second graph *layout*, not a newer version of the first: model
resources in their own `graph/model`, membership as a direct `arch:inModel` edge,
and a semantic graph partitioned per input as `graph/semantic/{repo}/{path}`. Both
layouts are stamped with the same converter version, which is why fixtures here are
identified by shape and `tests/test_fixtures.py` asserts the shape of each one.
Extraction proves a fixture was true of *some* build; only an assertion pins which.

Every selection rule in `fixtures/build_fixtures.py` exists because a template
returned zero rows without it. All 46 templates return rows against `augmented.trig`
paired with the published vocabulary fixtures: a template returning nothing is one the
suite cannot distinguish from a broken one. Details in
[fixtures/PROVENANCE.md](fixtures/PROVENANCE.md).

The RDF 1.2 bridge (`rdf:reifies`) is specified by the core ontology and extracted
from real converter output. Current converters write direct triples and their bridges
by default wherever the relationship class publishes an unqualified predicate; current
BPMN connectors are included. `--no-emit-direct-rel-triples` suppresses both. Earlier
descriptions of the bridge as opt-in or authored enrichment no longer describe these fixtures.

The **mapping is extracted** too: the
class-to-predicate pairs come from `arch:unqualifiedForm` in the ontologies
themselves, harvested into `fixtures/unqualified-forms.json`. `arch:unqualifiedForm`
is schema-level by declaration — core says to use it on schema definitions only, never
on instance data — so harvesting it from the ontology rather than expecting it in
converter output is correct, not a workaround. That distinction matters because the
mapping is irregular — `am:Serving` → `am:serves`, `am:Flow` → `am:flowsTo` — so the
obvious lowercase-first rule would have invented predicates that do not exist. Classes
whose ontology declares no unqualified form get no bridge, so missing-term findings need
vocabulary context. The augmented fixture deliberately removes one C4 bridge to retain
a real integrity defect; unasserted, unlinked proposals are excluded from the audit.

---

## 8. Progress

### Work items

| # | Item | Status | Evidence |
|---|---|---|---|
| 1 | Harvest ground truth from real converter output | Done | Appendix A |
| 2 | Repo skeleton, licence, APM manifest, Makefile | Done | `make help` |
| 3 | Profile artifact and loader | Done | 33 tests |
| 4 | Query-owned catalog, render, validate, envelope | Done | behavior tests |
| 5 | Connect-owned raw local and endpoint adapters | Done | executed against real output |
| 6 | Distinct CLIs, profile derivation, JSON contracts | Done | subprocess contract tests |
| 7 | Template library and catalogue (44) | Done | `tests/test_templates.py`, every template executes |
| 8 | Fixtures in three modes | Done | `fixtures/PROVENANCE.md` |
| 9 | Six SKILL.md files and 9 references | Done | `make skills` |
| 10 | Test suite and skill validator | Done | test suite passes |
| 11 | This document | Done | — |
| 12 | README, USAGE, ADAPTING | Done | 3 files, all links resolve |
| 13 | End-to-end verification | Done | §9 |
| 14 | Strict per-skill ownership and isolated installs | Done | 15 packaging tests |
| 15 | RDF 1.2 `rdf:reifies` as a gated capability | Done | 14 tests, 3 templates |
| 16 | Verified HTTPS, Git and optional GitLab MCP source acquisition | Done | source smoke checks and strict contracts |
| 17 | Load cost made visible (`load_ms`), selectable store modes, and `query batch` | Done | 45 tests, `references/store-modes.md` |
| 18 | Meta/converter alignment: asserted traversals, derivations, layer crossings and audience names | Done | D34; `tests/test_alignment.py`; 59 bundled questions checked against upstream examples |
| 19 | Complete test dependencies and an early interpreter check | Done | `tests/requirements.txt`, `tests/check_dependencies.py`, `tests/test_dependencies.py` |
| 20 | Release instructions, annotated tags and optional local archive build | Done | [CONTRIBUTING.md](CONTRIBUTING.md#releasing), `make release-check` guidance |

Items 14–16 came from review after item 13 had passed. They are worth recording as
evidence about the process rather than only the product: item 14 was a real defect
that a green build had hidden, item 15 was a stated non-goal that turned out to be
feasible once measured, and item 16 added a new trust boundary rather than teaching
connect to download arbitrary bytes.

Item 17 came from use rather than review, and its shape was decided by measurement that
partly said no — see D19. The reportable part is that the cost it addresses had been
invisible: `elapsed_ms` timed only execution, so a query on a large aggregate was reported
in single-digit milliseconds while the load it depended on took seconds. Nothing was wrong
with the number; it was answering a narrower question than anyone reading it assumed.

### Corrections

Each fact in §2 is pinned by a test that fails if it stops being true.

| Fact | Regression test |
|---|---|
| F1 the vocabulary is published, guesses are wrong | `test_no_template_carries_its_own_prefixes` |
| F2 graph scoping is a profile decision | `test_the_graph_scoping_defect_is_measurable` |
| F3 asserted traversals and qualified-resource readings are distinct | `tests/test_alignment.py::TestRelationshipRequirements`, `tests/test_reifies.py::TestGating` |
| F4 there is no validation graph | `test_default_profile_refuses_exactly_the_unsupported_templates` |

### Defects found and fixed during construction

Found by building and testing, not by review. Each is a case where the obvious
implementation silently returned nothing.

| Defect | Where | Fix |
|---|---|---|
| Graph-variable collision: two scopes both bound `?g`, requiring one graph IRI to end in two suffixes at once | `render.py` | Role-derived variables `?g_semantic`, `?g_provenance`; `{{GRAPH_VAR:role}}` directive |
| Same-role collision: two lookups on `semantic` forced both into one graph | `core/identity-audit` | Numbered alias `semantic2` opens an independent scope |
| Seven chained `OPTIONAL`s in a scope with no required triple returned every column unbound | `core/provenance` | One scope per lookup, each with a required triple |
| `dct:isPartOf` traversal to the model works for BPMN, breaks for C4 | `core/provenance` | Find the model by co-location in the same semantic graph |
| `dct:source` on the model (BPMN/C4/Backstage) versus on the `prov:Entity` (ArchiMate) | `core/provenance` | `UNION` over both, `SELECT DISTINCT` |
| Placeholders inside comment headers were being substituted | `render.py` | Comment-aware substitution, shared with the read-only checker |
| `extends` resolved only beside the profile file, so a project-local profile could not inherit | `profile.py` | Sibling first, then the profile skill's bundled `assets/profiles/` |
| Wildcard property path was unbounded traversal in disguise | `core/dependents-direct` | `iri_path` parameter type, capped alternation |
| A capability-gated template offered no alternative | `core/provenance` catalogue entry | Found by `test_gated_templates_offer_an_alternative` |
| **D-11.** Shared root runtime broke when a skill was copied alone | packaging | Move each module and asset to its sole owning skill; test isolated copies |
| **D-12.** Generated common payload duplicated safety/runtime code across every skill | ownership | Distinct packages and executables; JSON subprocess delegation, no cross-skill imports |
| A `FILTER NOT EXISTS` alone in a UNION branch left `?rel` unbound, because a FILTER is scoped to its own group's pattern — 4 rows reported where 6 were correct | `core/reifies-audit` | Anchor the branch with a required triple pattern |
| Hoisting the shared `arch:source`/`arch:target` patterns above a UNION made both disagreement branches match nothing and report a clean bridge | `core/reifies-audit` | Every UNION branch is now self-contained |

The last two are the same root cause as the `core/provenance` defect above: **a group
with no required triple pattern binds nothing, and a FILTER over unbound variables is
simply false.** Three instances now, each found by a test rather than by reading, and
each one had produced a plausible-looking empty or short result. Swept all 28
templates for the pattern afterwards; no others.

D-11 and D-12 established the current packaging rule: tests must execute owner skills
from isolated copies, not only from the repository, and no generated/common Python
payload may exist. `tests/test_packaging.py` hashes Python files across skills, checks
exact asset ownership, verifies root compatibility paths are absent, exercises each
owner's independent commands, checks missing-companion diagnostics, and runs profile
verification plus query execution from copied sibling skills.

### Known limitations

- **`apm install` has not been exercised end to end.** The manifest is validated against the
  normative [OpenAPM v0.1 schema](https://microsoft.github.io/apm/specs/schemas/manifest-v0.1.schema.json)
  and the package uses the documented `skills/<name>/SKILL.md` layout, which APM installs by
  promoting each nested skill. Packaging behaviour is covered by isolated-copy tests and the
  committed tree is itself the artifact — but no run of `apm install` against this package has
  been observed, because APM is not installed in the environment it was built in. **The first
  thing to do on release** is `apm install` it into a throwaway project for each target that
  matters and confirm the skills land.
- **`keywords:` is carried but not interpreted.** The v0.1 schema sets
  `additionalProperties: true`, so the key is legal and preserved verbatim; it is not one of
  the schema's declared properties, so nothing is promised about how a registry renders it.
  The sanctioned route for genuinely custom metadata is an `x-` prefixed key.
- **The package layout is not symmetric between `apm pack` and `apm install`.** Root
  `skills/<name>/` is a supported install source, but the authoring guide recommends
  `.apm/skills/<name>/` for marketplace publishers because that is the only layout both
  commands source from identically. Direct installs and Git-ref installs work as-is; revisit
  the layout before publishing to a marketplace or a REST registry.
- **pyoxigraph has no native query timeout.** The query owner bounds local execution
  in a child process with a deadline and memory watchdog, covered by
  `tests/test_local_bounds.py`. A `LIMIT` alone is not a work bound; costly query
  structures remain an open performance finding in B5.10.
- **Fixtures are not byte-stable.** Blank nodes regenerate per conversion. Assert on
  shape and counts.
- **Layer crossing needs the matching ontology.** Both implementations of
  `notation/archimate/layer-crossing` follow asserted direct triples and classify
  endpoints through the ontology's class hierarchy. The template requires attached
  vocabulary; the model question checks its metamodel. See D34 and B5.11.
- **`linked-archi-mcp` is not integrated.** The server sitting alongside this package is
  built on a vocabulary that no longer matches: `store.ts` declares
  `https://meta.linked.archi/archimate#` and its `get-relationships` tool uses the withdrawn
  `arch:relSource`. It needs the same profile treatment before it could be wired in as an
  optional adapter. See D17 for why that is not planned.
- **`rdf:reifies` needs a SPARQL 1.2 engine.** Current converters write the bridge
  alongside direct triples by default; `--no-emit-direct-rel-triples` suppresses both.
  Three templates use it
  and are refused unless the profile sets `capabilities.rdf_reifies`. That flag carries two
  claims at once — the dataset has the bridge, *and* the engine parses `<<( s p o )>>` —
  because on a SPARQL 1.1 endpoint the syntax is a parse error rather than an empty result.
  pyoxigraph 0.5.9 supports it; many endpoints do not. The same gate governs whether
  `verify` may look inside a triple term to settle `direct_rel_triples`.
- **A triple term is not an asserted triple, so the bridge cannot replace direct
  triples.** `?s am:serves ?o` matches nothing in a reified-only dataset, and property
  paths do not traverse triple terms. `core/neighbours-reified` is therefore one hop
  only, and `core/dependents-direct` still requires `direct_rel_triples`. Measured,
  and asserted in `tests/test_reifies.py`.
- **`arch:unqualifiedForm` is read from a committed extract, not live.**
  `fixtures/unqualified-forms.json` holds 104 pairs harvested from the ontologies;
  refresh it with `build_fixtures.py --refresh-forms` when the ontologies change.
  Nothing detects staleness automatically.

### Platform limits

Distinct from the limitations above: these cannot be fixed inside the package at all.
Recorded so effort is not spent trying, and carried here from the agent-usability plan when
that plan was retired.

- **Activation does not expose the skill's absolute install path.** Kiro loads skill content
  by name; the body cannot know where it lives. Everything available is mitigation — the
  `python3` bootstrap snippet in each `SKILL.md`, each owner's `doctor`, steering, or a
  consuming project's own agent with resolved paths.
- **There is no skills registry** mapping name to real path. That is a Kiro feature request,
  not a package change.
- **There is no skill-to-skill invocation API and no dependency resolver.** Cross-skill work
  stays instruction plus a published subprocess contract, which is why each owner has one.
- **A stale skill generation elsewhere on disk can shadow the right one.** Not preventable.
  Each `doctor` echoes its version so it is at least detectable.

### Open work

Two items, carried here from the converter-1.3 revalidation plan when that plan was retired.
Everything else it tracked shipped; these did not, and this is now the only record of them.
Neither is damage control — the "unsafe pass" that made that plan urgent is gone.

**O1. Ontology and metamodel acquisition.** *A feature, and it should be scoped as its own
proposal rather than carried as a bullet here.*

State the position honestly: none of this exists. `derive --metamodel` parses **one local
file's direct declarations**. It does not follow `owl:imports`, does not load a referenced
ontology corpus, and there is no `metamodel/*` template family.

Do the boundary work before the fetching. The source owner already has the hard parts —
HTTPS and Git verification, host allow-lists, size and time limits, digests, pinned manifests,
offline reuse, fail-closed exits. Ontology acquisition should be **a source kind, not a new
mechanism**, and `owl:imports` traversal must be bounded and pinned or it is an unbounded
fetch of whatever a document happens to name.

Only then the `metamodel/*` templates — modules, taxonomy tree, viewpoints, cross-mappings,
asserted-vs-derived, deliverable template — each with a catalogue entry, gating and a fixture
floor like every other template. And a genuinely **non-Linked.Archi fixture**, without which
"adapts to a custom ontology" is an untested claim. This is the largest item here and the one
most likely to be descoped; say so rather than half-building it.

Touches `skills/linked-archi-source/`, `skills/linked-archi-profile/`, and possibly
`assets/templates/metamodel/`.

~~**O2. Notation presence as a runtime gate.**~~ **Done**, as **D22**. `notations` was
metadata: a question about BPMN against a dataset holding no BPMN model ran, joined nothing
and answered with an empty table. Presence is now a claim a profile carries, measured by
`verify`, reported by `recommend`, and enforced as a refusal.

One deviation from the wording above, and it made the change smaller rather than larger: the
gate is **not** a new `requires` key. Every notation template already declares
`notation_namespace` for **D20**, so the presence check rides that same field and no catalogue
entry changed. A `requires.notations` key would have needed new branches in two parsers and a
third validator, and would have let a new notation template opt out of its own gate — which
**D20** deliberately made impossible.

---

## 9. Verification

`make check` runs what CI runs: a dependency preflight, the skill validator, then the suite.
Install `tests/requirements.txt` into the selected Python environment first. It includes
the local RDF engine, query parser, SHACL validator and development-only schema validator.
Missing packages stop the Make test targets before discovery with an installation command
for that interpreter, rather than producing misleading skips and unrelated test failures.
The setup is documented in [CONTRIBUTING.md](CONTRIBUTING.md#before-you-start).

The latest complete runtime check for 0.11.0, on 2026-11-08, produced the results below.
Counts and fixture shapes from earlier audits in the appendices remain historical evidence.

| Check | Result |
|---|---|
| `make skills` | 6 skills valid, 0 problems |
| `make check` | 1021 tests, 0 failures, 0 skipped in the fresh project virtual environment; 6 skills valid |
| `make verify` (default profile / `base.trig`) | 0 errors |
| `make verify-curated` (curated profile / `augmented.trig`) | 0 errors |
| `query batch` against separate `query run` commands | identical `rows`, `query_id`, `truncated` and `row_count`; load paid once |
| Store modes `memory`, `cached`, `readonly`, `refresh` | same quad and named-graph counts from each; a changed input rebuilds rather than serving a stale store |
| `la-query catalog list --profile linked-archi-default` | 44 templates plus bundled model questions; availability and refusal reasons are profile-specific |
| `la-query catalog list --profile curated-store` | All 46 templates available; bundled question requirements are checked separately |
| All 46 templates against `augmented.trig` and paired vocabulary fixtures | every one returns rows |
| Exit-code contracts | 9 of 9 |
| Owner skills copied alone to temp directories | independent commands run with `PYTHONPATH` scrubbed; combined siblings execute |

---

## 10. Decision log

Decisions worth not relitigating without new information.

**D1. Roles, not terms, in templates.** The single change that makes both the
vocabulary correction and custom-ontology support possible. Cost: one level of
indirection when reading a template.

**D2. Capability gating over best-effort execution.** A refusal is more useful than
an empty result. Cost: a `requires` block per template, and the risk of an
over-cautious profile refusing something available — mitigated by `verify`
reporting "claimed false but present" as a warning.

**D3. `partial` as a third capability state.** Reality is not binary: the views
graph exists for some models and not others. Without it, `views_graph` would have to
be `true` (and mislead) or `false` (and refuse working templates).

**D4. `use_default_graph_as_union` left off in the local adapter.** Turning it on
would make unscoped queries work and thereby **mask F2**. The profile's
`named_graphs` setting has to mean something.

**D5. Graph variables derived from the role.** A single `?g` is simpler and
unsatisfiable across two scopes. The numbered alias handles two independent scopes on
one role.

**D6. Fixtures extracted from real output, not authored.** An authored fixture is written to
satisfy the queries under test, so it cannot detect a vocabulary that does not exist. See §7.

**D7. Method separated from mechanism.** `analyse` and `query` install independently.
Query owns execution; analyse owns investigation and orchestration. Analyse originally
needed query for all useful work; D16 adds standalone planning and bundling with reduced
metadata, while execution still requires query and its companions.

**D8. No mandatory MCP dependency.** The package works
against local files, verified HTTPS/Git artifacts, or an endpoint. GitLab MCP is an
optional agent-mediated source: a consuming deployment supplies its trusted server,
credentials, and an independently trusted SHA-256. The source runtime authenticates
the pending constraints, verifies the staged bytes against that digest, and records
the commit only as MCP-reported because it cannot prove commit-to-blob membership.

**D9. Derivation produces a draft, never a verified profile.** Deriving what can be
derived and *reporting* the rest is what keeps the output honest. Guessing an
optional role is how a confident empty result gets built.

**D10. Runtime and assets have strict per-Agent-Skill ownership.** Source owns remote
identity, acquisition policy, RDF verification, cache and manifests; profile owns
profile loading/derivation and committed profile assets; connect owns local discovery
and raw transport adapters; query owns catalog/render/read-only validation/envelopes
and committed template assets; validate owns in-process SHACL execution, coverage
measurement and report reading; analyse owns pattern routing, planning and bundling, and
owns no execution path at all. See D15 and D16.

There is no root compatibility runtime and no generated common payload. Each owner has
a distinct executable and package name. Operations that cross ownership boundaries use
explicit subprocess delegation with `schema_version=1` JSON on stdin/stdout. Source
returns connect target v1 and accepts no query text. Profile is the only component
that loads inheritance and expands vocabulary terms; query consumes its normalized
`ResolvedProfile` snapshot. Connect submits all query text to query-owned lint before
backend access and returns backend-neutral raw results; query owns the auditable
envelope and presentation.

This matches Agent Skill installation semantics directly: every committed skill folder
is the installable artifact, so `git clone && cp -r skills/*` works without a build
step. Missing companions are explicit and name the required skill rather than borrowing
its runtime.

**D12. `rdf:reifies` is a role, not a new render directive.** A directive was
considered and rejected. `rdf:reifies` is a vocabulary *term*, which is precisely what
the role mechanism exists to bind (D1), and the `<<( s p o )>>` pattern is SPARQL 1.2
*grammar* — no more a vocabulary choice than `OPTIONAL` or `UNION`. A directive whose
only job is to emit fixed syntax would add indirection without adding adaptability.

The one real hazard is that an author reaches for the reifier shorthand
`<< s p o ~ r >>`, which *asserts* the triple and therefore matches nothing against a
reified-only dataset — silently, which is this package's signature failure mode. That
is guarded by `test_no_template_uses_the_asserting_reifier_shorthand` rather than by an
abstraction. A test is the cheaper guard when the risk is one specific mistake.

**D13. Remote acquisition is a source owner, not a connect adapter.** Downloading a
static RDF document or resolving a Git ref owns credentials, redirects, network
policy, mutable identities, cache and checksums. Connect owns local RDF loading and
SPARQL endpoint transport. Source therefore materializes verified local files and
returns the existing connect target instead of teaching connect to fetch arbitrary
bytes. This also leaves query-owned safety as the only execution choke point.

**D15. Validate owns SHACL in-process, and never executes SPARQL.** Validation used to
be instructions that drove a converter's `validate` subcommand. That made the skill
unusable without a JVM and a converter install, and it promised metrics the converter did
not produce — evaluated and skipped constraint counts, which no part of that toolchain
emits. Validate is now a runtime owner: `la-validate` runs SHACL through `pyshacl`, so a
consumer needs one Python dependency and no converter, Java runtime or network access.

Three boundaries hold it in place. It measures **target-class coverage** and vacuity,
which are computable, and reports the constraint counts as explicit `null` rather than
inventing them. It **never executes SPARQL** — query keeps read-only enforcement, so there
is still exactly one place where that policy has to be correct, and a packaging test fails
if validate ever references a SPARQL or store API. And it **never bundles shapes**: the
ontologies and shape documents are published separately under their own licence, so
callers pass local files or acquire them once through the source owner.

Two capabilities follow from owning the runtime rather than shelling out. A **report
produced elsewhere** — a converter's output, a CI artifact, a published
`graph-shacl-report.ttl` — can be summarised directly, with coverage reported as
unavailable because a report records what was found and never what was checked. And a run
that **selected no focus node** exits `2` instead of `0`: a namespace mismatch otherwise
reports `sh:conforms true` over zero checked constraints, which every CI step and every
reader records as a pass.

Rejected: keeping it instructions-only (needs a converter, and cannot report coverage for
an existing report); bundling shapes (licence, and staleness); and letting validate query
the graph (a second read-only enforcement point). Model-quality questions no shape covers
stay with analyse's model-quality pattern, and the two descriptions were separated so they
stop competing for the same request.

**D16. Analyse owns planning and bundling, and never executes.** Analyse used to be
instructions only: it described a method and left every step to be assembled by hand. That
made the good parts optional. Deciding which templates to run, in what order, and against
which profile happened afresh every session, and the reproducibility envelope — "include all
the sources and queries" — depended on the agent remembering to keep one.

`la-analyse` now owns two operations and neither of them touches a dataset. **`plan`** routes
a question to an analysis pattern from `assets/patterns.json`, then emits the numbered
`la-query` commands in doctrine order with their purposes, parameters, stop conditions and —
when query is installed — each template's availability under the chosen profile. Refused
candidates are explicit decisions, with alternatives to assess rather than silently substitute
(D23); the earlier wording claiming automatic replacement overstated the implementation.
**`bundle`** consumes
the envelopes those commands wrote and assembles one artifact, refusing envelopes from two
datasets or two profiles, carrying truncation and caveats forward, and requiring every claim
except an unknown to cite a step.

Three boundaries hold it in place. It **never executes**: no store, no transport, no SPARQL,
and a packaging test greps the runtime for all three plus `validate_readonly`. It **never
imports another owner's package**: template metadata comes from running query's documented
`catalog dump`, and the profile-verification marker is read through the same
`$LINKED_ARCHI_STATE_DIR` path convention profile writes and query reads — a convention
shared by three owners and imported by none. And it **degrades rather than failing**: without
query, a plan is still ordered and still names templates, and says it is unannotated.

Rejected, **option A**: leave analyse as instructions. It keeps the package simpler and was
the status quo, but it leaves the two things worth automating — routing with real availability,
and assembling the evidence — as work nobody does under time pressure. Rejected, **option C**:
let analyse execute its own plan. One command would be nicer, and it would put read-only
enforcement, dataset identity and result provenance in a second place. D7 (method separated
from mechanism) and D10 (strict per-skill ownership) both survive option B and neither
survives option C.

**D17. No MCP wrapper in this package, and an existing SPARQL-passthrough server is the
reason.** Exposing the owners as MCP tools is the strongest available answer to bootstrap: an
agent would never resolve a Python path at all. It is still declined here, and the
`linked-archi-mcp` server sitting alongside is the evidence rather than the counterexample.

That server exposes a `query-graph` tool taking arbitrary SPARQL with a prefix block
auto-injected. Two things follow. It **skips every layer this package is**: no profile
resolves the vocabulary, no capability gating refuses a question the dataset cannot answer, no
read-only lint, no result envelope, no dataset identity. And its prefix table has **decayed
into silence** — measured against `linked-archi-default`, not one of its Linked.Archi
namespaces still matches: `c4:` points at `.../c4#` where the real namespace is
`.../c4/onto#`, `amate:` and `lix:` are similarly stale, and even `schema:` differs by URI
scheme. A query written against it parses, runs, and returns zero rows. Nothing tells the
caller the prefixes were wrong, which is precisely the failure mode this package was built to
remove.

So the tradeoff is not "MCP versus CLI ergonomics". It is that an MCP surface is **another
interface to version against the machine contracts** (G5), and the tempting shape for it — one
tool that takes a query string — is the shape that throws away the guarantees. D8 (no mandatory
MCP dependency) already holds; this extends it to say the package does not ship an optional one
either.

What would have to be true to build one: it wraps the **`_machine` contracts**, one tool per
owner operation, carrying the same `schema_version` and the same refusals; it exposes **no
SPARQL-string tool**; and it is versioned in lockstep with those contracts. That is a real
piece of work with a real maintenance cost, and the CLIs remain the reference interface either
way. A consuming deployment that wants it has the contracts documented to build against.

This also settles the open question in §11: **`linked-archi-mcp` should be retired, not
corrected.** Correcting its prefix table would fix today's silence and leave the design — an
unguarded SPARQL passthrough — intact, and its whole surface is replaced by the machine
contracts plus the query owner's catalogue.

**D18. A capability claim follows the runtime; it never precedes it.** A profile or skill
must not declare a capability before the code that provides it exists. Stated as a decision
because the alternative was tried: a claim written ahead of its runtime is indistinguishable
from a claim whose runtime regressed, and gating then refuses templates that would have
worked, or admits templates that return nothing. Every capability in
`assets/profiles/linked-archi-default.yaml` is probed by `verify` for this reason, and §8's
work items record the one case where the order was reversed.

**D14. Skills are sufficient; no package custom agent.** A custom agent is useful
when a deployment needs its own model, persona, context or tool/MCP permission
boundary. These six units are reusable capabilities and instructions, so a package
agent would duplicate orchestration and reduce cross-client portability. A consuming
project may define a restricted source-broker or architecture-analyst agent that
includes the skills and its approved MCP; that trust decision does not belong here.
APM can carry agent primitives, but this package intentionally includes only skills.

**D19. Store reuse is a mode the caller selects; batching is the fix that works.** Recorded
at length because the obvious optimisation is genuinely appealing, was implemented, and was
then measured into a smaller role than it looked like it deserved. Without the numbers it
will be proposed again as free speed.

Every owner CLI is its own process, so a session asking ten questions of one dataset parses
it ten times. pyoxigraph's RocksDB-backed `Store(path)` removes that: parse once, reopen
after. It works, and for a selective lookup it is close to two orders of magnitude faster.
It is **not** the default, because a disk-backed store does not query at in-memory speed.
Measured on one large multi-notation TriG aggregate:

| An aggregating template | Load | Query | Total wall |
|---|---|---|---|
| parse into memory | full parse | baseline | baseline |
| reuse a cached store | ~1/100th | roughly 3x | **~1.6x worse** |

The load saving is real and the query penalty is larger. Whether caching wins depends on how
much work the query does, which nothing can know before running it — so it is a mode a caller
selects knowingly (`memory`, `cached`, `readonly`, `refresh`), never a default applied on
their behalf. Modes refuse rather than silently falling back, so a benchmark cannot measure
the slow path and report it as the fast one.

Three routes to "in-memory speed without the parse" were also measured, and all three lose to
simply parsing the TriG again: reopening a cached store read-only and copying into memory
~2.5x, dumping to N-Quads and reparsing ~1.25x. The reader moves hundreds of thousands of
quads per second; no serialisation here beats it.

That redirects the problem rather than solving it. **The per-process parse is irreducible, so
the way to stop paying it repeatedly is to stop starting a process per query** — `la-query
query batch`, one invocation, one parse, several queries, measured at roughly 2.8x faster than
the same queries as separate commands. A resident process would go further and is not
implemented.

Two supporting decisions follow from this. `load_ms` is reported beside `elapsed_ms` rather
than folded into it, because they are not comparable work and a fast query on a slow load is
not a fast command. And only the first result of a batch carries `load_ms`: the load happened
once, so stamping every result would make one parse read as several and report more loading
than the wall clock contained.

Cache invalidation is the only part that could produce a *wrong* answer rather than a slow
one, so the key is deliberately conservative — ordered file list with each file's size and
mtime, the `lenient` flag, the pyoxigraph version, and a revision of the load semantics.
Stat data rather than content hashes, because hashing a dataset to decide whether to skip
parsing it gives back most of the saving. The accepted cost is that two spellings of one
dataset get two stores, which is what the byte budget bounds.

**D20. A notation template is gated on its vocabulary's namespace IRI, not on its notation
label.** The catalogue carried a `notation` field from the beginning and never consulted it,
which made it documentation. That is a gap rather than a nicety: a notation template names
that notation's terms directly - there is no role indirection for `bpmn:SequenceFlow` or
`c4:hasContainer` - so against a dataset without the notation it runs and returns nothing,
and nothing distinguishes that from "this model has no sequence flows".

The gate keys on a new `notation_namespace`, the vocabulary IRI, because neither of the
obvious alternatives identifies a notation. The **slug** is not identity: ArchiMate's profile
slug is `model`, since the converter's `--path-model` defaults to that and is configurable,
while the catalogue directory is `archimate` - gating on the label would have refused a
supported template against every bundled profile. The **prefix** is not identity either, and
A12 already records why: the converters emit both `archvis:` and `arch-vis:` for one
namespace. The IRI is versioned by construction, which is a second benefit: a profile
describing an ArchiMate 4 dataset binds `am4`, so a template written against `am` (3.x) is
refused rather than quietly returning nothing - the versioning the audit flagged in
`notation/archimate/layer-crossing`.

Every template declaring `notation` must declare the namespace, enforced by a test, so a new
notation template cannot opt out of its own gate.

**D21. A capability is measured for coverage, not for presence, wherever coverage can differ.**
`TRISTATE` and the "partial warns rather than refuses" gate were already in place; what was
missing was verification that could ever *recommend* `partial`. The probe asked "does this
dataset have the bridge", answered yes, and told the operator to claim `true` - which
overstates every dataset where coverage differs. Current converters emit bridges by default
where a published direct predicate exists, but older output, disabled direct triples and
relationship classes without a mapping can still leave an aggregate store partly bridged.

Implemented for `rdf_reifies` as two static ASKs - one for presence, one for a qualified
relationship lacking a bridge - because the probe batch is planned against a stub and must
not branch on a probe result. Both together mean `partial`, and a measured `partial` outranks
a claim in either direction: `true` promises completeness the data lacks, `false` refuses
templates the data can partly answer. `examples/curated-store` now claims `partial`, which is
what its own comments always described.

The same two-ASK shape extends to `views_graph`, `view_geometry` and `element_lifecycle`,
which are all documented as partial and still probed existentially. Not done here, so their
`partial` claims are accepted rather than confirmed.

**D22. Whether a notation is DECLARED and whether the dataset HOLDS any of it are two facts,
and only the second decides whether a template can answer.** **D20** gated a notation template
on the vocabulary its profile binds, which catches the wrong-dataset case only when the profile
was narrowed to match. The common case is the opposite: a profile declares every notation
Linked.Archi publishes — the default one declares six — and the dataset holds two. Every
template for the other four then ran, joined nothing, and returned an empty table, which reads
as "this model has no gateways" rather than "there is no BPMN here".

So a notation spec may carry `present: true | false | partial`, a claim about the dataset in
exactly the sense a capability is, gated the same way: `false` refuses, `partial` warns, `true`
changes nothing. It lives inside the notation spec rather than in a top-level list because
notation maps merge key by key on inheritance, so a child profile can record presence for one
notation without restating the parent's set — the same reason the gating test has to narrow a
resolved snapshot instead of authoring a child.

**Unstated means unknown, and nothing is refused on an unknown.** That is what makes this
safe to add to a released package: every profile written before the key existed behaves
exactly as it did, and the 796 tests that existed before this change passed against it
unmodified. It also matches `_verify_capabilities`, which never contradicts a claim on the
strength of a probe that could not answer.

Presence is a **warning** in `verify`, never an error. Only an error moves the exit code, and
no dataset is obliged to hold all six notations the default profile declares — an error here
would make every bundled profile fail verification against every real store. `_verify_metamodel_pairing`
made the same call for the same reason. The finding carries no `fix` pair either, because
`emit_fix_profile` splits a fix key once and can write `capabilities.<name>` but not
`notations.<slug>.present`; the message names the edit instead.

Found while building it, and the reason the pass measures with a UNION rather than a scoped
ASK: `_verify_metamodel_pairing` asked its `declared` question inside `GRAPH ?g` only. Turtle
carries no graph identity, so on a flattened dataset every notation answered absent, every
branch below was skipped, and the pass reported "every metamodel the data declares has its
manifest attached" about a dataset it had not managed to look at. Fixed there too.

**D23. Pay for the question, not the entire investigation protocol.** The method/mechanism
split in D7 and D10 is a performance boundary as well as an ownership boundary. Render-only
work needs profile-resolved template metadata, not orientation queries. One bounded lookup
needs its inputs and evidence, not every analysis pattern. An investigation still belongs to
analyse: framing, orchestration, dependencies, budgets, interpretation and the final answer
must not migrate into query to make the entry instructions shorter.

The two skill entrypoints now route those cases before loading depth. Graph-shape rules,
read-only enforcement, scope, refusal handling and evidence attribution remain mandatory;
mode-specific execution and bundling details move to conditional references. The full query
remains in every saved envelope. Ordinary template answers can cite the template, parameters
or query hash and that artifact, matching analyse's output contract; render-only, adapted and
ad-hoc queries still show their SPARQL. This reduces repeated context, not auditability.

`catalog dump` gains repeatable template, stage and notation filters, preserving every field
and gate verdict for selected entries and leaving the unfiltered version-1 document unchanged.
Analyse asks for its shortlist in one subprocess, with fallback for older query installations.
`query run|literal -o FILE --preview` writes the exact full envelope and prints bounded TSV
with warnings, truncation and citation. Batch preview does the same per entry; batch-level
output remains a summary, so each evidence entry needs its own `out`. Display caps never
change saved evidence, query hashes or query truncation.

Planning no longer defines every resolved term automatically. Definitions are requested by
the question or `--definitions`, and the analyst adds them when ambiguity or pattern semantics
require them. Refused candidates move out of executable steps into explicit `decisions`,
retaining reasons, alternatives and semantic limits. No alternative is automatically assumed
equivalent. Version 1 keeps the existing step fields and string command representation;
dependencies, unresolved parameters, review status, decisions and batch manifests are additive.
Placeholder commands remain candidates, not executable instructions. Query budgets count query
steps, not refusal decisions, and remain advisory.

Independent, fully bound steps can share a query-owned batch (D19). Fresh orientation is the
first batch; later batches require review of their prerequisites. Unknown availability,
unbound parameters, unresolved decisions and over-budget steps cannot enter a manifest.
An explicit data path or endpoint is required for emitted batches. The CLI can write manifests
with `--batch-dir`, but neither it nor the machine planner executes them. Sequential pattern
review barriers remain: batching cannot erase a judgement that determines the next query.

Rejected: trusting a verification marker or equal filenames to skip fresh orientation. Current
dataset identity does not prove revision freshness. Also rejected: removing refusal/provenance
metadata, truncating saved artifacts, switching the default store mode, importing a sibling's
runtime, or making analyse an executor. Those trade correctness or ownership for apparent speed.
Tests cover unchanged filtered entries and envelopes, preview caveats, dependency barriers,
refusal decisions and generated-manifest execution through query followed by analyse bundling.
Output-size reductions are measurable; they are not claims about billed model tokens or a
universal latency multiplier.

The maintainer harness `tests/benchmark_queries.py` makes those measurements repeatable,
through existing owner CLIs rather than imports or a new execution route. Full/filtered
metadata, render-only generation, JSON/saved-preview lookups and separate/batched orientation
are measured on identical inputs, with analyse planning timed separately. It executes only
the two known ready orientation templates, never the remaining investigation automatically.
The default fixture is labelled test-only; custom data requires a supplied term and profile
selection remains the caller's responsibility. Data hashes and resolved-profile snapshots
are compared before/after; complete result evidence must agree before timings are reported.
Temporary artifacts cannot mask missing writes, and each batch entry keeps its own caveats.
Medians and samples report output bytes and top-level CLI calls, not invented token counts
or nested subprocess counts. Isolated verification state, explicit memory stores, preserved
resource bounds and alternating order reduce contamination without claiming cold-cache or
end-to-end agent performance. No skill runtime or public contract changes for this harness.

**D24. Endpoint syntax and transport are measured separately from dataset coverage.** The
ArchiSurance converter-backed snapshot carries RDF 1.2 triple terms. Choosing an RDF4J
server does not make the client capable of reading them: the HTTP adapter previously rejected
structured triple-valued JSON bindings, and remote profile discovery conservatively skipped
destructuring even when a server supported it.

Connect now validates the recursive JSON term structure and preserves triple terms in the
existing string-cell contract, including nested literal annotations. Versioned result media
types have unversioned fallbacks. No raw-result field changes meaning and no cross-skill
runtime import is introduced.

The additive `capabilities` public command and version-1 machine operation perform one
bounded, query-owner-linted known-answer probe. It checks construction, accessors and
structured JSON serialization, plus parsing of a false-filtered variable triple-term pattern.
The latter deliberately does not read application data and does not prove real-data matching
or persistence. A positive report is therefore named `triple_terms`, never "fully compliant
SPARQL 1.2". Wrong answers and syntax/negotiation refusal mean not verified; network,
authentication and malformed-result failures remain errors.

Profile `recommend|verify --probe-endpoint` opts into that operation once before planning its
normal batch. Successful syntax probing permits investigation of reification coverage; it
does not assert that bridges exist, change profile claims or bypass profile verification.
Without the flag the current conservative remote behavior remains. Ordinary queries and
constructors never probe implicitly, which preserves D23's latency boundary. Capability
reports are not cached as permanent facts about a mutable endpoint. Analyse continues to
own investigation/orchestration, query read-only policy and execution envelopes, and connect
transport. Server import/restart/export and actual answer equivalence belong in the E2E
fixture tests, not in a transport unit test.

**D25. Cross-notation routing has a conservative notation-name fallback.** In the first
converter-backed agent trial, a question naming ArchiMate, Backstage, LeanIX and BPMN matched no
phrase trigger. The agent read the pattern index and replanned with explicit
`--mode cross-notation` before it could investigate. The routing table now declares notation
names for that pattern. Only when no ordinary trigger matches does a question naming at least
two distinct notations select it. One named notation cannot trigger it, an explicit mode still
wins, and impact or coverage wording still has its original precedence. This changes analyse
planning, not query execution or review barriers. The observed baseline has real client token
telemetry and source-grounded answer checks, but one run does not demonstrate a latency or token
saving; paired agent trials remain required by `INVESTIGATION-PERFORMANCE-PLAN.md`.

**D26. Resolve what the question names, not the word “model” alone.** A bounded ArchiSurance
pilot asked for exact records named “General CRM System” in models. It selected
`core/resolve-model` first and returned matching model titles rather than the requested
ArchiMate, Backstage and LeanIX architecture elements. Query and analyse guidance and the
catalogue now distinguish an element *inside* a model from the model container itself.
`core/resolve-element` remains the route for the former, even when prose calls it a “model
record”; `core/resolve-model` serves the latter or a plausible model name after zero concept
matches. This is a routing clarification, not a new resolver, query executor or identity
claim. The diagnostic pilot is not evidence of measured performance improvement.

**D27. Preserve answer coverage across question clauses before widening audits.** The
five-pair converter-backed investigation comparison found a candidate run that used all twelve
queries on orientation, resolution, broad identity audits and related detail, then reported
the BPMN API-ownership clause unresolved. That statement was honest about its executed
evidence, but the verified dataset had a source-grounded 21-row join the run never queried.
The candidate removed manual cross-notation routing overrides, yet passed only four of five
answer-quality checks and had higher observed median wall time and input tokens. Routing
alone is not a performance or answer-quality win.

Analyse now asks for a claim-to-evidence checkpoint before optional or wider audits. Its
cross-notation plan explicitly says that its templates cover authored correspondence, not
every clause, and its stop conditions close only the identity-dependent claim. Other clauses
continue with their own evidence or a justified limitation. A relevant supplied or
project-local query can be inspected as a candidate when the template shortlist is insufficient,
but it establishes nothing until validated and executed by query. This is guidance and an
additive plan note, not a natural-language clause parser, automatic query runner or guarantee
that a missing relationship exists. Query remains the sole read-only executor; budget and review
barriers stay advisory and unchanged. Focused tests check the compound-question plan and
unchanged query shortlist. A separate five-pair agent comparison against the frozen
pre-D27 skills tree finds all five D27 answers manually defensible and exact on the
source-grounded 21-row process contract, versus four of five manually defensible and
three exact baseline answers. Median measured input tokens fall from 696,187 to 542,727
(22.0%), lower in all five pairs. Median wall time is effectively flat (255,268 versus
253,593 ms), with substantial variance, so no stable latency gain or attribution to this
single instruction change is claimed. The original failed-credit attempt is retained but
excluded from completed-run medians; raw evidence and caveats are recorded in
`INVESTIGATION-PERFORMANCE-PLAN.md`.

**D28. Downstream composition and query extension do not mutate installed skills.** A
consumer can pin its own graph and profile, install only the four skills needed for
analysis and querying, and keep its own query catalogue beside its model. External
catalogues are opt-in with `--catalog PATH`, never discovered from a working directory;
their names must not replace bundled entries. Template files are resolved within their
own catalogue directory. Query retains profile gating, rendering, read-only checks,
execution and envelopes for both bundled and external entries. The consumer owns tests
for external entries: the upstream one-fixture-test-per-template invariant applies to
the bundled catalogue, not to arbitrary project data. A catalogue path is a trust
decision, not a sandbox for third-party SPARQL. Registering a query does not extend
`la-analyse`'s pattern routing or cause automatic execution; investigation and
orchestration remain with analyse, and query remains the sole executor (D7, D10, D23).

**D29. Published SKOS schemes have distinct evidential roles.** A metamodel manifest
declares notation taxonomies and viewpoint libraries, but declaring an IRI does not
load its triples. Profile derivation preserves exact scheme IRIs (including `#`) and
records the viewpoint resources/catalog; operators explicitly attach the matching
vocabulary and verify the pairing. Instance classifications are assertions in the
semantic graph (`core/resolve-concept` → `core/classified-by`). A notation taxonomy
instead groups OWL types in the vocabulary graph (`core/resolve-vocabulary-concept` →
`core/elements-by-category`), and its scheme IRI stays in every result. A viewpoint
catalog describes prescribed palettes and audiences (`core/viewpoint-catalog` →
`core/viewpoint-detail`), while `core/views` reports actual diagrams and SHACL alone
judges conformance. Analyse routes these question intents and reviews ambiguity;
query remains the only executor. Catalog shortlist and detail facets avoid a
multi-valued cross-product that would waste rows and model tokens.

**D30. A step waits for what it needs, not for whatever was listed before it.** D23 kept
"sequential pattern review barriers" so that batching could not erase a judgement that
determines the next query. The planner implemented that as a chain: every pattern step
depended on the one before it, whether or not it needed that step's evidence. An agent that
follows a plan pays one model turn per review round, and every turn re-sends the whole
context, so a parameterless discovery query queued behind unrelated steps costs a turn and
buys nothing. In the D27 trials input tokens, not query execution, dominated cost.

Prerequisites are now derived. A pattern step waits for orientation, for the earlier steps
that supply its placeholders (`PARAMETER_PRODUCERS`, the same knowledge as the placeholder
text), and for any order its pattern declares in `assets/patterns.json` as `after`. `after`
records the judgements no parameter shows, each stated in the pattern's own file: neighbours
before dependents before transitive paths, an identity audit before a label sweep, a resolved
model before its notation template, a confirmed population and predicate spelling before a
coverage gap, a discovered decision predicate before element detail. Anything that cannot be
attributed keeps the old barrier: a placeholder with no known or planned source, and
`core/provenance`, whose focus is whatever the answer rests on, wait for every earlier step;
an unannotated plan, which has no parameter names, keeps the chain. Each step carries its
earliest `round`; `depends_on` drops prerequisites already implied by another. Batches group
by round and may span stages, so one load serves name resolution and the discovery that
needs no resolved name.

On the bundled profiles the twelve patterns need 0-3 fewer rounds each (impact 8 to 6, views
7 to 4; lifecycle and model quality 7 to 4 under `examples/curated-store`; traceability and
both taxonomy patterns are unchanged), and concern plans gain most - the published
questions informing one concern take no evidence from one another, so "Quality" falls from
9 rounds to 3. Lifecycle now lists `core/identity-audit` before `core/label-collisions`, so
the audit can hold the sweep back. Steps, parameters, refusals, stop conditions and the
budget are unchanged; no new step becomes executable early, because a step whose inputs come
from evidence is still unbound until that evidence is reviewed.

These are deterministic plan properties, **not** a measured agent saving. Whether agents run
a round in one turn, and what that does to input tokens and wall time, needs the paired
trials in `INVESTIGATION-PERFORMANCE-PLAN.md`. Rejected: running every fully bound pattern step
in round 2 regardless of method order (it would run a label sweep the audit makes
unnecessary, and a C4 template before knowing the model is C4), and inferring order from
catalogue stages (stage is a coarse category, not a dependency).

**D31. The text plan is for the model; the JSON plan is for programs.** The analyse
entrypoint recommended `--json -o plan.json`, which printed nothing, so an agent then read the
JSON: every field of every step, a descriptive placeholder repeated inside each command and
again beside it, identical orientation text twice, and a per-step command for steps a batch
replaces. That file is 10-12 KB for an impact question, and whatever an agent reads stays in
every later turn's input.

`plan -o FILE --preview` now saves the JSON and prints the text form, as `la-query query run
-o FILE --preview` does. The text groups steps by round (D30), shows a written batch instead of
its steps' commands, writes `<NAME>` in commands and lists each placeholder's source once,
prints a line shared by several steps once with their numbers, and drops the generic
"establishes" line. Nothing that governs execution is removed: every step, command not covered
by a batch, caveat, refusal decision, stop condition and placeholder source remains, which the
suite checks. An unwritten manifest is not offered as a command. The JSON plan, its commands and
`_machine plan` are unchanged; the shorter placeholder exists only in text. The impact plan
prints about 3.1 KB rather than 5.0 KB of the previous text form; output bytes are not model
tokens, and no agent-level saving is claimed until it is measured.

**D32. A shortlist costs a shortlist.** The query entrypoint sent an agent looking for an
unknown candidate to `catalog list --profile P --why`: every entry in every stage plus every
refusal, about 21 KB, most of it irrelevant to the candidate sought. `dump` could already be
narrowed by stage and notation; `list` could not. `list` now takes `--stage` and `--notation`
with `dump`'s rules (one shared filter), `--match` over name and purpose, and `--available`,
and `--why` explains only the refusals shown. The narrowed listing states how many of the
catalogue's entries matched, so a short list is not mistaken for a short catalogue, and an
unknown notation is an error rather than an empty list. `--available` hides refusals by
request only: a refusal names an alternative, and the default listing keeps showing them.
The grouped listing also stops repeating each entry's stage beside its stage heading. No
catalogue content, gate or machine contract changes.

**D33. An entrypoint carries rules and commands; its reasons live one link away.** Each
`SKILL.md` an agent opens stays in every later turn's input, and the D27 trials found the
two investigation entrypoints a substantial context source. The six entrypoints were 73.6 KB
together, and an investigation that also set up its dataset opened four of them.

Detail moves out of the entrypoints into references: dataset discovery, directory resolution
and the completeness warning to `connect/references/discovery.md`; what to do about each
`verify` finding to `profile/references/verify.md`; what to do when a fetch is refused,
negotiated wrongly or misses the offline cache, and what a manifest records, to
`source/references/acquisition.md`; model questions to `query/references/model-questions.md`.

A reference only saves anything if the entrypoint plus the reference, when both are opened,
stays smaller than the old entrypoint; otherwise an agent that needs the detail pays more than
before. So `verify.md` and `acquisition.md` keep only what an agent acts on - each finding with
its action, each refusal with its remedy - and do not repeat what `SKILL.md` says. The history
behind them (why negotiation asks for Turtle first, why `recommend` exists, why claims decay)
moves to the docs site, which is not part of an installed skill. Opened together, profile is
11.9 KB (was 15.2), source 11.2 KB (was 11.7), query 11.5 KB (was 11.6) and connect 14.3 KB
(was 14.5); query's reference says only how a model question runs and why one is refused, and
no longer repeats the entrypoint's summary of it. Moving the text broke two
relative links, which nothing checked; a packaging test now resolves every link inside
`references/`. The identical twelve-line discovery heredoc and its
surrounding paragraphs in connect, profile and source become one bounded command and the
`doctor` pointer. Every rule, command, refusal, prohibition and safety condition stays in its
entrypoint, including "never search the filesystem", which the suite checks. Analyse now says
its plan's commands are complete, so an investigation needs `linked-archi-query` installed but
its `SKILL.md` only for an ad-hoc query, an interpreted refusal or a failing command; the name
resolution rules it repeated from query shrink to the routing an analyst needs. Frontmatter
descriptions, which a client loads in every session, shrink from 3.3 KB to 2.5 KB with their
trigger words kept.

The entrypoints total 56 KB (connect 14.5 to 7.8 KB, profile 15.2 to 8.9 KB, source 11.7 to
8.8 KB, query 11.6 to 10.6 KB). These are file sizes, not measured tokens; whether agents still
open the query entrypoint during an investigation is for the paired trials to show.

### Requests deliberately not adopted as stated

Carried here from the agent-usability plan when that plan was retired, because each of these
will be proposed again otherwise. "Not as stated" matters: most were reframed rather than
refused outright, and the reframing is the useful part.

| Request | Disposition |
|---|---|
| Hard-gate queries on a prior `connect` call in the same session | **Reframed** as the non-blocking unverified-profile caveat. The CLIs are stateless; a session gate needs cross-invocation state, is trivially bypassed, and breaks both the machine contracts and CI. |
| Set `direct_rel_triples: true` in the default profile | **Rejected.** That profile describes default converter output, and a field dataset differs. The route is a derived child profile — `verify --emit-fix` produces one in a command. |
| Make "claimed false but present" a blocking error | **Rejected as stated.** The error/warning asymmetry is deliberate: blocking would refuse templates that would work. `--emit-fix` makes it actionable instead. |
| The default profile wrongly binds `arch:partOfModel` | **Inaccurate**, and doubly so now. It binds `part_of: dct:isPartOf` for containment and `part_of_model: arch:inModel` for the one-hop membership edge; `arch:partOfModel` is the name core deprecated in favour of `arch:inModel`. The real gap was traversal depth, since settled by the `direct-predicate` membership mode. |
| A one-command `la-analyse investigate` orchestrator | **Partly adopted.** Analyse owns `plan` and `bundle`; query keeps execution and read-only enforcement (D16). A full orchestrator stays rejected — it would duplicate orchestration and move safety out of the query owner. |
| Ship a consumer-specific merged profile | **Out of scope.** `derive` and `verify --emit-fix` let a consumer produce and check their own. |
| One shared `linked_archi.where` module as a path resolver | **Rejected as stated.** A shared package would break strict per-skill ownership (D10). Same outcome reached through each owner's `doctor`. |

---

## 11. What adoption should confirm

Released, so this is no longer a decision to make — but two claims in here have only been
checked by their author, and a first external user is worth more than another test.

1. Point one real project at it: `la-kg connect`, then `la-kg profile verify`
   against that project's actual graph. Fix whatever drift appears — in the profile,
   not the templates. That the profile absorbs the difference is the whole design bet.
2. Derive a profile for one custom metamodel end to end and confirm no template
   needed editing. That is the adaptability claim, and it should be checked by
   someone other than its author.
3. Retire `linked-archi-mcp`. Decided in **D17**: its prefix table no longer matches the
   real vocabulary in a single Linked.Archi namespace, so queries through it silently return
   nothing — and correcting that would preserve the design problem, an unguarded SPARQL
   passthrough that skips the profile, the gating, the lint and the envelope. Its surface is
   replaced by the documented machine contracts and the query catalogue.

Do not skip step 1. Everything here is verified against fixtures extracted from the
converters' own examples, which is not the same as verified against an enterprise's
graph.

---

## Appendix A: verification evidence

The measurements below record the original converter snapshot. They retain the output
shapes and defaults observed at that time; current fixtures and defaults are described in
§7 and F3. These historical measurements are not a fresh run of the 0.11.0 converters.
Sources:
`tools/converters/example-architecture-project/out/{bpmn,structurizr,backstage,leanix,plantuml}.trig`
and `tools/converters/linked-archi-converters/playground/out/archisurance.trig`
(9,214 quads, 18 named graphs across the six files). Those `out/` directories are
gitignored in the converter repos, which is why `fixtures/` exists.

**A1. The graph-scoping defect, measured.** Identical triple patterns against the
same dataset:

```
unscoped (no GRAPH clause):  0 rows
scoped via {{GRAPH_OPEN:semantic}}:  13 rows
```

`pyoxigraph` matches only the default graph when `use_default_graph_as_union` is off,
which is the default. Regression test:
`test_templates.py::test_the_graph_scoping_defect_is_measurable`.

**A2. Direct relationship triples were absent at the original default flags.** Zero direct
`source predicate target` triples in every default-flag output file.
`arch:QualifiedRelationship` count equals `arch:source` count in all six
(archisurance 178/178, backstage 8/8, bpmn 4/4, leanix 7/7, plantuml 6/6,
structurizr 1/1). The then-current regression test was
`test_direct_triples_are_absent_from_default_output`. Current defaults and their
replacement regression coverage are recorded in F3.

**A3. Named graph layout.** `{base}{notation}/{modelId}/graph/{semantic,views,provenance}`.
ArchiMate's notation slug is `model`, not `archimate` — `--path-model` defaults to
`model`. Backstage and LeanIX output has **no views graph**. No `graph/validation`
exists in any file.

**A4. Relationship shape.** The qualified resource carries the core class *and* the
notation class as separate `rdf:type` values, with `arch:source`/`arch:target`
endpoints — and every converter points into it from the source element with a
**qualified predicate**, which is the only way in, since the endpoints point outward:

```turtle
<.../relationship/Flow_2>
    a arch:QualifiedRelationship, arch:ModelConcept, bpmn:SequenceFlow ;
    arch:source <.../element/Task_Validate> ;
    arch:target <.../element/Task_Payment> .

<.../element/Task_Validate>
    bpmnl:qualifiedSequenceFlow <.../relationship/Flow_2> .
```

The predicate comes from the notation's published qualified form where there is one, and
from `arch:hasQualifiedRelationship` where there is not — core names it as the fallback for
exactly that case.

Zero occurrences of `arch:relPredicate`, `arch:relSource`, `arch:relTarget`; core publishes
none of the three. `rdf:reifies` is also zero **in this harvest**, which was taken with
default flags: every converter emits the bridge, but only inside the branch that writes the
direct triple, which `--emit-direct-rel-triples` then governed. The converters now write
both by default, so `linked-archi-default` claims `direct_rel_triples` and a `partial`
`rdf_reifies`, and `linked-archi-qualified` describes output like this harvest - the same
flag produces both, so the two capabilities move together.

**A5. Native identifiers differ by notation.** `skos:notation` in ArchiMate,
Backstage, LeanIX, PlantUML and Structurizr; **`bpmn:id` in BPMN**, where
`skos:notation` count is 0. Hence the fallback chain. The converters write the source's
identifier as `dcterms:identifier` since 1.4.0, so the chain begins with that term, and
`skos:notation` stays in it for output written before.

**A6. Ownership, identity and lifecycle are absent or notation-specific.** Across
all six files: `arch:conceptOwner` 0, `owl:sameAs` 0, `skos:exactMatch` 0.
`adms:status` appears once per file, on the **model**, in the provenance graph —
describing the conversion, not the architecture. Element lifecycle exists only as
`bs:lifecycleState` (Backstage) and `lmm:factSheetStatus` (LeanIX).

**A7. Provenance shape differs between converters.** BPMN, Structurizr and Backstage
put `dct:source` on the model; **ArchiMate puts it only on the `prov:Entity`** the
model was derived from. Folder-to-model membership via `dct:isPartOf` is emitted by
BPMN but the chain stops at `folder/Elements` for C4. Both facts forced
`core/provenance` to find the model by co-location and read the source through a
`UNION`. Verified working for all five notations afterwards.

**A8. Two generation times are legitimate.** The LeanIX model carries
`prov:generatedAtTime` twice: `2026-08-15T09:12:00Z` (author-declared export) and
`2026-08-19T09:43:21Z` (conversion run). A staleness signal, not a duplicate.

**A9. Read-only checking cannot use plain word boundaries.** `\b` around an update keyword
matches inside variable names and prefixed names, because `?` and `:` are non-word
characters — so a naive checker rejects legitimate queries. These pass and must:
`?add`, `?delete`, `ex:copy`, `ex:load`, a literal containing `INSERT DATA`, a comment
containing `DROP`, an IRI containing `delete`, a triple-quoted literal containing `LOAD`.
All 16 genuinely unsafe forms are still refused.
`tests/test_validate.py`.

**A10. The chained-`OPTIONAL` failure.** A `GRAPH` group with an empty required
basic pattern plus seven chained `OPTIONAL`s returned **every column unbound** (6
rows, all provenance columns empty). One `OPTIONAL` worked. Hence the rule that every
scoped group gets a required triple.

**A11. View node typing.** `archvis:ArchNode` with `archvis:archElement` in current
Structurizr and PlantUML output; ArchiMate playground output predates it and carries
`arch-vis:Node` with geometry and no `archElement`. Both shapes exist in the wild, so
`view_node_class` is a chain and queries match on `archvis:view` rather than the node
class.

**A12. Prefixes are not stable.** The converters emit both `archvis:` and
`arch-vis:` for `https://meta.linked.archi/core-vis#` depending on which emitter ran.
Nothing keys on a prefix.

---

## Appendix B: profile and template audit

An end-to-end audit of the bundled profiles and all catalogued templates, cross-checked
against three authorities rather than against this package's own documentation: the
published ontologies and SHACL shapes in `linked-archi-meta`, the converter emitters in
`tools/converters/linked-archi-converters`, and a large multi-notation aggregate export
produced by those converters.

**That export was a private third-party dataset and is deliberately not part of this
repository** — no identifiers, hosts, IRIs, model names or digests from it appear here or
in the fixtures. Everything recorded below is either a property of a shipped asset, a
property of the converters, or a measurement reproducible against `fixtures/`. Where a
finding was only observable at scale it says so, because that is a limit on the evidence
rather than a detail to omit.

The audit's own framing: **findings that describe a customer's profile configuration are
that customer's, not this package's**, and were discarded. What follows is only what is
wrong, or unproven, in what this package ships.

### B1–B3: corrected, with regression tests

**B1. A metamodel IRI was a near-miss, and near-misses here are silent.**
`linked-archi-default` bound the LeanIX notation to `leanix/metamodel#LeanIX`. No
ontology declares that term and no converter writes it: the published metamodel declares
`:LeanIXv4`, and `Conformance.kt` emits `metamodel#LeanIXv4`. `notation_for_metamodel`
is an exact string comparison, so every LeanIX model went undetected — no error, no empty
result, nothing to notice. The profile's own comment calls metamodel conformance the
reliable way to detect a notation, which is what made the miss expensive.

The pre-existing test checked one notation by hand, which is how this survived. The
replacement asserts over **every** metamodel the committed fixtures declare, so adding a
notation without binding it now fails:
`test_profiles.py::test_every_metamodel_the_fixtures_assert_is_recognised`.

**B2. A projected variable nothing binds.** `core/resolve-element` selected `?g` while
the scope binds one variable per graph role — `?g_semantic` here. SPARQL projects an
unbound variable without complaint, so the template advertised "the graph they came from"
and returned that column empty on every row of every result. Now projected through
`{{GRAPH_VAR:semantic}}`, like every other graph-reporting template.
`test_templates.py::test_resolve_element_reports_the_graph_it_matched_in`.

**B3. `core/traceability` claimed both directions and followed one.** Its header stated
that direction is a modelling convention and that both are followed; the two-hop branch
matched `source->mid->target` only. Three of the four orientations were missing, and they
are not exotic shapes: `source->mid<-target` is two things written to the same store,
`source<-mid->target` is one component serving both. The result was a confident "no path"
for genuinely connected pairs, which is the one answer this template exists to give.

Measured on `fixtures/base.trig`, restoring the orientations adds 19 reachable FactSheet
pairs the forward-only form denied. Written as two two-branch unions — a hop is
independently forward or reverse — so each hop reports its own orientation and the four
combinations cost a quarter of the duplication. `?relType2` was added because a two-hop
row previously named only the first edge.
`test_templates.py::test_traceability_follows_the_second_hop_in_both_directions` and
`::test_traceability_names_the_type_of_each_hop`.

### B4: investigated and found correct

Recorded so they are not re-litigated. Each looked like a defect and is not.

- **Taxonomy scheme IRIs omit the trailing `#`.** Deliberate: `_prefix_for_graph`
  documents that a SKOS scheme is conventionally written `.../tax` while the prefix
  covering its concepts is `.../tax#`, and comparison strips the separator on both sides.
  No template joins on the scheme value; `core/classified-by` walks `skos:broader` from a
  concept parameter instead.
- **`notations.bpmn.native_id: bpmn:id`.** Accurate for the output it describes — see
  **A5**, where BPMN's `skos:notation` count is 0 — and the role-level chain covers every
  spelling. A conversion with `--emit-identifiers` carries `dcterms:identifier` instead (a
  `skos:notation` before the converters' 1.4.0), so both shapes are real. The per-notation entry is also not consumed by the
  runtime; only `metamodel` is.
- **`notation/c4/containers` and direct relationship triples.** It uses
  `c4:hasContainer` / `c4:hasComponent` / `arch:hasPart`, which the Structurizr emitter
  writes unconditionally, outside the `emitDirectRelTriples` branch. No capability gate is
  owed.

### B5: findings and resolution status

Reconciled with 0.11.0 on 2026-11-08. The original findings and their resolutions are
retained below. Open work remains in item 4 (verification fit), item 7 (converter-backed
fixtures reproducing multiplicity), item 10 (query cost), and item 11 (`core/view-diff`
placement identity). The separate [performance plan](INVESTIGATION-PERFORMANCE-PLAN.md)
retains the unverified latency objective and D30–D33 agent trials. Completed deterministic
checks do not close those measurement tasks.

1. ~~**The `notation` field is declared but never enforced.**~~ **Done**, as **D20**. Gated
   on a new `notation_namespace` rather than the label, because a profile's slug for a
   notation is its own choice - ArchiMate's is `model`, so label matching would have
   refused a supported template against every bundled profile.
2. ~~**Relationship-form capabilities are Booleans describing a per-notation reality.**~~
   **Corrected, then done**, as **D21**. The premise was wrong: capability values were
   already tri-state (`TRISTATE = {True, False, "partial"}`) and the gate already
   downgraded a partial claim to a warning, so nothing needed a new capability model. What
   was missing sat in verification, which measured *presence* and could therefore only ever
   recommend `true` — overstating every dataset where the bridge is notation-specific.
   Now measured for coverage for `rdf_reifies`; `views_graph`, `view_geometry` and
   `element_lifecycle` are still probed existentially.
3. ~~**`requires:` drifts from what a template renders.**~~ **Done.** The suite checked
   that declared roles exist but not the converse, so a template could read roles it
   never declared. The mirror tests found it in **24 of 38 templates**: 22 undeclared
   roles, three undeclared `provenance` scopes, and two undeclared membership walks —
   which is what a class-level check buys over fixing instances. Since `expand_role`
   raises on a null binding, each was a `RenderError` from inside rendering waiting for
   the first profile honest enough to say a role is absent; they are now refusals that
   name the role. No bundled profile changed behaviour, because all the roles involved
   are bound in every one.

   Declaring the missing roles exposed the membership defect in item 5; that subsequent
   fix is recorded separately below.
4. **Verification fit remains partly open.** **D21** measures bridge coverage and B1's
   regression checks every fixture metamodel binding. Verification also checks notation
   presence, declared metamodel assets and attached vocabulary coverage. Those implemented
   checks close part of the original finding.

   The remaining gap is semantic fit within those probes: a role can occur anywhere, a
   fallback role can pass when any alternative occurs, and a matching non-empty graph does
   not prove its selected contents satisfy every consuming query. Native-id fit, scheme
   resolvability, base-IRI fit and the results of configured membership navigation still
   need stronger checks. Presence and pairing checks alone do not establish that fit.
5. ~~**Model membership is bypassed where it is meant.**~~ **Done.** All five templates
   now resolve `?model` through `{{MEMBERSHIP}}` and declare `requires.membership`. The
   hardcoded `dct:isPartOf` hop was the folder edge, which **A7** records as reaching the
   model for BPMN and stopping at `folder/Elements` for C4 — and since the lookup is
   `OPTIONAL`, the mismatch never raised. Measured on `fixtures/augmented.trig`
   beforehand: 0 of 2 C4 containers, 0 of 1 BPMN user task, 0 of 10 lifecycle rows and
   2 of 5 orphans named a model. The regression test asserts the invariant that holds
   under all three membership modes rather than any one mode's pattern: whatever lands in
   the column is an `arch:Model`.

   The scope question this raised is worth recording, because it looked like an
   inconsistency and is not. Membership renders **inside the scope that discovered the
   subject**, even in `core/coverage-gaps` where everything else is dataset-wide: under
   `same-graph-colocation` the pattern is "?model is a model", which only means "this
   subject's model" when evaluated in the subject's own graph. Rendered dataset-wide it
   would match every model in the store — the failure that mode's own documentation
   warns about. `core/coverage-gaps` is also the one template whose subject type is
   caller-chosen and may itself be a model, for which membership is meaningless and an
   unbound column is the correct answer; its test therefore excludes that column.
6. ~~**Negative tests and cross-role scope.**~~ **Done for `core/coverage-gaps`.** It
   scoped both the type search and the absence test to the semantic graph, and each was
   wrong in the opposite direction. `arch:Model` has lived in `graph/model` since the 1.3
   layout, so the type search found nothing and the template answered "no gaps" — the
   shape of answer that reads as perfect coverage. Meanwhile a graph-local absence test
   only establishes that a property is missing from the graph the type happened to be
   asserted in, and model provenance lives in `graph/provenance`.

   Both are now dataset-wide, which is the only reading under which absence is evidence
   that nobody recorded the property. The regression test pins an exact count because
   the count discriminates: on `fixtures/base.trig` the old form returns 0, widening only
   the type search returns 5, and the correct reading returns the 1 real gap.

   **`core/orphans` followed**, and the scope question resolved more cleanly than
   expected. The choice looked like "no relationship in the dataset" versus "none in the
   model", but graph-locality implements neither: under partitioning it means "none in
   the same converter input file", and a model spans several. So the reading is every
   semantic graph — wide enough to be true, narrow enough to stay meaningful, since a
   qualified relationship is a semantic fact and no views or provenance graph holds one.
   Expressed with the renderer's independent scopes (`semantic2`, `semantic3`), so the
   declared graph role is unchanged.

   No fixture and no observed export splits a relationship from its endpoints, so that
   one is correctness under partitioning rather than a measured change, and its test says
   so: an invariant guard that fails the moment a fixture does split them.

   **`core/reifies-audit` followed in 0.11.0 (D34).** Endpoint/bridge comparisons remain
   local to the resource description. The assertion checks now span independent semantic
   scopes: a qualified source link or the asserted direct triple can be in a sibling
   partition. An unlinked, unasserted proposition is excluded; an asserted relationship
   missing its direct triple is a finding. The regression in
   `tests/test_alignment.py::test_unlinked_proposal_is_not_a_template_integrity_violation`
   exercises those states across two partitions. Relationship types are aggregated, as
   recorded in item 7.
7. **Row multiplicity from optional projections.** Done for `core/orphans` (1,530 rows for
   1,009 distinct elements on a large export) and for `core/models` (263 rows for 55
   models). The second mattered most: an orientation template whose job is telling a reader
   how much is in front of them must not return more rows than models, and a catalogue
   built from a repository scan carries hundreds of `dct:source` values. Its source paths
   remain available per graph from `core/graph-provenance`.

   Also done for `core/identity-audit`, `core/reifies-audit` and
   `notation/leanix/factsheets`. Each counted once per value of a column rather than once
   per subject, and each result reads as a population — how many broken bridges, how large
   the inventory, how well reconciled the estate — so the inflation changed the finding
   rather than the formatting.

   `core/identity-audit` needed the thought rather than the pattern. Its inflation was the
   `any` scope: one assertion repeated across graphs is still one assertion, and converter
   output does repeat statements between graphs, which is how 4 `owl:sameAs` links became
   215 rows. So `DISTINCT`, which collapses graph repetition — and deliberately does **not**
   collapse direction, because a reciprocal pair and a one-sided assertion are different
   findings and the one-sided case is the one worth chasing.

   **Converter-backed reproduction remains open.** Tests pin the one-row-per-subject
   contract, but the converter extracts still need cases reproducing the original
   inflation: additional element/relationship types, multiple fact-sheet phases and
   cross-graph duplicate identity assertions. The 0.11.0 refresh supplies current output
   and an integrity defect; it does not establish coverage of those multiplicity cases.
   Per `CONTRIBUTING.md`, extending those extracts needs a converter run.
8. ~~**`core/discover-predicates` can describe a tuple that never existed**~~ **Done.** Two
   independent `SAMPLE`s pick independently, so the object kind and the example object
   could come from different solutions - real values describing a pair that never occurred,
   and invisibly so. The kinds are now the complete set rather than a sample, which is also
   the better answer: a predicate carrying both IRIs and literals is worth seeing, and a
   single sample hid exactly that.
9. ~~**Qualified classes are not unqualified predicates.**~~ **Done**, as documentation,
   which is where the defect was. `core/dependents-direct` told callers to source its
   `PREDICATE_PATH` from `core/discover-relationship-types`, which returns qualified
   *classes* (`am:Serving`); following a class as a predicate matches nothing and returns
   it as an empty answer. Both the template header and the parameter description now point
   at `core/reified-predicates`, whose triple terms name the predicate each relationship
   stands for - the same bridge that gates the template.
10. **Cost remains open.** Several templates sort or cross-join globally before `LIMIT`.
    In the recorded audit, `core/define-term`, `core/dependents-qualified` and
    `core/traceability` exceeded a 3-minute wall clock or a 3.6 GB ceiling on an aggregate
    export. Correctness came first
    here (B3 adds branches); the structural work needs a large synthetic fixture and a
    time budget in CI, neither of which exists yet. The 0.11.0 alignment did not repeat
    that large-model benchmark, so its successful fixture checks establish no scale gain.
11. **Smaller findings: resolved items and the open view-diff redesign.**

    - ~~`core/views` documents unbound node counts where `COUNT` returns `0`~~ — done
      alongside item 5, since it was the same file.
    - ~~`core/label-collisions` normalises ASCII only~~ — done, and worse than recorded.
      `[^a-z0-9]` does not merely miss accents: every non-ASCII character became a
      separator, so a label written entirely in a non-Latin script normalised to the empty
      string and matched every other such label. An identity *candidate* list that invents
      candidates is worse than one that misses them. Now `\p{L}\p{N}`, with an
      empty-normalisation guard, verified against the engine's regex support.
    - ~~The README's template count had drifted~~ — done, and the count is now pinned:
      `TestDocumentedCountsMatchReality` knew four phrasings for "the whole catalogue" and
      not the one the README actually used, which is why prose could disagree with the
      catalogue in the sentence most readers see first. That phrasing is now checked too.
    - `core/view-diff` still compares element sets and loses repeated placements of one
      element. Left open deliberately: preserving placement identity is a redesign of what
      the template compares, not a fix to how it compares.
    - ~~The BPMN component whitelist is hand-maintained against an ontology that can
      grow~~ — **addressed, and the premise was wrong twice.** First correction: the
      categories *are* derivable. `bpmn-tax.ttl` declares `skos:narrower` from each
      taxonomy concept to the ontology classes it covers, so "Gateways covers these five
      classes" is a published fact; the template's invented buckets ("2 automated", "3
      human") existed only because nothing had looked. Second correction: the blocker was
      never availability of the ontology — it is published and local — but whether it is
      *in the queried dataset*, which is a different question with a different answer.

      Resolved by attaching vocabulary at query time rather than emitting it: a new
      optional `vocabulary` graph role, and `core/elements-by-category`, which derives both
      membership and category and names no notation term. Measured on the fixture: standard
      `Activities`/`Events` under `FlowObjects`, where the hand table covered 17 of 49
      element classes and omitted every gateway and sub-process.

      The hand-table template stays as the documented alternative, because a dataset with no
      vocabulary attached is the normal case and refusing outright would remove the only
      answer available there.

      **Pairing is now verified**, which was the open risk in choosing query-time
      attachment: `verify` asks, per declared notation, whether the data uses its types and
      whether the attached vocabulary describes any of its classes, and names the notations
      where the first holds and the second does not. Version mismatch needs no separate
      probe — a notation ontology carries its version in its namespace, so vocabulary for
      `archimate3/onto#` simply covers none of an `archimate4/onto#` dataset and is
      reported as absent. On the committed pairing it correctly names four uncovered
      notations and not the one that is covered.

      **`notation/archimate/layer-crossing` — done in 0.11.0 (D34).** The old
      class-name heuristic misclassified a `BusinessRole → Value` association as
      `Business → Strategy`. A taxonomy-based replacement was investigated at the time,
      but was not shipped with that audit's fixture.

      The shipped implementation now matches the published model question: it follows
      asserted direct triples, classifies endpoint types through the attached ontology's
      `rdfs:subClassOf*` hierarchy, and counts distinct source-target pairs by relationship
      type and layer pair. It includes the question's `MotivationElement` grouping and
      excludes potential derivations that assert no triple. The earlier proposed
      `layer_grouping` role and taxonomy query were not the implementation adopted.

      The fixture blocker is resolved for the shipped implementation. Converter
      fixtures were regenerated, and `tests/test_templates.py` requires nonempty
      layer-crossing results against the augmented fixture with the published ArchiMate
      ontology attached. `tests/test_alignment.py::test_layer_crossing_template_and_question_count_the_same_asserted_pairs`
      also checks that both implementations return the same nonempty result set on the
      published question example. The required ontology attachment is covered by the
      vocabulary gate. This change did not add the separately proposed ArchiMate taxonomy
      grouping to `core/elements-by-category`.

### B6: method and limits

Read-only throughout: during the audit no RDF was mutated, no bundled profile was edited
to make a failing query succeed, and no execution ceiling was raised to obtain a result.
Guardrail failures are recorded as failures rather than retried at a higher limit, which
is why item 10 above is an open cost finding and not a completed fix.

Two limits worth stating. Endpoint-coincident direct predicates without an
`rdf:reifies` bridge are evidence that two elements share an edge, not proof that the
predicate is the relationship's intended unqualified form. And truncated results are
floors, never totals — a capped count says "at least", and no finding here treats one as a
population.


**D34. Asserted traversals and qualified-resource inspection have separate names.**
Recorded 2026-11-08 during the user-authorised metamodel alignment. The implementation
retains `core/neighbours-qualified` and `core/dependents-qualified` for compatibility;
`core/neighbours` and `core/dependents` are the current published direct-triple questions.
This applies the one-name/two-implementations rule in la-gram's query design D19: a
resource-level reading, which can include a proposal, is a different question. The impact
pattern selects asserted traversals; refusals offer qualified alternatives for explicit
review, never silent substitution. `notation/archimate/layer-crossing` keeps one name:
both implementations now count distinct asserted pairs by the ontology's layers.

Audience names are an independent enrichment (`core/context-names`). Canonical labels and
existing name resolution retain their meanings. Core-vis label expressions and pictures
are presentation data, not additional semantic relationships or executable instructions.

**D35. A dependency is read from the vocabulary's alignment, the way each predicate runs.**
Recorded 2026-11-22, with linked-archi-meta's DD-44: each language declares its dependency
predicates subproperties of the core's `arch:dependsOn`, or of `arch:dependencyOf` when they
run from what is needed to what needs it, as ArchiMate's `serves` does. Meta's
`core/what-depends-on-it` and `core/what-it-depends-on` read that alignment, and this package
bundles them with templates of the same name, one entry with two implementations (D34's
rule): the question on local data read as one graph, the template on graphs that are not -
reading the alignment from the vocabulary graph role and the triples from the semantic one,
each step with scopes of its own. Both stop at two hops, because a predicate set read at
query time cannot be followed to any depth: a SPARQL path takes no variable.

Without the alignment the question would answer from the core's two predicates alone, which
converter output rarely states, and an empty result would read as "nothing depends on it".
So a question that follows a property through `rdfs:subPropertyOf` is checked when it runs
for some predicate declared a subproperty of it, and refused otherwise; the template requires
the vocabulary graph role. An unrelated `rdfs:subPropertyOf` statement - core's own
deprecations - does not satisfy the check. The roles `depends_on`, `dependency_of` and
`subproperty_of` name the terms, so no template names a vocabulary term.

Not done here: the impact pattern of linked-archi-analyse still plans `core/neighbours` and
`core/dependents`; planning the dependency questions instead, where the vocabulary is
attached, is a change to the planner.
