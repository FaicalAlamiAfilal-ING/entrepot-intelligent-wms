"""
PIQ WMS v2 — Server Launcher
Double-cliquez sur ce fichier pour lancer l'application.
"""

import tkinter as tk
import tkinter.messagebox as mb
import subprocess
import threading
import webbrowser
import time
import sys
import socket
import os
from pathlib import Path

# ── Configuration ─────────────────────────────────────────────────────────────
PROJECT_DIR = Path(__file__).parent
SERVER_HOST = "127.0.0.1"
SERVER_PORT = 8000
SERVER_URL  = f"http://{SERVER_HOST}:{SERVER_PORT}"

# ── Python / venv detection ───────────────────────────────────────────────────
# Prefer the .venv inside the project if it exists — that's where all the
# project dependencies live.  Fall back to whichever Python launched this
# script (useful during first-time setup or if the user runs it directly).
def _find_python() -> str:
    """Return the Python executable to use for uvicorn."""
    candidates = [
        PROJECT_DIR / ".venv" / "Scripts" / "python.exe",   # Windows venv
        PROJECT_DIR / ".venv" / "bin" / "python",            # Linux/macOS venv
        PROJECT_DIR / "venv"  / "Scripts" / "python.exe",
        PROJECT_DIR / "venv"  / "bin" / "python",
    ]
    for p in candidates:
        if p.exists():
            return str(p)
    return sys.executable   # last resort — same Python that launched us

def _venv_status() -> tuple[str, str]:
    """
    Returns (status, message) where status is one of:
      'ok'       — venv found and uvicorn is importable
      'no_venv'  — no .venv folder at all
      'no_uvicorn' — venv exists but uvicorn not installed
    """
    venv_python = _find_python()
    has_venv = venv_python != sys.executable

    if not has_venv:
        return "no_venv", (
            "Aucun environnement virtuel (.venv) trouvé dans le dossier du projet.\n"
            "Le serveur utilisera l'installation Python globale.\n"
            "Pour créer un venv :\n"
            "  cd \"" + str(PROJECT_DIR) + "\"\n"
            "  python -m venv .venv\n"
            "  .venv\\Scripts\\activate\n"
            "  pip install -r requirements.txt"
        )

    # venv found — check uvicorn is installed inside it
    result = subprocess.run(
        [venv_python, "-c", "import uvicorn"],
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        return "no_uvicorn", (
            f"Environnement virtuel trouvé : {Path(venv_python).parent}\n"
            "Mais uvicorn n'est pas installé dedans.\n"
            "Pour installer les dépendances :\n"
            "  .venv\\Scripts\\activate\n"
            "  pip install -r requirements.txt"
        )

    return "ok", f"Environnement virtuel OK  →  {venv_python}"

PYTHON_EXE = _find_python()
SERVER_ENV = {**os.environ, "PYTHONUTF8": "1", "PYTHONUNBUFFERED": "1"}
NO_WINDOW = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
UVICORN_CMD = [
    PYTHON_EXE, "-m", "uvicorn",
    "src.presentation.api.main:app",
    "--host", "127.0.0.1",
    "--port", str(SERVER_PORT),
]

# ── Colour palette (Catppuccin Mocha) ─────────────────────────────────────────
BG_DARK   = "#1e1e2e"
BG_MID    = "#2a2a3e"
BG_PANEL  = "#13131f"
FG_WHITE  = "#cdd6f4"
FG_DIM    = "#6c7086"
GREEN     = "#a6e3a1"
RED       = "#f38ba8"
YELLOW    = "#f9e2af"
BLUE      = "#89b4fa"
PURPLE    = "#cba6f7"
ORANGE    = "#fab387"


# ── Main app class ─────────────────────────────────────────────────────────────
class WMSLauncher:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.server_process: subprocess.Popen | None = None
        self.is_running = False
        self._reader_thread: threading.Thread | None = None

        self._build_ui()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        # Defer the startup check so the window appears immediately,
        # then the venv/port check runs in a background thread (non-blocking).
        self.root.after(150, self._check_port_on_startup)

    # ── Startup check ──────────────────────────────────────────────────────────
    def _check_port_on_startup(self):
        """
        Kick off the venv + port check in a background thread so the window
        stays fully responsive while Python spawns the subprocess probe.
        Results are posted back to the UI thread via root.after().
        """
        def _run():
            # 1. Environment check (subprocess.run lives in this thread)
            status, msg = _venv_status()
            if status == "ok":
                self.root.after(0, self._log, f"✔  {msg}\n", "ok")
            elif status == "no_venv":
                self.root.after(0, self._log, "⚠  Environnement virtuel introuvable.\n", "warn")
                for line in msg.splitlines():
                    self.root.after(0, self._log, f"   {line}\n", "dim")
                self.root.after(0, self._log, "\n", "dim")
            else:  # no_uvicorn
                self.root.after(0, self._log, "❌ uvicorn non installé dans le venv.\n", "error")
                for line in msg.splitlines():
                    self.root.after(0, self._log, f"   {line}\n", "dim")
                self.root.after(0, self._log, "\n", "dim")

            # 2. Port check
            if self._port_in_use():
                self.root.after(0, self._set_status, "external", "Serveur déjà actif sur le port 8000")
                self.root.after(
                    0, self._log,
                    "⚠  Un processus tourne déjà sur le port 8000.\n"
                    "   Vous pouvez cliquer sur 'Ouvrir dans le Navigateur' directement.\n",
                    "warn",
                )
            else:
                self.root.after(
                    0, self._log,
                    "Prêt. Cliquez sur  ▶ Démarrer le Serveur  pour lancer l'application.\n",
                    "dim",
                )

        threading.Thread(target=_run, daemon=True).start()

    def _port_in_use(self) -> bool:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(0.3)
            return s.connect_ex((SERVER_HOST, SERVER_PORT)) == 0

    # ── UI construction ────────────────────────────────────────────────────────
    def _build_ui(self):
        self.root.title("PIQ WMS v2 — Launcher")
        self.root.configure(bg=BG_DARK)
        self.root.resizable(True, True)
        self.root.minsize(640, 520)

        # ── Header ────────────────────────────────────────────────────────────
        header = tk.Frame(self.root, bg=BG_MID, pady=18)
        header.pack(fill=tk.X)

        tk.Label(
            header, text="🏭  PIQ WMS v2",
            font=("Segoe UI", 20, "bold"),
            bg=BG_MID, fg=PURPLE,
        ).pack()
        tk.Label(
            header, text="Gestionnaire de Stock · Huile d'Olive",
            font=("Segoe UI", 10),
            bg=BG_MID, fg=FG_DIM,
        ).pack(pady=(2, 0))

        # ── Status row ────────────────────────────────────────────────────────
        status_row = tk.Frame(self.root, bg=BG_DARK, padx=28, pady=14)
        status_row.pack(fill=tk.X)

        self.status_dot = tk.Label(
            status_row, text="●", font=("Segoe UI", 15),
            bg=BG_DARK, fg=RED,
        )
        self.status_dot.pack(side=tk.LEFT)

        self.status_label = tk.Label(
            status_row, text="  Serveur arrêté",
            font=("Segoe UI", 11), bg=BG_DARK, fg=FG_WHITE,
        )
        self.status_label.pack(side=tk.LEFT)

        # ── URL row ───────────────────────────────────────────────────────────
        url_row = tk.Frame(self.root, bg=BG_DARK, padx=28)
        url_row.pack(fill=tk.X)

        tk.Label(
            url_row, text="URL :", font=("Segoe UI", 10),
            bg=BG_DARK, fg=FG_DIM,
        ).pack(side=tk.LEFT)

        url_lbl = tk.Label(
            url_row, text=f"  {SERVER_URL}",
            font=("Segoe UI", 10, "underline"),
            bg=BG_DARK, fg=BLUE, cursor="hand2",
        )
        url_lbl.pack(side=tk.LEFT)
        url_lbl.bind("<Button-1>", lambda _e: self._open_browser())

        # ── Buttons ───────────────────────────────────────────────────────────
        btn_row = tk.Frame(self.root, bg=BG_DARK, padx=28, pady=18)
        btn_row.pack(fill=tk.X)

        self.start_btn = tk.Button(
            btn_row,
            text="▶   Démarrer le Serveur",
            font=("Segoe UI", 12, "bold"),
            bg=GREEN, fg="#1e1e2e",
            activebackground="#94d891", activeforeground="#1e1e2e",
            relief=tk.FLAT, padx=28, pady=11,
            cursor="hand2",
            command=self._start_server,
        )
        self.start_btn.pack(side=tk.LEFT, padx=(0, 14))

        self.stop_btn = tk.Button(
            btn_row,
            text="⏹   Arrêter le Serveur",
            font=("Segoe UI", 12, "bold"),
            bg=RED, fg="#1e1e2e",
            activebackground="#e07070", activeforeground="#1e1e2e",
            relief=tk.FLAT, padx=28, pady=11,
            cursor="hand2",
            command=self._stop_server,
            state=tk.DISABLED,
        )
        self.stop_btn.pack(side=tk.LEFT, padx=(0, 14))

        self.browser_btn = tk.Button(
            btn_row,
            text="🌐   Ouvrir dans le Navigateur",
            font=("Segoe UI", 11),
            bg=BG_MID, fg=BLUE,
            activebackground="#3a3a5e", activeforeground=BLUE,
            relief=tk.FLAT, padx=22, pady=11,
            cursor="hand2",
            command=self._open_browser,
        )
        self.browser_btn.pack(side=tk.LEFT)

        # ── Separator ─────────────────────────────────────────────────────────
        sep = tk.Frame(self.root, bg=BG_MID, height=1)
        sep.pack(fill=tk.X, padx=28)

        # ── Log header ────────────────────────────────────────────────────────
        log_hdr = tk.Frame(self.root, bg=BG_DARK, padx=28, pady=8)
        log_hdr.pack(fill=tk.X)

        tk.Label(
            log_hdr, text="Logs du serveur",
            font=("Segoe UI", 10, "bold"),
            bg=BG_DARK, fg=FG_DIM,
        ).pack(side=tk.LEFT)

        tk.Button(
            log_hdr, text="Effacer",
            font=("Segoe UI", 9),
            bg=BG_DARK, fg=FG_DIM,
            activebackground=BG_MID, activeforeground=FG_WHITE,
            relief=tk.FLAT, cursor="hand2",
            command=self._clear_log,
        ).pack(side=tk.RIGHT)

        # ── Log panel ─────────────────────────────────────────────────────────
        log_wrap = tk.Frame(self.root, bg=BG_DARK, padx=28)
        log_wrap.pack(fill=tk.BOTH, expand=True, pady=(0, 20))

        self.log_text = tk.Text(
            log_wrap,
            bg=BG_PANEL, fg=FG_WHITE,
            font=("Consolas", 9),
            relief=tk.FLAT, bd=0,
            wrap=tk.WORD,
            state=tk.DISABLED,
            padx=12, pady=10,
            insertbackground=FG_WHITE,
            selectbackground=BG_MID,
        )
        self.log_text.pack(fill=tk.BOTH, expand=True, side=tk.LEFT)

        sb = tk.Scrollbar(log_wrap, command=self.log_text.yview,
                          bg=BG_MID, troughcolor=BG_PANEL, relief=tk.FLAT)
        sb.pack(fill=tk.Y, side=tk.RIGHT)
        self.log_text.configure(yscrollcommand=sb.set)

        # Colour tags
        self.log_text.tag_config("info",  foreground=FG_WHITE)
        self.log_text.tag_config("ok",    foreground=GREEN)
        self.log_text.tag_config("warn",  foreground=YELLOW)
        self.log_text.tag_config("error", foreground=RED)
        self.log_text.tag_config("dim",   foreground=FG_DIM)
        self.log_text.tag_config("url",   foreground=BLUE)
        self.log_text.tag_config("orange", foreground=ORANGE)

    # ── Server control ─────────────────────────────────────────────────────────
    def _run_script(self, name: str) -> bool:
        """Run a script of the project and show what it prints. True if it worked."""
        result = subprocess.run(
            [PYTHON_EXE, str(PROJECT_DIR / "scripts" / name)],
            cwd=str(PROJECT_DIR), env=SERVER_ENV, creationflags=NO_WINDOW,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            encoding="utf-8", errors="replace",
        )
        tag = "ok" if result.returncode == 0 else "error"
        self.root.after(0, self._log, result.stdout, tag)
        return result.returncode == 0

    def _start_server(self):
        """Prepare the database (accounts, zones), then start the server."""
        # First start = no database file yet and no other database chosen in .env
        first_start = not (
            (PROJECT_DIR / "wms_database.db").exists()
            or (PROJECT_DIR / ".env").exists()
            or os.getenv("DATABASE_URL")
        )
        demo = first_start and mb.askyesno(
            "Premier démarrage",
            "La base est vide.\n\nAjouter des données de démonstration (environ 250 bidons) ?",
        )
        self._set_status("starting", "Préparation…")
        self.start_btn.config(state=tk.DISABLED)

        def _prepare():
            ready = self._run_script("seed_operators_with_passwords.py")
            if ready and demo:
                ready = self._run_script("demo_data.py")
            self.root.after(0, self._launch_server if ready else self._prepare_failed)

        threading.Thread(target=_prepare, daemon=True).start()

    def _prepare_failed(self):
        self._set_status("stopped", "Préparation impossible")
        self._log("   Installez les outils : pip install -r requirements.txt\n", "warn")

    def _launch_server(self):
        if self._port_in_use():
            self._log(
                f"⚠  Port {SERVER_PORT} déjà occupé.\n"
                "   Arrêtez l'autre serveur avant de démarrer.\n", "warn",
            )
            self._set_status("external", f"Port {SERVER_PORT} déjà utilisé")
            return

        self._log("🚀 Démarrage du serveur uvicorn…\n", "orange")
        self._log(f"   Dossier : {PROJECT_DIR}\n", "dim")
        self._log(f"   CMD     : {' '.join(UVICORN_CMD)}\n\n", "dim")

        try:
            self.server_process = subprocess.Popen(
                UVICORN_CMD,
                cwd=str(PROJECT_DIR),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                encoding="utf-8",
                errors="replace",
                creationflags=NO_WINDOW,
                env=SERVER_ENV,
            )
        except FileNotFoundError as exc:
            self._log(f"❌ Impossible de lancer Python/uvicorn :\n   {exc}\n", "error")
            self._log("   Vérifiez que uvicorn est installé : pip install uvicorn\n", "warn")
            self._set_status("stopped", "Serveur arrêté")
            return

        self.is_running = True
        self._set_status("starting", "Démarrage en cours…")

        self._reader_thread = threading.Thread(target=self._read_output, daemon=True)
        self._reader_thread.start()

        threading.Thread(target=self._wait_and_open_browser, daemon=True).start()

    def _stop_server(self):
        if self.server_process:
            self._log("\n🛑 Arrêt du serveur…\n", "warn")
            self.server_process.terminate()
            try:
                self.server_process.wait(timeout=6)
            except subprocess.TimeoutExpired:
                self.server_process.kill()
            self.server_process = None

        self.is_running = False
        self._set_status("stopped", "Serveur arrêté")
        self._log("✔  Serveur arrêté proprement.\n", "dim")

    def _read_output(self):
        """Stream uvicorn output into the log panel (background thread)."""
        proc = self.server_process
        if proc is None or proc.stdout is None:
            return

        try:
            for line in proc.stdout:
                if not line:
                    continue
                line_up = line.upper()
                if "ERROR" in line_up:
                    tag = "error"
                elif "WARNING" in line_up or "WARN" in line_up:
                    tag = "warn"
                elif any(k in line for k in ("Application startup complete", "Uvicorn running", "Started server")):
                    tag = "ok"
                    self.root.after(0, lambda: self._set_status("running", "Serveur actif  ✓"))
                elif "INFO" in line:
                    tag = "dim"
                else:
                    tag = "info"
                self.root.after(0, self._log, line, tag)
        except Exception as exc:
            self.root.after(0, self._log, f"\n⚠  Lecture des logs interrompue : {exc}\n", "warn")
        finally:
            # Only update global launcher state if this thread is still bound to
            # the current process and that process has actually exited.
            if self.is_running and self.server_process is proc and proc.poll() is not None:
                self.is_running = False
                self.root.after(
                    0, self._set_status, "stopped",
                    "Serveur arrêté (processus terminé inopinément)",
                )
                self.root.after(0, self._log,
                                "\n⚠  Le processus du serveur s'est terminé inopinément.\n", "warn")

    def _wait_and_open_browser(self):
        """Poll until the port opens, then launch the browser."""
        for _ in range(24):          # try every 0.5 s, up to 12 s
            time.sleep(0.5)
            if self._port_in_use():
                time.sleep(0.4)      # let uvicorn finish its startup banner
                self.root.after(0, self._open_browser)
                return
        self.root.after(0, self._log,
                        "⚠  Timeout : le navigateur n'a pas pu s'ouvrir automatiquement.\n", "warn")

    # ── UI helpers ─────────────────────────────────────────────────────────────
    def _set_status(self, state: str, message: str):
        self.status_dot.config(fg={
            "running": GREEN, "starting": YELLOW, "external": YELLOW, "stopped": RED,
        }.get(state, RED))
        self.status_label.config(text=f"  {message}")

        if state == "running":
            self.start_btn.config(state=tk.DISABLED)
            self.stop_btn.config(state=tk.NORMAL)
        else:
            self.start_btn.config(state=tk.NORMAL)
            self.stop_btn.config(state=tk.DISABLED)

    def _open_browser(self):
        webbrowser.open(SERVER_URL)
        self._log(f"🌐  Navigateur ouvert → {SERVER_URL}\n", "url")

    def _log(self, message: str, tag: str = "info"):
        self.log_text.configure(state=tk.NORMAL)
        self.log_text.insert(tk.END, message, tag)
        self.log_text.see(tk.END)
        self.log_text.configure(state=tk.DISABLED)

    def _clear_log(self):
        self.log_text.configure(state=tk.NORMAL)
        self.log_text.delete("1.0", tk.END)
        self.log_text.configure(state=tk.DISABLED)

    def _on_close(self):
        if self.is_running:
            self._stop_server()
        self.root.destroy()


# ── Entry point ────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    try:
        root = tk.Tk()

        # Centre window on screen
        w, h = 720, 580
        sw = root.winfo_screenwidth()
        sh = root.winfo_screenheight()
        root.geometry(f"{w}x{h}+{(sw - w) // 2}+{(sh - h) // 2}")

        WMSLauncher(root)
        root.mainloop()

    except Exception:
        import traceback
        err = traceback.format_exc()
        # Try to show a popup — if tkinter itself is broken, fall back to a log file
        try:
            mb.showerror(
                "Erreur de démarrage — PIQ WMS",
                f"Le launcher a planté au démarrage :\n\n{err}\n\n"
                "Vérifiez que Python ≥ 3.11 est installé et que tkinter est disponible.",
            )
        except Exception:
            log_path = PROJECT_DIR / "launch_error.log"
            log_path.write_text(err, encoding="utf-8")
            print(f"Erreur loggée dans : {log_path}")
