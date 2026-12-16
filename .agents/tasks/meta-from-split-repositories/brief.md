# Read Meta from the split repositories

Not started. Written on 2026-12-16, with what a first try showed.

## Why

Linked.Archi Meta is no longer written in one repository, linked-archi-meta. Since December 2026 its
files are in `linked-archi/meta-index` and the `linked-archi/meta-*` module repositories on GitHub.
`meta-index` assembles them into one tree with the layout the one repository had: `core/`,
`modelingLanguages/`, `examples/`.

The maintainer's tooling here still reads a linked-archi-meta checkout near this repository. That
checkout no longer changes, so a refresh from it misses what has changed in Meta since. A consumer
of the package is not affected: everything it needs is committed.

## Constraints

- Never commit, stage, stash or push unless asked to.
- Run `git status` before editing, and never revert a change that is not one's own.
- `.linked-archi-cache/` in this repository holds real company data from an audit. Exclude it from
  every search, never open it, and never repeat anything from it.

## What reads the checkout

| Where | Reads | For |
| --- | --- | --- |
| `Makefile`: `META ?= ../../../linked-archi-meta` | passes the folder on | `make questions` |
| `skills/linked-archi-query/scripts/linked_archi_query/questions.py`: `BUNDLED_SETS`, `refresh()` | the three question sets, and every `core/*.ttl` and `modelingLanguages/**/*.ttl` | the bundled question sets and their `index.json` |
| `fixtures/build_fixtures.py`: `LINKED_ARCHI_META`, by default `linked-archi-meta` beside this repository's folder | the ontologies, shapes, manifests and taxonomies it names, and five files of `examples/` | `--refresh-forms`, `--refresh-axioms`, `--refresh-shapes`, `--refresh-questions` |
| `tests/test_semantic_schemes.py`: a fixed path three folders up | the ArchiMate 4.0 manifest, viewpoints and taxonomy | three tests, skipped without the checkout |

Note that the Makefile and the fixture builder do not agree on where the checkout is by default.

These name linked-archi-meta as the source and read nothing: `NOTICE`, `fixtures/PROVENANCE.md`,
the first line of each Turtle file under `fixtures/questions/`, `fixtures/unqualified-forms.json`,
`skills/linked-archi-query/references/template-contract.md`, `CHANGELOG.md` and `PROPOSAL.md`.

## What a first try showed

On 2026-12-16, on a scratch copy of this repository at `2928a6a`, with the folder pointing to a tree
that `meta-index` had assembled from the `main` of each repository
(`python3 build.py prepare <lock> <output>` there; the tree is `<output>/tree`):

- All 30 files the tooling names are in the tree, at the same paths. `core/` and
  `modelingLanguages/` hold 123 Turtle files, as the one repository did.
- `tests/test_semantic_schemes.py`: its 3 tests pass.
- `make questions META=<output>/tree`: exit 0. It changes 13 committed files: the three question
  sets, their `index.json`, and nine of the ten files of `fixtures/questions/`.
- Of the 13 files the refresh copies, 9 differ between linked-archi-meta and the split
  repositories, among them `core/core-questions.ttl`, `core/core-onto.ttl` and both question
  examples with their expected results. So the bundled sets are behind Meta, and a refresh from the
  old checkout would leave them there.

Nothing was changed in this repository.

## To decide

1. **Where the folder is by default.** An assembled tree has no fixed place: `build.py prepare`
   takes a new output directory each time. Proposed: no default. `make questions` and the
   `--refresh-…` options ask for `META` or `LINKED_ARCHI_META`, and their message says how to
   assemble a tree. A default that points to a tree which no longer changes is the present fault.
2. **The test.** Proposed: it reads `LINKED_ARCHI_META` like the fixture builder, and is skipped
   without it.
3. **The refresh itself.** The 13 changed files change what the package ships: a change of its own,
   with its tests and a line in `CHANGELOG.md`.
4. **How the notices name the source.** `NOTICE` and `fixtures/PROVENANCE.md` name one repository
   and one commit of it. With the split, a refresh comes from the commits of 15 repositories, which
   the lock of `meta-index` lists.

## Done when

- [ ] `make questions` and each `--refresh-…` option run against an assembled tree, and say how to
  get one when no folder is given.
- [ ] `tests/test_semantic_schemes.py` runs against the same folder.
- [ ] Nothing in the tooling names a path of the linked-archi-meta checkout as a default.
- [ ] `NOTICE`, `fixtures/PROVENANCE.md` and the fixtures' first lines name the source as decided.
- [ ] `make check` passes.
