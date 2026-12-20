import math
import tkinter as tk
from tkinter import ttk

def newell_plane(vertices):
    a = b = c = 0.0
    n = len(vertices)
    for i in range(n):
        x1, y1, z1 = vertices[i]
        x2, y2, z2 = vertices[(i + 1) % n]
        a += (y1 - y2) * (z1 + z2)
        b += (z1 - z2) * (x1 + x2)
        c += (x1 - x2) * (y1 + y2)
    length = math.sqrt(a * a + b * b + c * c)
    if length > 1e-9:
        a, b, c = a / length, b / length, c / length
    vx, vy, vz = vertices[0]
    d = -(a * vx + b * vy + c * vz)
    return a, b, c, d


def plane_test_all_same_side(plane, points, target_sign, eps=1e-4):
    a, b, c, d = plane
    vals = [a * x + b * y + c * z + d for x, y, z in points]
    if target_sign > 0:
        return all(v >= -eps for v in vals) and any(v > eps for v in vals)
    return all(v <= eps for v in vals) and any(v < -eps for v in vals)


def bbox_xy(poly):
    xs = [p[0] for p in poly]
    ys = [p[1] for p in poly]
    return min(xs), max(xs), min(ys), max(ys)


def overlap_1d(a0, a1, b0, b1, eps=1e-6):
    return min(a1, b1) - max(a0, b0) > eps


def point_in_poly_2d(x, y, poly):
    inside = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if (y1 > y) != (y2 > y):
            denom = (y2 - y1) if abs(y2 - y1) > 1e-12 else 1e-12
            x_int = x1 + (x2 - x1) * (y - y1) / denom
            if x < x_int:
                inside = not inside
    return inside


def projections_overlap_2d(poly_p, poly_q):
    p_min_x, p_max_x, p_min_y, p_max_y = bbox_xy(poly_p)
    q_min_x, q_max_x, q_min_y, q_max_y = bbox_xy(poly_q)
    if not overlap_1d(p_min_x, p_max_x, q_min_x, q_max_x):
        return False
    if not overlap_1d(p_min_y, p_max_y, q_min_y, q_max_y):
        return False

    for x, y in poly_p:
        if point_in_poly_2d(x, y, poly_q):
            return True
    for x, y in poly_q:
        if point_in_poly_2d(x, y, poly_p):
            return True

    def seg_intersect(a, b, c, d):
        def ccw(u, v, w):
            return (w[1] - u[1]) * (v[0] - u[0]) > (v[1] - u[1]) * (w[0] - u[0])
        return ccw(a, c, d) != ccw(b, c, d) and ccw(a, b, c) != ccw(a, b, d)

    for i in range(len(poly_p)):
        a, b = poly_p[i], poly_p[(i + 1) % len(poly_p)]
        for j in range(len(poly_q)):
            c, d = poly_q[j], poly_q[(j + 1) % len(poly_q)]
            if seg_intersect(a, b, c, d):
                return True
    return False


def make_box_faces(cx, cy, cz, sx, sy, sz, color, name):
    hx, hy, hz = sx / 2, sy / 2, sz / 2
    v = [
        (cx - hx, cy - hy, cz - hz),
        (cx + hx, cy - hy, cz - hz),
        (cx + hx, cy + hy, cz - hz),
        (cx - hx, cy + hy, cz - hz),
        (cx - hx, cy - hy, cz + hz),
        (cx + hx, cy - hy, cz + hz),
        (cx + hx, cy + hy, cz + hz),
        (cx - hx, cy + hy, cz + hz),
    ]
    raw_faces = [
        ([v[4], v[5], v[6], v[7]], "front"),
        ([v[1], v[0], v[3], v[2]], "back"),
        ([v[0], v[4], v[7], v[3]], "left"),
        ([v[5], v[1], v[2], v[6]], "right"),
        ([v[3], v[7], v[6], v[2]], "top"),
        ([v[0], v[1], v[5], v[4]], "bottom"),
    ]
    faces = []
    for verts, side in raw_faces:
        plane = newell_plane(verts)
        a, b, c, d = plane
        if a * cx + b * cy + c * cz + d > 0:
            plane = (-a, -b, -c, -d)
        faces.append({
            "obj": name,
            "face": f"{name}:{side}",
            "verts": verts,
            "plane": plane,
            "color": color,
        })
    return faces


def create_scene_5_objects():
    objects = [
        make_box_faces(-2.4, -0.5, -1.8, 2.6, 2.4, 2.2, "#60a5fa", "Obj1"),
        make_box_faces(-0.8, 0.2, 0.4, 2.4, 2.2, 2.2, "#34d399", "Obj2"),
        make_box_faces(1.4, -0.3, -0.8, 2.6, 2.6, 2.4, "#fbbf24", "Obj3"),
        make_box_faces(0.3, 1.3, 1.6, 2.2, 1.8, 2.0, "#f87171", "Obj4"),
        make_box_faces(2.6, 1.2, 0.6, 2.0, 2.1, 2.1, "#c084fc", "Obj5"),
    ]
    faces = []
    for obj_faces in objects:
        faces.extend(obj_faces)
    return faces


def newell_newell_sancha_sort(faces):
    pending = sorted(faces, key=lambda f: min(v[2] for v in f["verts"]))
    ordered = []
    swapped_from_pending = set()
    max_steps = len(pending) * len(pending) * 4 + 20
    steps = 0

    while pending and steps < max_steps:
        steps += 1
        p = pending[0]
        p_zmax = max(v[2] for v in p["verts"])
        p_bbox = bbox_xy([(x, y) for x, y, _ in p["verts"]])
        p_proj = [(x, y) for x, y, _ in p["verts"]]

        conflict_idx = None
        for idx in range(1, len(pending)):
            q = pending[idx]
            q_zmin = min(v[2] for v in q["verts"])
            if q_zmin >= p_zmax:
                break

            q_bbox = bbox_xy([(x, y) for x, y, _ in q["verts"]])
            if not overlap_1d(p_bbox[0], p_bbox[1], q_bbox[0], q_bbox[1]):
                continue
            if not overlap_1d(p_bbox[2], p_bbox[3], q_bbox[2], q_bbox[3]):
                continue

            q_proj = [(x, y) for x, y, _ in q["verts"]]
            if not projections_overlap_2d(p_proj, q_proj):
                continue

            if plane_test_all_same_side(q["plane"], p["verts"], target_sign=-1):
                continue
            if plane_test_all_same_side(p["plane"], q["verts"], target_sign=+1):
                continue

            conflict_idx = idx
            break

        if conflict_idx is None:
            ordered.append(pending.pop(0))
        else:
            q = pending[conflict_idx]
            key = (p["face"], q["face"])
            if key in swapped_from_pending:
                ordered.append(pending.pop(0))
            else:
                swapped_from_pending.add(key)
                pending.pop(conflict_idx)
                pending.insert(0, q)

    ordered.extend(pending)
    return ordered


class NNSLabApp(tk.Tk):
    W, H = 760, 560

    def __init__(self):
        super().__init__()
        self.resizable(False, False)

        self.scale = 58.0
        self.yaw = 0.55
        self.pitch = -0.35
        self.faces = create_scene_5_objects()

        self._build_ui()
        self.redraw()

    def _build_ui(self):
        root = ttk.Frame(self, padding=8)
        root.pack()

        self.canvas = tk.Canvas(root, width=self.W, height=self.H, bg="#ffffff", highlightthickness=1)
        self.canvas.grid(row=0, column=0, padx=(0, 8))
        self.canvas.bind("<MouseWheel>", self.on_wheel)

        panel = ttk.Frame(root, width=240)
        panel.grid(row=0, column=1, sticky="n")

        view_box = ttk.LabelFrame(panel, text="1. Оси, сетка и масштаб", padding=8)
        view_box.pack(fill="x")

        self.show_axes = tk.BooleanVar(value=True)
        self.show_grid = tk.BooleanVar(value=True)
        self.backface_cull = tk.BooleanVar(value=True)

        ttk.Checkbutton(view_box, text="Координатные оси", variable=self.show_axes, command=self.redraw).pack(anchor="w")
        ttk.Checkbutton(view_box, text="Масштабная сетка", variable=self.show_grid, command=self.redraw).pack(anchor="w")
        ttk.Checkbutton(view_box, text="Отсечение нелицевых граней", variable=self.backface_cull, command=self.redraw).pack(anchor="w")

        btn_row = ttk.Frame(view_box)
        btn_row.pack(fill="x", pady=(8, 0))
        ttk.Button(btn_row, text="Масштаб +", command=lambda: self.change_scale(1.15)).pack(side="left", expand=True, fill="x", padx=(0, 2))
        ttk.Button(btn_row, text="Масштаб -", command=lambda: self.change_scale(1 / 1.15)).pack(side="left", expand=True, fill="x", padx=2)
        ttk.Button(btn_row, text="Сброс", command=self.reset_view).pack(side="left", expand=True, fill="x", padx=(2, 0))
        rot_box = ttk.LabelFrame(panel, text="Ракурс (поворот)", padding=8)
        rot_box.pack(fill="x", pady=(8, 0))

        rot_row = ttk.Frame(rot_box)
        rot_row.pack(fill="x")
        ttk.Button(rot_row, text="Влево", command=lambda: self.rotate(-0.18, 0)).pack(side="left", expand=True,
                                                                                      fill="x", padx=(0, 2))
        ttk.Button(rot_row, text="Вправо", command=lambda: self.rotate(0.18, 0)).pack(side="left", expand=True,
                                                                                      fill="x", padx=2)
        ttk.Button(rot_row, text="Вверх", command=lambda: self.rotate(0, -0.15)).pack(side="left", expand=True,
                                                                                      fill="x", padx=2)
        ttk.Button(rot_row, text="Вниз", command=lambda: self.rotate(0, 0.15)).pack(side="left", expand=True, fill="x",
                                                                                    padx=(2, 0))

    def rotate(self, dyaw, dpitch):
        self.yaw += dyaw
        self.pitch = max(-1.3, min(1.3, self.pitch + dpitch))
        self.redraw()

    def change_scale(self, factor):
        self.scale = max(20.0, min(160.0, self.scale * factor))
        self.redraw()

    def on_wheel(self, event):
        self.change_scale(1.1 if event.delta > 0 else 1 / 1.1)

    def reset_view(self):
        self.scale = 58.0
        self.yaw = 0.55
        self.pitch = -0.35
        self.redraw()

    def rot_point(self, x, y, z):
        cy, sy = math.cos(self.yaw), math.sin(self.yaw)
        cp, sp = math.cos(self.pitch), math.sin(self.pitch)
        x1 = x * cy + z * sy
        z1 = -x * sy + z * cy
        y2 = y * cp - z1 * sp
        z2 = y * sp + z1 * cp
        return x1, y2, z2

    def to_screen(self, x, y):
        return self.W / 2 + x * self.scale, self.H / 2 - y * self.scale

    def redraw(self):
        self.canvas.delete("all")

        if self.show_grid.get():
            step = max(20.0, self.scale)
            i = 0
            while True:
                offset = i * step
                x_l = self.W / 2 - offset
                x_r = self.W / 2 + offset
                if x_l < 0 and x_r > self.W:
                    break
                for x in (x_l, x_r):
                    if 0 <= x <= self.W:
                        self.canvas.create_line(x, 0, x, self.H, fill="#eef2f7")
                i += 1
            j = 0
            while True:
                offset = j * step
                y_t = self.H / 2 - offset
                y_b = self.H / 2 + offset
                if y_t < 0 and y_b > self.H:
                    break
                for y in (y_t, y_b):
                    if 0 <= y <= self.H:
                        self.canvas.create_line(0, y, self.W, y, fill="#eef2f7")
                j += 1

        if self.show_axes.get():
            origin = self.to_screen(*self.rot_point(0, 0, 0)[:2])
            for axis_vec, label, col in [
                ((5.5, 0, 0), "X", "#dc2626"),
                ((0, 4.5, 0), "Y", "#16a34a"),
                ((0, 0, 5.5), "Z", "#2563eb"),
            ]:
                rx, ry, _ = self.rot_point(*axis_vec)
                sx, sy = self.to_screen(rx, ry)
                self.canvas.create_line(origin[0], origin[1], sx, sy, fill=col, width=2, arrow=tk.LAST)
                self.canvas.create_text(sx + 10, sy - 6, text=label, fill=col, font=("TkDefaultFont", 10, "bold"))

        rotated_faces = []
        for f in self.faces:
            rverts = [self.rot_point(*v) for v in f["verts"]]
            plane = newell_plane(rverts)
            _, _, c, _ = plane
            if self.backface_cull.get() and c <= 0:
                continue
            rotated_faces.append({
                "obj": f["obj"],
                "face": f["face"],
                "verts": rverts,
                "plane": plane,
                "color": f["color"],
            })

        ordered = newell_newell_sancha_sort(rotated_faces)

        for f in ordered:
            pts = []
            for x, y, _ in f["verts"]:
                sx, sy = self.to_screen(x, y)
                pts.extend([sx, sy])
            self.canvas.create_polygon(pts, fill=f["color"], outline="#1e293b", width=1.2)


if __name__ == "__main__":
    NNSLabApp().mainloop()
