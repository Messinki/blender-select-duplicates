bl_info = {
    "name": "Select Duplicates",
    "author": "",
    "version": (1, 0, 0),
    "blender": (5, 1, 0),
    "location": "View3D > Sidebar > Duplicates",
    "description": "Select duplicate mesh objects within the current selection",
    "category": "Object",
}

import bpy
import mathutils


def _round_vec(v, digits):
    return (round(v.x, digits), round(v.y, digits), round(v.z, digits))


def _tolerance_to_digits(tolerance):
    if tolerance <= 0.0:
        return 9
    import math
    return max(0, -int(math.floor(math.log10(tolerance))))


def _bbox_world(obj):
    corners = [obj.matrix_world @ mathutils.Vector(c) for c in obj.bound_box]
    xs = [c.x for c in corners]
    ys = [c.y for c in corners]
    zs = [c.z for c in corners]
    return (
        (min(xs) + max(xs)) / 2,
        (min(ys) + max(ys)) / 2,
        (min(zs) + max(zs)) / 2,
        max(xs) - min(xs),
        max(ys) - min(ys),
        max(zs) - min(zs),
    )


def _vertex_set(obj, digits):
    mw = obj.matrix_world
    return frozenset(
        _round_vec(mw @ v.co, digits) for v in obj.data.vertices
    )


def _vertex_hash(obj, digits, cache):
    if obj.name not in cache:
        mw = obj.matrix_world
        positions = sorted(
            _round_vec(mw @ v.co, digits) for v in obj.data.vertices
        )
        cache[obj.name] = hash(tuple(positions))
    return cache[obj.name]


def _are_duplicates(a, b, digits, hash_cache):
    # Tier 0: shared data-block
    if a.data is b.data:
        return True

    # Tier 4: first vertex of A must exist in B's vertex set
    if not a.data.vertices:
        return False
    mw_a = a.matrix_world
    v0 = _round_vec(mw_a @ a.data.vertices[0].co, digits)
    b_vset = _vertex_set(b, digits)
    if v0 not in b_vset:
        return False

    # Tier 5: full hash comparison
    return _vertex_hash(a, digits, hash_cache) == _vertex_hash(b, digits, hash_cache)


class OBJECT_OT_select_duplicates(bpy.types.Operator):
    bl_idname = "object.select_duplicates"
    bl_label = "Select Duplicates"
    bl_description = "Select duplicate mesh objects within the current selection"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        tolerance = context.scene.duplicate_objects_tolerance
        digits = _tolerance_to_digits(tolerance)

        all_selected = list(context.selected_objects)
        selected_meshes = sorted(
            [o for o in all_selected if o.type == "MESH"],
            key=lambda o: o.name,
        )

        if len(selected_meshes) < 2:
            self.report({"INFO"}, "Need at least 2 selected mesh objects")
            return {"FINISHED"}

        # Tier 1: group by topology signature
        topo_groups = {}
        for obj in selected_meshes:
            m = obj.data
            key = (len(m.vertices), len(m.edges), len(m.polygons))
            topo_groups.setdefault(key, []).append(obj)

        candidates_by_group = [g for g in topo_groups.values() if len(g) > 1]

        # Tier 2 + 3: sub-group by bbox dims then bbox centre
        def _refine_groups(groups, digits):
            refined = []
            for group in groups:
                sub = {}
                for obj in group:
                    cx, cy, cz, dx, dy, dz = _bbox_world(obj)
                    dims_key = (
                        round(dx, digits), round(dy, digits), round(dz, digits),
                    )
                    centre_key = (
                        round(cx, digits), round(cy, digits), round(cz, digits),
                    )
                    sub.setdefault((dims_key, centre_key), []).append(obj)
                for sg in sub.values():
                    if len(sg) > 1:
                        refined.append(sg)
            return refined

        candidate_groups = _refine_groups(candidates_by_group, digits)

        hash_cache = {}
        duplicate_set = set()
        group_count = 0

        for group in candidate_groups:
            group_had_duplicate = False
            for i in range(len(group)):
                if group[i] in duplicate_set:
                    continue
                for j in range(i + 1, len(group)):
                    if group[j] in duplicate_set:
                        continue
                    if _are_duplicates(group[i], group[j], digits, hash_cache):
                        duplicate_set.add(group[j])
                        group_had_duplicate = True
            if group_had_duplicate:
                group_count += 1

        # Apply selection: deselect everything, then re-select only duplicates
        for obj in all_selected:
            obj.select_set(False)
        for obj in duplicate_set:
            obj.select_set(True)

        n = len(duplicate_set)
        if n == 0:
            self.report({"INFO"}, "No duplicates found")
        else:
            self.report({"INFO"}, f"Found {n} duplicate{'s' if n != 1 else ''} across {group_count} group{'s' if group_count != 1 else ''}")

        return {"FINISHED"}


class VIEW3D_PT_select_duplicates(bpy.types.Panel):
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Duplicates"
    bl_label = "Select Duplicates"

    def draw(self, context):
        layout = self.layout
        layout.operator("object.select_duplicates")
        layout.prop(context.scene, "duplicate_objects_tolerance", text="Tolerance")


def register():
    bpy.utils.register_class(OBJECT_OT_select_duplicates)
    bpy.utils.register_class(VIEW3D_PT_select_duplicates)
    bpy.types.Scene.duplicate_objects_tolerance = bpy.props.FloatProperty(
        name="Tolerance",
        description="Maximum distance between vertices to be considered the same position",
        default=0.0001,
        min=0.0,
        soft_max=0.01,
        precision=6,
        unit="LENGTH",
    )


def unregister():
    bpy.utils.unregister_class(VIEW3D_PT_select_duplicates)
    bpy.utils.unregister_class(OBJECT_OT_select_duplicates)
    del bpy.types.Scene.duplicate_objects_tolerance


if __name__ == "__main__":
    register()
