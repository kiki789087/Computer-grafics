import math
import random
import tkinter as tk
from tkinter import colorchooser, messagebox, ttk


def signed_area(poly):
    if len(poly) < 3:
        return 0.0
    area = 0.0
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        area += x1 * y2 - x2 * y1
    return 0.5 * area


def convex_hull(points):
    pts = sorted(set((float(x), float(y)) for x, y in points))
    if len(pts) <= 2:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower = []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    upper = []
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def sutherland_hodgman_clip(subject_poly, clip_poly):
    if len(subject_poly) < 3 or len(clip_poly) < 3:
        return []
    clip = convex_hull(clip_poly)
    if len(clip) < 3:
        return []
    if signed_area(clip) < 0:
        clip.reverse()

    def inside(p, a, b):
        return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]) >= -1e-9

    def intersect(p1, p2, a, b):
        dc = (a[0] - b[0], a[1] - b[1])
        dp = (p1[0] - p2[0], p1[1] - p2[1])
        n1 = a[0] * b[1] - a[1] * b[0]
        n2 = p1[0] * p2[1] - p1[1] * p2[0]
        denom = dc[0] * dp[1] - dc[1] * dp[0]
        if abs(denom) < 1e-12:
            return p2
        return (n1 * dp[0] - n2 * dc[0]) / denom, (n1 * dp[1] - n2 * dc[1]) / denom

    output = [tuple(map(float, p)) for p in subject_poly]
    for i in range(len(clip)):
        a = clip[i]
        b = clip[(i + 1) % len(clip)]
        inp = output
        output = []
        if not inp:
            break
        s = inp[-1]
        for p in inp:
            if inside(p, a, b):
                if not inside(s, a, b):
                    output.append(intersect(s, p, a, b))
                output.append(p)
            elif inside(s, a, b):
                output.append(intersect(s, p, a, b))
            s = p
    return output


def draw_line_buf(buf, w, h, x0, y0, x1, y1, rgb):
    x0, y0, x1, y1 = int(round(x0)), int(round(y0)), int(round(x1)), int(round(y1))
    dx, dy = abs(x1 - x0), abs(y1 - y0)
    sx = 1 if x0 < x1 else -1
    sy = 1 if y0 < y1 else -1
    err = dx - dy
    while True:
        if 0 <= x0 < w and 0 <= y0 < h:
            buf[y0][x0] = rgb
        if x0 == x1 and y0 == y1:
            break
        e2 = 2 * err
        if e2 > -dy:
            err -= dy
            x0 += sx
        if e2 < dx:
            err += dx
            y0 += sy


def draw_point_buf(buf, w, h, x, y, rgb, radius=3):
    cx, cy = int(round(x)), int(round(y))
    r2 = radius * radius
    for dy in range(-radius, radius + 1):
        for dx in range(-radius, radius + 1):
            if dx * dx + dy * dy <= r2:
                px, py = cx + dx, cy + dy
                if 0 <= px < w and 0 <= py < h:
                    buf[py][px] = rgb


def fill_scanline_ael(buf, w, h, poly, fill_rgb):
    n = len(poly)
    if n < 3:
        return
    edges_by_y = {}
    y_min, y_max = h, -1
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if abs(y1 - y2) < 1e-9:
            continue
        if y1 > y2:
            x1, y1, x2, y2 = x2, y2, x1, y1
        ys = int(math.ceil(y1))
        ye = int(math.ceil(y2)) - 1
        if ye < ys:
            continue
        dx = (x2 - x1) / (y2 - y1)
        edges_by_y.setdefault(ys, []).append([ye, x1 + dx * (ys - y1), dx])
        y_min = min(y_min, ys)
        y_max = max(y_max, ye)

    ael = []
    for y in range(y_min, y_max + 1):
        if y in edges_by_y:
            ael.extend(edges_by_y[y])
        ael = [e for e in ael if e[0] >= y]
        ael.sort(key=lambda e: e[1])
        for i in range(0, len(ael) - 1, 2):
            xl = max(0, int(math.ceil(ael[i][1])))
            xr = min(w - 1, int(math.floor(ael[i + 1][1])))
            if 0 <= y < h:
                for x in range(xl, xr + 1):
                    buf[y][x] = fill_rgb
        for e in ael:
            e[1] += e[2]


def parse_points(text):
    pts = []
    for part in text.replace("\n", ";").split(";"):
        part = part.strip()
        if not part:
            continue
        nums = [p.strip() for p in part.replace(" ", ",").split(",") if p.strip()]
        if len(nums) != 2:
            raise ValueError(f"Неверные координаты: '{part}'")
        pts.append((float(nums[0]), float(nums[1])))
    return pts


def format_points(pts):
    return "; ".join(f"{int(round(x))},{int(round(y))}" for x, y in pts)


def hex_to_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i : i + 2], 16) for i in (0, 2, 4))


class SimpleLab13(tk.Tk):
    W, H = 640, 480

    def __init__(self):
        super().__init__()
        self.resizable(False, False)

        self.fill_hex = "#3b82f6"
        self.poly = []
        self.clip_win = []
        self.clipped = []
        self.do_fill = False

        self.photo = tk.PhotoImage(width=self.W, height=self.H)
        self._build_ui()
        self.draw_raster()

    def _build_ui(self):
        root = ttk.Frame(self, padding=8)
        root.grid(row=0, column=0)

        self.canvas = tk.Canvas(root, width=self.W, height=self.H, bg="#ffffff", highlightthickness=1)
        self.canvas.grid(row=0, column=0, padx=(0, 8))
        self.img_id = self.canvas.create_image(0, 0, anchor="nw", image=self.photo)

        panel = ttk.Frame(root, width=300)
        panel.grid(row=0, column=1, sticky="n")

        p_box = ttk.LabelFrame(panel, text="Многоугольник", padding=6)
        p_box.pack(fill="x", pady=(0, 6))

        row = ttk.Frame(p_box)
        row.pack(fill="x", pady=(0, 4))
        ttk.Label(row, text="Вершин:").pack(side="left")
        self.n_entry = ttk.Entry(row, width=6)
        self.n_entry.pack(side="left", padx=(4, 6))
        ttk.Button(row, text="Создать случайно", command=self.gen_random_poly).pack(side="left", fill="x", expand=True)

        self.poly_entry = ttk.Entry(p_box)
        self.poly_entry.pack(fill="x", pady=(0, 4))
        ttk.Button(p_box, text="Нарисовать многоугольник", command=self.draw_poly_only).pack(fill="x")

        c_box = ttk.LabelFrame(panel, text="Отсекающее окно", padding=6)
        c_box.pack(fill="x", pady=(0, 6))

        c_row = ttk.Frame(c_box)
        c_row.pack(fill="x", pady=(0, 4))
        ttk.Label(c_row, text="Вершин:").pack(side="left")
        self.clip_n_entry = ttk.Entry(c_row, width=6)
        self.clip_n_entry.pack(side="left", padx=(4, 6))
        ttk.Button(c_row, text="Создать случайно", command=self.gen_random_clip).pack(side="left", fill="x", expand=True)

        ttk.Label(c_box, text="Вершины (x,y; x,y; ...):").pack(anchor="w")
        self.clip_entry = ttk.Entry(c_box)
        self.clip_entry.pack(fill="x", pady=(2, 4))
        ttk.Button(c_box, text="Задать окно", command=self.set_clip_window).pack(fill="x")

        f_box = ttk.LabelFrame(panel, text="Растр и заливка", padding=6)
        f_box.pack(fill="x", pady=(0, 6))

        color_row = ttk.Frame(f_box)
        color_row.pack(fill="x", pady=(0, 6))
        ttk.Button(color_row, text="Цвет заливки", command=self.pick_color).pack(side="left", fill="x", expand=True)
        self.swatch = tk.Label(color_row, width=4, bg=self.fill_hex, relief="groove")
        self.swatch.pack(side="left", padx=(6, 0))

        ttk.Button(f_box, text="Отсечь и залить", command=self.clip_and_fill).pack(fill="x", pady=(0, 4))
        ttk.Button(f_box, text="Очистить", command=self.clear_all).pack(fill="x")

        info_box = ttk.LabelFrame(panel, text="Информация", padding=8)
        info_box.pack(fill="x")
        self.info_var = tk.StringVar(
            value="Многоугольник: 0 вершин\nОкно отсечения: 0 вершин\nРезультат: 0 вершин"
        )
        ttk.Label(info_box, textvariable=self.info_var, justify="center").pack(anchor="center")

    def _update_info(self, hull_win):
        self.info_var.set(
            f"Многоугольник: {len(self.poly)} вершин\n"
            f"Окно отсечения: {len(hull_win)} вершин\n"
            f"Результат: {len(self.clipped)} вершин"
        )

    def clear_all(self):
        self.poly = []
        self.clip_win = []
        self.clipped = []
        self.do_fill = False
        self.poly_entry.delete(0, tk.END)
        self.clip_entry.delete(0, tk.END)
        self.n_entry.delete(0, tk.END)
        self.clip_n_entry.delete(0, tk.END)
        self.draw_raster()

    def gen_random_poly(self):
        try:
            n = int(self.n_entry.get())
            if n < 3 or n > 30:
                raise ValueError
        except ValueError:
            messagebox.showerror("Ошибка", "Введите целое число вершин от 3 до 30.")
            return

        cx, cy = self.W / 2, self.H / 2
        angles = sorted(random.uniform(0, 2 * math.pi) for _ in range(n))
        self.poly = [
            (cx + random.uniform(70, 240) * math.cos(a), cy + random.uniform(60, 190) * math.sin(a))
            for a in angles
        ]
        self.poly_entry.delete(0, tk.END)
        self.poly_entry.insert(0, format_points(self.poly))
        self.do_fill = False
        self.clipped = []
        self.draw_raster()

    def gen_random_clip(self):
        raw = self.clip_n_entry.get().strip()
        try:
            n = int(raw) if raw else random.randint(4, 7)
            if n < 3 or n > 20:
                raise ValueError
        except ValueError:
            messagebox.showerror("Ошибка", "Введите целое число вершин окна от 3 до 20 (или оставьте пустым).")
            return

        cx, cy = self.W / 2, self.H / 2
        pts = [
            (cx + random.uniform(-190, 190), cy + random.uniform(-140, 140))
            for _ in range(max(n + 2, 6))
        ]
        hull = convex_hull(pts)
        while len(hull) > n:
            hull.pop(random.randrange(len(hull)))
        hull = convex_hull(hull)

        self.clip_win = hull
        self.clip_entry.delete(0, tk.END)
        self.clip_entry.insert(0, format_points(self.clip_win))
        self.do_fill = False
        self.clipped = []
        self.draw_raster()

    def draw_poly_only(self):
        try:
            self.poly = parse_points(self.poly_entry.get())
        except ValueError as e:
            messagebox.showerror("Ошибка", str(e))
            return
        self.do_fill = False
        self.clipped = []
        self.draw_raster()

    def set_clip_window(self):
        try:
            self.clip_win = parse_points(self.clip_entry.get())
        except ValueError as e:
            messagebox.showerror("Ошибка", str(e))
            return
        self.do_fill = False
        self.clipped = []
        self.draw_raster()

    def pick_color(self):
        _rgb, col = colorchooser.askcolor(color=self.fill_hex, title="Цвет заливки")
        if col:
            self.fill_hex = col
            self.swatch.configure(bg=col)
            if self.do_fill:
                self.draw_raster()

    def clip_and_fill(self):
        try:
            self.poly = parse_points(self.poly_entry.get())
            self.clip_win = parse_points(self.clip_entry.get())
        except ValueError as e:
            messagebox.showerror("Ошибка", str(e))
            return
        self.clipped = sutherland_hodgman_clip(self.poly, self.clip_win)
        self.do_fill = True
        self.draw_raster()

    def draw_raster(self):
        w, h = self.W, self.H
        buf = [[(255, 255, 255)] * w for _ in range(h)]

        if self.do_fill and len(self.clipped) >= 3:
            fill_scanline_ael(buf, w, h, self.clipped, hex_to_rgb(self.fill_hex))

        for i in range(len(self.poly)):
            x1, y1 = self.poly[i]
            x2, y2 = self.poly[(i + 1) % len(self.poly)]
            draw_line_buf(buf, w, h, x1, y1, x2, y2, (120, 120, 120))
        for x, y in self.poly:
            draw_point_buf(buf, w, h, x, y, (90, 90, 90), radius=3)

        hull_win = convex_hull(self.clip_win) if len(self.clip_win) >= 3 else self.clip_win
        for i in range(len(hull_win)):
            x1, y1 = hull_win[i]
            x2, y2 = hull_win[(i + 1) % len(hull_win)]
            draw_line_buf(buf, w, h, x1, y1, x2, y2, (220, 38, 38))
        for x, y in hull_win:
            draw_point_buf(buf, w, h, x, y, (220, 38, 38), radius=4)

        if len(self.clipped) >= 2:
            for i in range(len(self.clipped)):
                x1, y1 = self.clipped[i]
                x2, y2 = self.clipped[(i + 1) % len(self.clipped)]
                draw_line_buf(buf, w, h, x1, y1, x2, y2, (15, 23, 42))
        for x, y in self.clipped:
            draw_point_buf(buf, w, h, x, y, (15, 23, 42), radius=4)

        header = f"P6\n{w} {h}\n255\n".encode("ascii")
        raw = bytearray(header)
        for row in buf:
            for r, g, b in row:
                raw.extend((r, g, b))
        self.photo = tk.PhotoImage(width=w, height=h, data=bytes(raw), format="PPM")
        self.canvas.itemconfigure(self.img_id, image=self.photo)

        self._update_info(hull_win)


if __name__ == "__main__":
    SimpleLab13().mainloop()