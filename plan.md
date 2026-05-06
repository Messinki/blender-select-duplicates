# Blender Addon: Select Duplicates

## Goal
An addon with a single operator ("Select Duplicates") that identifies and selects duplicate mesh objects within the current selection — keeping the "original" selected and selecting all duplicates for easy deletion.

Targets Blender 5.1.1 (single `.py` file, `bl_info` registration).

---

## What Counts as a Duplicate
Two mesh objects are duplicates if their vertices occupy the **same world-space positions** (within tolerance). This covers the typical CAD case: the same part imported twice, stacked exactly on top of itself.

---

## Algorithm: Layered Pyramid

Work is split into progressively more expensive tiers. Each tier reduces the candidate pool before the next tier fires. All comparisons are upper-triangle only — if A has already been tested against B, B is never tested against A.

### Tier 0 — Shared mesh data-block (free)
`obj_a.data is obj_b.data` → confirmed duplicate immediately. Handles Blender-linked duplicates without any geometry work.

### Tier 1 — Topology signature (O(1) per object)
Group by `(vertex_count, edge_count, polygon_count)`. Objects in different groups cannot be duplicates. Discard singleton groups.

### Tier 2 — Bounding box dimensions (O(1) per object)
Within each topology group, sub-group by rounded world-space bounding box extents `(dx, dy, dz)`. Objects with different bounding box sizes are not duplicates.

### Tier 3 — Bounding box center (O(1) per object)
Sub-group by rounded world-space bounding box centre `(cx, cy, cz)`. Objects at different positions in the world are not duplicates.
*(This tier alone eliminates almost everything in the CAD case.)*

### Tier 4 — One-vertex membership check (O(V) with early bail-out)
For candidate pair (A, B): take vertex 0 of A in world space. Build a set of all world-space vertex positions for B (rounded to tolerance). If vertex 0 of A is not a member → not duplicates. Early exit avoids the full hash computation for most surviving candidates.

### Tier 5 — Full vertex hash (O(V log V), computed once per object)
Sort all world-space vertex positions (rounded to tolerance) into a tuple and hash it. Objects with matching hashes are confirmed duplicates. Each object's hash is computed at most once and cached within the operator run.

---

## Pairwise Comparison Logic (no redundant pairs)

```
duplicates = set()

for i in range(len(candidates)):
    if candidates[i] in duplicates:
        continue                          # already a duplicate, skip as reference
    for j in range(i+1, len(candidates)):
        if candidates[j] in duplicates:
            continue                      # already confirmed, skip as target
        if are_duplicates(candidates[i], candidates[j], tolerance):
            duplicates.add(candidates[j])
```

- A-B and B-A are never both tested (j > i always).
- B-C and B-D are still tested if B was not itself a duplicate of A.
- Once an object is in `duplicates` it is skipped in both loops — never re-examined.

"Original" = whichever object appears first (lower index) in the sorted candidates list. Candidates are sorted by object name alphabetically so the result is deterministic.

---

## Result Behaviour
- Deselect all objects in the current selection.
- Re-select only the duplicates (not the originals).
- Print a status message: "Found N duplicates across M groups" (or "No duplicates found").
- Works on the **current selection only** — objects not selected are ignored entirely.

---

## UI
Single panel in the 3D Viewport sidebar (N-panel), category "Duplicates".

```
[ Select Duplicates ]
Tolerance: [====|----] 0.0001
```

- Tolerance stored as a `FloatProperty` on the Scene so it persists across button presses within a session.
- Default: `0.0001` Blender units.
- Min: `0.0` / Max: `0.01` (soft), displayed with 6 decimal places.
- Pressing the button again with a new tolerance re-runs the full check.

---

## File Structure
```
duplicate_objects/
    __init__.py        # bl_info, register(), unregister()
```
Single-file addon for simplicity; no external dependencies.

---

## Implementation Steps

- [x] Scaffold addon: `bl_info`, empty `register`/`unregister`, minimal panel
- [x] Add `tolerance` FloatProperty to Scene
- [x] Implement Tier 0–3 pre-filters (grouping, no full geometry read yet)
- [x] Implement Tier 4 one-vertex membership check
- [x] Implement Tier 5 full vertex hash with per-run cache
- [x] Wire up pairwise loop with upper-triangle + duplicate-skip logic
- [x] Apply result: deselect all, select duplicates, report status
- [ ] Test with synthetic scenes (0 duplicates, 2 duplicates, 5-way group, mixed)
- [ ] Test performance with large selections (100+ objects)
