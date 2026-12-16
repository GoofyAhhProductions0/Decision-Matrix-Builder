#!/usr/bin/env python3
"""
QFD Matrix Builder — Lightweight, Standalone Decision-Making GUI
Zero external dependencies (uses Python standard library tkinter, json, csv).
Portable: can be stored on and executed directly from a USB thumb drive.
"""

import csv
import json
import os
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

from qfd_model import DEFAULT_DATA, QFDModel
from qfd_widgets import (
    ACCENT_AMBER,
    BG_HEADER,
    BG_PRIMARY,
    BG_ROW_ALT,
    BG_ROW_SEL,
    BG_SURFACE,
    BORDER_SUBTLE,
    MatrixOverlayMixin,
    STATUS_PASS,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    configure_styles,
    init_fonts,
)

MIN_CANDIDATES_MSG = (
    "IMPORTANT: A valid QFD trade study requires at least TWO (2) candidates "
    "that are functionally opposite of one another to establish meaningful "
    "design contrast and trade-off baselines.\n\n"
    "You cannot reduce this matrix below 2 candidates."
)


class QFDBuilderApp(MatrixOverlayMixin, tk.Tk):
    """Modern, flat, high-contrast tkinter GUI for QFD Matrix decision making."""

    def __init__(self):
        super().__init__()
        self.title("QFD MATRIX BUILDER // PORTABLE DECISION ENGINE")
        self.geometry("1360x840")
        self.minsize(1040, 620)
        self.configure(bg=BG_PRIMARY)

        self.model = QFDModel(DEFAULT_DATA)
        self.current_file = None
        self.selected_index = 0 if self.model.criteria else None
        self.is_dirty = False
        self._tree_resize_job = None
        self._sb_resize_job = None
        self._active_dominant_cats = set()
        self._suppress_dominant_popup = True

        self.fonts = init_fonts()
        configure_styles(self, self.fonts)
        self._build_menu()
        self._build_layout()
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.refresh_all()
        if self.selected_index is not None:
            self.on_row_select()
        self._suppress_dominant_popup = False
        self.after(150, self._run_startup_validations)

    # -----------------------------------------------------------------------
    # Menu & Main Layout Construction
    # -----------------------------------------------------------------------
    def _build_menu(self):
        menubar = tk.Menu(self, bg=BG_HEADER, fg=TEXT_PRIMARY, activebackground=BG_ROW_SEL, activeforeground=TEXT_PRIMARY, borderwidth=0)

        file_menu = tk.Menu(menubar, tearoff=0, bg=BG_SURFACE, fg=TEXT_PRIMARY, activebackground=BG_ROW_SEL, activeforeground=TEXT_PRIMARY)
        file_menu.add_command(label="NEW BLANK MATRIX", command=self.new_matrix, accelerator="Ctrl+N")
        file_menu.add_command(label="LOAD SAMPLE ENGINEERING MATRIX", command=self.load_sample)
        file_menu.add_separator()
        file_menu.add_command(label="OPEN JSON (.qfd.json)...", command=self.open_json, accelerator="Ctrl+O")
        file_menu.add_command(label="SAVE JSON", command=self.save_json, accelerator="Ctrl+S")
        file_menu.add_command(label="SAVE JSON AS...", command=self.save_json_as)
        file_menu.add_separator()
        file_menu.add_command(label="EXPORT TO CSV (EXCEL-READY)...", command=self.export_csv)
        file_menu.add_separator()
        file_menu.add_command(label="EXIT", command=self.on_close)
        menubar.add_cascade(label="FILE", menu=file_menu)

        opt_menu = tk.Menu(menubar, tearoff=0, bg=BG_SURFACE, fg=TEXT_PRIMARY, activebackground=BG_ROW_SEL, activeforeground=TEXT_PRIMARY)
        opt_menu.add_command(label="ADD OPTION / ALTERNATIVE...", command=self.add_option)
        opt_menu.add_command(label="RENAME OPTION...", command=self.rename_option)
        opt_menu.add_command(label="REMOVE OPTION...", command=self.remove_option)
        menubar.add_cascade(label="OPTIONS (COLUMNS)", menu=opt_menu)

        self.config(menu=menubar)
        self.bind("<Control-n>", lambda e: self.new_matrix())
        self.bind("<Control-o>", lambda e: self.open_json())
        self.bind("<Control-s>", lambda e: self.save_json())

    def _build_layout(self):
        # Top Header & Action Bar
        top_bar = tk.Frame(self, bg=BG_HEADER, padx=14, pady=10, highlightbackground=BORDER_SUBTLE, highlightthickness=1)
        top_bar.pack(fill=tk.X)

        tk.Label(top_bar, text="MATRIX TITLE //", bg=BG_HEADER, fg=ACCENT_AMBER, font=self.fonts["header"]).pack(side=tk.LEFT)
        self.title_var = tk.StringVar(value=self.model.title)
        title_entry = ttk.Entry(top_bar, textvariable=self.title_var, width=32, font=self.fonts["title"], style="Modern.TEntry")
        title_entry.pack(side=tk.LEFT, padx=(8, 18))
        title_entry.bind("<FocusOut>", lambda e: self._update_title())
        title_entry.bind("<Return>", lambda e: self._update_title())

        for label, cmd in (
            ("+ CRITERION", self.add_criterion),
            ("DUPLICATE", self.duplicate_criterion),
            ("UP", lambda: self.move_criterion(-1)),
            ("DOWN", lambda: self.move_criterion(1)),
            ("DELETE", self.delete_criterion),
        ):
            ttk.Button(top_bar, text=label, style="Flat.TButton", command=cmd).pack(side=tk.LEFT, padx=3)

        tk.Frame(top_bar, bg=BORDER_SUBTLE, width=1, height=24).pack(side=tk.LEFT, fill=tk.Y, padx=12)
        ttk.Button(top_bar, text="+ CANDIDATE", style="Flat.TButton", command=self.add_option).pack(side=tk.LEFT, padx=3)
        ttk.Button(top_bar, text="RENAME CANDIDATE", style="Flat.TButton", command=self.rename_option).pack(side=tk.LEFT, padx=3)
        ttk.Button(top_bar, text="REMOVE CANDIDATE", style="Flat.TButton", command=self.remove_option).pack(side=tk.LEFT, padx=3)
        ttk.Button(top_bar, text="EXPORT CSV", style="Flat.TButton", command=self.export_csv).pack(side=tk.RIGHT, padx=3)

        # Vertical Split Pane (Top: Matrix + Inspector | Bottom: Live Decision Scoreboard)
        main_vpane = tk.PanedWindow(self, orient=tk.VERTICAL, sashcursor="sb_v_double_arrow", bg=BG_PRIMARY, sashwidth=6, sashrelief=tk.FLAT, bd=0, opaqueresize=True)
        main_vpane.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        workspace = tk.PanedWindow(main_vpane, orient=tk.HORIZONTAL, sashcursor="sb_h_double_arrow", bg=BG_PRIMARY, sashwidth=6, sashrelief=tk.FLAT, bd=0, opaqueresize=True)
        score_wrapper = tk.Frame(main_vpane, bg=BG_HEADER, padx=14, pady=8, highlightbackground=BORDER_SUBTLE, highlightthickness=1)

        main_vpane.add(workspace, minsize=280, stretch="always")
        main_vpane.add(score_wrapper, minsize=95, height=138, stretch="never")
        self.main_vpane = main_vpane
        main_vpane.bind("<Double-Button-1>", self._on_vpane_double_click)

        # Bottom Scoreboard Header & Scrollable Cards
        sb_hdr = tk.Frame(score_wrapper, bg=BG_HEADER)
        self.sb_hdr = sb_hdr
        sb_hdr.pack(fill=tk.X, pady=(0, 5))
        tk.Label(sb_hdr, text="LIVE DECISION SCOREBOARD  //  DRAG TOP EDGE TO RESIZE", bg=BG_HEADER, fg=TEXT_SECONDARY, font=self.fonts["sub_header"]).pack(side=tk.LEFT)
        self.leader_banner_lbl = tk.Label(sb_hdr, text="", bg=BG_HEADER, fg=STATUS_PASS, font=self.fonts["sub_header"])
        self.leader_banner_lbl.pack(side=tk.RIGHT)

        sb_body = tk.Frame(score_wrapper, bg=BG_HEADER)
        sb_body.pack(fill=tk.BOTH, expand=True)
        sb_canvas = tk.Canvas(sb_body, bg=BG_HEADER, height=84, highlightthickness=0, borderwidth=0)
        sb_vsb = ttk.Scrollbar(sb_body, orient="vertical", command=sb_canvas.yview)
        self.scoreboard_inner = tk.Frame(sb_canvas, bg=BG_HEADER)
        self.scoreboard_inner.bind("<Configure>", self._on_scoreboard_configure)
        sb_canvas.bind("<Configure>", self._on_scoreboard_canvas_resize)
        self._sb_win_id = sb_canvas.create_window((0, 0), window=self.scoreboard_inner, anchor="nw")
        sb_canvas.configure(yscrollcommand=sb_vsb.set)
        sb_canvas.bind("<MouseWheel>", lambda e: sb_canvas.yview_scroll(int(-1 * (e.delta / 120)), "units"))

        sb_canvas.grid(row=0, column=0, sticky="nsew")
        sb_vsb.grid(row=0, column=1, sticky="ns")
        sb_body.rowconfigure(0, weight=1)
        sb_body.columnconfigure(0, weight=1)
        self.sb_canvas, self.sb_vsb, self._sb_last_cols = sb_canvas, sb_vsb, None

        # Left: Matrix Treeview Table
        grid_border = tk.Frame(workspace, bg=BORDER_SUBTLE, padx=1, pady=1)
        grid_frame = tk.Frame(grid_border, bg=BG_SURFACE)
        grid_frame.pack(fill=tk.BOTH, expand=True)

        self.tree = ttk.Treeview(grid_frame, show="headings", selectmode="browse")
        vsb = ttk.Scrollbar(grid_frame, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(grid_frame, orient="horizontal", command=self.tree.xview)
        self.tree.configure(
            yscrollcommand=lambda *a: (vsb.set(*a), self._schedule_overlay_sync()),
            xscrollcommand=lambda *a: (hsb.set(*a), self._schedule_overlay_sync()),
        )
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        grid_frame.rowconfigure(0, weight=1)
        grid_frame.columnconfigure(0, weight=1)

        self._init_overlay_pools()
        self.tree.bind("<<TreeviewSelect>>", self.on_row_select)
        self.tree.bind("<Double-1>", self.on_cell_double_click)
        self.tree.bind("<Configure>", self._on_tree_resize)
        self.tree.bind("<Shift-MouseWheel>", lambda e: self.tree.xview_scroll(int(-1 * (e.delta / 120)), "units"))

        # Right: Scrollable Sidebar (Criterion Inspector + Category Weight Balance)
        right_col = tk.Frame(workspace, bg=BG_PRIMARY, width=365)
        workspace.add(grid_border, minsize=440, stretch="always")
        workspace.add(right_col, minsize=340, width=365, stretch="never")
        self.workspace, self.right_col = workspace, right_col
        workspace.bind("<Double-Button-1>", self._on_hpane_double_click)

        side_canvas = tk.Canvas(right_col, bg=BG_PRIMARY, highlightthickness=0, borderwidth=0)
        side_vsb = ttk.Scrollbar(right_col, orient="vertical", command=side_canvas.yview)
        side_inner = tk.Frame(side_canvas, bg=BG_PRIMARY)
        self.side_canvas, self.side_inner, self.side_vsb = side_canvas, side_inner, side_vsb
        side_win = side_canvas.create_window((0, 0), window=side_inner, anchor="nw")

        side_inner.bind("<Configure>", lambda e: side_canvas.configure(scrollregion=side_canvas.bbox("all")))
        side_canvas.bind("<Configure>", lambda e: side_canvas.itemconfigure(side_win, width=e.width))
        side_canvas.configure(yscrollcommand=side_vsb.set)
        side_vsb.pack(side=tk.RIGHT, fill=tk.Y)
        side_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self._build_inspector_panel(side_inner)
        self._build_category_balance_panel(side_inner)
        self.bind_all("<Return>", self._on_enter_key)

    def _build_inspector_panel(self, parent):
        editor_border = tk.Frame(parent, bg=BORDER_SUBTLE, padx=1, pady=1)
        editor_border.pack(side=tk.TOP, fill=tk.X)
        editor_frame = tk.Frame(editor_border, bg=BG_SURFACE, padx=12, pady=7)
        editor_frame.pack(fill=tk.BOTH, expand=True)

        tk.Label(editor_frame, text="CRITERION INSPECTOR", bg=BG_SURFACE, fg=ACCENT_AMBER, font=self.fonts["header"]).pack(anchor="w", pady=(0, 5))
        form = tk.Frame(editor_frame, bg=BG_SURFACE)
        form.pack(fill=tk.X)

        self.editor_vars = {k: tk.StringVar(value="N" if k == "go_no_go" else "") for k in ("category", "name", "requirement", "weight", "go_no_go", "ranking_notes")}
        self.option_score_vars = {}

        fields = [
            ("CATEGORY", "category", "combo_cat"),
            ("CRITERION", "name", "entry"),
            ("REQUIREMENT", "requirement", "entry"),
            ("WEIGHT (0, 1, 3, 7, 9)", "weight", "combo_weight"),
        ]
        for r, (label_txt, key, kind) in enumerate(fields):
            tk.Label(form, text=label_txt, bg=BG_SURFACE, fg=TEXT_SECONDARY, font=self.fonts["sub_header"]).grid(row=r * 2, column=0, sticky="w", pady=(2, 0))
            if kind == "combo_cat":
                self.cat_combo = ttk.Combobox(form, textvariable=self.editor_vars[key], font=self.fonts["mono"], style="Modern.TCombobox")
                self.cat_combo.grid(row=r * 2 + 1, column=0, sticky="ew", pady=(0, 2))
                self.cat_combo.bind("<<ComboboxSelected>>", lambda e: self.apply_editor_changes())
            elif kind == "combo_weight":
                w_cb = ttk.Combobox(form, textvariable=self.editor_vars[key], values=["", "0", "1", "3", "7", "9"], font=self.fonts["mono"], style="Modern.TCombobox")
                w_cb.grid(row=r * 2 + 1, column=0, sticky="ew", pady=(0, 2))
                w_cb.bind("<<ComboboxSelected>>", lambda e: self.apply_editor_changes())
                w_cb.bind("<FocusOut>", lambda e: self.apply_editor_changes())
            else:
                ttk.Entry(form, textvariable=self.editor_vars[key], font=self.fonts["mono"], style="Modern.TEntry").grid(row=r * 2 + 1, column=0, sticky="ew", pady=(0, 2))

        tk.Label(form, text="GO / NO-GO GATE (MANDATORY)", bg=BG_SURFACE, fg=TEXT_SECONDARY, font=self.fonts["sub_header"]).grid(row=8, column=0, sticky="w", pady=(2, 1))
        gng_frame = tk.Frame(form, bg=BG_SURFACE)
        gng_frame.grid(row=9, column=0, sticky="w", pady=(0, 3))
        for txt, val, pad in (("YES (MUST PASS)", "Y", (0, 10)), ("NO (SCORED ONLY)", "N", (0, 0))):
            ttk.Radiobutton(gng_frame, text=txt, variable=self.editor_vars["go_no_go"], value=val, style="Surface.TRadiobutton", command=self.apply_editor_changes).pack(side=tk.LEFT, padx=pad)

        tk.Label(form, text="RANKING SCALE NOTES", bg=BG_SURFACE, fg=TEXT_SECONDARY, font=self.fonts["sub_header"]).grid(row=10, column=0, sticky="w", pady=(2, 0))
        ttk.Entry(form, textvariable=self.editor_vars["ranking_notes"], font=self.fonts["mono"], style="Modern.TEntry").grid(row=11, column=0, sticky="ew", pady=(0, 4))
        form.columnconfigure(0, weight=1)

        tk.Frame(editor_frame, bg=BORDER_SUBTLE, height=1).pack(fill=tk.X, pady=5)
        tk.Label(editor_frame, text="OPTION RATINGS (0/FAIL, 1, 3, 7, 9, PASS)", bg=BG_SURFACE, fg=ACCENT_AMBER, font=self.fonts["sub_header"]).pack(anchor="w", pady=(0, 3))

        self.scores_container = tk.Frame(editor_frame, bg=BG_SURFACE)
        self.scores_container.pack(fill=tk.X)

        ttk.Button(editor_frame, text="APPLY CHANGES [ENTER]", style="Accent.TButton", command=self.apply_editor_changes).pack(fill=tk.X, pady=(6, 4))
        tk.Label(
            editor_frame,
            text="DOUBLE-CLICK CELL: 9 -> 7 -> 3 -> 1 -> 0 (WEIGHTED) | PASS / FAIL (UNWEIGHTED)",
            bg=BG_SURFACE,
            fg=TEXT_SECONDARY,
            font=self.fonts["mono_small"],
            justify="left",
            wraplength=325,
        ).pack(anchor="w")

    def _build_category_balance_panel(self, parent):
        cat_border = tk.Frame(parent, bg=BORDER_SUBTLE, padx=1, pady=1)
        cat_border.pack(side=tk.TOP, fill=tk.X, pady=(6, 4))
        cat_panel = tk.Frame(cat_border, bg=BG_SURFACE, padx=12, pady=8)
        cat_panel.pack(fill=tk.X)

        cat_hdr = tk.Frame(cat_panel, bg=BG_SURFACE)
        cat_hdr.pack(fill=tk.X, pady=(0, 6))
        tk.Label(cat_hdr, text="CATEGORY WEIGHT BALANCE", bg=BG_SURFACE, fg=ACCENT_AMBER, font=self.fonts["header"]).pack(side=tk.LEFT)
        self.total_weight_lbl = tk.Label(cat_hdr, text="TOTAL: 0 PTS", bg=BG_SURFACE, fg=TEXT_SECONDARY, font=self.fonts["mono_small"])
        self.total_weight_lbl.pack(side=tk.RIGHT)

        self.cat_balance_inner = tk.Frame(cat_panel, bg=BG_SURFACE)
        self.cat_balance_inner.pack(fill=tk.X)

    # -----------------------------------------------------------------------
    # Validation, Candidate Guardrails & Dominant Category Popups
    # -----------------------------------------------------------------------
    def _run_startup_validations(self):
        self._check_minimum_candidates()
        breakdown, _ = self.model.calculate_category_weights()
        dominant_items = [b for b in breakdown if b.get("status") == "dominant"]
        if dominant_items:
            self._notify_dominant_categories(dominant_items, force=True)

    def _check_minimum_candidates(self):
        """Alerts user when loading/running a matrix with <= 2 candidates."""
        count = len(self.model.options)
        if count < 2:
            messagebox.showerror(
                "CRITICAL ERROR: BELOW MINIMUM CANDIDATES",
                f"This matrix currently has only {count} candidate(s).\n\n{MIN_CANDIDATES_MSG}",
                parent=self,
            )
        elif count == 2:
            messagebox.showwarning(
                "MINIMUM CANDIDATE THRESHOLD (2 CANDIDATES)",
                "NOTICE: This matrix has only 2 candidates remaining.\n\n"
                "It is essential best practice to maintain at least two candidates "
                "that are functionally opposite of one another so you can properly "
                "evaluate design trade-offs. You will not be able to remove any more candidates.",
                parent=self,
            )

    def _notify_dominant_categories(self, dominant_items, force=False):
        """Pops up a UI error dialog ONLY when a category is in [DOMINANT] state."""
        current_dom = {item["category"].strip().upper() for item in dominant_items}
        if getattr(self, "_suppress_dominant_popup", False):
            self._active_dominant_cats = current_dom
            return

        newly_dominant = current_dom if force else (current_dom - self._active_dominant_cats)
        self._active_dominant_cats = current_dom

        if newly_dominant and dominant_items:
            n_cats = dominant_items[0].get("category_count", len(dominant_items))
            dom_lim = dominant_items[0].get("dominant_limit", 50.0)
            lines = "\n".join(
                f"  • {d['category'].upper()}: {d['percentage']:.1f}% ({d['weight_points']:g} weight pts)"
                for d in dominant_items
            )
            messagebox.showerror(
                "CATEGORY WEIGHT IMBALANCE // [DOMINANT]",
                f"A category holds excessive decision-making power relative to the {n_cats} categories in this matrix "
                f"(exceeds the {dom_lim:.0f}% dominance limit):\n\n"
                f"{lines}\n\n"
                "No single category should overwhelm all others, as it dictates the outcome of the entire decision matrix. "
                "Consider lowering weights in the dominant category or splitting it into distinct subcategories.",
                parent=self,
            )

    # -----------------------------------------------------------------------
    # UI Synchronization, Layout Sizing & Scroll Routing
    # -----------------------------------------------------------------------
    def _set_dirty(self, dirty=True):
        self.is_dirty = dirty
        fname = os.path.basename(self.current_file) if self.current_file else "Unsaved Matrix"
        self.title(f"QFD MATRIX BUILDER // {fname}{' *' if self.is_dirty else ''}")

    def _confirm_discard_or_save(self):
        if not self.is_dirty:
            return True
        ans = messagebox.askyesnocancel("UNSAVED CHANGES", "You have unsaved changes in your QFD matrix.\n\nDo you want to save before continuing?", parent=self)
        return False if ans is None else (self.save_json() if ans else True)

    def on_close(self):
        if self._confirm_discard_or_save():
            self.destroy()

    def _update_title(self):
        new_t = self.title_var.get().strip() or "QFD DECISION MATRIX"
        if new_t != self.model.title:
            self.model.title = new_t
            self._set_dirty(True)

    def refresh_all(self):
        self.title_var.set(self.model.title)
        self._rebuild_tree_columns()
        self._populate_tree()
        self._rebuild_option_score_inputs()
        self._update_category_choices()
        self.update_scoreboard()

    def _rebuild_tree_columns(self):
        cols = ["category", "name", "requirement", "weight", "go_no_go"] + [f"opt_{i}" for i in range(len(self.model.options))] + ["ranking_notes"]
        self.tree["columns"] = cols
        max_note_chars = max([len("RANKING SCALE / NOTES")] + [len(c.get("ranking_notes", "")) for c in self.model.criteria])
        notes_width = max(280, min(900, max_note_chars * 8 + 28))

        headers = {
            "category": ("CATEGORY", 125, "w"),
            "name": ("CRITERION / DESIGN", 210, "w"),
            "requirement": ("REQUIREMENT", 125, "center"),
            "weight": ("WEIGHT", 75, "center"),
            "go_no_go": ("GO/NO-GO", 85, "center"),
            "ranking_notes": ("RANKING SCALE / NOTES", notes_width, "w"),
        }
        self._base_col_widths = {}
        for col in cols:
            if col in headers:
                label, width, anchor = headers[col]
            else:
                label = self.model.options[int(col.split("_")[1])].upper()
                width, anchor = max(85, len(label) * 10 + 24), "center"
            self._base_col_widths[col] = width
            self.tree.heading(col, text=label)
            self.tree.column(col, width=width, anchor=anchor, minwidth=65, stretch=False)
        self._fit_tree_to_viewport()

    def _on_tree_resize(self, _event=None):
        """Debounces tree resize passes (~60 FPS) to eliminate sash-drag stutter."""
        if self._tree_resize_job is not None:
            self.after_cancel(self._tree_resize_job)
        self._tree_resize_job = self.after(16, self._run_debounced_tree_resize)

    def _run_debounced_tree_resize(self):
        self._tree_resize_job = None
        self._fit_tree_to_viewport()
        self._schedule_overlay_sync()

    def _fit_tree_to_viewport(self):
        if not getattr(self, "_base_col_widths", None):
            return
        viewport_w = self.tree.winfo_width()
        if viewport_w <= 50:
            return
        extra = viewport_w - sum(self._base_col_widths.values()) - 4
        for col, base_w in self._base_col_widths.items():
            if extra > 0 and col == "ranking_notes":
                self.tree.column(col, width=base_w + int(extra * 0.7))
            elif extra > 0 and col == "name":
                self.tree.column(col, width=base_w + int(extra * 0.3))
            else:
                self.tree.column(col, width=base_w)

    def _populate_tree(self):
        self.tree.delete(*self.tree.get_children())
        self.tree.tag_configure("even_row", background=BG_SURFACE, foreground=TEXT_PRIMARY)
        self.tree.tag_configure("odd_row", background=BG_ROW_ALT, foreground=TEXT_PRIMARY)
        self._gng_cells = []

        for idx, crit in enumerate(self.model.criteria):
            w_str = "-" if crit["weight"] is None else str(crit["weight"])
            is_gng = crit["go_no_go"] == "Y"
            is_weighted = crit.get("weight") is not None

            opt_vals = []
            for opt_i, opt in enumerate(self.model.options):
                val = crit["scores"].get(opt)
                disp = ("-" if is_weighted else "FAIL") if val is None else str(val)
                opt_vals.append(disp)

                is_num = isinstance(val, (int, float)) and not isinstance(val, bool)
                norm_str = val.strip().upper() if isinstance(val, str) else ""
                if (is_gng and self.model.is_gate_failed(val)) or (is_num and val == 0) or norm_str == "FAIL":
                    self._gng_cells.append((idx, opt_i, disp, "fail"))
                elif (is_num and val == 9) or norm_str == "PASS":
                    self._gng_cells.append((idx, opt_i, disp, "pass"))

            row_values = [crit["category"].upper(), crit["name"], crit["requirement"] or "-", w_str, "YES" if is_gng else "NO", *opt_vals, crit["ranking_notes"]]
            self.tree.insert("", "end", iid=str(idx), values=row_values, tags=("even_row" if idx % 2 == 0 else "odd_row",))

        for opt_i, opt in enumerate(self.model.options):
            self.tree.heading(f"opt_{opt_i}", text=opt.upper())

        if self.selected_index is not None and 0 <= self.selected_index < len(self.model.criteria):
            self.tree.selection_set(str(self.selected_index))
        self._schedule_overlay_sync()

    def _select_row_from_overlay(self, row_iid):
        if self.tree.selection() != (row_iid,):
            self.tree.selection_set(row_iid)

    def _on_sidebar_mousewheel(self, event):
        if not hasattr(self, "side_canvas"):
            return
        w = event.widget
        if isinstance(w, ttk.Combobox) and self.focus_get() is w:
            values = list(w.cget("values"))
            if values:
                curr = w.get()
                idx = values.index(curr) if curr in values else -1
                if getattr(event, "num", None) == 4 or getattr(event, "delta", 0) > 0:
                    new_idx = max(0, idx - 1) if idx >= 0 else 0
                else:
                    new_idx = min(len(values) - 1, idx + 1)
                w.set(values[new_idx])
                w.event_generate("<<ComboboxSelected>>")
            return "break"

        if getattr(event, "num", None) == 4:
            self.side_canvas.yview_scroll(-2, "units")
        elif getattr(event, "num", None) == 5:
            self.side_canvas.yview_scroll(2, "units")
        elif getattr(event, "delta", 0):
            self.side_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        return "break"

    def _bind_sidebar_scroll_recursive(self, widget):
        widget.bind("<MouseWheel>", self._on_sidebar_mousewheel)
        widget.bind("<Button-4>", self._on_sidebar_mousewheel)
        widget.bind("<Button-5>", self._on_sidebar_mousewheel)
        if not isinstance(widget, (ttk.Entry, ttk.Combobox, ttk.Button, ttk.Radiobutton)):
            widget.bind("<Button-1>", lambda e: self.focus_set(), add="+")
        for child in widget.winfo_children():
            self._bind_sidebar_scroll_recursive(child)

    def _rebuild_option_score_inputs(self):
        for widget in self.scores_container.winfo_children():
            widget.destroy()
        self.option_score_vars.clear()

        for r, opt in enumerate(self.model.options):
            tk.Label(self.scores_container, text=opt.upper(), bg=BG_SURFACE, fg=TEXT_PRIMARY, font=self.fonts["mono_bold"]).grid(row=r, column=0, sticky="w", pady=2)
            var = tk.StringVar()
            cb = ttk.Combobox(self.scores_container, textvariable=var, values=["", "9", "7", "3", "1", "0", "PASS", "FAIL"], width=14, font=self.fonts["mono"], style="Modern.TCombobox")
            cb.grid(row=r, column=1, sticky="e", padx=(12, 0), pady=2)
            cb.bind("<<ComboboxSelected>>", lambda e: self.apply_editor_changes())
            self.option_score_vars[opt] = var
        self.scores_container.columnconfigure(1, weight=1)
        if hasattr(self, "side_inner"):
            self._bind_sidebar_scroll_recursive(self.side_inner)

    def _update_category_choices(self):
        self.cat_combo["values"] = sorted({c["category"] for c in self.model.criteria if c["category"]})

    def _on_hpane_double_click(self, event):
        if event.widget is not self.workspace:
            return
        try:
            elem = self.workspace.identify(event.x, event.y)
        except tk.TclError:
            elem = None
        if not elem or elem[1] != "sash":
            return
        self.update_idletasks()
        total_w = self.workspace.winfo_width()
        sash_w = int(self.workspace.cget("sashwidth"))
        if total_w <= 100:
            return
        req_inner_w = self.side_inner.winfo_reqwidth() if hasattr(self, "side_inner") else 365
        vsb_w = self.side_vsb.winfo_reqwidth() if (hasattr(self, "side_vsb") and self.side_vsb.winfo_ismapped()) else 16
        target_right_w = min(max(355, req_inner_w + vsb_w + 8), max(340, total_w - 440 - sash_w))
        self.workspace.sash_place(0, max(440, total_w - target_right_w - sash_w), 0)
        self.after_idle(self._fit_tree_to_viewport)

    def _calc_scoreboard_cols(self):
        vis_w = self.sb_canvas.winfo_width() if hasattr(self, "sb_canvas") else 0
        if vis_w <= 50:
            vis_w = max(800, self.winfo_width() - 40)
        return max(1, vis_w // 345)

    def _on_scoreboard_canvas_resize(self, event=None):
        if not hasattr(self, "sb_canvas"):
            return
        if event is not None and hasattr(self, "_sb_win_id"):
            self.sb_canvas.itemconfigure(self._sb_win_id, width=event.width)
        if self._sb_resize_job is not None:
            self.after_cancel(self._sb_resize_job)
        self._sb_resize_job = self.after(16, self._run_debounced_sb_resize)

    def _run_debounced_sb_resize(self):
        self._sb_resize_job = None
        cols = self._calc_scoreboard_cols()
        if cols != getattr(self, "_sb_last_cols", None):
            self._reflow_scoreboard_cards(cols)
        self._on_scoreboard_configure()

    def _reflow_scoreboard_cards(self, cols=None):
        if not hasattr(self, "_sb_cards"):
            return
        cols = cols or self._calc_scoreboard_cols()
        self._sb_last_cols = cols
        for c in range(max(cols, len(self.model.options)) + 2):
            self.scoreboard_inner.columnconfigure(c, weight=0)
        for idx, card in enumerate(self._sb_cards):
            r, c = divmod(idx, cols)
            pad_r = 0 if (c == cols - 1 or idx == len(self._sb_cards) - 1) else 10
            pad_b = 8 if (r < (len(self._sb_cards) - 1) // cols) else 0
            card.grid(row=r, column=c, padx=(0, pad_r), pady=(0, pad_b), sticky="nsew")
        for c in range(min(cols, max(1, len(self._sb_cards)))):
            self.scoreboard_inner.columnconfigure(c, weight=1, uniform="sb_card")

    def _on_vpane_double_click(self, event):
        if event.widget is not self.main_vpane:
            return
        try:
            elem = self.main_vpane.identify(event.x, event.y)
        except tk.TclError:
            elem = None
        if not elem or elem[1] != "sash":
            return
        self.update_idletasks()
        total_h = self.main_vpane.winfo_height()
        sash_h = int(self.main_vpane.cget("sashwidth"))
        if total_h <= 150:
            return
        hdr_h = self.sb_hdr.winfo_reqheight() if hasattr(self, "sb_hdr") else 22
        cards_h = self.scoreboard_inner.winfo_reqheight() if hasattr(self, "scoreboard_inner") else 84
        target_bottom_h = min(max(105, hdr_h + cards_h + 27), max(95, total_h - 240 - sash_h))
        self.main_vpane.sash_place(0, 0, max(240, total_h - target_bottom_h - sash_h))
        self.after_idle(self._on_scoreboard_configure)

    def _on_scoreboard_configure(self, _event=None):
        if not hasattr(self, "sb_canvas"):
            return
        self.sb_canvas.configure(scrollregion=self.sb_canvas.bbox("all"))
        req_h, vis_h = self.scoreboard_inner.winfo_reqheight(), self.sb_canvas.winfo_height()
        self.sb_vsb.grid() if (req_h > max(1, vis_h) and vis_h > 10) else self.sb_vsb.grid_remove()

    # -----------------------------------------------------------------------
    # Row Selection & Editing Handlers
    # -----------------------------------------------------------------------
    def on_row_select(self, _event=None):
        sel = self.tree.selection()
        if not sel:
            return
        idx = int(sel[0])
        self.selected_index = idx
        self._schedule_overlay_sync()
        crit = self.model.criteria[idx]

        for k in ("category", "name", "requirement", "go_no_go", "ranking_notes"):
            self.editor_vars[k].set(crit[k])
        self.editor_vars["weight"].set("" if crit["weight"] is None else str(crit["weight"]))
        for opt in self.model.options:
            val = crit["scores"].get(opt)
            self.option_score_vars[opt].set("" if val is None else str(val))

    def _cycle_option_cell(self, row_idx, opt_idx):
        if not (0 <= row_idx < len(self.model.criteria)) or not (0 <= opt_idx < len(self.model.options)):
            return
        crit, opt = self.model.criteria[row_idx], self.model.options[opt_idx]
        curr = crit["scores"].get(opt)
        if crit.get("weight") is None:
            cycle = ["PASS", "FAIL"]
            norm = curr.strip().upper() if isinstance(curr, str) else curr
            next_val = cycle[(cycle.index(norm) + 1) % len(cycle)] if norm in cycle else "PASS"
        else:
            cycle = [9, 7, 3, 1, 0]
            next_val = cycle[(cycle.index(curr) + 1) % len(cycle)] if curr in cycle else 9
        crit["scores"][opt] = next_val
        self.model.invalidate_cache()
        self.selected_index = row_idx
        self._set_dirty(True)
        self._populate_tree()
        self.on_row_select()
        self.update_scoreboard()

    def on_cell_double_click(self, event):
        region = self.tree.identify("region", event.x, event.y)
        col_id = self.tree.identify_column(event.x)
        if not col_id:
            return
        col_idx = int(col_id.replace("#", "")) - 1
        cols = self.tree["columns"]
        if not (0 <= col_idx < len(cols)):
            return
        col_name = cols[col_idx]

        if region == "heading":
            if col_name.startswith("opt_"):
                self.rename_option(preselect=self.model.options[int(col_name.split("_")[1])])
            return
        if region != "cell":
            return
        row_id = self.tree.identify_row(event.y)
        if not row_id:
            return

        row_idx = int(row_id)
        crit = self.model.criteria[row_idx]
        if col_name.startswith("opt_"):
            self._cycle_option_cell(row_idx, int(col_name.split("_")[1]))
        elif col_name == "weight":
            cycle = [None, 9, 7, 3, 1, 0]
            curr = crit["weight"]
            new_w = cycle[(cycle.index(curr) + 1) % len(cycle)] if curr in cycle else 9
            crit["weight"] = new_w
            for opt in self.model.options:
                s = crit["scores"].get(opt)
                if new_w is None and not isinstance(s, str):
                    crit["scores"][opt] = "PASS" if (isinstance(s, (int, float)) and s > 0) else "FAIL"
                elif new_w is not None and isinstance(s, str):
                    crit["scores"][opt] = 9 if s.strip().upper() == "PASS" else 0
            self.model.invalidate_cache()
            self._set_dirty(True)
            self._populate_tree()
            self.on_row_select()
            self.update_scoreboard()
        elif col_name == "go_no_go":
            crit["go_no_go"] = "N" if crit["go_no_go"] == "Y" else "Y"
            self.model.invalidate_cache()
            self._set_dirty(True)
            self._populate_tree()
            self.on_row_select()
            self.update_scoreboard()

    @staticmethod
    def _parse_score_or_none(text):
        raw = text.strip()
        if raw == "":
            return None
        upper = raw.upper()
        if upper in ("PASS", "FAIL"):
            return upper
        val = float(raw)
        return int(val) if val.is_integer() else val

    def _on_enter_key(self, event):
        if isinstance(event.widget, (ttk.Entry, ttk.Combobox)) and self.selected_index is not None:
            self.apply_editor_changes()

    def apply_editor_changes(self):
        if self.selected_index is None or not (0 <= self.selected_index < len(self.model.criteria)):
            return
        try:
            weight_raw = self.editor_vars["weight"].get().strip()
            weight = None if weight_raw == "" else (int(float(weight_raw)) if float(weight_raw).is_integer() else float(weight_raw))
            new_scores = {opt: self._parse_score_or_none(var.get()) for opt, var in self.option_score_vars.items()}
        except ValueError:
            messagebox.showerror(
                "INVALID INPUT",
                "Weight must be numeric (0, 1, 3, 7, 9) or blank.\nOption scores must be numeric (0, 1, 3, 7, 9), PASS, FAIL, or blank.",
            )
            return

        crit = self.model.criteria[self.selected_index]
        crit.update({
            "category": self.editor_vars["category"].get().strip() or "General",
            "name": self.editor_vars["name"].get().strip(),
            "requirement": self.editor_vars["requirement"].get().strip(),
            "weight": weight,
            "go_no_go": self.editor_vars["go_no_go"].get(),
            "ranking_notes": self.editor_vars["ranking_notes"].get().strip(),
            "scores": new_scores,
        })
        self.model.invalidate_cache()
        self._set_dirty(True)
        self._rebuild_tree_columns()
        self._populate_tree()
        self._update_category_choices()
        self.update_scoreboard()

    # -----------------------------------------------------------------------
    # Row & Column CRUD
    # -----------------------------------------------------------------------
    def add_criterion(self):
        default_cat = self.model.criteria[self.selected_index]["category"] if (self.selected_index is not None and 0 <= self.selected_index < len(self.model.criteria)) else "General"
        new_item = {
            "category": default_cat,
            "name": "New Criterion",
            "requirement": "",
            "weight": 3,
            "go_no_go": "N",
            "scores": {opt: 0 for opt in self.model.options},
            "ranking_notes": "1: Low, 3: Med, 9: High",
        }
        insert_pos = (self.selected_index + 1) if self.selected_index is not None else len(self.model.criteria)
        self.model.criteria.insert(insert_pos, new_item)
        self.model.invalidate_cache()
        self.selected_index = insert_pos
        self._set_dirty(True)
        self._populate_tree()
        self.on_row_select()
        self.update_scoreboard()

    def duplicate_criterion(self):
        if self.selected_index is None:
            return
        orig = self.model.criteria[self.selected_index]
        copy_item = {**orig, "name": orig["name"] + " (Copy)", "scores": dict(orig["scores"])}
        self.model.criteria.insert(self.selected_index + 1, copy_item)
        self.model.invalidate_cache()
        self.selected_index += 1
        self._set_dirty(True)
        self._populate_tree()
        self.on_row_select()
        self.update_scoreboard()

    def move_criterion(self, delta):
        if self.selected_index is None:
            return
        new_idx = self.selected_index + delta
        if 0 <= new_idx < len(self.model.criteria):
            items = self.model.criteria
            items[self.selected_index], items[new_idx] = items[new_idx], items[self.selected_index]
            self.selected_index = new_idx
            self._set_dirty(True)
            self._populate_tree()
            self.on_row_select()

    def delete_criterion(self):
        if self.selected_index is None:
            return
        del self.model.criteria[self.selected_index]
        self.model.invalidate_cache()
        self._set_dirty(True)
        self.selected_index = min(self.selected_index, len(self.model.criteria) - 1) if self.model.criteria else None
        self._populate_tree()
        if self.selected_index is not None:
            self.on_row_select()
        self.update_scoreboard()

    def _next_alphabetical_option_name(self):
        existing = {o.strip().upper() for o in self.model.options}
        idx = 0
        while True:
            n, chars = idx, []
            while True:
                chars.append(chr(ord("A") + (n % 26)))
                n = n // 26 - 1
                if n < 0:
                    break
            candidate = "".join(reversed(chars))
            if candidate not in existing:
                return candidate
            idx += 1

    def add_option(self):
        default_name = self._next_alphabetical_option_name()
        name = simpledialog.askstring("ADD CANDIDATE", f"Candidate name (defaults to '{default_name}'):", initialvalue=default_name, parent=self)
        if name is None:
            return
        name = name.strip() or default_name
        if name in self.model.options:
            messagebox.showwarning("DUPLICATE NAME", f"'{name}' already exists.")
            return
        self.model.options.append(name)
        for crit in self.model.criteria:
            crit["scores"][name] = 0 if crit.get("weight") is not None else "FAIL"
        self.model.invalidate_cache()
        self._set_dirty(True)
        self.refresh_all()
        if self.selected_index is not None:
            self.on_row_select()

    def rename_option(self, preselect=None):
        if not self.model.options:
            return
        if preselect and preselect in self.model.options:
            old_name = preselect
        elif len(self.model.options) == 1:
            old_name = self.model.options[0]
        else:
            raw = simpledialog.askstring("RENAME CANDIDATE", f"Current candidates: {', '.join(self.model.options)}\nEnter candidate name to rename:", initialvalue=self.model.options[0], parent=self)
            if not raw:
                return
            old_name = next((o for o in self.model.options if o.lower() == raw.strip().lower()), None)
            if not old_name:
                messagebox.showwarning("NOT FOUND", f"Candidate '{raw}' was not found.")
                return

        new_name = simpledialog.askstring("RENAME CANDIDATE", f"Enter new name for '{old_name}':", initialvalue=old_name, parent=self)
        if not new_name:
            return
        new_name = new_name.strip()
        if not new_name or new_name == old_name:
            return
        if new_name in self.model.options:
            messagebox.showwarning("DUPLICATE NAME", f"'{new_name}' already exists.")
            return
        self.model.options[self.model.options.index(old_name)] = new_name
        for crit in self.model.criteria:
            crit["scores"][new_name] = crit["scores"].pop(old_name, None)
        self.model.invalidate_cache()
        self._set_dirty(True)
        self.refresh_all()
        if self.selected_index is not None:
            self.on_row_select()

    def remove_option(self):
        if len(self.model.options) <= 2:
            messagebox.showerror(
                "CANNOT REMOVE CANDIDATE — MINIMUM 2 REQUIRED",
                MIN_CANDIDATES_MSG,
                parent=self,
            )
            return
        raw = simpledialog.askstring("REMOVE CANDIDATE", f"Current candidates: {', '.join(self.model.options)}\nEnter candidate name to remove:", parent=self)
        if not raw:
            return
        target = next((o for o in self.model.options if o.lower() == raw.strip().lower()), None)
        if not target:
            messagebox.showwarning("NOT FOUND", f"Candidate '{raw}' was not found.", parent=self)
            return
        self.model.options.remove(target)
        for crit in self.model.criteria:
            crit["scores"].pop(target, None)
        self.model.invalidate_cache()
        self._set_dirty(True)
        self.refresh_all()
        if self.selected_index is not None:
            self.on_row_select()
        if len(self.model.options) <= 2:
            self._check_minimum_candidates()

    # -----------------------------------------------------------------------
    # File I/O (JSON & Excel-Ready CSV)
    # -----------------------------------------------------------------------
    def _reset_model(self, data):
        if not self._confirm_discard_or_save():
            return
        self._active_dominant_cats = set()
        self.model = QFDModel(data)
        self.current_file = None
        self.selected_index = 0 if self.model.criteria else None
        self._set_dirty(False)
        self.refresh_all()
        if self.selected_index is not None:
            self.on_row_select()
        self._check_minimum_candidates()

    def new_matrix(self):
        self._reset_model({
            "title": "NEW DECISION MATRIX",
            "options": ["A", "B", "C"],
            "criteria": [{"category": "Primary", "name": "Cost", "requirement": "< $1,000", "weight": 9, "go_no_go": "Y", "scores": {"A": 0, "B": 0, "C": 0}, "ranking_notes": "1: High, 3: Med, 9: Low"}],
        })

    def load_sample(self):
        self._reset_model(DEFAULT_DATA)

    def open_json(self):
        if not self._confirm_discard_or_save():
            return
        path = filedialog.askopenfilename(title="OPEN QFD MATRIX", filetypes=[("QFD JSON Files", "*.json"), ("All Files", "*.*")])
        if not path:
            return
        try:
            self._active_dominant_cats = set()
            with open(path, "r", encoding="utf-8") as f:
                self.model.load_dict(json.load(f))
            self.current_file = path
            self.selected_index = 0 if self.model.criteria else None
            self._set_dirty(False)
            self.refresh_all()
            if self.selected_index is not None:
                self.on_row_select()
            self._check_minimum_candidates()
        except Exception as exc:
            messagebox.showerror("OPEN ERROR", f"Could not load file:\n{exc}")

    def save_json(self):
        self._update_title()
        if not self.current_file:
            return self.save_json_as()
        try:
            with open(self.current_file, "w", encoding="utf-8") as f:
                json.dump(self.model.to_dict(), f, indent=2)
            self._set_dirty(False)
            messagebox.showinfo("SAVED", f"Saved to {os.path.basename(self.current_file)}")
            return True
        except Exception as exc:
            messagebox.showerror("SAVE ERROR", f"Could not save file:\n{exc}")
            return False

    def save_json_as(self):
        self._update_title()
        path = filedialog.asksaveasfilename(title="SAVE QFD MATRIX", defaultextension=".qfd.json", filetypes=[("QFD JSON Files", "*.qfd.json *.json"), ("All Files", "*.*")])
        if not path:
            return False
        self.current_file = path
        return self.save_json()

    def export_csv(self):
        self._update_title()
        path = filedialog.asksaveasfilename(title="EXPORT TO EXCEL-COMPATIBLE CSV", defaultextension=".csv", filetypes=[("CSV Files", "*.csv"), ("All Files", "*.*")])
        if not path:
            return
        try:
            totals, _, failures = self.model.calculate_totals()
            moe = self._get_moe_safe(threshold_pct=10.0)
            with open(path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow([self.model.title])
                writer.writerow(["Category", "Criterion / Design", "Requirement", "Weighting", "Go/No Go", *self.model.options, "Ranking"])
                for crit in self.model.criteria:
                    writer.writerow([
                        crit["category"],
                        crit["name"],
                        crit["requirement"],
                        "" if crit["weight"] is None else crit["weight"],
                        crit["go_no_go"],
                        *["" if crit["scores"].get(o) is None else crit["scores"][o] for o in self.model.options],
                        crit["ranking_notes"],
                    ])
                writer.writerow(["***", "", "", "", ""])
                writer.writerow(["Score", "", "", "", "--->", *[f"{totals[o]:g}" for o in self.model.options], ""])
                decision_notes = [
                    "DISQUALIFIED" if failures[o]
                    else (f"CLOSE CALL (-{moe['spread_pct'][o]:.1f}%)" if (o in moe["contenders"] and len(moe["contenders"]) > 1)
                          else ("CLEAR LEADER" if (moe["ranked"] and o == moe["ranked"][0]) else f"-{moe['spread_pct'].get(o, 0.0):.1f}%"))
                    for o in self.model.options
                ]
                writer.writerow(["Go/No-Go Status", "", "", "", "--->", *["FAIL" if failures[o] else "PASS" for o in self.model.options], ""])
                writer.writerow(["Decision Confidence (10% Tol.)", "", "", "", "--->", *decision_notes, ""])
                writer.writerow([])
                writer.writerow(["Category Weight Balance", "Weight Points", "Max Score Points", "Share (%)", "Balance Status"])
                breakdown, total_w = self.model.calculate_category_weights()
                for b in breakdown:
                    writer.writerow([b["category"], f"{b['weight_points']:g}", f"{b['max_score_points']:g}", f"{b['percentage']:.1f}%", b.get("status", "balanced").upper()])
                writer.writerow(["Total", f"{total_w:g}", f"{total_w * 9:g}", "100.0%", ""])
            messagebox.showinfo("EXPORTED", f"CSV exported successfully to:\n{path}")
        except Exception as exc:
            messagebox.showerror("EXPORT ERROR", f"Could not export CSV:\n{exc}")


if __name__ == "__main__":
    app = QFDBuilderApp()
    app.mainloop()