# Select Duplicates — Blender Addon

A Blender 5.1 addon that finds and selects duplicate mesh objects within your current selection. Useful for cleaning up CAD imports where the same part has been accidentally stacked on top of itself.

## What counts as a duplicate

Two objects are duplicates if all their vertices occupy the **same world-space positions** within a configurable tolerance. Objects at different locations are never flagged, even if they share the same shape. This is intentional — the goal is to catch stacked copies, not similar-looking parts placed around a scene.

## Installation

1. Download `select_duplicates.zip`
2. In Blender: **Edit → Preferences → Add-ons → Install**
3. Select the zip and enable **Select Duplicates**

## Usage

Open the **N-panel** in the 3D Viewport and switch to the **Duplicates** tab.

```
[ Select Duplicates ]
Tolerance: [====|----] 0.0001
```

1. Select the objects you want to check — lights, cameras, and other non-mesh objects are ignored entirely
2. Adjust **Tolerance** if needed (default `0.0001` Blender units, range `0.0` – `0.01`)
3. Click **Select Duplicates**
4. All duplicates are now selected; the originals are deselected — press `X` to delete

The "original" is determined alphabetically: the object whose name comes first is kept, all others are selected as duplicates. This makes the result deterministic regardless of selection order.

The tolerance value is stored on the Scene and persists across button presses within a session. Re-running with a different tolerance re-checks the full selection from scratch.

A status message reports how many duplicates were found and across how many groups, e.g. `Found 3 duplicates across 2 groups`.

## Algorithm

Detection runs a layered filter pyramid. Each tier cheaply eliminates non-candidates before the next, more expensive tier runs. Only pairs that survive every filter reach the geometry comparison stage.

Pairwise comparisons use an upper-triangle loop — if A has already been compared against B, B is never compared against A. Once an object is confirmed as a duplicate it is skipped in both the outer and inner loop.

| Tier | Check | Cost |
|------|-------|------|
| 0 | Shared mesh data-block (`obj_a.data is obj_b.data`) | Free — handles Blender-linked duplicates with no geometry work |
| 1 | Topology signature `(vertex_count, edge_count, polygon_count)` | O(1) per object — objects with different counts grouped out |
| 2 | World-space bounding box dimensions `(dx, dy, dz)` | O(1) per object — different-sized objects eliminated |
| 3 | World-space bounding box centre `(cx, cy, cz)` | O(1) per object — objects at different positions eliminated |
| 4 | Vertex 0 of A present in B's world-space vertex set | O(V) with early bail-out |
| 5 | Full sorted world-space vertex hash, cached per object per run | O(V log V), computed at most once per object |

Tiers 2 and 3 together eliminate nearly all candidates in the typical CAD case. The geometry tiers (4 and 5) only fire for the rare pairs that survive all spatial filters.

```python
for i in range(len(candidates)):
    if candidates[i] in duplicates:
        continue                        # already a duplicate, skip as reference
    for j in range(i+1, len(candidates)):
        if candidates[j] in duplicates:
            continue                    # already confirmed, skip as target
        if are_duplicates(candidates[i], candidates[j], tolerance):
            duplicates.add(candidates[j])
```
