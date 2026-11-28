import json
import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from . import __version__, catalog, config, csdk, package, payload, steam
from .errors import Refusal

BG = "#0d1210"
PANEL = "#141b17"
LINE = "#26332b"
INK = "#e9e4d6"
MUTED = "#93a095"
LIME = "#c8f05a"
AMBER = "#e3a34c"
RED = "#e06c5f"


class App:
    def __init__(self, root, cfg_path=None):
        self.root = root
        self.cfg_path = cfg_path
        self.queue = queue.Queue()
        self.busy = False
        self.status = {}
        self.status_labels = {}
        self.root.title("Deadlock Classic")
        self.root.geometry("1020x760")
        self.root.minsize(880, 640)
        self.root.configure(bg=BG)
        self.vars = {
            "payload": tk.StringVar(),
            "catalog": tk.StringVar(),
            "csdk": tk.StringVar(),
            "strip": tk.StringVar(),
            "game": tk.StringVar(),
        }
        self._style()
        self._build()
        self._load()
        self.root.after(120, self._poll)
        self.detect()

    def _style(self):
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure(".", background=BG, foreground=INK, fieldbackground=PANEL, bordercolor=LINE)
        style.configure("TFrame", background=BG)
        style.configure("TLabel", background=BG, foreground=INK, font=("Segoe UI", 10))
        style.configure("Muted.TLabel", foreground=MUTED, font=("Consolas", 9))
        style.configure("Title.TLabel", font=("Georgia", 26, "bold"), foreground=INK)
        style.configure("Sub.TLabel", font=("Consolas", 10), foreground=MUTED)
        style.configure("TButton", background=PANEL, foreground=INK, bordercolor=LINE, padding=(12, 8))
        style.map("TButton", background=[("active", "#1d2a22")], foreground=[("disabled", "#5d675f")])
        style.configure("Accent.TButton", background=LIME, foreground="#0d1210", font=("Segoe UI", 10, "bold"))
        style.map("Accent.TButton", background=[("active", "#d7ff77")])
        style.configure("TEntry", fieldbackground=PANEL, foreground=INK, insertcolor=INK, padding=7)
        style.configure("TLabelframe", background=BG, bordercolor=LINE)
        style.configure("TLabelframe.Label", background=BG, foreground=LIME, font=("Consolas", 9))

    def _build(self):
        head = ttk.Frame(self.root, padding=(26, 22, 26, 10))
        head.pack(fill="x")
        ttk.Label(head, text="Deadlock Classic", style="Title.TLabel").pack(anchor="w")
        ttk.Label(head, text="May 2024 sandbox for the CSDK13 thin client", style="Sub.TLabel").pack(anchor="w", pady=(4, 0))

        state = ttk.LabelFrame(self.root, text="STATE", padding=(18, 12))
        state.pack(fill="x", padx=26, pady=(8, 10))
        rows = (
            ("steam", "Steam"),
            ("game", "Deadlock"),
            ("csdk", "CSDK13"),
            ("payload", "Payload"),
            ("catalog", "Catalog"),
            ("client", "Client"),
        )
        for index, (key, label) in enumerate(rows):
            ttk.Label(state, text=label, width=10, style="Muted.TLabel").grid(row=index // 3, column=(index % 3) * 2, sticky="w", padx=(0, 8), pady=3)
            value = tk.StringVar(value="not checked")
            self.status[key] = value
            widget = tk.Label(state, textvariable=value, bg=BG, fg=MUTED, font=("Consolas", 9), anchor="w")
            widget.grid(row=index // 3, column=(index % 3) * 2 + 1, sticky="w", padx=(0, 28), pady=3)
            self.status_labels[key] = widget

        form = ttk.LabelFrame(self.root, text="INPUTS", padding=(18, 12))
        form.pack(fill="x", padx=26, pady=6)
        self._field(form, 0, "Payload folder", "payload", True)
        self._field(form, 1, "Catalog file", "catalog", False)
        self._field(form, 2, "CSDK13 root", "csdk", True)
        self._field(form, 3, "Stripped client root", "strip", True)
        for column in (1, 3):
            form.columnconfigure(column, weight=1)

        actions = ttk.Frame(self.root, padding=(26, 4))
        actions.pack(fill="x")
        buttons = (
            ("Detect Steam", self.detect, "TButton"),
            ("Steam install page", self.open_steam, "TButton"),
            ("Check inputs", self.check_inputs, "TButton"),
            ("Stage addon", self.stage, "TButton"),
            ("Compile addon", self.compile, "Accent.TButton"),
            ("Install client", self.install, "TButton"),
            ("Package tool", self.package, "TButton"),
            ("Save paths", self.save, "TButton"),
        )
        for index, (label, command, style) in enumerate(buttons):
            ttk.Button(actions, text=label, command=command, style=style).grid(row=index // 4, column=index % 4, sticky="ew", padx=(0, 8), pady=4)
        for column in range(4):
            actions.columnconfigure(column, weight=1)

        log_frame = ttk.LabelFrame(self.root, text="LOG", padding=(12, 8))
        log_frame.pack(fill="both", expand=True, padx=26, pady=(10, 8))
        self.logbox = tk.Text(log_frame, bg="#0a0e0c", fg=INK, insertbackground=INK, relief="flat", font=("Consolas", 9), wrap="word", padx=10, pady=8)
        self.logbox.pack(side="left", fill="both", expand=True)
        scroll = ttk.Scrollbar(log_frame, orient="vertical", command=self.logbox.yview)
        scroll.pack(side="right", fill="y")
        self.logbox.configure(yscrollcommand=scroll.set, state="disabled")

        ttk.Label(self.root, text="Unofficial fan tool. No game files are bundled. Version " + __version__, style="Muted.TLabel").pack(anchor="w", padx=28, pady=(0, 14))

    def _field(self, parent, row, label, key, folder):
        ttk.Label(parent, text=label, width=19, style="Muted.TLabel").grid(row=row, column=0, sticky="w", pady=4)
        ttk.Entry(parent, textvariable=self.vars[key]).grid(row=row, column=1, sticky="ew", padx=(0, 8), pady=4)
        ttk.Button(parent, text="Browse", command=lambda: self._browse(key, folder)).grid(row=row, column=2, sticky="ew", pady=4)

    def _browse(self, key, folder):
        if folder:
            chosen = filedialog.askdirectory()
        else:
            chosen = filedialog.askopenfilename(filetypes=(("JSON", "*.json"), ("All files", "*.*")))
        if chosen:
            self.vars[key].set(chosen)

    def _load(self):
        try:
            data = config.load(self.cfg_path)
        except (OSError, ValueError, json.JSONDecodeError):
            data = {}
        for key in ("payload", "catalog", "csdk", "strip"):
            value = data.get(key + "_root") if key != "catalog" else data.get("catalog_path")
            if value:
                self.vars[key].set(value)
        if data.get("game_root"):
            self.vars["game"].set(data["game_root"])

    def save(self):
        body = {
            "payload_root": self.vars["payload"].get(),
            "catalog_path": self.vars["catalog"].get(),
            "csdk_root": self.vars["csdk"].get(),
            "strip_root": self.vars["strip"].get(),
            "game_root": self.vars["game"].get(),
        }
        target = Path(self.cfg_path) if self.cfg_path else config.ROOT / "classic.json"
        target.write_text(json.dumps(body, indent=2) + "\n", encoding="utf-8")
        self.log("saved paths to " + str(target))

    def set_status(self, key, text, tone="muted"):
        self.status[key].set(text)
        colors = {"muted": MUTED, "ok": LIME, "warn": AMBER, "bad": RED}
        self.status_labels[key].configure(fg=colors.get(tone, MUTED))

    def log(self, text):
        self.logbox.configure(state="normal")
        self.logbox.insert("end", text.rstrip() + "\n")
        self.logbox.see("end")
        self.logbox.configure(state="disabled")

    def detect(self):
        self.set_status("steam", "checking", "warn")
        roots = steam.roots()
        libraries = []
        for root in roots:
            for library in steam.libraries(root):
                if library not in libraries:
                    libraries.append(library)
        app = steam.app(libraries)
        if app:
            self.set_status("steam", "app 1422450", "ok")
            self.set_status("game", app.get("installdir") or "found", "ok")
            self.vars["game"].set(app["game"])
        else:
            self.set_status("steam", "not found", "bad")
            self.set_status("game", "not found", "bad")
        try:
            found = csdk.find(self.vars["csdk"].get() or None)
            self.set_status("csdk", "compiler found", "ok")
            self.vars["csdk"].set(str(found["root"]))
        except Refusal as error:
            self.set_status("csdk", error.code, "bad")
        self.set_status("payload", "set" if self.vars["payload"].get() else "not set", "ok" if self.vars["payload"].get() else "muted")
        self.set_status("catalog", "set" if self.vars["catalog"].get() else "not set", "ok" if self.vars["catalog"].get() else "muted")
        self.set_status("client", "set" if self.vars["strip"].get() else "not set", "ok" if self.vars["strip"].get() else "muted")
        self.log("steam roots: " + (", ".join(str(path) for path in roots) if roots else "none"))
        self.log("libraries: " + (", ".join(str(path) for path in libraries) if libraries else "none"))

    def open_steam(self):
        self.log("opened " + steam.open_install_page())

    def check_inputs(self):
        try:
            data = payload.load(self.vars["payload"].get())
            summary = payload.summary(data)
            self.set_status("payload", str(summary["files"]) + " files", "ok")
            self.log("payload " + json.dumps(summary))
            if self.vars["catalog"].get():
                cat = catalog.load(self.vars["catalog"].get())
                self.set_status("catalog", str(len(cat.get("heroes", []))) + " heroes", "ok")
                self.log("catalog heroes=%d items=%d balance=%d lanes=%s" % (len(cat.get("heroes", [])), len(cat.get("items", [])), len(cat.get("balance", {})), cat.get("lanes")))
            else:
                self.log("catalog not set; stage will copy payload only")
        except Refusal as error:
            self.log("REFUSED " + error.code + ": " + error.message)
            messagebox.showerror("Refused", error.code + "\n\n" + error.message)

    def stage(self):
        try:
            data = payload.load(self.vars["payload"].get())
            found = csdk.find(self.vars["csdk"].get() or None)
            addon = data["manifest"]["addon"]
            replace = True
            if (Path(found["root"]) / "content" / "citadel_addons" / addon).exists():
                replace = messagebox.askyesno("Replace addon", "The addon folder exists. Replace it?")
                if not replace:
                    return
            result = csdk.stage(found, addon, data, catalog_path=self.vars["catalog"].get() or None, replace=replace)
            self.log("staged " + json.dumps(result))
            self.set_status("payload", "staged", "ok")
        except Refusal as error:
            self.log("REFUSED " + error.code + ": " + error.message)
            messagebox.showerror("Refused", error.code + "\n\n" + error.message)

    def compile(self):
        try:
            found = csdk.find(self.vars["csdk"].get() or None)
        except Refusal as error:
            messagebox.showerror("Refused", error.code + "\n\n" + error.message)
            return
        addon = payload.load(self.vars["payload"].get())["manifest"]["addon"] if self.vars["payload"].get() else "deadlock_classic"

        def work():
            return csdk.compile(found, addon)

        self.run_task(work, "compiled")

    def install(self):
        if not self.vars["strip"].get():
            messagebox.showerror("Refused", "Set the stripped client root first.")
            return
        try:
            found = csdk.find(self.vars["csdk"].get() or None)
        except Refusal as error:
            messagebox.showerror("Refused", error.code + "\n\n" + error.message)
            return
        addon = payload.load(self.vars["payload"].get())["manifest"]["addon"] if self.vars["payload"].get() else "deadlock_classic"
        strip = self.vars["strip"].get()

        def work():
            return csdk.install(found, strip, addon)

        self.run_task(work, "installed")

    def package(self):
        def work():
            return package.build_tool("dist")

        self.run_task(work, "packaged")

    def run_task(self, function, label):
        if self.busy:
            return
        self.busy = True
        self.log(label + " started")

        def work():
            try:
                self.queue.put(("ok", function()))
            except Refusal as error:
                self.queue.put(("refusal", error))
            except Exception as error:
                self.queue.put(("error", error))

        threading.Thread(target=work, daemon=True).start()

    def _poll(self):
        try:
            while True:
                kind, value = self.queue.get_nowait()
                self.busy = False
                if kind == "ok":
                    self.log(json.dumps(value, indent=2, default=str))
                elif kind == "refusal":
                    self.log("REFUSED " + value.code + ": " + value.message)
                    messagebox.showerror("Refused", value.code + "\n\n" + value.message)
                else:
                    self.log("ERROR " + type(value).__name__ + ": " + str(value))
        except queue.Empty:
            pass
        self.root.after(120, self._poll)


def run(cfg_path=None):
    root = tk.Tk()
    App(root, cfg_path)
    root.mainloop()
