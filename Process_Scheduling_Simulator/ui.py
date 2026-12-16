
from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from scheduler import (
    Process,
    ScheduleResult,
    compare_algorithms,
    run_algorithm,
)

COLORS = {
    "app": "#F3F6FB",
    "card": "#FFFFFF",
    "panel": "#F7F9FC",
    "border": "#E1E8F0",
    "ink": "#172B4D",
    "muted": "#64748B",
    "blue": "#356AE6",
    "blue_hover": "#2858C8",
    "teal": "#0F9D91",
    "green": "#16865B",
    "green_soft": "#E8F6EF",
    "red": "#C2414B",
    "red_soft": "#FFF0F0",
    "row_alt": "#F7F9FC",
    "white": "#FFFFFF",
}

FONT = "Segoe UI"
FORM_INLINE_MIN_WIDTH = 390    

ALGORITHM_HELP = {
    "FCFS": "First Come, First Served: processes run in arrival order. Once a process starts, it keeps the CPU until it finishes.",
    "SJN (Non-Preemptive)": "Shortest Job Next: among arrived processes, the one with the shortest CPU burst runs next and is not interrupted.",
    "Round Robin": "Round Robin: each ready process receives up to the selected time quantum. Unfinished processes return to the end of the ready queue.",
}


class GanttChart(tk.Frame):
    """CPU timeline. Every block shows its process; "start-end" sits underneath."""

    PROCESS_COLORS = (
        "#356AE6", "#0F9D91", "#7957D5", "#D97736",
        "#16865B", "#C14F79", "#56758F", "#A47B22",
    )
    IDLE_COLOR = "#AAB5C4"
    MIN_SCALE = 46.0  
    MAX_SCALE = 110.0

    def __init__(self, master: tk.Misc, on_hover=None) -> None:
        super().__init__(master, bg=COLORS["card"])
        self.on_hover = on_hover
        self.canvas = tk.Canvas(self, height=110, background="#FBFCFE", highlightthickness=0, borderwidth=0)
        self.scrollbar = ttk.Scrollbar(self, orient="horizontal", command=self.canvas.xview)
        self.canvas.configure(xscrollcommand=self.scrollbar.set)
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.scrollbar.grid(row=1, column=0, sticky="ew", pady=(4, 0))
        self.canvas.bind("<Configure>", self._schedule_redraw)
        self._result: ScheduleResult | None = None
        self._redraw_job: str | None = None

    def clear(self) -> None:
        self._result = None
        self._draw()

    def show_schedule(self, result: ScheduleResult) -> None:
        self._result = result
        self._draw()

    def _schedule_redraw(self, _event: tk.Event) -> None:
        if self._redraw_job is not None:
            self.after_cancel(self._redraw_job)
        self._redraw_job = self.after(30, self._draw)

    def _draw(self) -> None:
        self._redraw_job = None
        result = self._result
        canvas = self.canvas
        canvas.delete("all")
        if result is None or not result.timeline:
            canvas.configure(scrollregion=(0, 0, 1, 1))
            self.scrollbar.grid_remove()
            canvas.create_text(
                canvas.winfo_width() / 2, canvas.winfo_height() / 2, fill="#8A98AB", font=(FONT, 10),
                text="Run an algorithm to generate the CPU timeline", width=max(canvas.winfo_width() - 40, 100))
            return

        colors = {
            metric.pid: self.PROCESS_COLORS[i % len(self.PROCESS_COLORS)]
            for i, metric in enumerate(result.metrics)
        }

        width = max(canvas.winfo_width(), 320)
        height = max(canvas.winfo_height(), 90)
        total = max(result.total_time, 1)
        left, right = 36.0, 30.0
        scale = max(self.MIN_SCALE, min(self.MAX_SCALE, (width - left - right) / total))
        chart_width = left + total * scale + right
        canvas.configure(scrollregion=(0, 0, max(width, chart_width), height))
        if chart_width > width:
            self.scrollbar.grid()
        else:
            self.scrollbar.grid_remove()

        block_h = max(34.0, min(96.0, height * 0.42))
        y_top = max(6.0, (height - block_h - 36) / 2)
        y_bottom = y_top + block_h
        canvas.create_line(left, y_bottom + 2, left + total * scale, y_bottom + 2, fill="#D8E0EA")

        for index, segment in enumerate(result.timeline):
            x1 = left + segment.start * scale
            x2 = left + segment.end * scale
            fill = colors.get(segment.pid, self.IDLE_COLOR)
            name = segment.pid if segment.pid is not None else "IDLE"
            tag = f"seg{index}"
            canvas.create_rectangle(x1, y_top, x2, y_bottom, fill=fill, outline="#FBFCFE", width=2, tags=("seg", tag))
            if x2 - x1 >= 28:
                canvas.create_text(
                    (x1 + x2) / 2, (y_top + y_bottom) / 2, text=name, fill="#FFFFFF",
                    font=(FONT, 10, "bold"), tags=("seg", tag),
                )

            label = f"{segment.start}-{segment.end}"
            fits = (x2 - x1) >= len(label) * 6.6 + 8
            label_y = y_bottom + 16 + (0 if fits else 14 * (index % 2))
            canvas.create_line(x1, y_bottom + 3, x1, y_bottom + 9, fill="#8997AA")
            canvas.create_line(x2, y_bottom + 3, x2, y_bottom + 9, fill="#8997AA")
            canvas.create_text(
                (x1 + x2) / 2, label_y, text=label, anchor="n", fill="#334155", font=(FONT, 9, "bold"),
            )

            details = (
                f"{name}  ·  start {segment.start}  ·  end {segment.end}  ·  duration {segment.duration}"
            )
            canvas.tag_bind(tag, "<Enter>", lambda _e, t=tag, d=details: self._hover(t, d, True))
            canvas.tag_bind(tag, "<Leave>", lambda _e, t=tag: self._hover(t, "", False))

    def _hover(self, tag: str, details: str, entering: bool) -> None:
        for item in self.canvas.find_withtag(tag):
            if self.canvas.type(item) == "rectangle":
                self.canvas.itemconfigure(item, outline="#172B4D" if entering else "#FBFCFE")
        if self.on_hover is not None:
            self.on_hover(details)


def build_results_figure(
    result: ScheduleResult, comparison: dict[str, ScheduleResult] | None = None
) -> Figure:
    """Waiting-time and turnaround-time bar charts (per process, or per algorithm)."""

    text, grid = "#52637A", "#E8EDF4"
    figure = Figure(figsize=(8.0, 2.4), dpi=100, layout="constrained", facecolor=COLORS["card"])
    waiting_axis, turnaround_axis = figure.subplots(1, 2)

    if comparison:
        labels = [name.replace(" ", "\n") for name in comparison]
        waiting = [r.average_waiting_time for r in comparison.values()]
        turnaround = [r.average_turnaround_time for r in comparison.values()]
        x_label = "Scheduling algorithm"
    else:
        labels = [m.pid for m in result.metrics]
        waiting = [m.waiting_time for m in result.metrics]
        turnaround = [m.turnaround_time for m in result.metrics]
        x_label = "Process"

    positions = list(range(len(labels)))
    for axis, values, color, title in (
        (waiting_axis, waiting, COLORS["blue"], "Waiting Time"),
        (turnaround_axis, turnaround, COLORS["teal"], "Turnaround Time"),
    ):
        bars = axis.bar(positions, values, width=0.58, color=color, zorder=3, edgecolor="white", linewidth=1.2)
        axis.set_facecolor(COLORS["card"])
        axis.set_ylabel(title, fontsize=8, color=text)
        axis.set_xlabel(x_label, fontsize=8, color=text)
        axis.set_xticks(positions, labels, fontsize=8, color=text)
        axis.tick_params(axis="y", labelsize=8, colors=text, length=0)
        axis.grid(axis="y", linewidth=0.8, color=grid, zorder=0)
        axis.set_axisbelow(True)
        for side in ("top", "right", "left"):
            axis.spines[side].set_visible(False)
        axis.spines["bottom"].set_color(grid)
        axis.set_ylim(0, max(values, default=0) * 1.22 + 0.5)
        for bar, value in zip(bars, values):
            axis.annotate(
                f"{value:.2f}" if comparison else f"{value:g}",
                (bar.get_x() + bar.get_width() / 2, bar.get_height()),
                xytext=(0, 4), textcoords="offset points", ha="center", va="bottom",
                fontsize=8, color=text,
            )
    return figure


class SchedulerApp:
    """Desktop UI for entering processes and comparing CPU schedulers."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("CPU Scheduler Studio | Process Scheduling Simulator")
        self.root.geometry("1240x760")
        self.root.minsize(820, 660)
        self.root.configure(bg=COLORS["app"])

        self.processes: list[Process] = []
        self.editing_pid: str | None = None
        self.last_mode: str | None = None          # "single" or "all"
        self.figure_canvas: FigureCanvasTkAgg | None = None

        self._configure_style()
        self._build_layout()
        self._render_rows()
        self._set_status("Ready. Add processes or load the sample dataset.")

    def _configure_style(self) -> None:
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure("Primary.TButton", font=(FONT, 9, "bold"), padding=(12, 7),
                        background=COLORS["blue"], foreground=COLORS["white"], borderwidth=0)
        style.map("Primary.TButton", background=[("active", COLORS["blue_hover"]), ("disabled", "#AAB9D8")])
        style.configure("Secondary.TButton", font=(FONT, 9, "bold"), padding=(10, 6),
                        background="#EEF2F8", foreground=COLORS["ink"], borderwidth=0)
        style.map("Secondary.TButton", background=[("active", "#E0E8F3")])
        style.configure("TEntry", padding=(8, 5), fieldbackground="#FBFCFE", foreground=COLORS["ink"],
                        bordercolor=COLORS["border"], lightcolor=COLORS["border"], darkcolor=COLORS["border"],
                        font=(FONT, 10))
        style.configure("TCombobox", padding=(8, 6), fieldbackground="#FBFCFE", foreground=COLORS["ink"],
                        bordercolor=COLORS["border"], arrowcolor=COLORS["muted"])
        style.map("TCombobox", fieldbackground=[("readonly", "#FBFCFE")])
        style.configure("Treeview", background=COLORS["white"], fieldbackground=COLORS["white"],
                        foreground=COLORS["ink"], rowheight=27, borderwidth=0, font=(FONT, 9))
        style.configure("Treeview.Heading", background="#F0F4F9", foreground="#52637A",
                        font=(FONT, 9, "bold"), padding=(8, 8), borderwidth=0)
        style.map("Treeview", background=[("selected", "#DCE8FF")], foreground=[("selected", COLORS["ink"])])
        style.configure("TNotebook", background=COLORS["app"], borderwidth=0, tabmargins=(0, 0, 0, 0))
        style.configure("TNotebook.Tab", background="#E9EEF6", foreground=COLORS["muted"],
                        padding=(14, 9), font=(FONT, 9, "bold"))
        style.map("TNotebook.Tab", background=[("selected", COLORS["white"])],
                  foreground=[("selected", COLORS["blue"])])

    @staticmethod
    def _label(parent: tk.Widget, text: str = "", *, size: int = 9, bold: bool = False,
               fg: str = COLORS["ink"], bg: str = COLORS["card"], **options: object) -> tk.Label:
        return tk.Label(parent, text=text, bg=bg, fg=fg, font=(FONT, size, "bold" if bold else "normal"),
                        **options)

    @staticmethod
    def _card(parent: tk.Widget, **options: object) -> tk.Frame:
        return tk.Frame(parent, bg=COLORS["card"], highlightbackground=COLORS["border"],
                        highlightcolor=COLORS["border"], highlightthickness=1, bd=0, **options)

    def _build_layout(self) -> None:
        outer = tk.Frame(self.root, bg=COLORS["app"], padx=16, pady=10)
        outer.pack(fill="both", expand=True)

        header = tk.Frame(outer, bg=COLORS["app"])
        header.pack(fill="x")
        self._label(header, "CPU", size=10, bold=True, fg=COLORS["white"], bg=COLORS["blue"],
                    padx=9, pady=4).pack(side="left", padx=(0, 10))
        self._label(header, "Process Scheduling Simulator", size=17, bold=True, bg=COLORS["app"]).pack(side="left")
        self._label(header, "FCFS  ·  SJN  ·  ROUND ROBIN", size=8, bold=True, fg="#8A98AB",
                    bg=COLORS["app"]).pack(side="right")

        self.panes = tk.PanedWindow(outer, orient="horizontal", bg=COLORS["app"], bd=0, sashwidth=10,
                                    sashrelief="flat", sashcursor="sb_h_double_arrow", opaqueresize=True)
        self.panes.pack(fill="both", expand=True, pady=(10, 0))
        self.left = tk.Frame(self.panes, bg=COLORS["app"])
        self.right = tk.Frame(self.panes, bg=COLORS["app"])
        self.left.columnconfigure(0, weight=1)
        self.left.rowconfigure(0, weight=1)
        self.right.columnconfigure(0, weight=1)
        self.right.rowconfigure(0, weight=1)
        self._build_process_card(self.left)
        self._build_controls_card(self.left)
        self._build_results(self.right)
        self.panes.add(self.left, stretch="always", minsize=400)
        self.panes.add(self.right, stretch="always", minsize=380)
        self.sash_ratio = 0.44
        self.panes.bind("<Configure>", lambda e: self._place_sash(e.width))
        self.panes.bind("<ButtonRelease-1>", self._remember_sash)

        status = tk.Frame(outer, bg=COLORS["app"])
        status.pack(fill="x", pady=(8, 0))
        self.status_var = tk.StringVar()
        tk.Label(status, textvariable=self.status_var, bg=COLORS["app"], fg=COLORS["muted"],
                 font=(FONT, 8), anchor="w").pack(side="left")

    def _place_sash(self, width: int | None = None) -> None:
        """Keep the divider at the user's chosen proportion while the window is resized."""
        width = width or self.panes.winfo_width()
        if width < 800:
            return
        x = min(max(int(width * self.sash_ratio), 400), width - 380)
        try:
            self.panes.sash_place(0, x, 0)
        except tk.TclError:
            pass

    def _remember_sash(self, _event: tk.Event) -> None:
        width = self.panes.winfo_width()
        if width > 1:
            self.sash_ratio = self.panes.sash_coord(0)[0] / width

    def _build_process_card(self, parent: tk.Frame) -> None:
        card = self._card(parent)
        card.grid(row=0, column=0, sticky="nsew", pady=(0, 10))
        card.columnconfigure(0, weight=1)
        card.rowconfigure(2, weight=1)

        box = tk.Frame(card, bg=COLORS["panel"], highlightbackground=COLORS["border"],
                       highlightcolor=COLORS["border"], highlightthickness=1, padx=14, pady=12)
        box.grid(row=0, column=0, sticky="ew", padx=12, pady=(12, 10))
        box.columnconfigure(0, weight=1)
        self._label(box, "Add New Process", size=11, bold=True, bg=COLORS["panel"]).grid(
            row=0, column=0, sticky="w", pady=(0, 8))

        self.form = tk.Frame(box, bg=COLORS["panel"])
        self.form.grid(row=1, column=0, sticky="ew")
        entries: list[ttk.Entry] = []
        for column, (caption, default) in enumerate((("Process ID", "P1"), ("Arrival Time", "0"), ("Burst Time", "1"))):
            self.form.columnconfigure(column, weight=1, uniform="field")
            self._label(self.form, caption, bold=True, fg=COLORS["muted"], bg=COLORS["panel"]).grid(
                row=0, column=column, sticky="w", padx=(0 if column == 0 else 8, 0), pady=(0, 4))
            entry = ttk.Entry(self.form)
            entry.insert(0, default)
            entry.grid(row=1, column=column, sticky="ew", padx=(0 if column == 0 else 8, 0))
            entry.bind("<Return>", lambda _e: self.add_process())
            entries.append(entry)
        self.pid_entry, self.arrival_entry, self.burst_entry = entries
        self.add_button = ttk.Button(self.form, text="+  Add Process", style="Primary.TButton",
                                     command=self.add_process)
        self.form.columnconfigure(3, weight=0)
        self.form_narrow: bool | None = None
        self.form.bind("<Configure>", self._reflow_form)

        heading = tk.Frame(card, bg=COLORS["card"])
        heading.grid(row=1, column=0, sticky="new", padx=12)
        heading.columnconfigure(0, weight=1)
        self.count_var = tk.StringVar()
        tk.Label(heading, textvariable=self.count_var, bg=COLORS["card"], fg=COLORS["ink"],
                 font=(FONT, 10, "bold")).grid(row=0, column=0, sticky="w", padx=(0, 8))
        ttk.Button(heading, text="Clear all", style="Secondary.TButton", command=self.clear_all).grid(
            row=0, column=2, padx=(6, 0))
        ttk.Button(heading, text="Load sample", style="Secondary.TButton", command=self.load_example).grid(
            row=0, column=1)

        table = tk.Frame(card, bg=COLORS["card"], highlightbackground=COLORS["border"],
                         highlightcolor=COLORS["border"], highlightthickness=1)
        table.grid(row=2, column=0, sticky="nsew", padx=12, pady=(8, 12))
        table.columnconfigure(0, weight=1)
        table.rowconfigure(1, weight=1)

        head = tk.Frame(table, bg="#F0F4F9")
        head.grid(row=0, column=0, sticky="ew")
        self._configure_row_columns(head)
        for column, caption in enumerate(("Process ID", "Arrival Time", "Burst Time", "Actions")):
            self._label(head, caption, bold=True, fg="#52637A", bg="#F0F4F9", anchor="w").grid(
                row=0, column=column, sticky="ew", padx=(10, 0), pady=8)

        self.rows_canvas = tk.Canvas(table, bg=COLORS["card"], highlightthickness=0, bd=0, height=110)
        self.rows_canvas.grid(row=1, column=0, sticky="nsew")
        self.rows_scroll = ttk.Scrollbar(table, orient="vertical", command=self.rows_canvas.yview)
        self.rows_scroll.grid(row=1, column=1, sticky="ns")
        self.rows_canvas.configure(yscrollcommand=self.rows_scroll.set)
        self.rows_frame = tk.Frame(self.rows_canvas, bg=COLORS["card"])
        self.rows_window = self.rows_canvas.create_window((0, 0), window=self.rows_frame, anchor="nw")
        self.rows_frame.columnconfigure(0, weight=1)
        self.rows_frame.bind("<Configure>", lambda _e: self._sync_rows_scroll())
        self.rows_canvas.bind("<Configure>", lambda e: (
            self.rows_canvas.itemconfigure(self.rows_window, width=e.width), self._sync_rows_scroll()))
        for widget in (self.rows_canvas, self.rows_frame):
            widget.bind("<Enter>", self._bind_wheel)
            widget.bind("<Leave>", self._unbind_wheel)

    @staticmethod
    def _configure_row_columns(frame: tk.Frame) -> None:
        for column in range(3):
            frame.columnconfigure(column, weight=1, uniform="col")
        frame.columnconfigure(3, weight=0, minsize=96)

    def _reflow_form(self, event: tk.Event) -> None:
        narrow = event.width < FORM_INLINE_MIN_WIDTH
        if narrow == self.form_narrow:
            return
        self.form_narrow = narrow
        if narrow:
            self.add_button.grid(row=2, column=0, columnspan=3, sticky="ew", pady=(10, 0), padx=0)
        else:
            self.add_button.grid(row=1, column=3, sticky="ew", padx=(10, 0), pady=0)

    def _sync_rows_scroll(self) -> None:
        self.rows_canvas.configure(scrollregion=self.rows_canvas.bbox("all"))
        needed = self.rows_frame.winfo_reqheight() > self.rows_canvas.winfo_height()
        if needed:
            self.rows_scroll.grid()
        else:
            self.rows_scroll.grid_remove()
            self.rows_canvas.yview_moveto(0)

    def _bind_wheel(self, _event: tk.Event) -> None:
        self.root.bind_all("<MouseWheel>", self._on_wheel)
        self.root.bind_all("<Button-4>", self._on_wheel)
        self.root.bind_all("<Button-5>", self._on_wheel)

    def _unbind_wheel(self, _event: tk.Event) -> None:
        for sequence in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.root.unbind_all(sequence)

    def _on_wheel(self, event: tk.Event) -> None:
        if self.rows_frame.winfo_reqheight() <= self.rows_canvas.winfo_height():
            return
        if getattr(event, "num", None) == 4:
            step = -1
        elif getattr(event, "num", None) == 5:
            step = 1
        else:
            step = -1 if event.delta > 0 else 1
        self.rows_canvas.yview_scroll(step, "units")

    def _icon_button(self, parent: tk.Widget, text: str, fg: str, hover_bg: str, command, bg: str) -> tk.Label:
        button = tk.Label(parent, text=text, fg=fg, bg=bg, font=(FONT, 10, "bold"), width=3, cursor="hand2",
                          highlightbackground=COLORS["border"], highlightthickness=1)
        button.bind("<Button-1>", lambda _e: command())
        button.bind("<Enter>", lambda _e: button.configure(bg=hover_bg))
        button.bind("<Leave>", lambda _e: button.configure(bg=bg))
        return button

    def _render_rows(self) -> None:
        for child in self.rows_frame.winfo_children():
            child.destroy()
        count = len(self.processes)
        self.count_var.set(f"Current Processes ({count})")

        if not self.processes:
            self._label(self.rows_frame, "No processes yet. Add one above or load the sample dataset.",
                        fg=COLORS["muted"], pady=22).grid(row=0, column=0, sticky="ew")
        for index, process in enumerate(self.processes):
            bg = COLORS["row_alt"] if index % 2 else COLORS["white"]
            row = tk.Frame(self.rows_frame, bg=bg)
            row.grid(row=index, column=0, sticky="ew")
            self._configure_row_columns(row)
            if process.pid == self.editing_pid:
                self._build_edit_row(row, process, bg)
                continue
            for column, value in enumerate((process.pid, process.arrival_time, process.burst_time)):
                self._label(row, str(value), bold=column == 0, bg=bg, anchor="w").grid(
                    row=0, column=column, sticky="ew", padx=(10, 0), pady=7)
            actions = tk.Frame(row, bg=bg)
            actions.grid(row=0, column=3, padx=(10, 6))
            self._icon_button(actions, "✎", COLORS["ink"], "#E6EDFA", lambda p=process: self._start_edit(p.pid),
                              bg).pack(side="left", padx=(0, 4))
            self._icon_button(actions, "✕", COLORS["red"], COLORS["red_soft"], lambda p=process: self._delete(p.pid),
                              bg).pack(side="left")
        self.root.after_idle(self._sync_rows_scroll)

    def _build_edit_row(self, row: tk.Frame, process: Process, bg: str) -> None:
        variables = [tk.StringVar(value=str(v)) for v in (process.pid, process.arrival_time, process.burst_time)]
        entries = []
        for column, variable in enumerate(variables):
            entry = ttk.Entry(row, textvariable=variable, width=6)
            entry.grid(row=0, column=column, sticky="ew", padx=(10 if column == 0 else 6, 0), pady=4)
            entry.bind("<Return>", lambda _e: self._commit_edit(process.pid, variables))
            entry.bind("<Escape>", lambda _e: self._cancel_edit())
            entries.append(entry)
        actions = tk.Frame(row, bg=bg)
        actions.grid(row=0, column=3, padx=(10, 6))
        self._icon_button(actions, "✓", COLORS["green"], COLORS["green_soft"],
                          lambda: self._commit_edit(process.pid, variables), bg).pack(side="left", padx=(0, 4))
        self._icon_button(actions, "✕", COLORS["muted"], "#EEF2F8", self._cancel_edit, bg).pack(side="left")
        entries[0].focus_set()
        entries[0].select_range(0, "end")

    def _start_edit(self, pid: str) -> None:
        self.editing_pid = pid
        self._render_rows()

    def _cancel_edit(self) -> None:
        self.editing_pid = None
        self._render_rows()

    def _commit_edit(self, old_pid: str, variables: list[tk.StringVar]) -> None:
        try:
            updated = self._parse_process(*(v.get() for v in variables), ignore_pid=old_pid)
        except ValueError as error:
            messagebox.showerror("Invalid process", str(error), parent=self.root)
            return
        self.processes = [updated if p.pid == old_pid else p for p in self.processes]
        self.editing_pid = None
        self._set_status(f"Updated {updated.pid}.")
        self._on_data_changed()

    def _delete(self, pid: str) -> None:
        self.processes = [p for p in self.processes if p.pid != pid]
        if self.editing_pid == pid:
            self.editing_pid = None
        self._set_status(f"Deleted {pid}.")
        self._on_data_changed()

    def _build_controls_card(self, parent: tk.Frame) -> None:
        card = self._card(parent)
        card.grid(row=1, column=0, sticky="ew")
        body = tk.Frame(card, bg=COLORS["card"], padx=14, pady=12)
        body.pack(fill="x")
        body.columnconfigure(0, weight=3)
        body.columnconfigure(1, weight=1)

        self._label(body, "SCHEDULING ALGORITHM", bold=True, fg=COLORS["muted"]).grid(row=0, column=0, sticky="w")
        self.quantum_caption = self._label(body, "TIME QUANTUM", bold=True, fg=COLORS["muted"])
        self.algorithm_var = tk.StringVar(value="FCFS")
        self.algorithm_combo = ttk.Combobox(body, textvariable=self.algorithm_var, values=tuple(ALGORITHM_HELP),
                                            state="readonly")
        self.algorithm_combo.bind("<<ComboboxSelected>>", self._on_algorithm_changed)
        self.quantum_entry = ttk.Entry(body, width=6)
        self.quantum_entry.insert(0, "2")
        self.quantum_entry.bind("<Return>", lambda _e: self._rerun_last())
        self.quantum_entry.bind("<FocusOut>", lambda _e: self._rerun_last())
        self.last_quantum = 2

        self.help_label = self._label(body, "", fg=COLORS["muted"], justify="left", anchor="w")
        self.help_label.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(10, 12))
        body.bind("<Configure>", lambda e: self.help_label.configure(wraplength=max(e.width - 34, 120)))

        buttons = tk.Frame(body, bg=COLORS["card"])
        buttons.grid(row=3, column=0, columnspan=2, sticky="ew")
        buttons.columnconfigure((0, 1), weight=1, uniform="run")
        ttk.Button(buttons, text="▶  Run selected", style="Primary.TButton", command=self.run_selected).grid(
            row=0, column=0, sticky="ew", padx=(0, 5))
        ttk.Button(buttons, text="Run all", style="Secondary.TButton", command=self.run_all).grid(
            row=0, column=1, sticky="ew", padx=(5, 0))
        self._update_quantum_visibility()

    def _update_quantum_visibility(self) -> None:
        """The Time Quantum field only exists for Round Robin."""
        algorithm = self.algorithm_var.get()
        self.help_label.configure(text=ALGORITHM_HELP.get(algorithm, ""))
        if algorithm == "Round Robin":
            self.algorithm_combo.grid(row=1, column=0, columnspan=1, sticky="ew", pady=(4, 0))
            self.quantum_caption.grid(row=0, column=1, sticky="w", padx=(10, 0))
            self.quantum_entry.grid(row=1, column=1, sticky="ew", padx=(10, 0), pady=(4, 0))
        else:
            self._sync_quantum()
            self.quantum_caption.grid_remove()
            self.quantum_entry.grid_remove()
            self.algorithm_combo.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(4, 0))

    def _sync_quantum(self) -> None:
        """Remember a valid quantum; put the last valid one back if the field holds garbage."""
        try:
            value = int(self.quantum_entry.get().strip())
        except ValueError:
            value = 0
        if value > 0:
            self.last_quantum = value
        else:
            self.quantum_entry.delete(0, "end")
            self.quantum_entry.insert(0, str(self.last_quantum))

    def _tab_heading(self, parent: tk.Widget, text: str | tk.StringVar) -> tk.Label:
        options = {"textvariable": text} if isinstance(text, tk.StringVar) else {"text": text}
        return tk.Label(parent, bg=COLORS["card"], fg=COLORS["ink"], font=(FONT, 11, "bold"), anchor="w", **options)

    def _build_results(self, parent: tk.Frame) -> None:
        self.notebook = ttk.Notebook(parent)
        self.notebook.grid(row=0, column=0, sticky="nsew")
        gantt_tab, metrics_tab, comparison_tab = (
            tk.Frame(self.notebook, bg=COLORS["card"], padx=16, pady=14) for _ in range(3)
        )
        self.notebook.add(gantt_tab, text="Gantt chart")
        self.notebook.add(metrics_tab, text="Process metrics")
        self.notebook.add(comparison_tab, text="Comparison")
        for tab in (gantt_tab, metrics_tab, comparison_tab):
            tab.columnconfigure(0, weight=1)

        gantt_tab.rowconfigure(1, weight=1)
        self._tab_heading(gantt_tab, "Execution timeline").grid(row=0, column=0, sticky="w", pady=(0, 10))
        self.gantt_area = tk.Frame(gantt_tab, bg=COLORS["card"])
        self.gantt_area.grid(row=1, column=0, sticky="nsew")
        self.gantt_area.columnconfigure(0, weight=1)
        self.gantt_panels: list[tuple[tk.Frame, tk.Label, tk.Label, GanttChart]] = []
        for _ in range(3):
            panel = tk.Frame(self.gantt_area, bg=COLORS["card"])
            panel.columnconfigure(0, weight=1)
            panel.rowconfigure(1, weight=1)
            name = self._label(panel, "", size=10, bold=True)
            name.grid(row=0, column=0, sticky="w", pady=(0, 4))
            info = self._label(panel, "", fg=COLORS["muted"])
            info.grid(row=0, column=0, sticky="e", pady=(0, 4))
            chart = GanttChart(panel, on_hover=self._on_gantt_hover)
            chart.grid(row=1, column=0, sticky="nsew")
            self.gantt_panels.append((panel, name, info, chart))
        self._layout_gantt_panels(1)
        self.hover_var = tk.StringVar()
        self.hover_label = tk.Label(gantt_tab, textvariable=self.hover_var, bg=COLORS["card"], fg=COLORS["muted"],
                                    font=(FONT, 9), anchor="w", justify="left")
        self.hover_label.grid(row=2, column=0, sticky="ew", pady=(10, 0))
        gantt_tab.bind("<Configure>", lambda e: self.hover_label.configure(wraplength=max(e.width - 34, 150)))
        self._on_gantt_hover("")

        metrics_tab.rowconfigure(1, weight=1)
        self._tab_heading(metrics_tab, "Per-process performance").grid(row=0, column=0, sticky="w", pady=(0, 10))
        wrap = tk.Frame(metrics_tab, bg=COLORS["card"], highlightbackground=COLORS["border"],
                        highlightcolor=COLORS["border"], highlightthickness=1)
        wrap.grid(row=1, column=0, sticky="nsew")
        wrap.rowconfigure(0, weight=1)
        wrap.columnconfigure(0, weight=1)
        columns = (("pid", "PROCESS", 200), ("arrival", "ARRIVAL", 80), ("burst", "BURST", 80),
                   ("completion", "COMPLETION", 105), ("turnaround", "TURNAROUND", 110), ("waiting", "WAITING", 90))
        self.result_tree = ttk.Treeview(wrap, columns=[c[0] for c in columns], show="headings", height=6)
        for key, title, width in columns:
            self.result_tree.heading(key, text=title)
            self.result_tree.column(key, width=width, minwidth=150 if key == "pid" else 60, anchor="center")
        self.result_tree.tag_configure("odd", background=COLORS["row_alt"])
        self.result_tree.tag_configure("group", background="#E9EEF6", foreground=COLORS["blue"], font=(FONT, 9, "bold"))
        self.result_tree.tag_configure("avg", background=COLORS["green_soft"], foreground=COLORS["green"],
                                       font=(FONT, 9, "bold"))
        self.result_tree.grid(row=0, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(wrap, orient="vertical", command=self.result_tree.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self.result_tree.configure(yscrollcommand=scroll.set)

        self.summary_frame = tk.Frame(metrics_tab, bg=COLORS["card"])
        self.summary_frame.columnconfigure(0, weight=1)
        self._tab_heading(self.summary_frame, "Algorithm summary").grid(row=0, column=0, sticky="w", pady=(0, 10))
        summary_wrap = tk.Frame(self.summary_frame, bg=COLORS["card"], highlightbackground=COLORS["border"],
                                highlightcolor=COLORS["border"], highlightthickness=1)
        summary_wrap.grid(row=1, column=0, sticky="ew")
        summary_wrap.columnconfigure(0, weight=1)
        self.comparison_tree = ttk.Treeview(
            summary_wrap, columns=("algorithm", "avg_waiting", "avg_turnaround"), show="headings", height=3)
        for key, title, width in (("algorithm", "ALGORITHM", 160), ("avg_waiting", "AVG WAITING", 110),
                                  ("avg_turnaround", "AVG TURNAROUND", 130)):
            self.comparison_tree.heading(key, text=title)
            self.comparison_tree.column(key, width=width, minwidth=80, anchor="center", stretch=True)
        self.comparison_tree.tag_configure("best", background=COLORS["green_soft"], foreground=COLORS["green"])
        self.comparison_tree.grid(row=0, column=0, sticky="ew")

        comparison_tab.rowconfigure(1, weight=1)
        self.chart_title_var = tk.StringVar(value="Algorithm comparison")
        self._tab_heading(comparison_tab, self.chart_title_var).grid(row=0, column=0, sticky="w", pady=(0, 10))
        self.graph_container = tk.Frame(comparison_tab, bg=COLORS["card"])
        self.graph_container.grid(row=1, column=0, sticky="nsew")
        self.chart_placeholder = tk.Label(
            self.graph_container, text="Run an algorithm to display its charts, or Run all to compare the three algorithms.",
            bg=COLORS["card"], fg=COLORS["muted"], font=(FONT, 10), wraplength=360)
        self.chart_placeholder.pack(expand=True)
        self.verdict_label = tk.Label(comparison_tab, bg=COLORS["card"], fg=COLORS["muted"], font=(FONT, 10),
                                      anchor="w", justify="left", padx=12, pady=9)
        self.verdict_label.grid(row=2, column=0, sticky="ew", pady=(10, 0))
        comparison_tab.bind("<Configure>", lambda e: self.verdict_label.configure(wraplength=max(e.width - 60, 150)))
        self._set_verdict(None)

    def _layout_gantt_panels(self, count: int) -> None:
        for index, (panel, *_rest) in enumerate(self.gantt_panels):
            panel.grid_forget()
            self.gantt_area.rowconfigure(index, weight=0, uniform="")
        for index in range(count):
            self.gantt_panels[index][0].grid(row=index, column=0, sticky="nsew", pady=(0 if index == 0 else 12, 0))
            self.gantt_area.rowconfigure(index, weight=1, uniform="gantt")

    def _on_gantt_hover(self, details: str) -> None:
        self.hover_var.set(details or "Each block is one CPU interval, with its start-end time underneath. "
                                      "Gray blocks are CPU idle time. Hover a block for details.")

    def _set_verdict(self, results: dict[str, ScheduleResult] | None) -> None:
        if not results:
            self.verdict_label.configure(
                bg=COLORS["panel"], fg=COLORS["muted"], font=(FONT, 10),
                text="Press Run all to see which algorithm has the lowest average waiting and turnaround time.")
            return

        def best(attribute: str) -> str:
            values = {name: round(getattr(r, attribute), 9) for name, r in results.items()}
            lowest = min(values.values())
            names = ", ".join(name for name, value in values.items() if value == lowest)
            return f"{names} ({lowest:.2f})"

        self.verdict_label.configure(
            bg=COLORS["green_soft"], fg=COLORS["green"], font=(FONT, 10, "bold"),
            text=f"Lowest avg waiting time: {best('average_waiting_time')}     ·     "
                 f"Lowest avg turnaround time: {best('average_turnaround_time')}")

    def _set_status(self, message: str) -> None:
        self.status_var.set(message)

    def _suggest_pid(self) -> str:
        used = {p.pid.casefold() for p in self.processes}
        number = len(self.processes) + 1
        while f"p{number}" in used:
            number += 1
        return f"P{number}"

    def _parse_process(self, pid: str, arrival: str, burst: str, ignore_pid: str | None = None) -> Process:
        try:
            process = Process(pid.strip(), int(arrival.strip()), int(burst.strip()))
        except ValueError as error:
            text = str(error)
            if text.startswith("invalid literal"):
                text = "Arrival Time and Burst Time must be whole numbers."
            raise ValueError(text) from None
        for existing in self.processes:
            if existing.pid != ignore_pid and existing.pid.casefold() == process.pid.casefold():
                raise ValueError(f"Process ID '{process.pid}' already exists.")
        return process

    def add_process(self) -> None:
        try:
            process = self._parse_process(self.pid_entry.get(), self.arrival_entry.get(), self.burst_entry.get())
        except ValueError as error:
            messagebox.showerror("Invalid process", str(error), parent=self.root)
            return
        self.processes.append(process)
        self._reset_form()
        self._set_status(f"Added {process.pid}. {len(self.processes)} process(es) are ready.")
        self._on_data_changed()
        self.rows_canvas.update_idletasks()
        self.rows_canvas.yview_moveto(1.0)
        self.burst_entry.focus_set()
        self.burst_entry.select_range(0, "end")

    def _reset_form(self) -> None:
        for entry, value in ((self.pid_entry, self._suggest_pid()), (self.arrival_entry, "0"), (self.burst_entry, "1")):
            entry.delete(0, "end")
            entry.insert(0, value)

    def clear_all(self) -> None:
        if not self.processes:
            return
        self.processes.clear()
        self.editing_pid = None
        self._reset_form()
        self._set_status("All processes cleared.")
        self._on_data_changed()

    def load_example(self) -> None:
        self.processes = [Process("P1", 0, 5), Process("P2", 1, 3), Process("P3", 2, 1), Process("P4", 3, 2)]
        self.editing_pid = None
        self.quantum_entry.delete(0, "end")
        self.quantum_entry.insert(0, "2")
        self.last_quantum = 2
        self._reset_form()
        self._set_status("Sample dataset loaded: 4 processes, Round Robin quantum = 2.")
        self._on_data_changed()

    def _on_data_changed(self) -> None:
        """Redraw the table and refresh any visible result so the UI always matches the data."""
        self._render_rows()
        if not self.processes:
            self._clear_results()
        else:
            self._rerun_last()

    def _read_quantum(self) -> int:
        """Quantum for Round Robin. While the field is hidden the last valid value is used."""
        try:
            quantum = int(self.quantum_entry.get().strip())
        except ValueError:
            quantum = 0
        if quantum <= 0:
            if self.algorithm_var.get() == "Round Robin":
                raise ValueError("Time Quantum must be a positive integer.")
            return self.last_quantum
        self.last_quantum = quantum
        return quantum

    def _on_algorithm_changed(self, _event: object = None) -> None:
        self._update_quantum_visibility()
        self._rerun_last()

    def _rerun_last(self) -> None:
        if self.last_mode == "single":
            self.run_selected(quiet=True)
        elif self.last_mode == "all":
            self.run_all(quiet=True)

    def _fail(self, title: str, error: Exception, quiet: bool) -> None:
        if quiet:
            self._set_status(str(error))
        else:
            messagebox.showerror(title, str(error), parent=self.root)

    def run_selected(self, quiet: bool = False) -> None:
        try:
            if not self.processes:
                raise ValueError("Add at least one process before running a scheduler.")
            algorithm = self.algorithm_var.get()
            quantum = self._read_quantum() if algorithm == "Round Robin" else None
            result = run_algorithm(algorithm, list(self.processes), quantum)
        except (ValueError, TypeError) as error:
            self._fail("Cannot run scheduler", error, quiet)
            return
        self.last_mode = "single"
        self._display([result], None)
        if not quiet:
            self.notebook.select(0)
            self._set_status(f"{result.algorithm} completed for {len(result.metrics)} process(es).")

    def run_all(self, quiet: bool = False) -> None:
        try:
            if not self.processes:
                raise ValueError("Add at least one process before running a scheduler.")
            results = compare_algorithms(list(self.processes), self._read_quantum())
        except (ValueError, TypeError) as error:
            self._fail("Cannot run the algorithms", error, quiet)
            return
        self.last_mode = "all"
        self._display(list(results.values()), results)
        if not quiet:
            self.notebook.select(0)
            best = min(results.items(), key=lambda pair: pair[1].average_waiting_time)
            self._set_status(
                f"All algorithms completed. Lowest average waiting time: {best[0]} ({best[1].average_waiting_time:.2f})."
            )

    def _display(self, results: list[ScheduleResult], comparison: dict[str, ScheduleResult] | None) -> None:
        """Show one result (Run selected) or three (Run all) in every tab."""
        self._show_gantts(results)
        self._show_metrics(results, comparison)
        self._draw_graph(results[0], comparison)
        self.chart_title_var.set(
            "Algorithm comparison · average per algorithm" if comparison
            else f"{results[0].algorithm} · waiting and turnaround time per process")
        self._set_verdict(comparison)

    @staticmethod
    def _title(result: ScheduleResult) -> str:
        return f"{result.algorithm}  ·  Quantum {result.quantum}" if result.quantum is not None else result.algorithm

    def _show_gantts(self, results: list[ScheduleResult]) -> None:
        self._layout_gantt_panels(len(results))
        for (_panel, name, info, chart), result in zip(self.gantt_panels, results):
            name.configure(text=self._title(result))
            info.configure(text=f"Total time: {result.total_time}")
            chart.show_schedule(result)

    def _show_metrics(self, results: list[ScheduleResult], comparison: dict[str, ScheduleResult] | None) -> None:
        tree = self.result_tree
        tree.delete(*tree.get_children())
        for result in results:
            if comparison:
                tree.insert("", "end", tags=("group",), values=(self._title(result), "", "", "", "", ""))
            for index, m in enumerate(result.metrics):
                tree.insert("", "end", tags=("odd",) if index % 2 else (), values=(
                    m.pid, m.arrival_time, m.burst_time, m.completion_time, m.turnaround_time, m.waiting_time))
            tree.insert("", "end", tags=("avg",), values=(
                "Average", "", "", "", f"{result.average_turnaround_time:.2f}", f"{result.average_waiting_time:.2f}"))

        self.comparison_tree.delete(*self.comparison_tree.get_children())
        if not comparison:
            self.summary_frame.grid_remove()
            return
        best = min(round(r.average_waiting_time, 9) for r in comparison.values())
        for name, result in comparison.items():
            self.comparison_tree.insert(
                "", "end", tags=("best",) if round(result.average_waiting_time, 9) == best else (),
                values=(name, f"{result.average_waiting_time:.2f}", f"{result.average_turnaround_time:.2f}"))
        self.summary_frame.grid(row=2, column=0, sticky="ew", pady=(16, 0))

    def _draw_graph(self, result: ScheduleResult, comparison: dict[str, ScheduleResult] | None) -> None:
        if self.figure_canvas is not None:
            self.figure_canvas.get_tk_widget().destroy()
        self.chart_placeholder.pack_forget()
        # The Tk canvas resizes its figure automatically, so the charts follow the pane size.
        self.figure_canvas = FigureCanvasTkAgg(build_results_figure(result, comparison), master=self.graph_container)
        self.figure_canvas.get_tk_widget().pack(fill="both", expand=True)
        self.figure_canvas.draw_idle()

    def _clear_results(self) -> None:
        self.last_mode = None
        self.result_tree.delete(*self.result_tree.get_children())
        self.comparison_tree.delete(*self.comparison_tree.get_children())
        self.summary_frame.grid_remove()
        self._layout_gantt_panels(1)
        for _panel, name, info, chart in self.gantt_panels:
            name.configure(text="")
            info.configure(text="")
            chart.clear()
        if self.figure_canvas is not None:
            self.figure_canvas.get_tk_widget().destroy()
            self.figure_canvas = None
        self.chart_title_var.set("Algorithm comparison")
        self.chart_placeholder.pack(expand=True)
        self._set_verdict(None)


def launch_app() -> None:
    root = tk.Tk()
    SchedulerApp(root)
    root.mainloop()
