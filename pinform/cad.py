"""All dimensions in mm. Z=0 is the board-facing datum."""

import math
import time
import cadquery as cq
from .design import Spec, Issue, check


def block(l, d, h, x=0, y=0, z=0):
    return cq.Workplane("XY", origin=(x, y, z)).box(
        l, d, h, centered=(True, True, False)
    )


def shroud(s, length, depth, height, floor, grid, width):
    t = s.wall
    body = block(length, depth, height).edges("|Z").chamfer(0.38)
    body = body.cut(block(length - 2 * t, depth - 2 * t, height, z=floor))
    body = body.faces(">Z").edges().chamfer(0.145)
    if s.keyed:
        key = min(length * 0.27, 4.1)
        body = body.cut(block(key, 2 * t + 1, height, y=-depth / 2, z=floor + 0.5))
    # Molded rails on the two end faces, recessed channels and a pin-one index.
    for side in (-1, 1):
        x = side * length / 2
        body = body.cut(block(0.54, depth * 0.40, height, x=x, z=1.1))
        for j in (-1, 1):
            rail = block(0.52, 0.64, height - 0.78, x=x, y=j * depth * 0.315, z=0.32)
            body = body.union(rail.edges(">Z").chamfer(0.15))
        if length > 10:
            for j in (-1, 1):
                rib = block(
                    0.85, 0.54, height - 0.50, x=side * length * 0.36, y=j * depth / 2
                )
                body = body.union(rib.edges(">Z").chamfer(0.16))
    tri = (
        cq.Workplane("XZ", origin=(-length * 0.245, -depth / 2 + 0.05, height * 0.72))
        .polyline([(-0.52, 0.45), (0.52, 0.45), (0, -0.48)])
        .close()
        .extrude(0.19)
    )
    body = body.union(tri)
    holes = (
        cq.Workplane("XY", origin=(0, 0, -0.5))
        .pushPoints(grid)
        .rect(width + 0.06, width + 0.06)
        .extrude(floor + 1)
    )
    return body.cut(holes).val()


def mesh(shape):
    vertices, triangles = shape.tessellate(0.02, 0.12)
    return dict(
        vertices=[round(c, 5) for v in vertices for c in v.toTuple()],
        indices=[i for triangle in triangles for i in triangle],
    )


def build(result, folder):
    start = time.perf_counter()
    s, w = Spec(**result["spec"]), result["width"]
    check(s, w)
    cols = s.pins // s.rows
    grid = [
        ((i - (cols - 1) / 2) * s.pitch, (j - (s.rows - 1) / 2) * s.pitch)
        for j in range(s.rows)
        for i in range(cols)
    ]
    l = (cols - 1) * s.pitch + 3.8 + 2 * s.wall
    d = (s.rows - 1) * s.pitch + 3.8 + 2 * s.wall
    h = {2.54: 8.8, 2.0: 7.5, 1.27: 6.2}[s.pitch]
    floor = h * 0.245
    body = shroud(s, l, d, h, floor, grid, w)
    contact = (
        block(w, w, h + s.tail - 0.68, z=-s.tail).edges("#Z").chamfer(w * 0.29).val()
    )
    pins = [contact.translate((x, y, 0)) for x, y in grid]
    metal = cq.Compound.makeCompound(pins)
    assembly = cq.Assembly(name="PF-Header")
    assembly.add(body, name="Shroud", color=cq.Color(0.12, 0.16, 0.22))
    for i, pin in enumerate(pins):
        assembly.add(pin, name=f"Contact-{i+1:02}", color=cq.Color(0.95, 0.68, 0.21))
    solid = cq.Compound.makeCompound([body, *pins])
    if not solid.isValid() or len(solid.Solids()) != s.pins + 1:
        raise Issue("Invalid solid topology.", "cad")
    interference = body.intersect(metal).Volume()
    if interference > 1e-7:
        raise Issue("Contact and shroud overlap.", "cad")
    assembly.export(str(folder / "header.step"))
    solid.exportStl(str(folder / "header.stl"), tolerance=0.02, angularTolerance=0.12)
    back = cq.importers.importStep(str(folder / "header.step")).val()
    if (
        not back.isValid()
        or len(back.Solids()) != s.pins + 1
        or not math.isclose(back.Volume(), solid.Volume(), rel_tol=1e-6)
    ):
        raise Issue(
            "STEP re-import failed volume, topology or part count check.", "cad"
        )
    bounds = solid.BoundingBox()
    gap = s.hole - math.sqrt(2) * w
    checks = [
        [
            "Solid integrity",
            f"{len(solid.Solids())} valid solids",
            "OpenCascade topology validation",
        ],
        [
            "Interference",
            f"{interference:.3f} mm³",
            "Shared volume of housing and contact array",
        ],
        [
            "Hole clearance",
            f"{gap:.3f} mm",
            "Finished drill minus pin diagonal ≥ 0.10 mm",
        ],
        [
            "Board web",
            f"{s.pitch-s.hole:.2f} mm",
            "Pitch minus hole diameter ≥ 0.35 mm",
        ],
        [
            "Contact spacing",
            f"{s.pitch-w:.2f} mm",
            "Nominal edge gap between adjacent pins",
        ],
        [
            "STEP round trip",
            "Verified",
            "Re-imported topology, count and volume within 1 ppm",
        ],
    ]
    return dict(
        size=[round(v, 3) for v in (bounds.xlen, bounds.ylen, bounds.zlen)],
        volume=round(solid.Volume(), 3),
        checks=checks,
        geometry=dict(body=mesh(body), pin=mesh(contact), grid=grid),
        cad_ms=round(1000 * (time.perf_counter() - start), 2),
    )
