# Mapping explorer mock-up (reference only)

The spike behind `../../2026-12-30-mapping-explorer-design.md`, kept as reference for the
implementation. Not shipped, not tested, not maintained.

- `mockup.html`: the mock-up page with its data placeholder (`/*DATA*/null`) left empty.
  One long script with dead branches (the retired grouped and side-by-side flag views,
  `FV`, `drawFlag`, `drawFlagSide`); the merged view is `nbModel`, `bandKids`, `nbPlace`
  and `drawProv`.
- `mockup_extract.py`: how the mock-up's data was built from the dashboard payload, the
  r2 SSSOM release, the neighbourhood export and the pinned Mondo release (scratch paths;
  run once, by hand).
