#!/usr/bin/env python3
"""
图片切割覆盖工具
  左侧源图片框选 → 切块自动出现在右侧目标图片上
  拖拽移动 / 滚轮缩放 / 拖拽右下角手柄缩放
  导出合成结果
依赖: pip install Pillow
"""

import tkinter as tk
from tkinter import filedialog, messagebox
from PIL import Image, ImageTk
import os


class CropOverlayApp:

    # ── Catppuccin 风格配色 ──────────────────────────────
    C = {
        "bg":     "#1e1e2e",
        "surf":   "#313244",
        "surf1":  "#45475a",
        "text":   "#cdd6f4",
        "sub":    "#a6adc8",
        "red":    "#f38ba8",
        "green":  "#a6e3a1",
        "blue":   "#89b4fa",
        "mauve":  "#cba6f7",
        "canvas": "#11111b",
    }

    def __init__(self, root):
        self.root = root
        self.root.title("图片切割覆盖工具")
        self.root.geometry("1300x760")
        self.root.minsize(960, 580)
        self.root.configure(bg=self.C["bg"])

        # ── 图片数据 ──
        self.src_img = None          # 源图 (PIL RGBA)
        self.dst_img = None          # 目标图
        self.crop_img = None         # 切下的块

        self._photos = {}            # PhotoImage 引用防 GC

        # ── 画布 & 适配 ──
        self.cw = self.ch = 400      # 当前画布像素
        self.src_fit = (1.0, 0, 0)   # (scale, ox, oy)
        self.dst_fit = (1.0, 0, 0)

        # ── 源图选区 (图片坐标) ──
        self.sel = None              # (x0, y0, x1, y1)
        self._sel_on = False
        self._sel_ax = self._sel_ay = 0

        # ── 源图画布缩放 ──
        self.src_cz = 1.0
        self.src_ox = 0.0
        self.src_oy = 0.0

        # ── 目标图画布缩放 ──
        self.dst_cz = 1.0            # 画布缩放倍率 (相对于 fit 后)
        self.dst_ox = 0.0            # 画布平移偏移
        self.dst_oy = 0.0

        # ── 覆盖层 (目标图坐标) ──
        self.ov_x = 0.0
        self.ov_y = 0.0
        self.ov_s = 1.0              # 缩放倍率
        self._ov_act = None          # "move" | "resize" | None
        self._ov_lx = self._ov_ly = 0
        self._ov_handle = None       # 缩放手柄画布矩形
        self._ov_init_s = 1.0
        self._ov_init_d = 1.0

        self._build()
        self.root.after(80, self._render)

    # ================================================================
    #  构建 UI
    # ================================================================
    def _build(self):
        C = self.C
        bk = dict(
            font=("Microsoft YaHei UI", 10), bg=C["surf1"], fg=C["text"],
            activebackground=C["mauve"], activeforeground=C["bg"],
            relief="flat", bd=0, padx=14, pady=7, cursor="hand2",
        )

        # ── 顶部工具栏 ──
        bar = tk.Frame(self.root, bg=C["bg"])
        bar.pack(fill=tk.X, padx=14, pady=(14, 8))

        tk.Button(bar, text="📂 加载源图片", command=self._load_src, **bk)\
            .pack(side=tk.LEFT, padx=(0, 6))
        tk.Button(bar, text="📂 加载目标图片", command=self._load_dst, **bk)\
            .pack(side=tk.LEFT, padx=(0, 6))
        tk.Button(bar, text="↩ 重置覆盖位置", command=self._reset_ov, **bk)\
            .pack(side=tk.LEFT, padx=(18, 6))
        tk.Button(bar, text="💾 导出结果", command=self._export,
                  bg=C["blue"], **{k: v for k, v in bk.items() if k != "bg"})\
            .pack(side=tk.RIGHT)

        self.status = tk.Label(
            bar, text="就绪 — 加载两张图片后，在左侧框选即可切割",
            font=("Microsoft YaHei UI", 9), bg=C["bg"], fg=C["sub"],
        )
        self.status.pack(side=tk.LEFT, padx=20)

        # ── 双面板 ──
        body = tk.Frame(self.root, bg=C["bg"])
        body.pack(fill=tk.BOTH, expand=True, padx=14, pady=(0, 14))
        body.columnconfigure(0, weight=1)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)

        panels = [
            (0, "  源图片 · 滚轮缩放 / 鼠标框选切割区域  ", "crosshair"),
            (1, "  目标图片 · 拖拽移动 / 滚轮缩放  ", "fleur"),
        ]
        for col, title, cursor in panels:
            pad = (0, 7) if col == 0 else (7, 0)
            lf = tk.LabelFrame(
                body, text=title,
                font=("Microsoft YaHei UI", 10, "bold"),
                bg=C["bg"], fg=C["sub"], bd=1, relief="groove",
                labelanchor="n",
            )
            lf.grid(row=0, column=col, sticky="nsew", padx=pad)
            cv = tk.Canvas(lf, bg=C["canvas"], highlightthickness=0, cursor=cursor)
            cv.pack(fill=tk.BOTH, expand=True, padx=6, pady=(2, 6))
            if col == 0:
                self.src_cv = cv
            else:
                self.dst_cv = cv

        # ── 事件绑定 ──
        self.src_cv.bind("<Button-1>",        self._src_dn)
        self.src_cv.bind("<B1-Motion>",        self._src_mv)
        self.src_cv.bind("<ButtonRelease-1>",  self._src_up)
        self.src_cv.bind("<MouseWheel>",       self._src_wh)        # Win / macOS
        self.src_cv.bind("<Button-4>",         lambda e: self._zoom_src(e.x, e.y, 1.15))  # Linux ↑
        self.src_cv.bind("<Button-5>",         lambda e: self._zoom_src(e.x, e.y, 1/1.15))# Linux ↓

        self.dst_cv.bind("<Button-1>",        self._dst_dn)
        self.dst_cv.bind("<B1-Motion>",        self._dst_mv)
        self.dst_cv.bind("<ButtonRelease-1>",  self._dst_up)
        self.dst_cv.bind("<Motion>",           self._dst_hover)
        self.dst_cv.bind("<MouseWheel>",       self._dst_wh)        # Win / macOS
        self.dst_cv.bind("<Button-4>",         lambda e: self._zoom_dst(e.x, e.y, 1.15))  # Linux ↑
        self.dst_cv.bind("<Button-5>",         lambda e: self._zoom_dst(e.x, e.y, 1/1.15))# Linux ↓

        self._cfg_job = None
        self.root.bind("<Configure>", self._on_cfg)

    # ================================================================
    #  窗口 resize 防抖
    # ================================================================
    def _on_cfg(self, _):
        if self._cfg_job:
            self.root.after_cancel(self._cfg_job)
        self._cfg_job = self.root.after(80, self._render)

    # ================================================================
    #  坐标转换
    # ================================================================
    @staticmethod
    def _fit(img, mw, mh):
        """计算图片适配画布的 (scale, offset_x, offset_y)，不放大超过 2×"""
        s = min(mw / img.width, mh / img.height, 2.0)
        return s, (mw - img.width * s) / 2, (mh - img.height * s) / 2

    @staticmethod
    def _i2c(ix, iy, f):
        """图片坐标 → 画布坐标"""
        return ix * f[0] + f[1], iy * f[0] + f[2]

    @staticmethod
    def _c2i(cx, cy, f):
        """画布坐标 → 图片坐标"""
        return (cx - f[1]) / f[0], (cy - f[2]) / f[0]

    def _s2i(self, sx, sy):
        """屏幕坐标 → 目标图片坐标 (考虑画布缩放)"""
        s, ox, oy = self.dst_fit
        return (sx - ox - self.dst_ox) / (s * self.dst_cz), \
               (sy - oy - self.dst_oy) / (s * self.dst_cz)

    def _s2i_src(self, sx, sy):
        """屏幕坐标 → 源图片坐标 (考虑画布缩放)"""
        s, ox, oy = self.src_fit
        return (sx - ox - self.src_ox) / (s * self.src_cz), \
               (sy - oy - self.src_oy) / (s * self.src_cz)

    # ================================================================
    #  渲染
    # ================================================================
    def _render(self):
        w = self.src_cv.winfo_width()
        h = self.src_cv.winfo_height()
        if w > 10:
            self.cw, self.ch = w, h
        self._draw_src()
        self._draw_dst()

    # ── 源画布 ──────────────────────────────────────────
    def _draw_src(self):
        c = self.src_cv
        cw, ch = self.cw, self.ch
        c.delete("all")

        if not self.src_img:
            c.create_text(
                cw // 2, ch // 2, text="点击左上按钮加载源图片",
                font=("Microsoft YaHei UI", 14), fill="#45475a",
            )
            return

        s, ox, oy = self._fit(self.src_img, cw, ch)
        self.src_fit = (s, ox, oy)

        cz = self.src_cz
        ds = s * cz
        dw = max(1, int(self.src_img.width * ds))
        dh = max(1, int(self.src_img.height * ds))
        self._photos["src"] = ImageTk.PhotoImage(
            self.src_img.resize((dw, dh), Image.LANCZOS)
        )
        c.create_image(ox + self.src_ox, oy + self.src_oy,
                       anchor=tk.NW, image=self._photos["src"])

        # ── 选区 ──
        if not self.sel:
            return
        x0, y0, x1, y1 = self.sel
        cx0 = x0 * ds + ox + self.src_ox
        cy0 = y0 * ds + oy + self.src_oy
        cx1 = x1 * ds + ox + self.src_ox
        cy1 = y1 * ds + oy + self.src_oy

        # 半透明遮罩 (选区外变暗)
        img_l = ox + self.src_ox
        img_t = oy + self.src_oy
        img_r = img_l + dw
        img_b = img_t + dh
        for rect in [
            (img_l, img_t, img_r, cy0),          # 上
            (img_l, cy1, img_r, img_b),           # 下
            (img_l, cy0, cx0, cy1),              # 左
            (cx1, cy0, img_r, cy1),              # 右
        ]:
            c.create_rectangle(*rect, fill="#000", stipple="gray25", outline="")

        c.create_rectangle(cx0, cy0, cx1, cy1, outline=self.C["red"], width=2)

        sw, sh = abs(x1 - x0), abs(y1 - y0)
        ly = max(cy0 - 16, 4)
        c.create_text(
            (cx0 + cx1) / 2, ly,
            text=f"{int(sw)} × {int(sh)}",
            fill=self.C["red"], font=("Consolas", 9, "bold"),
        )

    # ── 目标画布 ────────────────────────────────────────
    def _draw_dst(self):
        c = self.dst_cv
        cw, ch = self.cw, self.ch
        c.delete("all")

        if not self.dst_img:
            c.create_text(
                cw // 2, ch // 2, text="点击左上按钮加载目标图片",
                font=("Microsoft YaHei UI", 14), fill="#45475a",
            )
            return

        s, ox, oy = self._fit(self.dst_img, cw, ch)
        self.dst_fit = (s, ox, oy)

        cz = self.dst_cz
        ds = s * cz
        dw = max(1, int(self.dst_img.width * ds))
        dh = max(1, int(self.dst_img.height * ds))
        self._photos["dst"] = ImageTk.PhotoImage(
            self.dst_img.resize((dw, dh), Image.LANCZOS)
        )
        c.create_image(ox + self.dst_ox, oy + self.dst_oy,
                       anchor=tk.NW, image=self._photos["dst"])

        if self.crop_img:
            self._draw_ov(c, s, ox, oy)

    # ── 覆盖层 ──────────────────────────────────────────
    def _draw_ov(self, c, ds, dox, doy):
        ci = self.crop_img
        cz = self.dst_cz
        ow = ci.width  * self.ov_s          # 覆盖层在目标图坐标中的宽高
        oh = ci.height * self.ov_s

        cx = self.ov_x * ds * cz + dox + self.dst_ox   # 画布坐标
        cy = self.ov_y * ds * cz + doy + self.dst_oy
        ccw = ow * ds * cz
        cch = oh * ds * cz

        # 缩放切块用于显示
        dw = max(1, int(ccw))
        dh = max(1, int(cch))
        try:
            self._photos["ov"] = ImageTk.PhotoImage(
                ci.resize((dw, dh), Image.LANCZOS)
            )
            c.create_image(cx, cy, anchor=tk.NW, image=self._photos["ov"])
        except Exception:
            pass

        # 虚线边框
        c.create_rectangle(
            cx, cy, cx + ccw, cy + cch,
            outline=self.C["green"], width=2, dash=(6, 3),
        )

        # 右下角缩放手柄
        hs = max(8, min(16, int(min(ccw, cch) * 0.1)))
        r = (cx + ccw - hs, cy + cch - hs, cx + ccw, cy + cch)
        c.create_rectangle(*r, fill=self.C["green"], outline=self.C["bg"], width=1)
        self._ov_handle = r

        # 信息标签
        c.create_text(
            cx + ccw / 2, cy + cch + 16,
            text=f"{int(ow)} × {int(oh)} px   {self.ov_s:.2f}×",
            fill=self.C["green"], font=("Consolas", 9),
        )

    # ================================================================
    #  源图片交互 — 框选
    # ================================================================
    def _src_dn(self, e):
        if not self.src_img:
            return
        self._sel_on = True
        ix, iy = self._s2i_src(e.x, e.y)
        self._sel_ax, self._sel_ay = ix, iy
        self.sel = (ix, iy, ix, iy)

    def _src_mv(self, e):
        if not self._sel_on:
            return
        ix, iy = self._s2i_src(e.x, e.y)
        ix = max(0, min(self.src_img.width, ix))
        iy = max(0, min(self.src_img.height, iy))
        self.sel = (self._sel_ax, self._sel_ay, ix, iy)
        self._draw_src()

    def _src_up(self, e):
        if not self._sel_on:
            return
        self._sel_on = False
        if self.sel:
            x0, y0, x1, y1 = self.sel
            self.sel = (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))
            if self.sel[2] - self.sel[0] > 2 and self.sel[3] - self.sel[1] > 2:
                self._do_crop()
            else:
                self.sel = None
            self._draw_src()

    # ================================================================
    #  目标图片交互 — 拖拽 / 缩放
    # ================================================================
    def _dst_dn(self, e):
        if not self.dst_img or not self.crop_img:
            return
        s, ox, oy = self.dst_fit
        cz = self.dst_cz

        # ① 检查缩放手柄
        if self._ov_handle:
            hx0, hy0, hx1, hy1 = self._ov_handle
            pad = 10
            if hx0 - pad <= e.x <= hx1 + pad and hy0 - pad <= e.y <= hy1 + pad:
                self._ov_act = "resize"
                self._ov_lx, self._ov_ly = e.x, e.y
                self._ov_init_s = self.ov_s
                cx = self.ov_x * s * cz + ox + self.dst_ox
                cy = self.ov_y * s * cz + oy + self.dst_oy
                self._ov_init_d = max(1, ((e.x - cx) ** 2 + (e.y - cy) ** 2) ** 0.5)
                self.dst_cv.config(cursor="crosshair")
                return

        # ② 检查覆盖层区域 (使用 _s2i 转换到图片坐标)
        ix, iy = self._s2i(e.x, e.y)
        ow = self.crop_img.width * self.ov_s
        oh = self.crop_img.height * self.ov_s
        if self.ov_x <= ix <= self.ov_x + ow and self.ov_y <= iy <= self.ov_y + oh:
            self._ov_act = "move"
            self._ov_lx, self._ov_ly = e.x, e.y

    def _dst_mv(self, e):
        if not self._ov_act:
            return
        s, ox, oy = self.dst_fit
        cz = self.dst_cz

        if self._ov_act == "move":
            dx = (e.x - self._ov_lx) / (s * cz)
            dy = (e.y - self._ov_ly) / (s * cz)
            self.ov_x += dx
            self.ov_y += dy
            self._ov_lx, self._ov_ly = e.x, e.y

        elif self._ov_act == "resize":
            cx = self.ov_x * s * cz + ox + self.dst_ox
            cy = self.ov_y * s * cz + oy + self.dst_oy
            d = ((e.x - cx) ** 2 + (e.y - cy) ** 2) ** 0.5
            if self._ov_init_d > 5:
                ratio = d / self._ov_init_d
                self.ov_s = max(0.05, min(10.0, self._ov_init_s * ratio))

        self._draw_dst()

    def _dst_up(self, _):
        self._ov_act = None
        self.dst_cv.config(cursor="fleur")

    def _dst_hover(self, e):
        """鼠标悬停时切换光标"""
        if not self.dst_img or not self.crop_img:
            self.dst_cv.config(cursor="arrow")
            return
        if self._ov_handle:
            hx0, hy0, hx1, hy1 = self._ov_handle
            pad = 10
            if hx0 - pad <= e.x <= hx1 + pad and hy0 - pad <= e.y <= hy1 + pad:
                self.dst_cv.config(cursor="crosshair")
                return
        # 覆盖层区域内 (使用 _s2i 转换到图片坐标)
        ix, iy = self._s2i(e.x, e.y)
        ow = self.crop_img.width * self.ov_s
        oh = self.crop_img.height * self.ov_s
        if self.ov_x <= ix <= self.ov_x + ow and self.ov_y <= iy <= self.ov_y + oh:
            self.dst_cv.config(cursor="fleur")
        else:
            self.dst_cv.config(cursor="arrow")

    def _dst_wh(self, e):
        if not self.dst_img:
            return
        factor = 1.15 if e.delta > 0 else 1 / 1.15
        self._zoom_dst(e.x, e.y, factor)

    def _zoom_dst(self, mx, my, factor):
        """以鼠标位置为锚点缩放目标图画布"""
        if not self.dst_img:
            return
        s, ox, oy = self.dst_fit
        old_cz = self.dst_cz
        self.dst_cz = max(0.1, min(20.0, self.dst_cz * factor))

        ix = (mx - ox - self.dst_ox) / (s * old_cz)
        iy = (my - oy - self.dst_oy) / (s * old_cz)
        self.dst_ox = mx - ox - ix * (s * self.dst_cz)
        self.dst_oy = my - oy - iy * (s * self.dst_cz)

        self._st(f"目标图缩放: {self.dst_cz:.0%}")
        self._draw_dst()

    def _src_wh(self, e):
        if not self.src_img:
            return
        factor = 1.15 if e.delta > 0 else 1 / 1.15
        self._zoom_src(e.x, e.y, factor)

    def _zoom_src(self, mx, my, factor):
        """以鼠标位置为锚点缩放源图画布"""
        if not self.src_img:
            return
        s, ox, oy = self.src_fit
        old_cz = self.src_cz
        self.src_cz = max(0.1, min(20.0, self.src_cz * factor))

        ix = (mx - ox - self.src_ox) / (s * old_cz)
        iy = (my - oy - self.src_oy) / (s * old_cz)
        self.src_ox = mx - ox - ix * (s * self.src_cz)
        self.src_oy = my - oy - iy * (s * self.src_cz)

        self._st(f"源图缩放: {self.src_cz:.0%}")
        self._render()

    # ================================================================
    #  核心操作
    # ================================================================
    def _load_src(self):
        p = filedialog.askopenfilename(
            title="选择源图片",
            filetypes=[("图片文件", "*.png *.jpg *.jpeg *.bmp *.webp *.tiff *.gif")],
        )
        if not p:
            return
        self.src_img = Image.open(p).convert("RGBA")
        self.sel = None
        self.crop_img = None
        self.src_cz = 1.0
        self.src_ox = 0.0
        self.src_oy = 0.0
        self._st(f"源图片: {os.path.basename(p)}  "
                 f"({self.src_img.width}×{self.src_img.height})")
        self._render()

    def _load_dst(self):
        p = filedialog.askopenfilename(
            title="选择目标图片",
            filetypes=[("图片文件", "*.png *.jpg *.jpeg *.bmp *.webp *.tiff *.gif")],
        )
        if not p:
            return
        self.dst_img = Image.open(p).convert("RGBA")
        if self.crop_img:
            self._center_ov()
        self._st(f"目标图片: {os.path.basename(p)}  "
                 f"({self.dst_img.width}×{self.dst_img.height})")
        self._render()

    def _do_crop(self):
        """根据当前选区执行切割"""
        if not self.src_img or not self.sel:
            return
        x0, y0, x1, y1 = (int(v) for v in self.sel)
        x0 = max(0, min(self.src_img.width, x0))
        x1 = max(0, min(self.src_img.width, x1))
        y0 = max(0, min(self.src_img.height, y0))
        y1 = max(0, min(self.src_img.height, y1))
        if x1 - x0 < 2 or y1 - y0 < 2:
            return

        self.crop_img = self.src_img.crop((x0, y0, x1, y1))
        self.ov_s = 1.0
        self._center_ov()
        self._st(f"已切割 {self.crop_img.width}×{self.crop_img.height} px  —  "
                 f"右侧拖拽定位，滚轮缩放底图/覆盖层")
        self._draw_dst()

    def _center_ov(self):
        """将覆盖层居中到目标图"""
        if self.crop_img and self.dst_img:
            self.ov_x = (self.dst_img.width  - self.crop_img.width  * self.ov_s) / 2
            self.ov_y = (self.dst_img.height - self.crop_img.height * self.ov_s) / 2

    def _reset_ov(self):
        if not self.crop_img:
            return
        self.ov_s = 1.0
        self.src_cz = 1.0
        self.src_ox = 0.0
        self.src_oy = 0.0
        self.dst_cz = 1.0
        self.dst_ox = 0.0
        self.dst_oy = 0.0
        self._center_ov()
        self._render()
        self._st("覆盖层已重置到中心 (1:1)，画布缩放已重置")

    def _export(self):
        if not self.dst_img:
            messagebox.showwarning("提示", "请先加载目标图片")
            return
        if not self.crop_img:
            messagebox.showwarning("提示", "请先在源图片上框选并切割区域")
            return

        # ── 合成 ──
        result = self.dst_img.copy()
        if result.mode != "RGBA":
            result = result.convert("RGBA")

        nw = max(1, int(self.crop_img.width  * self.ov_s))
        nh = max(1, int(self.crop_img.height * self.ov_s))
        cs = self.crop_img.resize((nw, nh), Image.LANCZOS)

        px, py = int(self.ov_x), int(self.ov_y)

        # 用 alpha composite 安全粘贴（自动处理越界 & 透明度）
        layer = Image.new("RGBA", result.size, (0, 0, 0, 0))
        if cs.mode == "RGBA":
            layer.paste(cs, (px, py), cs)
        else:
            layer.paste(cs, (px, py))
        result = Image.alpha_composite(result, layer)

        # ── 保存 ──
        path = filedialog.asksaveasfilename(
            title="导出合成结果",
            defaultextension=".png",
            filetypes=[("PNG 图片", "*.png"), ("JPEG 图片", "*.jpg"), ("所有文件", "*.*")],
        )
        if not path:
            return

        if path.lower().endswith((".jpg", ".jpeg")):
            result = result.convert("RGB")
        result.save(path, quality=95)
        self._st(f"已导出: {os.path.basename(path)}")
        messagebox.showinfo("导出成功", f"合成结果已保存到:\n{path}")

    # ── 状态栏 ──
    def _st(self, text):
        self.status.config(text=text)


# ════════════════════════════════════════════════════════
def main():
    root = tk.Tk()
    CropOverlayApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
