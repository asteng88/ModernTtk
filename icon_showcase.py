"""ModernTtk Icon Library Showcase — Browse all 780+ embedded Fluent Duotone icons.

Features:
- Instant Light / Dark mode switch in the top header
- Virtualized Canvas grid (renders only visible tiles for instant 60+ FPS scrolling & resizing)
- Live search, 15 category filters, size selector (16–48 px), and click-to-copy icon names

Run:
    python icon_showcase.py
"""

from __future__ import annotations

import math
import tkinter as tk
from typing import Dict, List, Optional, Tuple

import modernttk as mtk
from modernttk.icons import AVAILABLE_ICONS, ICON_CATEGORIES, create_icon_image, icon_category, icon_label, list_icons
from modernttk.utils import create_rounded_rect_image, get_cached_font


class VirtualIconGrid(tk.Canvas, mtk.widgets.base.ThemedWidgetMixin):
    """High-performance virtualized icon grid that only paints tiles inside the visible viewport."""

    def __init__(
        self,
        master: tk.Misc,
        on_select,
        **kwargs,
    ) -> None:
        self._on_select = on_select
        self._icons: List[str] = list(AVAILABLE_ICONS)
        self._icon_size: int = 28
        self._duotone: bool = True
        self._tile_w: int = 126
        self._tile_h: int = 92
        self._gap: int = 10
        self._pad: int = 14
        self._cols: int = 8
        self._hover_idx: Optional[int] = None
        self._selected_name: Optional[str] = None
        self._photo_refs: List[tk.PhotoImage] = []
        self._last_parent_bg: Optional[str] = None
        self._redraw_job: Optional[str] = None

        super().__init__(
            master,
            bd=0,
            highlightthickness=0,
            cursor="hand2",
            **kwargs,
        )
        self._init_themed()

        self.bind("<Configure>", lambda _e: self._schedule_paint())
        self.bind("<Motion>", self._on_motion)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonRelease-1>", self._on_click)
        self.bind("<MouseWheel>", self._on_wheel)
        self.bind("<Button-4>", lambda _e: self._scroll_units(-3))
        self.bind("<Button-5>", lambda _e: self._scroll_units(3))

    def set_icons(self, names: List[str]) -> None:
        self._icons = names
        self._hover_idx = None
        self.yview_moveto(0.0)
        self._update_scrollregion()
        self._schedule_paint()

    def set_icon_size(self, size: int) -> None:
        self._icon_size = int(size)
        self._tile_w = max(118, self._icon_size + 94)
        self._tile_h = max(86, self._icon_size + 62)
        self._update_scrollregion()
        self._schedule_paint()

    def set_duotone(self, enabled: bool) -> None:
        self._duotone = bool(enabled)
        self._schedule_paint()

    def yview(self, *args):
        res = super().yview(*args)
        if args:
            self._schedule_paint()
        return res

    def _scroll_units(self, units: int) -> None:
        self.yview_scroll(units, "units")
        self._schedule_paint()

    def _on_wheel(self, e: tk.Event) -> None:
        delta = -1 if e.delta > 0 else 1
        self._scroll_units(delta * 3)

    def _on_theme_changed(self, _palette: mtk.ThemePalette) -> None:
        self._schedule_paint()

    def _compute_cols(self) -> int:
        w = max(self.winfo_width(), 400)
        usable = max(self._tile_w, w - self._pad * 2)
        return max(1, (usable + self._gap) // (self._tile_w + self._gap))

    def _update_scrollregion(self) -> None:
        self._cols = self._compute_cols()
        rows = max(1, math.ceil(len(self._icons) / self._cols))
        total_h = self._pad * 2 + rows * self._tile_h + max(0, rows - 1) * self._gap
        w = max(self.winfo_width(), 400)
        self.configure(scrollregion=(0, 0, w, total_h), yscrollincrement=28)

    def _schedule_paint(self) -> None:
        if self._redraw_job is not None:
            return
        try:
            self._redraw_job = self.after_idle(self._paint_visible)
        except tk.TclError:
            self._redraw_job = None

    def _idx_at(self, canvas_x: float, canvas_y: float) -> Optional[int]:
        step_x = self._tile_w + self._gap
        step_y = self._tile_h + self._gap
        rx = canvas_x - self._pad
        ry = canvas_y - self._pad
        if rx < 0 or ry < 0:
            return None
        col = int(rx // step_x)
        row = int(ry // step_y)
        if col < 0 or col >= self._cols:
            return None
        if (rx % step_x) > self._tile_w or (ry % step_y) > self._tile_h:
            return None
        idx = row * self._cols + col
        return idx if 0 <= idx < len(self._icons) else None

    def _on_motion(self, e: tk.Event) -> None:
        idx = self._idx_at(self.canvasx(e.x), self.canvasy(e.y))
        if idx != self._hover_idx:
            self._hover_idx = idx
            self._schedule_paint()

    def _on_leave(self, _e: tk.Event) -> None:
        if self._hover_idx is not None:
            self._hover_idx = None
            self._schedule_paint()

    def _on_click(self, e: tk.Event) -> None:
        idx = self._idx_at(self.canvasx(e.x), self.canvasy(e.y))
        if idx is not None:
            name = self._icons[idx]
            self._selected_name = name
            self._schedule_paint()
            self._on_select(name)

    def _paint_visible(self) -> None:
        self._redraw_job = None
        if not self.winfo_exists():
            return

        p = self.palette
        bg = p.bg
        if bg != self._last_parent_bg:
            self._last_parent_bg = bg
            super().configure(bg=bg)

        self._update_scrollregion()
        self.delete("all")
        self._photo_refs.clear()

        if not self._icons:
            font_empty = get_cached_font(p.font_family, p.font_size + 1, root=self)
            self.create_text(
                max(200, self.winfo_width() // 2),
                120,
                text="No icons match your search.",
                fill=p.fg_muted,
                font=font_empty,
            )
            return

        view_top = self.canvasy(0)
        view_bot = self.canvasy(max(1, self.winfo_height()))
        step_x = self._tile_w + self._gap
        step_y = self._tile_h + self._gap

        first_row = max(0, int((view_top - self._pad) // step_y) - 1)
        last_row = int((view_bot - self._pad) // step_y) + 1
        total_rows = math.ceil(len(self._icons) / self._cols)
        last_row = min(total_rows - 1, last_row)

        # Tile backgrounds are cached once by (tile_w, tile_h, state) -> zero PIL cost!
        tile_normal = create_rounded_rect_image(
            self._tile_w, self._tile_h, p.radius_md,
            fill_hex=p.surface, border_hex=p.border, border_width=1, bg_hex=bg,
        )
        tile_hover = create_rounded_rect_image(
            self._tile_w, self._tile_h, p.radius_md,
            fill_hex=p.surface_hover, border_hex=p.primary, border_width=1, bg_hex=bg,
        )
        tile_sel = create_rounded_rect_image(
            self._tile_w, self._tile_h, p.radius_md,
            fill_hex=p.role_subtle_bg("primary"), border_hex=p.primary, border_width=2, bg_hex=bg,
        )
        self._photo_refs.extend((tile_normal, tile_hover, tile_sel))

        font_name = get_cached_font("Consolas", max(8, p.font_size - 2), root=self)
        accent_hex = p.primary if self._duotone else p.fg

        for row in range(first_row, last_row + 1):
            y = self._pad + row * step_y
            for col in range(self._cols):
                idx = row * self._cols + col
                if idx >= len(self._icons):
                    break
                name = self._icons[idx]
                x = self._pad + col * step_x
                is_sel = name == self._selected_name
                is_hov = idx == self._hover_idx
                bg_img = tile_sel if is_sel else (tile_hover if is_hov else tile_normal)
                self.create_image(x, y, image=bg_img, anchor="nw")

                ic_img = create_icon_image(
                    name,
                    size=self._icon_size,
                    color=p.primary if is_sel else p.fg,
                    accent=accent_hex,
                )
                self._photo_refs.append(ic_img)
                icon_cy = y + (self._tile_h - 24) // 2 + 2
                self.create_image(x + self._tile_w // 2, icon_cy, image=ic_img, anchor="center")

                disp = name if len(name) <= 17 else (name[:15] + "…")
                self.create_text(
                    x + self._tile_w // 2,
                    y + self._tile_h - 15,
                    text=disp,
                    fill=p.primary if (is_sel or is_hov) else p.fg_muted,
                    font=font_name,
                    anchor="center",
                )


class IconShowcaseApp(mtk.ModernWindow):
    """Standalone Light/Dark showcase for ModernTtk's embedded 784-icon library."""

    def __init__(self) -> None:
        super().__init__(
            title=f"ModernTtk Icon Showcase — {len(AVAILABLE_ICONS)} Fluent Duotone Icons",
            themename="fluent_dark",
            geometry="1240x820",
        )
        self.minsize(760, 520)
        mtk.set_motion_mode("snappy")

        self._active_category = "all"
        self._search_query = ""
        self._cat_buttons: Dict[str, mtk.ModernButton] = {}

        # ── Top Header Bar with Simple Light / Dark Switch ───────────────────
        header = mtk.ModernFrame(self, surface_role="surface", padx=18, pady=12)
        header.pack(fill="x")

        left = mtk.ModernFrame(header, surface_role="surface")
        left.pack(side="left")

        mtk.ModernLabel(
            left,
            text="ModernTtk Icon Library",
            surface_role="surface",
            font_size_delta=4,
            bold=True,
        ).pack(side="left")

        self._count_badge = mtk.ModernBadge(
            left,
            text=f"{len(AVAILABLE_ICONS)} icons",
            bootstyle="primary-subtle",
        )
        self._count_badge.pack(side="left", padx=(10, 0))

        # Right side of top header: Size, Duotone, and Simple Light/Dark Switch
        right = mtk.ModernFrame(header, surface_role="surface")
        right.pack(side="right")

        self._dark_var = tk.BooleanVar(value=True)
        self._theme_switch = mtk.ModernSwitch(
            right,
            text="Dark Mode",
            variable=self._dark_var,
            command=self._on_toggle_theme,
            bootstyle="primary",
        )
        self._theme_switch.pack(side="right", padx=(14, 0))

        self._duotone_var = tk.BooleanVar(value=True)
        mtk.ModernSwitch(
            right,
            text="Duotone",
            variable=self._duotone_var,
            command=self._on_toggle_duotone,
            bootstyle="info",
        ).pack(side="right", padx=(12, 0))

        self._size_seg = mtk.ModernSegmentedButton(
            right,
            values=("16", "24", "32", "48"),
            default="24",
            command=self._on_size_change,
            height=30,
        )
        self._size_seg.pack(side="right", padx=(8, 0))

        # ── Search & Category Filter Bar ─────────────────────────────────────
        controls = mtk.ModernFrame(self, surface_role="bg", padx=16, pady=10)
        controls.pack(fill="x")

        self._search_var = tk.StringVar()
        self._search_bar = mtk.ModernEntry(
            controls,
            placeholder="Search 784 icons by name or category (e.g. play, cloud, git, lock, chart)...",
            textvariable=self._search_var,
            prefix_icon="search",
            suffix_icon="close",
            on_suffix_click=lambda: self._search_var.set(""),
            width=380,
            height=34,
        )
        self._search_bar.pack(side="left")
        self._search_var.trace_add("write", lambda *_: self._apply_filters())

        self._info_lbl = mtk.ModernLabel(
            controls,
            text="Click any icon to copy its exact name",
            muted=True,
            font_size_delta=-1,
        )
        self._info_lbl.pack(side="right")

        # Category pills (two neat wrapped rows via Frame)
        cat_wrap = mtk.ModernFrame(self, surface_role="bg", padx=16)
        cat_wrap.pack(fill="x", pady=(0, 8))

        cat_counts: Dict[str, int] = {"all": len(AVAILABLE_ICONS)}
        for name in AVAILABLE_ICONS:
            c = icon_category(name)
            cat_counts[c] = cat_counts.get(c, 0) + 1

        all_cats = ["all", *ICON_CATEGORIES]
        row1 = mtk.ModernFrame(cat_wrap, surface_role="bg")
        row1.pack(fill="x", pady=(0, 4))
        row2 = mtk.ModernFrame(cat_wrap, surface_role="bg")
        row2.pack(fill="x")

        for idx, cat in enumerate(all_cats):
            parent_row = row1 if idx < 8 else row2
            lbl = f"{cat.title()} ({cat_counts.get(cat, 0)})"
            btn = mtk.ModernButton(
                parent_row,
                text=lbl,
                bootstyle="primary" if cat == "all" else "secondary-subtle",
                height=26,
                padx=10,
                pill=True,
                command=lambda c=cat: self._select_category(c),
            )
            btn.pack(side="left", padx=(0, 6))
            self._cat_buttons[cat] = btn

        # ── Main Virtualized Icon Grid + ModernScrollbar ─────────────────────
        grid_frame = mtk.ModernFrame(self, surface_role="bg")
        grid_frame.pack(fill="both", expand=True)

        self._grid = VirtualIconGrid(grid_frame, on_select=self._on_icon_clicked)
        self._scrollbar = mtk.ModernScrollbar(
            grid_frame,
            orient="vertical",
            command=self._grid.yview,
        )
        self._grid.configure(yscrollcommand=self._scrollbar.set)
        self._grid.pack(side="left", fill="both", expand=True)
        self._scrollbar.pack(side="right", fill="y", padx=(0, 4), pady=4)

        # ── Footer Status Bar ────────────────────────────────────────────────
        footer = mtk.ModernFrame(self, surface_role="surface", padx=16, pady=8)
        footer.pack(fill="x")
        self._status_lbl = mtk.ModernLabel(
            footer,
            text='Usage:  mtk.icon("save", size=24, color=p.fg, accent=p.primary)   |   mtk.Button(root, text="Save", icon="save")',
            surface_role="surface",
            muted=True,
            font_size_delta=-1,
        )
        self._status_lbl.pack(side="left")

        self._grid.set_icon_size(24)
        self._apply_filters()

    def _on_toggle_theme(self) -> None:
        is_dark = self._dark_var.get()
        self._theme_switch.configure(text="Dark Mode" if is_dark else "Light Mode")
        mtk.set_theme("fluent_dark" if is_dark else "fluent_light", root=self)

    def _on_toggle_duotone(self) -> None:
        self._grid.set_duotone(self._duotone_var.get())

    def _on_size_change(self, val: str) -> None:
        self._grid.set_icon_size(int(val))

    def _select_category(self, cat: str) -> None:
        if cat == self._active_category:
            return
        old = self._cat_buttons.get(self._active_category)
        if old is not None:
            old.configure_button(bootstyle="secondary-subtle")
        self._active_category = cat
        new_b = self._cat_buttons.get(cat)
        if new_b is not None:
            new_b.configure_button(bootstyle="primary")
        self._apply_filters()

    def _apply_filters(self) -> None:
        if not hasattr(self, "_grid"):
            return
        q = self._search_bar.get().strip()
        matches = list_icons(category=self._active_category, query=q)
        self._grid.set_icons(matches)
        self._count_badge.set_text(f"{len(matches)} / {len(AVAILABLE_ICONS)}")

    def _on_icon_clicked(self, name: str) -> None:
        try:
            self.clipboard_clear()
            self.clipboard_append(name)
        except tk.TclError:
            pass
        cat = icon_category(name)
        lbl = icon_label(name)
        self._status_lbl.configure(
            text=f'Copied "{name}"  ({lbl} · {cat})  —  mtk.icon("{name}", size={self._grid._icon_size})'
        )
        self._info_lbl.configure(text=f'Copied "{name}" to clipboard!')


if __name__ == "__main__":
    app = IconShowcaseApp()
    app.mainloop()
