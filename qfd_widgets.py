#!/usr/bin/env python3
"""Theme constants, ttk styling, pooled overlay badges, and scoreboard/category renderers."""

import tkinter as tk
from tkinter import font as tkfont, ttk

BG_PRIMARY = "#141920"
BG_SURFACE = "#1C232D"
BG_ROW_ALT = "#181E27"
BG_ROW_SEL = "#2B3A4E"
BG_HEADER = "#10141A"
ACCENT_AMBER = "#F59E0B"
ACCENT_CYAN = "#38BDF8"
TEXT_PRIMARY = "#F8FAFC"
TEXT_SECONDARY = "#94A3B8"
BORDER_SUBTLE = "#2B3544"
STATUS_PASS = "#10B981"
STATUS_FAIL = "#EF4444"


def init_fonts():
    available = set(tkfont.families())
    header_family = next(
        (f for f in ("Bahnschrift", "Segoe UI Semibold", "Arial Black", "Helvetica", "DejaVu Sans") if f in available),
        "TkHeadingFont",
    )
    mono_family = next(
        (f for f in ("JetBrains Mono", "Cascadia Mono", "Consolas", "SF Mono", "Liberation Mono", "DejaVu Sans Mono", "Courier New") if f in available),
        "TkFixedFont",
    )
    return {
        "title": (header_family, 13, "bold"),
        "header": (header_family, 10, "bold"),
        "sub_header": (header_family, 9, "bold"),
        "mono": (mono_family, 10),
        "mono_bold": (mono_family, 10, "bold"),
        "mono_small": (mono_family, 9),
    }


def configure_styles(root, fonts):
    style = ttk.Style(root)
    if "clam" in style.theme_names():
        style.theme_use("clam")

    style.configure(".", background=BG_PRIMARY, foreground=TEXT_PRIMARY, borderwidth=0, focuscolor=ACCENT_CYAN)
    style.configure("TFrame", background=BG_PRIMARY)
    style.configure("Surface.TFrame", background=BG_SURFACE)
    style.configure("TLabel", background=BG_PRIMARY, foreground=TEXT_PRIMARY, font=fonts["mono"])
    style.configure("Surface.TLabel", background=BG_SURFACE, foreground=TEXT_PRIMARY, font=fonts["mono"])
    style.configure("Muted.TLabel", background=BG_SURFACE, foreground=TEXT_SECONDARY, font=fonts["mono_small"])
    style.configure("Header.TLabel", background=BG_PRIMARY, foreground=TEXT_PRIMARY, font=fonts["header"])
    style.configure("SectionHeader.TLabel", background=BG_SURFACE, foreground=ACCENT_AMBER, font=fonts["sub_header"])

    style.configure("Flat.TButton", background=BG_SURFACE, foreground=TEXT_PRIMARY, font=fonts["sub_header"], padding=(10, 6), borderwidth=1, relief="flat")
    style.map("Flat.TButton", background=[("active", BG_ROW_SEL), ("pressed", ACCENT_AMBER)], foreground=[("pressed", BG_PRIMARY)])

    style.configure("Accent.TButton", background=ACCENT_AMBER, foreground=BG_PRIMARY, font=fonts["sub_header"], padding=(12, 7), relief="flat")
    style.map("Accent.TButton", background=[("active", "#FBBF24"), ("pressed", "#D97706")], foreground=[("active", BG_PRIMARY)])

    for widget_style in ("Modern.TEntry", "Modern.TCombobox"):
        style.configure(
            widget_style,
            fieldbackground=BG_PRIMARY,
            background=BG_SURFACE,
            foreground=TEXT_PRIMARY,
            insertcolor=TEXT_PRIMARY,
            arrowcolor=TEXT_PRIMARY,
            bordercolor=BORDER_SUBTLE,
            lightcolor=ACCENT_CYAN,
            darkcolor=BORDER_SUBTLE,
            padding=(5, 3),
        )
    style.map("Modern.TCombobox", fieldbackground=[("readonly", BG_PRIMARY)], foreground=[("readonly", TEXT_PRIMARY)])

    style.configure("Surface.TRadiobutton", background=BG_SURFACE, foreground=TEXT_PRIMARY, font=fonts["mono"])
    style.map("Surface.TRadiobutton", background=[("active", BG_SURFACE)])

    style.configure("Treeview", background=BG_SURFACE, foreground=TEXT_PRIMARY, fieldbackground=BG_SURFACE, rowheight=30, font=fonts["mono"], borderwidth=0)
    style.configure("Treeview.Heading", background=BG_HEADER, foreground=TEXT_PRIMARY, font=fonts["header"], padding=(8, 8), relief="flat", borderwidth=0)
    style.map("Treeview.Heading", background=[("active", BG_ROW_SEL)])
    style.map("Treeview", background=[("selected", BG_ROW_SEL)], foreground=[("selected", TEXT_PRIMARY)])

    for sb in ("Vertical.TScrollbar", "Horizontal.TScrollbar"):
        style.configure(sb, background=BG_SURFACE, troughcolor=BG_PRIMARY, arrowcolor=TEXT_SECONDARY, borderwidth=0)


class MatrixOverlayMixin:
    """Mixin providing pooled matrix badge overlays, candidate headers, and scoreboard/category rendering."""

    def _init_overlay_pools(self):
        self._cell_badge_pool = []
        self._hdr_badge_pool = []
        self._frame_bar_pool = []
        self._overlay_sync_job = None

    def _schedule_overlay_sync(self):
        """Coalesces multiple scroll/select/resize triggers into a single idle repaint."""
        if getattr(self, "_overlay_sync_job", None) is None:
            self._overlay_sync_job = self.after_idle(self._run_scheduled_overlay_sync)

    def _run_scheduled_overlay_sync(self):
        self._overlay_sync_job = None
        self._sync_fail_cell_overlays()

    def _get_pooled_label(self, pool, idx):
        if idx < len(pool):
            return pool[idx]
        lbl = tk.Label(self.tree, font=self.fonts["mono_bold"], anchor="center", highlightthickness=1)
        pool.append(lbl)
        return lbl

    def _get_pooled_bar(self, idx):
        if idx < len(self._frame_bar_pool):
            return self._frame_bar_pool[idx]
        bar = tk.Frame(self.tree, bd=0, highlightthickness=0)
        self._frame_bar_pool.append(bar)
        return bar

    @staticmethod
    def _hide_unused(pool, used_count):
        for i in range(used_count, len(pool)):
            pool[i].place_forget()

    def _get_moe_safe(self, threshold_pct=10.0):
        moe = self.model.evaluate_margin_of_error(threshold_pct=threshold_pct)
        if not isinstance(moe, dict):
            return {"ranked": [], "best_score": None, "contenders": [], "close_pairs": [], "spread_pct": {}}
        return moe

    def _compute_candidate_header_statuses(self):
        totals, _, failures = self.model.calculate_totals()
        moe = self._get_moe_safe(threshold_pct=10.0)
        best_score, contenders = moe.get("best_score"), moe.get("contenders", [])
        has_close_call = len(contenders) > 1

        statuses = {}
        for opt in self.model.options:
            score = totals[opt]
            is_dq = bool(failures[opt])
            is_top = (not is_dq) and (best_score is not None) and (score == best_score) and (score > 0)
            if is_dq:
                statuses[opt] = "fail"
            elif (not is_dq) and (opt in contenders) and has_close_call:
                statuses[opt] = "close"
            elif is_top:
                statuses[opt] = "best"
            else:
                statuses[opt] = "none"
        return statuses

    def _sync_fail_cell_overlays(self):
        """Renders pooled green (9 / PASS) & red (0 / FAIL / No-Go fail) badges, headers, and cyan table frame."""
        if not hasattr(self, "_cell_badge_pool"):
            self._init_overlay_pools()

        tree_w, tree_h = self.tree.winfo_width(), self.tree.winfo_height()
        if tree_w <= 20 or tree_h <= 20:
            self._hide_unused(self._cell_badge_pool, 0)
            self._hide_unused(self._hdr_badge_pool, 0)
            self._hide_unused(self._frame_bar_pool, 0)
            return

        visible_rows = self.tree.get_children()
        header_h = table_bottom = 30
        for r_iid in visible_rows:
            rb = self.tree.bbox(r_iid)
            if rb:
                if table_bottom == header_h:
                    header_h = max(24, rb[1])
                table_bottom = max(table_bottom, rb[1] + rb[3])
        table_bottom = min(tree_h, table_bottom)

        # 1) Pooled cell-level green (9 / PASS) & red (0 / FAIL / Go/No-Go fail) badges
        cell_used = 0
        sel_idx = self.selected_index
        for row_idx, opt_i, disp_text, status in getattr(self, "_gng_cells", []):
            bbox = self.tree.bbox(str(row_idx), column=f"opt_{opt_i}")
            if not bbox:
                continue
            x, y, w, h = bbox
            if y < header_h - 4 or y + h > tree_h + 2 or x + w <= 0 or x >= tree_w:
                continue

            is_sel = sel_idx == row_idx
            if status == "fail":
                cell_bg, cell_fg, border_c = ("#5C222E" if is_sel else "#451A24"), "#FCA5A5", STATUS_FAIL
            else:
                cell_bg, cell_fg, border_c = ("#164A3B" if is_sel else "#12382E"), "#6EE7B7", STATUS_PASS

            lbl = self._get_pooled_label(self._cell_badge_pool, cell_used)
            cell_used += 1
            lbl.config(text=disp_text, bg=cell_bg, fg=cell_fg, font=self.fonts["mono_bold"], highlightbackground=border_c, highlightthickness=1)
            lbl.place(x=x + 3, y=y + 2, width=max(10, w - 6), height=max(10, h - 4))
            lbl.bind("<Button-1>", lambda e, r=str(row_idx): self._select_row_from_overlay(r))
            lbl.bind("<Double-1>", lambda e, r=row_idx, o=opt_i: self._cycle_option_cell(r, o))
        self._hide_unused(self._cell_badge_pool, cell_used)

        # 2) Pooled Candidate Header Badges & Cyan Bounding Frame
        n_opts = len(self.model.options)
        if n_opts <= 0:
            self._hide_unused(self._hdr_badge_pool, 0)
            self._hide_unused(self._frame_bar_pool, 0)
            return

        col_x_ranges = {}
        if visible_rows:
            for opt_i in range(n_opts):
                for r_iid in visible_rows:
                    cb = self.tree.bbox(r_iid, column=f"opt_{opt_i}")
                    if cb:
                        col_x_ranges[opt_i] = (cb[0], cb[0] + cb[2])
                        break
        else:
            x_cursor = -int(self.tree.xview()[0] * sum(self.tree.column(c, "width") for c in self.tree["columns"]))
            for c in self.tree["columns"]:
                cw = int(self.tree.column(c, "width"))
                if c.startswith("opt_"):
                    col_x_ranges[int(c.split("_")[1])] = (x_cursor, x_cursor + cw)
                x_cursor += cw

        header_statuses = self._compute_candidate_header_statuses()
        style_map = {
            "fail": ("#451A24", "#FCA5A5", STATUS_FAIL, 1),
            "close": ("#453211", "#FCD34D", ACCENT_AMBER, 1),
            "best": ("#12382E", "#6EE7B7", STATUS_PASS, 1),
            "none": (BG_HEADER, TEXT_PRIMARY, BG_HEADER, 0),
        }

        hdr_used = 0
        for opt_i, opt in enumerate(self.model.options):
            if opt_i not in col_x_ranges:
                continue
            cx0, cx1 = col_x_ranges[opt_i]
            cw = cx1 - cx0
            if cx1 <= 0 or cx0 >= tree_w or cw <= 8:
                continue
            h_bg, h_fg, h_bd, h_thick = style_map[header_statuses.get(opt, "none")]
            hdr_lbl = self._get_pooled_label(self._hdr_badge_pool, hdr_used)
            hdr_used += 1
            hdr_lbl.config(text=opt.upper(), bg=h_bg, fg=h_fg, font=self.fonts["header"], highlightbackground=h_bd, highlightthickness=h_thick)
            hdr_lbl.place(x=cx0 + 3, y=3, width=max(10, cw - 6), height=max(16, header_h - 6))
            hdr_lbl.bind("<Double-1>", lambda e, o_name=opt: self.rename_option(preselect=o_name))
        self._hide_unused(self._hdr_badge_pool, hdr_used)

        bar_used = 0
        if 0 in col_x_ranges and (n_opts - 1) in col_x_ranges:
            first_x, last_right = col_x_ranges[0][0], col_x_ranges[n_opts - 1][1]
            box_h = max(header_h, table_bottom)
            if 0 <= first_x < tree_w:
                bar = self._get_pooled_bar(bar_used)
                bar_used += 1
                bar.config(bg=ACCENT_CYAN)
                bar.place(x=first_x, y=0, width=2, height=box_h)
            if 0 < last_right <= tree_w:
                bar = self._get_pooled_bar(bar_used)
                bar_used += 1
                bar.config(bg=ACCENT_CYAN)
                bar.place(x=last_right - 2, y=0, width=2, height=box_h)
            for opt_i in range(1, n_opts):
                if opt_i in col_x_ranges and 0 < col_x_ranges[opt_i][0] < tree_w and box_h > header_h:
                    mid = self._get_pooled_bar(bar_used)
                    bar_used += 1
                    mid.config(bg="#334155")
                    mid.place(x=col_x_ranges[opt_i][0], y=header_h, width=1, height=box_h - header_h)
            vis_x0, vis_x1 = max(0, first_x), min(tree_w, last_right)
            if vis_x1 > vis_x0:
                for y_pos in (0, max(0, box_h - 2)):
                    cap = self._get_pooled_bar(bar_used)
                    bar_used += 1
                    cap.config(bg=ACCENT_CYAN)
                    cap.place(x=vis_x0, y=y_pos, width=vis_x1 - vis_x0, height=2)
        self._hide_unused(self._frame_bar_pool, bar_used)

    def update_scoreboard(self):
        for widget in self.scoreboard_inner.winfo_children():
            widget.destroy()

        totals, max_possible, failures = self.model.calculate_totals()
        moe = self._get_moe_safe(threshold_pct=10.0)
        ranked_eligible = moe.get("ranked", [])
        best_score = moe.get("best_score")
        contenders = moe.get("contenders", [])
        spread_pct = moe.get("spread_pct", {})
        has_close_call = len(contenders) > 1

        if ranked_eligible and best_score and best_score > 0:
            pct_best = (best_score / max_possible * 100.0) if max_possible > 0 else 0.0
            if has_close_call:
                c_str = " vs ".join(f"{o.upper()} ({totals[o]:g})" for o in contenders)
                self.leader_banner_lbl.config(text=f"⚠ CLOSE CALL (≤10% MARGIN): {c_str} — WITHIN HUMAN ERROR TOLERANCE", fg=ACCENT_AMBER)
            else:
                self.leader_banner_lbl.config(text=f"CLEAR LEADER: {ranked_eligible[0].upper()} ({best_score:g} / {max_possible:g} PTS — {pct_best:.1f}%)", fg=STATUS_PASS)
        elif not ranked_eligible:
            self.leader_banner_lbl.config(text="ALL CANDIDATES FAILED MANDATORY GO/NO-GO GATES", fg=STATUS_FAIL)
        else:
            self.leader_banner_lbl.config(text="ENTER RATINGS TO RANK ELIGIBLE CANDIDATES", fg=ACCENT_AMBER)

        rank_map, current_rank = {}, 1
        for i, o in enumerate(ranked_eligible):
            if i > 0 and totals[o] < totals[ranked_eligible[i - 1]]:
                current_rank = i + 1
            rank_map[o] = current_rank

        self._sb_cards = []
        for opt in self.model.options:
            score = totals[opt]
            pct = (score / max_possible * 100.0) if max_possible > 0 else 0.0
            failed_gates = failures[opt]
            is_dq = bool(failed_gates)
            is_top = (not is_dq) and (best_score is not None) and (score == best_score) and (score > 0)
            is_contender = (not is_dq) and (opt in contenders) and has_close_call

            border_col = STATUS_FAIL if is_dq else (ACCENT_AMBER if is_contender else (STATUS_PASS if is_top else BORDER_SUBTLE))
            card = tk.Frame(self.scoreboard_inner, bg=BG_SURFACE, padx=12, pady=6, highlightbackground=border_col, highlightthickness=2 if (is_dq or is_top or is_contender) else 1)
            self._sb_cards.append(card)

            if is_dq:
                badge, badge_fg = f"DISQUALIFIED ({len(failed_gates)} NO-GO FAIL)", STATUS_FAIL
                detail = f"FAILED: {failed_gates[0]}" if len(failed_gates) == 1 else f"FAILED: Multiple failed criteria ({len(failed_gates)} gates)"
            elif is_contender:
                gap = spread_pct.get(opt, 0.0)
                badge = "⚠ TIED / CLOSE LEADER (≤10% SPREAD)" if is_top else f"⚠ STATISTICAL TIE (-{gap:.1f}% FROM #1)"
                badge_fg, detail = ACCENT_AMBER, "WITHIN ±10% ERROR MARGIN — REVIEW TRADE-OFFS"
            elif is_top:
                badge, badge_fg, detail = "★ RANK #1  //  CLEAR LEADER (>10% LEAD)", STATUS_PASS, "ALL GO/NO-GO GATES PASSED"
            else:
                r_num, gap = rank_map.get(opt, "-"), spread_pct.get(opt, 0.0)
                badge = f"RANK #{r_num}  //  ELIGIBLE (-{gap:.1f}%)" if best_score and best_score > 0 else f"RANK #{r_num}  //  ELIGIBLE"
                badge_fg = ACCENT_CYAN if score > 0 else TEXT_SECONDARY
                detail = "ALL GO/NO-GO GATES PASSED"

            tk.Label(card, text=f"{opt.upper()}  //  {score:g} PTS ({pct:.1f}%)", bg=BG_SURFACE, fg=TEXT_PRIMARY, font=self.fonts["header"]).pack(anchor="w")
            tk.Label(card, text=badge, bg=BG_SURFACE, fg=badge_fg, font=self.fonts["sub_header"]).pack(anchor="w", pady=(2, 0))
            tk.Label(card, text=detail, bg=BG_SURFACE, fg=TEXT_SECONDARY, font=self.fonts["mono_small"]).pack(anchor="w", pady=(1, 0))

        self._reflow_scoreboard_cards()
        self.scoreboard_inner.update_idletasks()
        self._on_scoreboard_configure()
        self.update_category_balance()

    def update_category_balance(self):
        for widget in self.cat_balance_inner.winfo_children():
            widget.destroy()

        breakdown, total_weight = self.model.calculate_category_weights()
        self.total_weight_lbl.config(text=f"TOTAL: {total_weight:g} WT PTS")
        if not breakdown:
            return

        dominant_items = [b for b in breakdown if b.get("status") == "dominant"]
        high_items = [b for b in breakdown if b.get("status") == "high"]

        for item in breakdown:
            cat = item["category"].upper()
            w_pts = item["weight_points"]
            max_pts = item["max_score_points"]
            pct = item["percentage"]
            status = item.get("status", "balanced")

            if status == "dominant":
                row_bg, row_bd, row_thick = "#2C161D", STATUS_FAIL, 1
                lbl_fg, bar_fg, tag = "#FCA5A5", STATUS_FAIL, " [DOMINANT]"
            elif status == "high":
                row_bg, row_bd, row_thick = BG_SURFACE, BG_SURFACE, 0
                lbl_fg, bar_fg, tag = ACCENT_AMBER, ACCENT_AMBER, " [HIGH]"
            else:
                row_bg, row_bd, row_thick = BG_SURFACE, BG_SURFACE, 0
                lbl_fg, bar_fg, tag = TEXT_PRIMARY, ACCENT_CYAN, ""

            row = tk.Frame(
                self.cat_balance_inner,
                bg=row_bg,
                padx=6 if status == "dominant" else 0,
                pady=5 if status == "dominant" else 4,
                highlightbackground=row_bd,
                highlightthickness=row_thick,
            )
            row.pack(fill=tk.X, pady=(0, 3 if status == "dominant" else 0))

            top_line = tk.Frame(row, bg=row_bg)
            top_line.pack(fill=tk.X)

            tk.Label(top_line, text=f"{cat}{tag}", bg=row_bg, fg=lbl_fg, font=self.fonts["sub_header"]).pack(side=tk.LEFT)
            tk.Label(
                top_line,
                text=f"{w_pts:g} wt ({max_pts:g} max) | {pct:5.1f}%",
                bg=row_bg,
                fg=lbl_fg if status != "balanced" else TEXT_SECONDARY,
                font=self.fonts["mono_small"],
            ).pack(side=tk.RIGHT)

            bar_bg = tk.Frame(row, bg=BG_PRIMARY, height=7, highlightbackground=STATUS_FAIL if status == "dominant" else BORDER_SUBTLE, highlightthickness=1)
            bar_bg.pack(fill=tk.X, pady=(3, 0))
            bar_bg.pack_propagate(False)
            fill_frac = min(max(pct / 100.0, 0.0), 1.0)
            if fill_frac > 0:
                tk.Frame(bar_bg, bg=bar_fg, height=5).place(relx=0.0, rely=0.0, relwidth=fill_frac, relheight=1.0)

        # Inline UI messaging for two-tier thresholds
        n_cats = breakdown[0].get("category_count", len(breakdown))
        high_lim = breakdown[0].get("high_limit", 45.0)
        dom_lim = breakdown[0].get("dominant_limit", 50.0)

        if dominant_items:
            names = ", ".join(f"'{d['category'].upper()}' ({d['percentage']:.1f}%)" for d in dominant_items)
            alert_box = tk.Frame(self.cat_balance_inner, bg="#451A24", padx=8, pady=6, highlightbackground=STATUS_FAIL, highlightthickness=1)
            alert_box.pack(fill=tk.X, pady=(6, 0))
            tk.Label(
                alert_box,
                text=(
                    f"✖ DOMINANT CATEGORY IMBALANCE (>{dom_lim:.0f}% LIMIT FOR {n_cats} CATEGORIES): "
                    f"{names} holds disproportionate decision-making power relative to the number of categories."
                ),
                bg="#451A24",
                fg="#FCA5A5",
                font=self.fonts["mono_small"],
                justify="left",
                wraplength=310,
            ).pack(anchor="w")
        elif high_items:
            names = ", ".join(f"'{h['category'].upper()}' ({h['percentage']:.1f}%)" for h in high_items)
            warn_box = tk.Frame(self.cat_balance_inner, bg="#38280E", padx=8, pady=6, highlightbackground=ACCENT_AMBER, highlightthickness=1)
            warn_box.pack(fill=tk.X, pady=(6, 0))
            tk.Label(
                warn_box,
                text=(
                    f"⚠ HIGH CATEGORY SHARE (>{high_lim:.0f}% WARNING FOR {n_cats} CATEGORIES): "
                    f"{names} carries elevated weight—consider splitting or rebalancing criteria."
                ),
                bg="#38280E",
                fg="#FCD34D",
                font=self.fonts["mono_small"],
                justify="left",
                wraplength=310,
            ).pack(anchor="w")

        if hasattr(self, "side_inner"):
            self._bind_sidebar_scroll_recursive(self.side_inner)

        if hasattr(self, "_notify_dominant_categories"):
            self._notify_dominant_categories(dominant_items)