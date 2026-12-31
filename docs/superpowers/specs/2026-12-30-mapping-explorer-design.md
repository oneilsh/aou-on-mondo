# Mapping explorer: design

Status: approved by the maintainer, 2026-12-30.
Mock-up: the "Provenance view mock-ups" artifact (claude.ai, private to the maintainer),
built from the published payload, release `mapping-guards-v6-2026-12-29-r2` and the
neighbourhood export of experiment `2026-12-30-1959-flag-neighbourhood`.

## Intent

The dashboard shows how many diagnoses reach each Mondo label, but not how they get there.
The mapping is a chain of vocabulary steps (a recorded source code, OMOP Maps to, SNOMED
Is a, Mondo same_as), and the only way to see a chain today is one code at a time, in the
drawer's mapping-path dialog. The explorer draws all of them for one Mondo label at once,
with the diagnoses on every step, so a reader can trace any count back to the codes behind
it (provenance), see which steps carry most of it, and see why a link is flagged.

A flagged link (⚑) means SNOMED places, beneath the concept the label maps to, the concepts
of other Mondo labels that Mondo files elsewhere. The explorer shows those concepts, the
codes that flow into them and on to their own labels, and where Mondo files those labels,
so the disagreement between the two hierarchies can be read off the picture. This also
shows, for each label, which more specific SNOMED concepts beneath it have no Mondo link: a
known gap that matters to OMOP users building concept sets.

## Goals

- One dialog per Mondo label, opened from the drawer ("Explore mappings"), that shows every
  source code reaching the label, each step to it, and the diagnoses on every step.
- The flag neighbourhood in the same view, folded by default, opened in place.
- Readable for a label of any size: progressive disclosure, zoom and pan.
- Every relation named and pointed the way the vocabulary states it.

## Non-goals

- No review workflow: flags come from the hierarchy test alone (level `flag` or `near`, and
  the count). No review states anywhere ("declared", "pending", "not reviewed yet").
- No second mapping path that no diagnosis takes (for example a Mondo cross-reference that
  OMOP maps to the same concept as the label's own SNOMED same_as): every edge drawn is a
  step diagnoses take, or the faint SNOMED structure of the neighbourhood.
- No editing, no export from the dialog.

## Anti-goals

- No SNOMED CT text (concept names) in any published file or page; SNOMED concepts show
  their code and link to Athena.
- No patient-level data and no new counts: every number is a published cell (each code's
  20-wide midpoint) or a sum of them, as the drawer shows today.
- Not a second copy of the drawer: the drawer keeps the summary, the explorer the detail.

## Approaches considered

1. **Separate flag view** (grouped by shared Mondo ancestor, or two hierarchies side by
   side), opened from the ⚑. Tried in the mock-ups: the grouped layout misled (it looked as
   though the label sat outside the shared ancestors); side by side read better but
   separated the disagreement from the flows it affects.
2. **Merged view** (chosen): the neighbourhood hangs beneath the flagged concept in the
   provenance view, and its codes flow to their own labels. It shows why codes climb where
   they do: a code beneath another label's concept goes to that label, not this one.
3. **A graph-layout library** (ELK.js, dagre) instead of a hand-written layout: rejected.
   Columns follow role (source code, SNOMED steps, the concept Mondo maps to, Mondo label),
   so the layout is a tree laid out by depth, about the size of the code a library would
   need around it, and it adds no dependency to a single-file page.

## Entry points

- **Drawer: "Explore mapping neighborhood"**, a button above the drawer's source-code
  list, for any label with source codes (the UI says "neighborhood", the maintainer's
  spelling; code and files keep "neighbourhood").
- **Drawer: the ⚑ icon** opens the explorer with the flag neighbourhood open.
- **Drawer: a source code** in the list opens the explorer with that code selected (its
  route traced), in place of today's per-code mapping-path dialog (my call: the dialog
  duplicates the explorer's card).
- **Deep links**: the explorer's state (label, neighbourhood open, agreeing labels open,
  selection) joins the existing `#v1=` link state, so a link can open it.

## The dialog

A modal over the dashboard, filling most of the window.

- **Central label**: the label the dialog is for stands out: a thick Mondo-pink border on a
  pink-tinted fill, a larger bold title.
- **Header**: label, Mondo id, diagnoses, number of source codes ("(400 in this view)" when
  the payload caps the list), the count of custom concepts hidden when they are, and a
  ⚑ button ("⚑ 19 filed elsewhere · show / hide") when the label's link is flagged; close ×.
- **Toolbar** (inside the frame, top left): Expand all · Reset view · Relation names ·
  Hide custom concepts · ⚑ Flag neighbourhood · ✓ Agreeing labels (shown once the
  neighbourhood is open) · Key. Top right: zoom +, −, Fit.
- **Frame**: the drawing; scroll or pinch to zoom around the pointer, drag to pan; Fit shows
  everything. A label opens at the width-fitted scale (no less than 70%), centred on the
  label the dialog is for.
- **Card** (bottom left, inside the frame): appears only when something is selected; × or
  Esc or a click on empty space clears it. No summary card.
- **Key**: the legend (relation colours, arrows, the S badge, dashed boxes) and short notes
  (counts and the 20-wide midpoints, SNOMED names, custom concepts, the neighbourhood).
- No em dashes in the dialog's text (they read as arrows).

## The provenance drawing

- **Columns**: source codes (as recorded) | SNOMED concepts (Is a steps, by depth) | the
  concept Mondo maps to | the Mondo label.
- **Boxes**: one line (code and count) unless there is something to add: an ICD-10-CM,
  ICD-9-CM or HCPCS name (live from NIH Clinical Tables, as the drawer does), or "▸ N codes
  beneath · click to open" on a folded box. The flagged concept adds its ⚑ line. An "S"
  badge marks every OMOP standard concept (SNOMED steps, the concept Mondo maps to, and a
  source code that is itself standard).
- **Edges**, coloured by relation and pointed the way it is stated:
  - OMOP Maps to (blue): code → concept; dashed when a standard concept maps to itself;
  - SNOMED Is a (the dashboard's violet): concept → parent;
  - Mondo same_as (teal): stated from the label, so the arrow points back to the concept or
    code.
  Width follows diagnoses; arrowheads grow with the width so they stay visible. Relation
  names on every edge, or none (one switch; on by default for small labels).
- **Folding**: a straight run of SNOMED parents (one child each, no code entering) folds
  into one edge labelled "Is a · n steps"; the card still lists every step.
- **Opening view**: the source codes that cover 80% of the label's diagnoses (at least 8,
  at most 40; all of them for a label with 12 or fewer), with every route to them open;
  everything else waits in "+ N more" boxes beside them, so no large code starts hidden.
  Siblings are in order of count. Expand all opens everything; Reset view returns to this.
- **Selection**: a click on a box lights its route to the label and what feeds it, and the
  card spells out the chain with each relation as a small coloured chip
  (`OMOP Maps to →`, `SNOMED Is a →`, `← Mondo same_as`), with links (Athena for concepts,
  Monarch for Mondo labels). Opening a folded box keeps it where it was on screen.
- **Hide custom concepts**: drops source concepts outside the OHDSI vocabularies (the
  payload's vocabulary `?`, ids at or above 2,000,000,000 and a few below) and any branch
  only they feed; counts then add up what is shown, and the header says how many codes and
  diagnoses are hidden.

## The flag neighbourhood (in the same drawing)

Folded by default; opened by the ⚑ line on the flagged concept, the header's ⚑ button or the
toolbar switch. Opening it zooms to the flagged concept, the band and the Mondo side.

- **Beneath the flagged concept**, in a band below this label's flows and in the same
  SNOMED columns: the concepts other Mondo labels map to, and the SNOMED concepts on the
  paths up to the flagged concept. A concept already in the view (this label's codes climb
  through it) is joined, not repeated; a concept with two parents is placed under one, its
  other Is a edges drawn as cross links. These boxes are dashed; their Is a edges are thin
  and faint ("Is a · n steps" in the middle of the edge), since no diagnosis reaches this
  label that way.
- **The codes of those labels**: each concept's own codes flow into it as this label's do
  (the largest few per label, at most 5, covering 80% of its diagnoses there; "+ N more"
  for the rest), and a same_as flow, sized by those diagnoses, runs on to the label.
  Selecting one of those codes traces it to its own label, and the card says its diagnoses
  go there, not to this label. Codes Mondo lists for those labels directly do not pass
  through their concepts and are not drawn; the label's card gives their total.
- **Mondo side**: one Mondo hierarchy, root (the top ancestor the labels share) at the far
  right, deeper labels further left: this label, the labels behind the flag (⚑) and the
  agreeing labels (✓) each at their true depth, with the Mondo labels that connect them
  (straight runs folded into "via") and ordinary Mondo is_a edges. Agreeing labels are this
  label's Mondo descendants, so they sit to its left, mirroring their concepts beneath the
  flagged concept in SNOMED: agreement is the same is_a in both hierarchies. This label's
  box moves to its place in that hierarchy (the flow from the concept Mondo maps to
  lengthens). Labels sit level with their concepts where they can, so same_as edges stay
  short. The two kinds are marked on the box, not on the edge (edges keep their relation
  colours): ⚑ and a thin orange stripe for a label behind the flag, ✓ and a thin green
  stripe for an agreeing label. The Key explains both.
- **Agreeing labels**: a second switch, off by default.
- **Large neighbourhoods**: more than 12 labels shows the largest 8 and "+ N more · show"
  (separately for ⚑ and ✓ labels).

## Data

All three inputs are vocabulary structure or published cells; nothing new is counted.

1. **The dashboard payload** (`mondo_usage.json`, unchanged): each label's source codes with
   step, standard concept, climb path and published cell, the concept identities, the flag
   on each link.
2. **A new file, `flag_neighbourhood.json`**, beside the payloads, fetched when the
   neighbourhood is first opened (1.7 MB gzipped, 9.4 MB raw, for all 766 flagged
   concepts; larger than the export's 0.9 MB because it also carries the Mondo side). Per flagged concept: its labelled concepts with their Mondo labels, every
   SNOMED concept on the paths between, the Is a edges among them, and, added for the
   dashboard, the Mondo side: for each label behind the flag, its nearest shared ancestor
   with each flagged label, the Mondo paths down from it, and the paths up to the common
   top; for each agreeing label, its path from the flagged label. Ids, codes and Mondo
   labels only. Carries the mapping identity; the dialog refuses to draw a neighbourhood
   whose identity differs from the payload's and says so.
3. **Mondo hierarchy for the Mondo side**: computed into the file at build time from the
   pinned Mondo release (the payload's Mondo graph collapses linear levels, so it cannot
   give real paths).

**Build what can be built locally** (the maintainer, 2026-12-30): workbench exports stay
as small and as few as possible. Only the SNOMED structure needs the OMOP vocabulary;
the Mondo side comes from the pinned Mondo release, and the flows into the other labels'
concepts come from the payload the page already has. So:

**Build**: `scripts/build_mapping.py --flag-neighbourhood` (done, experiment
`2026-12-30-1959-flag-neighbourhood`) gives the SNOMED part; a local step
(`scripts/flag_neighbourhood_payload.py`) adds the Mondo side from the pinned Mondo release
and writes `dashboard/flag_neighbourhood.json`, trimmed to what the page draws (no
`near`-only concepts it cannot open, no fields it does not read). The dashboard release
runbook gains that step. When the payloads are next rebuilt on the workbench, the
neighbourhood export rides in the same zip, so a release is still one download.

**Disclosure check**: `scripts/check_dashboard_payloads.py` learns the third file: no
count fields at all (only `n_unrelated`, a count of Mondo labels), no concept names; the
release check becomes `--expect 3`.

## The drawer

Decided by the maintainer (2026-12-30):

- **Source codes**: the list stays (the preview, "Show N more", the step marks). Above it,
  an **"Explore mapping neighborhood"** button opens the explorer. The help text below it
  becomes exactly: "Key: ≡ same-as · → via SNOMED · ↑ climbed. Numbers are diagnoses
  (participants with that code), each the middle of its 20-wide range: 10* = 1–20,
  30 = 21–40, 50 = 41–60, …" (for an HPO phenotype, "◆ HPO" joins the key, my call).
- **⚑**: an icon only, no paragraph, in the explorer's flag colour (fainter for a `near`
  flag), with the hover text "Explore the mapping neighborhood for detail on flagged
  sources"; a click opens the explorer with the neighbourhood open. The same on the ⚑
  marks in the code list. PR #17's long flag text and its hover explainer (two figures) go.
- **Subtree roll-up**: stays, without the "Used terms" row.
- **Shares diagnoses with**: removed (the explorer shows which codes reach several labels).
- Unchanged: diagnoses, the named / climbed-only split, the Mondo id, the category and rare
  pills.

## Testing

Headless-Chrome harnesses, as the dashboard's existing tests (`tests/dashboard/*.html`):

- opening view: every hidden code is no larger than every shown code; the 8 / 40 / 12
  bounds;
- edges: arrow direction per relation; widths follow flows; relation names all on or off;
- folding: a straight Is a run becomes one "Is a · n steps" edge; the card lists every step;
- selection: the card's chain for a code, a climbed code, a band code (ends at its own
  label); Esc, × and empty-space clicks clear it;
- hide custom concepts: none drawn, header count right, totals add up;
- neighbourhood: folded by default; opening it draws the band, the labels and the Mondo
  side; "+ N more" past 12; agreeing labels only with the switch; identity mismatch shows a
  notice and draws nothing;
- deep link round trip with the explorer open;
- the dialog stays inside a narrow window and a short one.

Unit tests: `flag_neighbourhood_payload.py` on the synthetic world (Mondo paths, shared
ancestors, agreeing labels), and the disclosure check on the third file.

## Left to the builder

The file layout inside `dashboard/index.html`, the exact pixel sizes, how the mock-up's code
is reorganised for the page (it is a spike: one long script with dead branches), and the
order of the work.

## Later, not in this change

- ICD-10-CM category names (M19 has none from NIH Clinical Tables, which indexes billable
  codes only): a small bundled table from the CMS code files.
- What the custom concepts are (a short workbench query, vocabulary tallies only).
- The payload's 400-code cap per label.
- The Mondo request list (memory: deferred).

## Supersedes

PR #17 (flag text and hover explainer): its short flag wording survives only as the
explorer's ⚑ line and the graph tooltip, without review states; the drawer's paragraph and
the hover explainer go. PR #17 is closed in favour of this change.

## Revisions after review (2026-12-31)

Recorded here rather than edited above. From the maintainer's walkthrough of PR #18:

- **Column headers** above the drawing are gone; **hover cards** name a box's role instead,
  with its full name, its diagnoses and its ⚑. Edges get hover cards too (relation, ends in
  the stated direction, load), with a wider invisible area to catch the pointer. No native
  tooltips are left in the drawing.
- **≤20** replaces 10* for a single source code with 1–20 diagnoses, throughout the page;
  totals that include such codes keep their * (they add them as 10).
- **Dashes** now mean an edge carries no diagnoses to the label (the neighbourhood's Is a
  edges, SNOMED "another parent" links, a same_as with none). An OMOP Maps to from a code
  to itself is drawn as any Maps to, and a climb whose steps are not recorded is dotted.
  The neighbourhood's concept boxes are solid.
- **Folded chains** carry a pill on the edge ("Mondo is_a · 5 steps"); the hover lists
  every node, top to bottom, names and ids. Edge text is 11px.
- **Connecting Mondo labels** show their Mondo id; the hover says what is mapped to the
  label itself (2,137 of the 3,936 such labels have diagnoses of their own).
- **Collapse custom concepts** replaces Hide custom concepts: the custom concepts that reach
  the same box become one box, their diagnoses added up; no count changes.
- A selection now dims the dashed and zero edges too (a CSS specificity bug).
- The drawer's **Explore mapping neighborhood** button is the panel's main action: full
  width, accent colour, an icon.
- The bottom **card** is gone. A click lights the route and pins a card beside the box:
  the hover card's contents, the ladder step that placed a code, the flag's count, where a
  neighbourhood code's diagnoses go, and links to Athena and Monarch. Notices (the file
  missing, another identity, nothing recorded) have their own line at the bottom left.
- The **toolbar never moves the view**: Expand all and Collapse custom concepts hold the
  label in place, the neighbourhood's switches hold the flagged concept. Opening the dialog
  (the drawer's ⚑ included), a link, Fit and Reset view still move it.
- Tried and withdrawn: larger text that follows the zoom (disorienting) and a plain font
  increase (no gain at the zoom that shows structure).

