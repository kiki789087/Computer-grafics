import sys
import tkinter as tk
from tkinter import filedialog, messagebox
from pathlib import Path

import numpy as np

WIDTH, HEIGHT = 900, 640
DEFAULT_KD = (0.6, 0.6, 0.6)
START_YAW, START_PITCH = -30.0, 25.0


def read_text(path):
    data = Path(path).read_bytes()
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1251")


def load_mtl(path):
    materials, name = {}, None
    for line in read_text(path).splitlines():
        parts = line.split("#")[0].split()
        if not parts:
            continue
        if parts[0] == "newmtl":
            name = " ".join(parts[1:])
            materials[name] = DEFAULT_KD
        elif parts[0] == "Kd" and name is not None:
            materials[name] = tuple(float(x) for x in parts[1:4])
    return materials


def load_obj(path):
    vertices, faces, materials, warnings = [], [], {}, []
    current = None
    for line in read_text(path).splitlines():
        parts = line.split("#")[0].split()
        if not parts:
            continue
        key = parts[0]
        if key == "v":
            vertices.append([float(x) for x in parts[1:4]])
        elif key == "mtllib":
            mtl = Path(path).parent / line.split(maxsplit=1)[1].strip()
            if mtl.is_file():
                materials.update(load_mtl(mtl))
            else:
                warnings.append(f"Не найден файл {mtl.name}")
        elif key == "usemtl":
            current = " ".join(parts[1:])
        elif key == "f":
            ids = [int(p.split("/")[0]) for p in parts[1:]]
            ids = [i - 1 if i > 0 else len(vertices) + i for i in ids]
            faces.append((ids, current))
    if not vertices or not faces:
        raise ValueError("В файле нет вершин или граней")
    missing = {m for _, m in faces if m is not None and m not in materials}
    if missing:
        warnings.append("Нет материалов: " + ", ".join(sorted(missing)))
    return np.array(vertices), faces, materials, warnings


def to_srgb(color):
    c = np.clip(color, 0, 1)
    c = np.where(c <= 0.0031308, 12.92 * c, 1.055 * c ** (1 / 2.4) - 0.055)
    return (c * 255).astype(np.uint8)


def rotation(yaw, pitch):
    a, b = np.radians(yaw), np.radians(pitch)
    ry = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
    rx = np.array([[1, 0, 0], [0, np.cos(b), -np.sin(b)], [0, np.sin(b), np.cos(b)]])
    return rx @ ry


def fill_triangle(image, zbuf, p, color):
    h, w = zbuf.shape
    x0, y0 = np.maximum(np.floor(p[:, :2].min(axis=0)).astype(int), 0)
    x1, y1 = np.minimum(np.ceil(p[:, :2].max(axis=0)).astype(int), (w - 1, h - 1))
    (ax, ay, az), (bx, by, bz), (cx, cy, cz) = p
    det = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
    if x0 > x1 or y0 > y1 or abs(det) < 1e-9:
        return
    ys, xs = np.mgrid[y0:y1 + 1, x0:x1 + 1]
    l1 = ((by - cy) * (xs - cx) + (cx - bx) * (ys - cy)) / det  # барицентрические
    l2 = ((cy - ay) * (xs - cx) + (ax - cx) * (ys - cy)) / det  # координаты
    l3 = 1 - l1 - l2
    z = l1 * az + l2 * bz + l3 * cz
    view = (slice(y0, y1 + 1), slice(x0, x1 + 1))
    mask = (l1 >= -1e-6) & (l2 >= -1e-6) & (l3 >= -1e-6) & (z > zbuf[view])
    zbuf[view][mask] = z[mask]
    image[view][mask] = color


def draw_edge(image, zbuf, a, b, bias):
    n = int(max(abs(b[0] - a[0]), abs(b[1] - a[1]))) + 1
    pts = a + (b - a) * np.linspace(0, 1, n)[:, None]
    x, y = np.rint(pts[:, 0]).astype(int), np.rint(pts[:, 1]).astype(int)
    ok = (x >= 0) & (x < zbuf.shape[1]) & (y >= 0) & (y < zbuf.shape[0])
    x, y, z = x[ok], y[ok], pts[ok, 2]
    visible = z >= zbuf[y, x] - bias
    image[y[visible], x[visible]] = (30, 41, 59)


def render(vertices, faces, materials, yaw, pitch, zoom=1.0,
           edges=True, light=True, width=WIDTH, height=HEIGHT):
    center = (vertices.max(axis=0) + vertices.min(axis=0)) / 2
    points = (vertices - center) @ rotation(yaw, pitch).T
    radius = np.linalg.norm(vertices - center, axis=1).max() or 1.0
    scale = 0.46 * min(width, height) / radius * zoom
    screen = points * scale
    screen[:, 0] += width / 2
    screen[:, 1] = height / 2 - screen[:, 1]

    image = np.full((height, width, 3), 255, np.uint8)
    zbuf = np.full((height, width), -np.inf)
    sun = np.array([0.3, 0.5, 0.8])
    sun /= np.linalg.norm(sun)

    for ids, name in faces:
        color = np.array(materials.get(name, DEFAULT_KD))
        if light:
            normal = np.cross(points[ids[1]] - points[ids[0]], points[ids[2]] - points[ids[0]])
            length = np.linalg.norm(normal)
            if length > 0:
                color = color * (0.35 + 0.65 * abs(normal @ sun) / length)
        rgb = to_srgb(color)
        for i in range(1, len(ids) - 1):        # грань делится на треугольники веером
            fill_triangle(image, zbuf, screen[[ids[0], ids[i], ids[i + 1]]], rgb)

    if edges:
        for ids, _ in faces:
            for a, b in zip(ids, ids[1:] + ids[:1]):
                draw_edge(image, zbuf, screen[a], screen[b], bias=1.5)
    return image


class Viewer:
    def __init__(self, root, path=None):
        self.root, self.model, self.drag = root, None, None
        self.yaw, self.pitch, self.zoom = START_YAW, START_PITCH, 1.0
        self.edges = tk.BooleanVar(value=True)
        self.light = tk.BooleanVar(value=True)
        root.title("Просмотр 3D-модели (OBJ + MTL)")

        bar = tk.Frame(root, padx=6, pady=6)
        bar.pack(fill="x")
        tk.Button(bar, text="Открыть OBJ...", command=self.open_dialog).pack(side="left")
        for text, var in (("Рёбра", self.edges), ("Освещение", self.light)):
            tk.Checkbutton(bar, text=text, variable=var, command=self.redraw).pack(side="left")
        for text, dy, dp in (("◄", -15, 0), ("►", 15, 0), ("▲", 0, -15), ("▼", 0, 15)):
            tk.Button(bar, text=text, width=2,
                      command=lambda a=dy, b=dp: self.rotate(a, b)).pack(side="left", padx=1)
        tk.Button(bar, text="Сброс", command=self.reset).pack(side="left", padx=6)
        self.status = tk.Label(bar, text="Файл не загружен")
        self.status.pack(side="right")

        self.canvas = tk.Canvas(root, width=WIDTH, height=HEIGHT, bg="white", highlightthickness=0)
        self.canvas.pack()
        self.canvas.bind("<ButtonPress-1>", lambda e: setattr(self, "drag", (e.x, e.y)))
        self.canvas.bind("<B1-Motion>", self.on_drag)
        self.canvas.bind("<MouseWheel>", lambda e: self.scale(1.1 if e.delta > 0 else 1 / 1.1))
        self.canvas.bind("<Button-4>", lambda e: self.scale(1.1))
        self.canvas.bind("<Button-5>", lambda e: self.scale(1 / 1.1))
        if path:
            self.load(path)

    def open_dialog(self):
        path = filedialog.askopenfilename(filetypes=[("Wavefront OBJ", "*.obj")])
        if path:
            self.load(path)

    def load(self, path):
        try:
            vertices, faces, materials, warnings = load_obj(path)
        except (OSError, ValueError, IndexError) as error:
            messagebox.showerror("Ошибка загрузки", str(error))
            return
        if any(i < 0 or i >= len(vertices) for ids, _ in faces for i in ids):
            messagebox.showerror("Ошибка загрузки", "Грань ссылается на несуществующую вершину")
            return
        self.model = (vertices, faces, materials)
        self.status.config(text=f"Файл: {Path(path).name} | Материалов: {len(materials)}")
        self.reset()
        if warnings:
            messagebox.showwarning("Внимание", "\n".join(warnings))

    def redraw(self):
        if not self.model:
            return
        image = render(*self.model, self.yaw, self.pitch, self.zoom,
                       self.edges.get(), self.light.get())
        ppm = f"P6 {WIDTH} {HEIGHT} 255\n".encode() + image.tobytes()
        self.photo = tk.PhotoImage(data=ppm, format="PPM")
        self.canvas.delete("all")
        self.canvas.create_image(0, 0, anchor="nw", image=self.photo)

    def rotate(self, dyaw, dpitch):
        self.yaw += dyaw
        self.pitch += dpitch
        self.redraw()

    def on_drag(self, event):
        x, y = self.drag
        self.drag = (event.x, event.y)
        self.rotate((event.x - x) * 0.5, (event.y - y) * 0.5)

    def scale(self, factor):
        self.zoom *= factor
        self.redraw()

    def reset(self):
        self.yaw, self.pitch, self.zoom = START_YAW, START_PITCH, 1.0
        self.redraw()


if __name__ == "__main__":
    window = tk.Tk()
    Viewer(window, sys.argv[1] if len(sys.argv) > 1 else None)
    window.mainloop()