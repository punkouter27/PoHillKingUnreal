"""Prepare the fighter "Matt" from Assets/Art/Raw/Matt/Matt.glb, an unrigged textured mesh (an AI-generated man in a
sweatshirt and shorts, barefoot, standing in an A-pose on a flat base plate welded to his soles, a card in his left
hand). Run in headless Blender:

    "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup --python scripts/make_matt.py

The pipeline is scripts/make_grandpa.py's (clean, rig with bone heat, T-pose + walk-cycle export, game rest pose,
rig JSON, game FBX + textures, archived .blend), configured for Matt, with two of its steps replaced:
  - before cleaning, the base plate is cut off just above its top face and the cut soles are capped, so his height
    is measured from his soles (HEIGHT_M = 1.85);
  - the hips are centred over his thighs, not his trunk (his belly sits far forward of his hips);
  - the arm landmarks: his A-pose hands hang at about half his height, below the band make_grandpa.py looks for
    arms in, so each arm is found outward of the shoulder instead. The card stays in his hand (it rides on Hand.L).
Log and renders: SCREENSHOTS/matt-261201/. Profile of his physics body: Training/koth/build_matt.py.
"""

import os
import sys

import bmesh
import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_grandpa as mg  # noqa: E402

mg.configure("Matt", 1.85, 20.0, "matt-261201")


def cut_base(body):
    """Delete the base plate under his feet: bisect just above the plate's surface beside the feet, cap the cut soles,
    then drop the pieces of the plate's curled rim that stick up through the cut (everything but the largest island).
    His toes sink a little into the plate, so the cut sits at its 99th percentile, not its highest point."""
    co = mg.verts(body)
    zmax = co[:, 2].max()
    above = co[co[:, 2] > 0.1 * zmax]
    centre = np.median(above[:, :2], axis=0)
    low = co[co[:, 2] < 0.075 * zmax]
    far = low[np.linalg.norm(low[:, :2] - centre, axis=1) > 0.6 * np.linalg.norm(low[:, :2] - centre, axis=1).max()]
    top = float(np.percentile(far[:, 2], 99))
    cut = top + 0.0006 * zmax
    mg.ops(body, "EDIT")
    bm = bmesh.from_edit_mesh(body.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-5)  # the importer splits vertices at UV seams
    geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
    res = bmesh.ops.bisect_plane(bm, geom=geom, plane_co=(0, 0, cut), plane_no=(0, 0, 1), clear_inner=True)
    edges = [e for e in res["geom_cut"] if isinstance(e, bmesh.types.BMEdge) and e.is_valid]
    bmesh.ops.holes_fill(bm, edges=edges, sides=0)
    # islands: keep the largest (the body)
    bm.verts.index_update()
    island, k = {}, -1
    for v in bm.verts:
        if v.index in island:
            continue
        stack, k = [v], k + 1
        island[v.index] = k
        while stack:
            x = stack.pop()
            for e in x.link_edges:
                o = e.other_vert(x)
                if o.index not in island:
                    island[o.index] = k
                    stack.append(o)
    sizes = np.bincount(np.array(list(island.values())))
    keep = int(sizes.argmax())
    drop = [v for v in bm.verts if island[v.index] != keep]
    bmesh.ops.delete(bm, geom=drop, context="VERTS")
    bmesh.update_edit_mesh(body.data)
    bpy.ops.object.mode_set(mode="OBJECT")
    mg.say(
        f"0. base plate: surface at z {top:.4f}, cut at {cut:.4f} (scan units), {len(edges)} cut edges capped, "
        f"{len(sizes) - 1} rim pieces ({len(drop)} vertices) dropped"
    )


def hips_x(co):
    """x of the thighs inside the shorts: his belly is far forward of his hips, so the trunk's x would put the hips
    over his toes."""
    H = mg.HEIGHT_M
    s = co[(co[:, 2] > 0.30 * H) & (co[:, 2] < 0.45 * H) & (np.abs(co[:, 1]) < 0.25)]
    return float(np.median(s[:, 0]))


def landmarks(co, H):
    """make_grandpa.landmarks for legs, spine and head; the arms from the shoulder outward (A-pose)."""
    out = grandpa_landmarks(co, H)
    z_sh = 0.80 * H
    for side in "LR":
        sg = 1 if side == "L" else -1
        band = co[(np.abs(co[:, 2] - z_sh) < 0.015) & (sg * co[:, 1] > 0)]
        y_out = float(np.abs(band[:, 1]).max())  # the deltoid's outer surface
        sh_y = y_out - 0.055
        near = band[np.abs(np.abs(band[:, 1]) - sh_y) < 0.03]
        sh = np.array([(near[:, 0].min() + near[:, 0].max()) / 2, sg * sh_y, z_sh])
        clav = np.array([sh[0] + 0.01, sg * 0.03, z_sh + 0.01])
        # the hand: farthest point from the shoulder well outside the trunk and above the knees
        arm = co[(sg * co[:, 1] > sh_y + 0.06) & (co[:, 2] > 0.35 * H)]
        tip = arm[np.linalg.norm(arm - sh, axis=1).argmax()]
        u = (tip - sh) / np.linalg.norm(tip - sh)
        L = np.linalg.norm(tip - sh)
        side_pts = co[(sg * co[:, 1] > 0) & (co[:, 2] > 0.35 * H)]
        pts = [sh]
        for t in np.arange(0.08, L - 0.02, 0.03):
            q = side_pts[np.abs((side_pts - sh) @ u - t) < 0.02]
            q = q[np.linalg.norm((q - sh) - np.outer((q - sh) @ u, u), axis=1) < 0.09]
            if len(q) > 5:
                pts.append((q.min(0) + q.max(0)) / 2)
        pts = np.array(pts + [tip])
        seg = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]

        def at(s, pts=pts, seg=seg):
            return np.array([np.interp(s, seg, pts[:, k]) for k in range(3)])

        elbow, wrist = at(0.186 * H), at(0.332 * H)
        out[f"Shoulder.{side}"] = (clav, sh)
        out[f"UpperArm.{side}"] = (sh, elbow)
        out[f"LowerArm.{side}"] = (elbow, wrist)
        out[f"Hand.{side}"] = (wrist, tip)
    return out


grandpa_landmarks = mg.landmarks
mg.landmarks = landmarks
mg.PRE_CLEAN = cut_base
mg.HIPS_X = hips_x

if __name__ == "__main__":
    mg.run()
