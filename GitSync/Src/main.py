
import os
import json
import shutil
import subprocess
import urllib.request
import tkinter as tk
from tkinter import filedialog
from datetime import datetime

import customtkinter as ctk

try:
    from PIL import Image
    from io import BytesIO
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False


# ============================================================
# SETTINGS
# ============================================================

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("dark-blue")

BG = "#111116"
SIDEBAR = "#17171F"
PANEL = "#1D1D27"
PANEL_HOVER = "#292936"
BORDER = "#30303D"
TEXT = "#F4F4F8"
MUTED = "#9292A5"
PURPLE = "#8B5CF6"
PURPLE_HOVER = "#7545DF"
PURPLE_SOFT = "#29213E"
GREEN = "#35C98A"
RED = "#F16C75"
YELLOW = "#F5C76B"
FONT = "Segoe UI"


# ============================================================
# FILE LOCATIONS AND GIT/GITHUB HELPERS
# ============================================================

APP_FOLDER = os.path.join(
    os.environ.get("APPDATA", os.path.expanduser("~")),
    "GitSync"
)

SETTINGS_FILE = os.path.join(APP_FOLDER, "settings.json")


def find_github_cli():
    found = shutil.which("gh") or shutil.which("gh.exe")

    if found:
        return found

    candidates = [
        r"C:\Program Files\GitHub CLI\gh.exe",
        os.path.join(
            os.environ.get("LOCALAPPDATA", ""),
            "Programs",
            "GitHub CLI",
            "gh.exe"
        )
    ]

    for path in candidates:
        if path and os.path.isfile(path):
            return path

    return None


def run_command(command, cwd=None, timeout=60):
    """
    Run a command without opening a Windows console window.

    This is used for Git and GitHub CLI commands that do not
    require interactive terminal input.
    """
    try:
        options = {}

        if os.name == "nt":
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startupinfo.wShowWindow = subprocess.SW_HIDE

            options = {
                "startupinfo": startupinfo,
                "creationflags": subprocess.CREATE_NO_WINDOW
            }

        result = subprocess.run(
            command,
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=timeout,
            **options
        )

        return (
            result.returncode,
            result.stdout.strip(),
            result.stderr.strip()
        )

    except subprocess.TimeoutExpired:
        return 1, "", "The command timed out."

    except (OSError, FileNotFoundError) as error:
        return 1, "", str(error)


def run_git(repo, *args, timeout=60):
    if not repo:
        return 1, "", "No repository selected."

    return run_command(
        ["git", "-C", repo, *args],
        timeout=timeout
    )


def validate_repository(path):
    if not path:
        return None

    code, output, error = run_git(
        path,
        "rev-parse",
        "--show-toplevel"
    )

    if code != 0:
        return None

    return os.path.normpath(output)


def get_branch(repo):
    code, output, error = run_git(
        repo,
        "branch",
        "--show-current"
    )

    return output if code == 0 and output else "Unknown"


def get_branches(repo):
    code, output, error = run_git(
        repo,
        "branch",
        "--format=%(refname:short)"
    )

    if code != 0:
        return []

    return [
        line.strip()
        for line in output.splitlines()
        if line.strip()
    ]


def get_commit_count(repo):
    code, output, error = run_git(
        repo,
        "rev-list",
        "--count",
        "HEAD"
    )

    try:
        return int(output) if code == 0 else 0
    except ValueError:
        return 0


def get_changed_files(repo):
    code, output, error = run_git(
        repo,
        "status",
        "--short"
    )

    if code != 0:
        return 0

    return len([
        line for line in output.splitlines()
        if line.strip()
    ])


def get_history(repo, limit=100):
    code, output, error = run_git(
        repo,
        "log",
        f"-{limit}",
        "--date=iso-strict",
        "--pretty=format:%H%x1f%s%x1f%an%x1f%ad"
    )

    if code != 0 or not output:
        return []

    commits = []

    for line in output.splitlines():
        parts = line.split("\x1f")

        if len(parts) != 4:
            continue

        commit_id, message, author, date = parts

        commits.append({
            "id": commit_id,
            "short_id": commit_id[:7],
            "message": message,
            "author": author,
            "date": date
        })

    return commits


def format_date(value):
    try:
        return datetime.fromisoformat(value).strftime(
            "%d %b %Y, %H:%M"
        )
    except (ValueError, TypeError):
        return value


# ============================================================
# MAIN APPLICATION
# ============================================================

class GitSyncApp(ctk.CTk):

    def __init__(self):
        super().__init__()

        self.title("GitSync")
        self.geometry("1250x800")
        self.minsize(1000, 650)
        self.configure(fg_color=BG)

        self.gh_path = find_github_cli()

        self.repositories = []
        self.repo_path = None
        self.current_page = "Overview"

        self.repo_buttons = {}
        self.profile_image = None
        self.github_username = None
        self.github_avatar_url = None

        self.history_page = 0
        self.commits_per_page = 10

        self.load_settings()

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self.create_sidebar()
        self.create_main_area()

        self.update_repository_list()

        if self.repo_path not in self.repositories:
            self.repo_path = (
                self.repositories[0]
                if self.repositories else None
            )

        self.show_page(self.current_page)

        self.protocol("WM_DELETE_WINDOW", self.close_app)

        self.after(500, self.refresh_github_profile)

    # ========================================================
    # SAVE AND RESTORE SETTINGS
    # ========================================================

    def load_settings(self):
        os.makedirs(APP_FOLDER, exist_ok=True)

        if not os.path.isfile(SETTINGS_FILE):
            return

        try:
            with open(
                SETTINGS_FILE,
                "r",
                encoding="utf-8"
            ) as file:
                data = json.load(file)

            saved_repositories = data.get("repositories", [])

            for path in saved_repositories:
                if validate_repository(path):
                    if path not in self.repositories:
                        self.repositories.append(path)

            saved_repo = data.get("selected_repository")

            if saved_repo in self.repositories:
                self.repo_path = saved_repo

            saved_page = data.get("current_page")

            allowed_pages = [
                "Overview",
                "History",
                "Branches",
                "GitHub Browser",
                "GitHub Connections"
            ]

            if saved_page in allowed_pages:
                self.current_page = saved_page

        except (OSError, json.JSONDecodeError):
            self.repositories = []
            self.repo_path = None

    def save_settings(self):
        os.makedirs(APP_FOLDER, exist_ok=True)

        data = {
            "repositories": self.repositories,
            "selected_repository": self.repo_path,
            "current_page": self.current_page
        }

        temporary_file = SETTINGS_FILE + ".tmp"

        try:
            with open(
                temporary_file,
                "w",
                encoding="utf-8"
            ) as file:
                json.dump(data, file, indent=4)

            os.replace(temporary_file, SETTINGS_FILE)

        except OSError as error:
            print("Could not save GitSync settings:", error)

    def close_app(self):
        self.save_settings()
        self.destroy()

    # ========================================================
    # DIALOGS
    # ========================================================

    def show_dialog(
        self,
        kind,
        title,
        message,
        confirm=False
    ):
        dialog = ctk.CTkToplevel(self)
        dialog.title(title)
        dialog.geometry(
            "440x250" if confirm else "420x225"
        )
        dialog.resizable(False, False)
        dialog.configure(fg_color=BG)
        dialog.transient(self)
        dialog.grab_set()

        result = {"value": False}

        icons = {
            "success": ("✓", GREEN),
            "error": ("!", RED),
            "warning": ("!", YELLOW),
            "info": ("i", PURPLE)
        }

        icon, colour = icons.get(
            kind,
            ("i", PURPLE)
        )

        panel = ctk.CTkFrame(
            dialog,
            fg_color=PANEL,
            corner_radius=14,
            border_width=1,
            border_color=BORDER
        )
        panel.pack(
            fill="both",
            expand=True,
            padx=8,
            pady=8
        )

        ctk.CTkLabel(
            panel,
            text=icon,
            width=38,
            height=38,
            corner_radius=12,
            fg_color=colour,
            text_color="#111116",
            font=(FONT, 20, "bold")
        ).pack(
            anchor="w",
            padx=20,
            pady=(18, 10)
        )

        ctk.CTkLabel(
            panel,
            text=title,
            font=(FONT, 17, "bold"),
            text_color=TEXT
        ).pack(
            anchor="w",
            padx=20,
            pady=(0, 7)
        )

        ctk.CTkLabel(
            panel,
            text=message,
            font=(FONT, 11),
            text_color=MUTED,
            wraplength=370,
            justify="left"
        ).pack(
            anchor="w",
            padx=20,
            fill="x"
        )

        buttons = ctk.CTkFrame(
            panel,
            fg_color="transparent"
        )
        buttons.pack(
            side="bottom",
            fill="x",
            padx=18,
            pady=15
        )

        def close():
            dialog.destroy()

        if confirm:

            def accept():
                result["value"] = True
                dialog.destroy()

            ctk.CTkButton(
                buttons,
                text="Cancel",
                width=90,
                fg_color=PANEL_HOVER,
                hover_color=BORDER,
                text_color=TEXT,
                command=close
            ).pack(side="right", padx=(8, 0))

            ctk.CTkButton(
                buttons,
                text="Confirm",
                width=100,
                fg_color=PURPLE,
                hover_color=PURPLE_HOVER,
                command=accept
            ).pack(side="right")

        else:
            ctk.CTkButton(
                buttons,
                text="Got it",
                width=95,
                fg_color=PURPLE,
                hover_color=PURPLE_HOVER,
                command=close
            ).pack(side="right")

        dialog.protocol("WM_DELETE_WINDOW", close)
        self.wait_window(dialog)

        return result["value"]

    def dialog_success(self, title, message):
        self.show_dialog("success", title, message)

    def dialog_error(self, title, message):
        self.show_dialog("error", title, message)

    def dialog_warning(self, title, message):
        self.show_dialog("warning", title, message)

    def dialog_info(self, title, message):
        self.show_dialog("info", title, message)

    def dialog_confirm(self, title, message):
        return self.show_dialog(
            "warning",
            title,
            message,
            confirm=True
        )

    # ========================================================
    # SIDEBAR
    # ========================================================

    def create_sidebar(self):
        self.sidebar = ctk.CTkFrame(
            self,
            width=245,
            corner_radius=0,
            fg_color=SIDEBAR
        )

        self.sidebar.grid(
            row=0,
            column=0,
            sticky="nsew"
        )
        self.sidebar.grid_propagate(False)

        logo_area = ctk.CTkFrame(
            self.sidebar,
            fg_color="transparent"
        )
        logo_area.pack(
            fill="x",
            padx=22,
            pady=(22, 28)
        )

        ctk.CTkLabel(
            logo_area,
            text="G",
            width=38,
            height=38,
            corner_radius=11,
            fg_color=PURPLE,
            text_color="white",
            font=(FONT, 21, "bold")
        ).pack(side="left")

        ctk.CTkLabel(
            logo_area,
            text="GitSync",
            font=(FONT, 21, "bold"),
            text_color=TEXT
        ).pack(side="left", padx=12)

        ctk.CTkLabel(
            self.sidebar,
            text="WORKSPACE",
            text_color=MUTED,
            font=(FONT, 10, "bold")
        ).pack(
            anchor="w",
            padx=23,
            pady=(0, 10)
        )

        self.nav_buttons = {}

        for page in [
            "Overview",
            "History",
            "Branches",
            "GitHub Browser",
            "GitHub Connections"
        ]:
            self.add_nav_button(page)

        ctk.CTkFrame(
            self.sidebar,
            height=1,
            fg_color=BORDER
        ).pack(
            fill="x",
            padx=17,
            pady=18
        )

        repo_heading = ctk.CTkFrame(
            self.sidebar,
            fg_color="transparent"
        )
        repo_heading.pack(fill="x", padx=20)

        ctk.CTkLabel(
            repo_heading,
            text="MY REPOSITORIES",
            text_color=MUTED,
            font=(FONT, 10, "bold")
        ).pack(side="left")

        ctk.CTkButton(
            repo_heading,
            text="+",
            width=27,
            height=25,
            corner_radius=6,
            fg_color=PURPLE_SOFT,
            hover_color=PURPLE_HOVER,
            text_color="#C8B5FF",
            font=(FONT, 16, "bold"),
            command=self.add_repository
        ).pack(side="right")

        self.repo_list = ctk.CTkScrollableFrame(
            self.sidebar,
            fg_color="transparent",
            corner_radius=0
        )
        self.repo_list.pack(
            fill="both",
            expand=True,
            padx=10,
            pady=(10, 10)
        )

        self.github_panel = ctk.CTkFrame(
            self.sidebar,
            fg_color=PANEL,
            corner_radius=12,
            border_width=1,
            border_color=BORDER
        )
        self.github_panel.pack(
            side="bottom",
            fill="x",
            padx=14,
            pady=15
        )

        self.profile_button = ctk.CTkButton(
            self.github_panel,
            text="  Checking GitHub...",
            image=None,
            anchor="w",
            height=54,
            corner_radius=9,
            fg_color="transparent",
            hover_color=PANEL_HOVER,
            text_color=TEXT,
            font=(FONT, 11, "bold"),
            command=self.open_profile_menu
        )
        self.profile_button.pack(
            fill="x",
            padx=6,
            pady=6
        )

    def add_nav_button(self, name):
        button = ctk.CTkButton(
            self.sidebar,
            text="   " + name,
            height=38,
            corner_radius=8,
            anchor="w",
            fg_color="transparent",
            hover_color=PANEL_HOVER,
            text_color=MUTED,
            font=(FONT, 12),
            command=lambda: self.show_page(name)
        )

        button.pack(
            fill="x",
            padx=13,
            pady=2
        )

        self.nav_buttons[name] = button

    # ========================================================
    # GITHUB PROFILE AND SIGN OUT
    # ========================================================

    def get_github_user(self):
        self.gh_path = find_github_cli()

        if not self.gh_path:
            return None

        code, output, error = run_command([
            self.gh_path,
            "api",
            "user",
            "--jq",
            "{login: .login, name: .name, avatar: .avatar_url}"
        ])

        if code != 0:
            return None

        try:
            return json.loads(output)
        except json.JSONDecodeError:
            return None

    def refresh_github_profile(self):
        user = self.get_github_user()

        if not user:
            self.github_username = None
            self.github_avatar_url = None
            self.profile_image = None

            self.profile_button.configure(
                text="  Not connected to GitHub",
                image=None
            )
            return

        self.github_username = user.get("login")
        self.github_avatar_url = user.get("avatar")

        self.profile_button.configure(
            text="  @" + self.github_username,
            image=None
        )

        self.load_profile_avatar()

    def load_profile_avatar(self):
        if not PIL_AVAILABLE or not self.github_avatar_url:
            return

        try:
            request = urllib.request.Request(
                self.github_avatar_url,
                headers={"User-Agent": "GitSync"}
            )

            with urllib.request.urlopen(
                request,
                timeout=8
            ) as response:
                image_data = response.read()

            image = Image.open(
                BytesIO(image_data)
            ).convert("RGB")

            self.profile_image = ctk.CTkImage(
                light_image=image,
                dark_image=image,
                size=(36, 36)
            )

            self.profile_button.configure(
                image=self.profile_image,
                text="  @" + self.github_username
            )

        except Exception:
            pass

    def open_profile_menu(self):
        menu = ctk.CTkToplevel(self)
        menu.title("GitHub account")
        menu.geometry("250x155")
        menu.resizable(False, False)
        menu.configure(fg_color=PANEL)
        menu.transient(self)

        if not self.github_username:
            ctk.CTkLabel(
                menu,
                text="Not connected to GitHub",
                text_color=MUTED,
                font=(FONT, 12)
            ).pack(pady=(20, 12))

            ctk.CTkButton(
                menu,
                text="Connect to GitHub",
                fg_color=PURPLE,
                hover_color=PURPLE_HOVER,
                command=lambda: [
                    menu.destroy(),
                    self.show_page("GitHub Connections")
                ]
            ).pack(fill="x", padx=15)

            return

        ctk.CTkLabel(
            menu,
            text="SIGNED IN AS",
            text_color=MUTED,
            font=(FONT, 10, "bold")
        ).pack(pady=(17, 5))

        ctk.CTkLabel(
            menu,
            text="@" + self.github_username,
            text_color=TEXT,
            font=(FONT, 14, "bold")
        ).pack(pady=(0, 12))

        ctk.CTkButton(
            menu,
            text="Sign out",
            fg_color="#382126",
            hover_color="#542A31",
            text_color="#F19AA1",
            command=lambda: [
                menu.destroy(),
                self.sign_out_github()
            ]
        ).pack(fill="x", padx=15, pady=(0, 12))

    def sign_out_github(self):
        if not self.dialog_confirm(
            "Sign out of GitHub?",
            "This will sign GitSync out of your GitHub CLI account.\n\n"
            "Your local repositories and files will not be deleted."
        ):
            return

        if not self.gh_path:
            self.dialog_error(
                "GitHub CLI missing",
                "GitHub CLI could not be found."
            )
            return

        code, output, error = run_command([
            self.gh_path,
            "auth",
            "logout",
            "--hostname",
            "github.com"
        ])

        if code != 0:
            self.dialog_error(
                "Sign out failed",
                error or output or "GitHub sign out failed."
            )
            return

        self.github_username = None
        self.github_avatar_url = None
        self.profile_image = None

        self.profile_button.configure(
            text="  Not connected to GitHub",
            image=None
        )

        self.dialog_success(
            "Signed out",
            "You have been signed out of GitHub."
        )

    # ========================================================
    # MAIN AREA AND TOP BAR
    # ========================================================

    def create_main_area(self):
        self.main_area = ctk.CTkFrame(
            self,
            fg_color=BG,
            corner_radius=0
        )

        self.main_area.grid(
            row=0,
            column=1,
            sticky="nsew"
        )

        self.main_area.grid_columnconfigure(0, weight=1)
        self.main_area.grid_rowconfigure(1, weight=1)

        self.topbar = ctk.CTkFrame(
            self.main_area,
            fg_color=BG,
            height=75,
            corner_radius=0
        )
        self.topbar.grid(
            row=0,
            column=0,
            sticky="ew",
            padx=32
        )

        self.topbar.grid_columnconfigure(0, weight=1)

        self.page_title = ctk.CTkLabel(
            self.topbar,
            text="Overview",
            font=(FONT, 24, "bold"),
            text_color=TEXT
        )
        self.page_title.grid(
            row=0,
            column=0,
            sticky="w",
            pady=20
        )

        self.pull_button = ctk.CTkButton(
            self.topbar,
            text="Pull Changes",
            width=105,
            height=34,
            corner_radius=8,
            fg_color=PANEL,
            hover_color=PANEL_HOVER,
            text_color=TEXT,
            font=(FONT, 10),
            command=self.pull_changes
        )
        self.pull_button.grid(
            row=0,
            column=1,
            padx=(0, 7),
            pady=20
        )

        self.push_button = ctk.CTkButton(
            self.topbar,
            text="Commit & Push",
            width=115,
            height=34,
            corner_radius=8,
            fg_color=PURPLE,
            hover_color=PURPLE_HOVER,
            text_color="white",
            font=(FONT, 10),
            command=self.commit_and_push
        )
        self.push_button.grid(
            row=0,
            column=2,
            padx=(0, 7),
            pady=20
        )

        self.refresh_button = ctk.CTkButton(
            self.topbar,
            text="Refresh",
            width=75,
            height=34,
            corner_radius=8,
            fg_color=PANEL,
            hover_color=PANEL_HOVER,
            text_color=TEXT,
            font=(FONT, 10),
            command=self.refresh_page
        )
        self.refresh_button.grid(
            row=0,
            column=3,
            pady=20
        )

        self.page_container = ctk.CTkFrame(
            self.main_area,
            fg_color="transparent"
        )
        self.page_container.grid(
            row=1,
            column=0,
            sticky="nsew",
            padx=32,
            pady=(0, 25)
        )

        self.page_container.grid_columnconfigure(0, weight=1)
        self.page_container.grid_rowconfigure(0, weight=1)

    # ========================================================
    # REPOSITORY MANAGEMENT
    # ========================================================

    def add_repository(self):
        folder = filedialog.askdirectory(
            title="Select a Git repository"
        )

        if not folder:
            return

        repo = validate_repository(folder)

        if not repo:
            self.dialog_error(
                "Invalid repository",
                "This folder is not a Git repository."
            )
            return

        if repo not in self.repositories:
            self.repositories.append(repo)

        self.update_repository_list()
        self.select_repository(repo)

    def add_repository_path(self, path):
        repo = validate_repository(path)

        if not repo:
            self.dialog_error(
                "Invalid repository",
                "The folder is not a valid Git repository."
            )
            return

        if repo not in self.repositories:
            self.repositories.append(repo)

        self.update_repository_list()
        self.select_repository(repo)

    def update_repository_list(self):
        for widget in self.repo_list.winfo_children():
            widget.destroy()

        self.repo_buttons = {}

        if not self.repositories:
            ctk.CTkLabel(
                self.repo_list,
                text="No repositories added",
                text_color=MUTED,
                font=(FONT, 11)
            ).pack(anchor="w", padx=10, pady=10)

            return

        for repo in self.repositories:
            name = os.path.basename(repo)

            button = ctk.CTkButton(
                self.repo_list,
                text="  " + name,
                height=36,
                corner_radius=7,
                anchor="w",
                fg_color=(
                    PURPLE_SOFT
                    if repo == self.repo_path
                    else "transparent"
                ),
                hover_color=PANEL_HOVER,
                text_color=(
                    "#C8B5FF"
                    if repo == self.repo_path
                    else MUTED
                ),
                font=(FONT, 11),
                command=lambda path=repo: self.select_repository(path)
            )

            button.pack(fill="x", pady=2)
            self.repo_buttons[repo] = button

    def select_repository(self, repo):
        if repo not in self.repositories:
            return

        self.repo_path = repo
        self.history_page = 0

        self.save_settings()
        self.update_repository_list()
        self.show_page(self.current_page)

    # ========================================================
    # NAVIGATION
    # ========================================================

    def show_page(self, page):
        self.current_page = page
        self.page_title.configure(text=page)

        self.save_settings()

        for name, button in self.nav_buttons.items():
            if name == page:
                button.configure(
                    fg_color=PURPLE_SOFT,
                    text_color="#C8B5FF"
                )
            else:
                button.configure(
                    fg_color="transparent",
                    text_color=MUTED
                )

        for widget in self.page_container.winfo_children():
            widget.destroy()

        if page == "Overview":
            self.build_overview()

        elif page == "History":
            self.build_history()

        elif page == "Branches":
            self.build_branches()

        elif page == "GitHub Browser":
            self.build_github_browser()

        elif page == "GitHub Connections":
            self.build_github_connections()

    def refresh_page(self):
        if self.current_page in [
            "GitHub Browser",
            "GitHub Connections"
        ]:
            self.show_page(self.current_page)
            return

        if self.repo_path:
            self.show_page(self.current_page)

    # ========================================================
    # EMPTY STATE AND VALIDATION
    # ========================================================

    def show_no_repository(self):
        panel = ctk.CTkFrame(
            self.page_container,
            fg_color=PANEL,
            corner_radius=14
        )
        panel.pack(fill="both", expand=True)

        ctk.CTkLabel(
            panel,
            text="No repository selected",
            font=(FONT, 22, "bold"),
            text_color=TEXT
        ).pack(pady=(110, 10))

        ctk.CTkLabel(
            panel,
            text="Add a repository to see its dashboard, commits and branches.",
            font=(FONT, 12),
            text_color=MUTED
        ).pack(pady=5)

        ctk.CTkButton(
            panel,
            text="+ Add Repository",
            width=170,
            height=40,
            fg_color=PURPLE,
            hover_color=PURPLE_HOVER,
            command=self.add_repository
        ).pack(pady=20)

    def has_repository(self):
        if not self.repo_path:
            self.show_no_repository()
            return False

        if not os.path.isdir(self.repo_path):
            self.dialog_warning(
                "Repository unavailable",
                "The selected repository folder could not be found."
            )

            if self.repo_path in self.repositories:
                self.repositories.remove(self.repo_path)

            self.repo_path = None
            self.save_settings()
            self.update_repository_list()
            self.show_no_repository()
            return False

        if not validate_repository(self.repo_path):
            self.dialog_warning(
                "Repository unavailable",
                "This folder is no longer a valid Git repository."
            )
            return False

        return True

    # ========================================================
    # GIT PUSH AND PULL
    # ========================================================

    def commit_and_push(self):
        if not self.has_repository():
            return

        repo = self.repo_path

        code, status, error = run_git(
            repo,
            "status",
            "--porcelain"
        )

        if code != 0:
            self.dialog_error(
                "Git status failed",
                error or "Could not check repository changes."
            )
            return

        if status:
            dialog = ctk.CTkInputDialog(
                text="Enter a commit message:",
                title="Commit changes"
            )

            message = dialog.get_input()

            if message is None:
                return

            message = message.strip()

            if not message:
                self.dialog_warning(
                    "Commit message required",
                    "Enter a message before committing."
                )
                return

            code, output, error = run_git(
                repo,
                "add",
                "-A"
            )

            if code != 0:
                self.dialog_error(
                    "Could not stage changes",
                    error or output
                )
                return

            code, output, error = run_git(
                repo,
                "commit",
                "-m",
                message
            )

            if code != 0:
                self.dialog_error(
                    "Commit failed",
                    error or output
                )
                return

        code, remote, error = run_git(
            repo,
            "remote",
            "get-url",
            "origin"
        )

        if code != 0:
            self.dialog_error(
                "No GitHub remote",
                "This repository does not have an origin remote.\n\n"
                "Clone it from GitHub or configure its origin remote "
                "before pushing."
            )
            return

        branch = get_branch(repo)

        if branch == "Unknown":
            self.dialog_error(
                "No current branch",
                "Git could not determine the current branch."
            )
            return

        code, upstream, error = run_git(
            repo,
            "rev-parse",
            "--abbrev-ref",
            "--symbolic-full-name",
            "@{u}"
        )

        if code == 0:
            code, output, error = run_git(
                repo,
                "push"
            )
        else:
            code, output, error = run_git(
                repo,
                "push",
                "--set-upstream",
                "origin",
                branch
            )

        if code != 0:
            self.dialog_error(
                "Push failed",
                error or output or
                "Git could not push your changes to GitHub."
            )
            return

        self.dialog_success(
            "Push successful",
            "Your committed changes have been pushed to GitHub."
        )

        self.show_page(self.current_page)

    def pull_changes(self):
        if not self.has_repository():
            return

        repo = self.repo_path

        code, remote, error = run_git(
            repo,
            "remote",
            "get-url",
            "origin"
        )

        if code != 0:
            self.dialog_error(
                "No GitHub remote",
                "This repository does not have an origin remote."
            )
            return

        code, status, error = run_git(
            repo,
            "status",
            "--porcelain"
        )

        if code != 0:
            self.dialog_error(
                "Could not check repository",
                error or "Git could not check the repository status."
            )
            return

        if status:
            self.dialog_warning(
                "Uncommitted changes",
                "You have local changes that have not been committed.\n\n"
                "Commit or safely store those changes before pulling."
            )
            return

        code, output, error = run_git(
            repo,
            "pull",
            "--ff-only",
            timeout=180
        )

        if code != 0:
            self.dialog_error(
                "Pull failed",
                (error or output or "Git could not pull changes.")
                + "\n\nYour local branch may have diverged from GitHub. "
                "No automatic merge was attempted."
            )
            return

        self.dialog_success(
            "Pull successful",
            output or "Your repository is up to date."
        )

        self.show_page(self.current_page)

    # ========================================================
    # OVERVIEW
    # ========================================================

    def create_stat_card(
        self,
        parent,
        title,
        value,
        description
    ):
        card = ctk.CTkFrame(
            parent,
            fg_color=PANEL,
            corner_radius=12,
            border_width=1,
            border_color=BORDER
        )

        ctk.CTkLabel(
            card,
            text=title,
            text_color=MUTED,
            font=(FONT, 11)
        ).pack(anchor="w", padx=15, pady=(15, 5))

        ctk.CTkLabel(
            card,
            text=str(value),
            text_color=TEXT,
            font=(FONT, 25, "bold")
        ).pack(anchor="w", padx=15, pady=2)

        ctk.CTkLabel(
            card,
            text=description,
            text_color=MUTED,
            font=(FONT, 10)
        ).pack(anchor="w", padx=15, pady=(3, 15))

        return card

    def build_overview(self):
        if not self.has_repository():
            return

        repo = self.repo_path
        commits = get_commit_count(repo)
        branches = get_branches(repo)
        changed = get_changed_files(repo)
        branch = get_branch(repo)
        history = get_history(repo, 1)

        root = ctk.CTkFrame(
            self.page_container,
            fg_color="transparent"
        )
        root.pack(fill="both", expand=True)

        ctk.CTkLabel(
            root,
            text="Repository overview and latest activity.",
            font=(FONT, 12),
            text_color=MUTED
        ).pack(anchor="w", pady=(0, 20))

        banner = ctk.CTkFrame(
            root,
            fg_color=PANEL,
            corner_radius=12,
            border_width=1,
            border_color=BORDER
        )
        banner.pack(fill="x", pady=(0, 18))

        ctk.CTkLabel(
            banner,
            text="SELECTED REPOSITORY",
            font=(FONT, 10, "bold"),
            text_color=MUTED
        ).pack(anchor="w", padx=17, pady=(14, 5))

        ctk.CTkLabel(
            banner,
            text=os.path.basename(repo),
            font=(FONT, 19, "bold"),
            text_color=TEXT
        ).pack(anchor="w", padx=17)

        ctk.CTkLabel(
            banner,
            text=repo,
            font=(FONT, 10),
            text_color=MUTED
        ).pack(anchor="w", padx=17, pady=(3, 14))

        stats = ctk.CTkFrame(
            root,
            fg_color="transparent"
        )
        stats.pack(fill="x", pady=(0, 22))

        for i in range(4):
            stats.grid_columnconfigure(i, weight=1)

        values = [
            ("Commits", commits, "Total commits"),
            ("Branches", len(branches), "Local branches"),
            ("Changed files", changed, "Uncommitted changes"),
            ("Current branch", branch, "Active branch")
        ]

        for i, (title, value, description) in enumerate(values):
            card = self.create_stat_card(
                stats,
                title,
                value,
                description
            )

            card.grid(
                row=0,
                column=i,
                sticky="nsew",
                padx=(0 if i == 0 else 6, 6 if i < 3 else 0)
            )

        ctk.CTkLabel(
            root,
            text="Latest activity",
            font=(FONT, 16, "bold"),
            text_color=TEXT
        ).pack(anchor="w", pady=(0, 10))

        activity = ctk.CTkFrame(
            root,
            fg_color=PANEL,
            corner_radius=12,
            border_width=1,
            border_color=BORDER
        )
        activity.pack(fill="x")

        if history:
            commit = history[0]

            ctk.CTkLabel(
                activity,
                text=commit["message"],
                font=(FONT, 13, "bold"),
                text_color=TEXT
            ).pack(anchor="w", padx=17, pady=(15, 5))

            ctk.CTkLabel(
                activity,
                text=(
                    commit["author"]
                    + "  ·  "
                    + format_date(commit["date"])
                    + "  ·  "
                    + commit["short_id"]
                ),
                font=(FONT, 10),
                text_color=MUTED
            ).pack(anchor="w", padx=17, pady=(0, 15))

        else:
            ctk.CTkLabel(
                activity,
                text="No commits have been made yet.",
                text_color=MUTED,
                font=(FONT, 12)
            ).pack(anchor="w", padx=17, pady=18)

        ctk.CTkButton(
            root,
            text="View commit history  →",
            height=36,
            fg_color=PURPLE_SOFT,
            hover_color=PANEL_HOVER,
            text_color="#C8B5FF",
            command=lambda: self.show_page("History")
        ).pack(anchor="w", pady=17)

    # ========================================================
    # COMMIT HISTORY
    # ========================================================

    def build_history(self):
        if not self.has_repository():
            return

        root = ctk.CTkFrame(
            self.page_container,
            fg_color="transparent"
        )
        root.pack(fill="both", expand=True)

        commits = get_history(self.repo_path, 1000)
        total = len(commits)

        pages = max(
            1,
            (total + self.commits_per_page - 1)
            // self.commits_per_page
        )

        self.history_page = min(
            self.history_page,
            pages - 1
        )

        start = self.history_page * self.commits_per_page
        visible = commits[
            start:start + self.commits_per_page
        ]

        ctk.CTkLabel(
            root,
            text="Recent commits for "
            + os.path.basename(self.repo_path),
            font=(FONT, 12),
            text_color=MUTED
        ).pack(anchor="w", pady=(0, 17))

        history_list = ctk.CTkScrollableFrame(
            root,
            fg_color="transparent"
        )
        history_list.pack(fill="both", expand=True)

        if not visible:
            ctk.CTkLabel(
                history_list,
                text="No commits found.",
                text_color=MUTED
            ).pack(pady=40)

        for commit in visible:
            row = ctk.CTkFrame(
                history_list,
                fg_color=PANEL,
                corner_radius=9,
                border_width=1,
                border_color=BORDER
            )
            row.pack(fill="x", pady=4)

            ctk.CTkLabel(
                row,
                text=commit["message"],
                text_color=TEXT,
                font=(FONT, 12, "bold"),
                wraplength=650,
                justify="left"
            ).pack(anchor="w", padx=15, pady=(12, 4))

            ctk.CTkLabel(
                row,
                text=(
                    commit["short_id"]
                    + "   ·   "
                    + commit["author"]
                    + "   ·   "
                    + format_date(commit["date"])
                ),
                text_color=MUTED,
                font=(FONT, 10)
            ).pack(anchor="w", padx=15, pady=(0, 12))

        pagination = ctk.CTkFrame(
            root,
            fg_color="transparent"
        )
        pagination.pack(fill="x", pady=(12, 0))

        ctk.CTkButton(
            pagination,
            text="← Previous",
            width=105,
            height=34,
            fg_color=PANEL,
            hover_color=PANEL_HOVER,
            text_color=TEXT,
            state=(
                "normal" if self.history_page > 0
                else "disabled"
            ),
            command=lambda: self.change_history_page(-1)
        ).pack(side="left")

        ctk.CTkLabel(
            pagination,
            text=f"Page {self.history_page + 1} of {pages}",
            text_color=MUTED,
            font=(FONT, 11)
        ).pack(side="left", expand=True)

        ctk.CTkButton(
            pagination,
            text="Next →",
            width=105,
            height=34,
            fg_color=PURPLE,
            hover_color=PURPLE_HOVER,
            state=(
                "normal"
                if self.history_page < pages - 1
                else "disabled"
            ),
            command=lambda: self.change_history_page(1)
        ).pack(side="right")

    def change_history_page(self, direction):
        self.history_page += direction
        self.show_page("History")

    # ========================================================
    # BRANCH MANAGEMENT
    # ========================================================

    def build_branches(self):
        if not self.has_repository():
            return

        root = ctk.CTkFrame(
            self.page_container,
            fg_color="transparent"
        )
        root.pack(fill="both", expand=True)

        current = get_branch(self.repo_path)

        ctk.CTkLabel(
            root,
            text="Current branch: " + current,
            text_color=GREEN,
            font=(FONT, 15, "bold")
        ).pack(anchor="w", pady=(0, 15))

        create_panel = ctk.CTkFrame(
            root,
            fg_color=PANEL,
            corner_radius=11
        )
        create_panel.pack(fill="x", pady=(0, 17))

        ctk.CTkLabel(
            create_panel,
            text="Create a branch",
            font=(FONT, 14, "bold"),
            text_color=TEXT
        ).pack(anchor="w", padx=15, pady=(13, 8))

        create_row = ctk.CTkFrame(
            create_panel,
            fg_color="transparent"
        )
        create_row.pack(fill="x", padx=13, pady=(0, 13))

        self.branch_entry = ctk.CTkEntry(
            create_row,
            placeholder_text="Enter new branch name...",
            height=36,
            fg_color=BG,
            border_color=BORDER,
            text_color=TEXT
        )
        self.branch_entry.pack(
            side="left",
            fill="x",
            expand=True,
            padx=(0, 9)
        )

        ctk.CTkButton(
            create_row,
            text="Create branch",
            width=120,
            height=36,
            fg_color=PURPLE,
            hover_color=PURPLE_HOVER,
            command=self.create_branch
        ).pack(side="right")

        ctk.CTkLabel(
            root,
            text="All local branches",
            font=(FONT, 15, "bold"),
            text_color=TEXT
        ).pack(anchor="w", pady=(0, 9))

        self.branch_list = ctk.CTkScrollableFrame(
            root,
            fg_color="transparent"
        )
        self.branch_list.pack(fill="both", expand=True)

        self.populate_branch_list()

    def populate_branch_list(self):
        for widget in self.branch_list.winfo_children():
            widget.destroy()

        branches = get_branches(self.repo_path)
        current = get_branch(self.repo_path)

        for branch in branches:
            row = ctk.CTkFrame(
                self.branch_list,
                fg_color=PANEL,
                corner_radius=9,
                border_width=1,
                border_color=BORDER
            )
            row.pack(fill="x", pady=4)

            ctk.CTkLabel(
                row,
                text=branch + (
                    "  (CURRENT)" if branch == current else ""
                ),
                text_color=GREEN if branch == current else TEXT,
                font=(FONT, 12, "bold")
            ).pack(side="left", padx=14, pady=13)

            if branch != current:
                ctk.CTkButton(
                    row,
                    text="Switch",
                    width=72,
                    height=29,
                    fg_color=PURPLE_SOFT,
                    hover_color=PANEL_HOVER,
                    text_color="#C8B5FF",
                    command=lambda b=branch: self.switch_branch(b)
                ).pack(side="right", padx=5)

                ctk.CTkButton(
                    row,
                    text="Delete",
                    width=70,
                    height=29,
                    fg_color="#382126",
                    hover_color="#542A31",
                    text_color="#F19AA1",
                    command=lambda b=branch: self.delete_branch(b)
                ).pack(side="right", padx=(5, 12))

    def create_branch(self):
        if not self.has_repository():
            return

        name = self.branch_entry.get().strip()

        if not name:
            self.dialog_warning(
                "Branch name required",
                "Please enter a branch name."
            )
            return

        code, output, error = run_git(
            self.repo_path,
            "check-ref-format",
            "--branch",
            name
        )

        if code != 0:
            self.dialog_error(
                "Invalid branch name",
                error or "Git does not accept that branch name."
            )
            return

        code, output, error = run_git(
            self.repo_path,
            "branch",
            name
        )

        if code != 0:
            self.dialog_error(
                "Could not create branch",
                error or output
            )
            return

        self.dialog_success(
            "Branch created",
            "Branch '" + name + "' was created."
        )

        self.show_page("Branches")

    def switch_branch(self, branch):
        if not self.has_repository():
            return

        if get_changed_files(self.repo_path) > 0:
            if not self.dialog_confirm(
                "Uncommitted changes",
                "You have uncommitted changes. Git may refuse "
                "to switch if they conflict with the target branch.\n\n"
                "Attempt the switch?"
            ):
                return

        code, output, error = run_git(
            self.repo_path,
            "switch",
            branch
        )

        if code != 0:
            self.dialog_error(
                "Could not switch branch",
                error or output
            )
            return

        self.dialog_success(
            "Branch switched",
            "You are now on '" + branch + "'."
        )

        self.show_page("Branches")

    def delete_branch(self, branch):
        if not self.has_repository():
            return

        if not self.dialog_confirm(
            "Delete branch?",
            "Delete '" + branch + "'?\n\n"
            "Git will refuse if it contains unmerged commits."
        ):
            return

        code, output, error = run_git(
            self.repo_path,
            "branch",
            "-d",
            branch
        )

        if code != 0:
            self.dialog_error(
                "Could not delete branch",
                error or output
            )
            return

        self.dialog_success(
            "Branch deleted",
            "Branch '" + branch + "' was deleted."
        )

        self.show_page("Branches")

    # ========================================================
    # GITHUB CONNECTIONS PAGE
    # ========================================================

    def build_github_connections(self):
        root = ctk.CTkFrame(
            self.page_container,
            fg_color="transparent"
        )
        root.pack(fill="both", expand=True)

        ctk.CTkLabel(
            root,
            text="Connect and manage your GitHub account.",
            font=(FONT, 12),
            text_color=MUTED
        ).pack(anchor="w", pady=(0, 20))

        panel = ctk.CTkFrame(
            root,
            fg_color=PANEL,
            corner_radius=14,
            border_width=1,
            border_color=BORDER
        )
        panel.pack(fill="x")

        ctk.CTkLabel(
            panel,
            text="GITHUB ACCOUNT",
            font=(FONT, 11, "bold"),
            text_color=MUTED
        ).pack(anchor="w", padx=20, pady=(20, 10))

        ctk.CTkLabel(
            panel,
            text="GitHub",
            font=(FONT, 23, "bold"),
            text_color=TEXT
        ).pack(anchor="w", padx=20)

        self.connection_status = ctk.CTkLabel(
            panel,
            text="Checking connection...",
            font=(FONT, 12),
            text_color=MUTED
        )
        self.connection_status.pack(
            anchor="w",
            padx=20,
            pady=(8, 4)
        )

        self.connection_username = ctk.CTkLabel(
            panel,
            text="",
            font=(FONT, 11),
            text_color=GREEN
        )
        self.connection_username.pack(
            anchor="w",
            padx=20,
            pady=(0, 20)
        )

        buttons = ctk.CTkFrame(
            panel,
            fg_color="transparent"
        )
        buttons.pack(
            fill="x",
            padx=20,
            pady=(0, 20)
        )

        ctk.CTkButton(
            buttons,
            text="Connect to GitHub",
            width=155,
            height=38,
            fg_color=PURPLE,
            hover_color=PURPLE_HOVER,
            command=self.connect_github
        ).pack(side="left", padx=(0, 10))

        ctk.CTkButton(
            buttons,
            text="Refresh status",
            width=120,
            height=38,
            fg_color=PANEL_HOVER,
            hover_color=BORDER,
            text_color=TEXT,
            command=self.refresh_connection_status
        ).pack(side="left")

        self.refresh_connection_status()

    def refresh_connection_status(self):
        self.gh_path = find_github_cli()

        if not self.gh_path:
            self.connection_status.configure(
                text="GitHub CLI is not installed",
                text_color=RED
            )
            self.connection_username.configure(text="")
            return

        code, output, error = run_command([
            self.gh_path,
            "auth",
            "status"
        ])

        if code != 0:
            self.connection_status.configure(
                text="Not connected to GitHub",
                text_color=MUTED
            )
            self.connection_username.configure(text="")
            return

        user = self.get_github_user()

        if not user:
            self.connection_status.configure(
                text="Could not verify GitHub account",
                text_color=RED
            )
            self.connection_username.configure(text="")
            return

        self.connection_status.configure(
            text="Successfully connected",
            text_color=GREEN
        )

        self.connection_username.configure(
            text="Signed in as @" + user["login"]
        )

        self.refresh_github_profile()

    def connect_github(self):
        self.gh_path = find_github_cli()

        if not self.gh_path:
            self.dialog_error(
                "GitHub CLI missing",
                "GitHub CLI could not be found."
            )
            return

        code, output, error = run_command([
            self.gh_path,
            "auth",
            "status"
        ])

        if code == 0:
            self.refresh_connection_status()
            self.dialog_info(
                "Already connected",
                "Your GitHub account is already connected."
            )
            return

        try:
            popen_options = {}

            if os.name == "nt":
                popen_options["creationflags"] = (
                    subprocess.CREATE_NEW_CONSOLE
                )

            subprocess.Popen(
                [
                    self.gh_path,
                    "auth",
                    "login",
                    "--web"
                ],
                **popen_options
            )

            self.dialog_info(
                "GitHub login started",
                "Follow the instructions in the terminal and your browser "
                "to sign in.\n\n"
                "Return to GitSync and click Refresh status."
            )

        except OSError as error:
            self.dialog_error(
                "GitHub connection error",
                str(error)
            )

    # ========================================================
    # GITHUB REPOSITORY BROWSER
    # ========================================================

    def build_github_browser(self):
        root = ctk.CTkFrame(
            self.page_container,
            fg_color="transparent"
        )
        root.pack(fill="both", expand=True)

        ctk.CTkLabel(
            root,
            text="Browse and manage repositories from your GitHub account.",
            font=(FONT, 12),
            text_color=MUTED
        ).pack(anchor="w", pady=(0, 15))

        toolbar = ctk.CTkFrame(
            root,
            fg_color="transparent"
        )
        toolbar.pack(fill="x", pady=(0, 12))

        self.browser_search = ctk.CTkEntry(
            toolbar,
            placeholder_text="Search your repositories...",
            height=39,
            fg_color=PANEL,
            border_color=BORDER,
            text_color=TEXT
        )
        self.browser_search.pack(
            side="left",
            fill="x",
            expand=True,
            padx=(0, 10)
        )

        self.browser_search.bind(
            "<KeyRelease>",
            lambda event: self.filter_github_repositories()
        )

        ctk.CTkButton(
            toolbar,
            text="Refresh",
            width=90,
            height=39,
            fg_color=PANEL,
            hover_color=PANEL_HOVER,
            text_color=TEXT,
            command=self.load_github_repositories
        ).pack(side="right")

        self.browser_account = ctk.CTkLabel(
            root,
            text="Loading repositories...",
            font=(FONT, 11),
            text_color=MUTED
        )
        self.browser_account.pack(
            anchor="w",
            pady=(0, 10)
        )

        self.browser_list = ctk.CTkScrollableFrame(
            root,
            fg_color="transparent"
        )
        self.browser_list.pack(
            fill="both",
            expand=True
        )

        self.github_repositories = []
        self.filtered_github_repositories = []

        self.load_github_repositories()

    def load_github_repositories(self):
        self.gh_path = find_github_cli()

        if not self.gh_path:
            self.browser_account.configure(
                text="GitHub CLI could not be found.",
                text_color=RED
            )
            return

        self.browser_account.configure(
            text="Loading repositories...",
            text_color=MUTED
        )

        code, output, error = run_command([
            self.gh_path,
            "repo",
            "list",
            "--limit",
            "100",
            "--json",
            "name,description,isPrivate,updatedAt,url"
        ], timeout=30)

        if code != 0:
            self.browser_account.configure(
                text="Could not load repositories. Check your login.",
                text_color=RED
            )
            self.dialog_error(
                "Could not load repositories",
                error or output
            )
            return

        try:
            self.github_repositories = json.loads(output)
        except json.JSONDecodeError:
            self.dialog_error(
                "GitHub response error",
                "GitHub returned invalid repository data."
            )
            return

        self.filter_github_repositories()

        user = self.get_github_user()
        username = user["login"] if user else None

        self.browser_account.configure(
            text=(
                f"Showing {len(self.github_repositories)} repositories"
                + (f" for @{username}" if username else "")
            ),
            text_color=GREEN
        )

    def filter_github_repositories(self):
        if not hasattr(self, "github_repositories"):
            return

        search = self.browser_search.get().strip().lower()

        self.filtered_github_repositories = [
            repo for repo in self.github_repositories
            if search in repo.get("name", "").lower()
            or search in (repo.get("description") or "").lower()
        ]

        self.display_github_repositories()

    def display_github_repositories(self):
        for widget in self.browser_list.winfo_children():
            widget.destroy()

        if not self.filtered_github_repositories:
            ctk.CTkLabel(
                self.browser_list,
                text="No repositories found.",
                text_color=MUTED,
                font=(FONT, 13)
            ).pack(pady=40)
            return

        for repo in self.filtered_github_repositories:
            self.create_github_repository_card(repo)

    def find_local_repository(self, repo):
        target_url = repo.get("url", "").rstrip("/").lower()

        for local_path in self.repositories:
            if not os.path.isdir(local_path):
                continue

            code, remote, error = run_git(
                local_path,
                "remote",
                "get-url",
                "origin"
            )

            if code == 0:
                remote = remote.removesuffix(".git").rstrip("/").lower()

                if remote == target_url:
                    return local_path

        return None

    def create_github_repository_card(self, repo):
        card = ctk.CTkFrame(
            self.browser_list,
            fg_color=PANEL,
            corner_radius=12,
            border_width=1,
            border_color=BORDER
        )
        card.pack(fill="x", pady=5, padx=2)

        top = ctk.CTkFrame(
            card,
            fg_color="transparent"
        )
        top.pack(fill="x", padx=16, pady=(14, 4))

        ctk.CTkLabel(
            top,
            text=repo.get("name", "Unknown"),
            font=(FONT, 15, "bold"),
            text_color=TEXT
        ).pack(side="left")

        private = repo.get("isPrivate", False)

        ctk.CTkLabel(
            top,
            text="PRIVATE" if private else "PUBLIC",
            font=(FONT, 9, "bold"),
            text_color="#C8B5FF" if private else GREEN,
            fg_color="#29213E" if private else "#19382E",
            corner_radius=5
        ).pack(side="right")

        ctk.CTkLabel(
            card,
            text=repo.get("description") or "No description provided.",
            font=(FONT, 11),
            text_color=MUTED,
            wraplength=650,
            justify="left"
        ).pack(anchor="w", padx=16, pady=(4, 9))

        updated = repo.get("updatedAt", "")[:10]

        ctk.CTkLabel(
            card,
            text="Last updated: " + (updated or "Unknown"),
            font=(FONT, 9),
            text_color=MUTED
        ).pack(anchor="w", padx=16, pady=(0, 10))

        buttons = ctk.CTkFrame(
            card,
            fg_color="transparent"
        )
        buttons.pack(
            fill="x",
            padx=13,
            pady=(0, 13)
        )

        local = self.find_local_repository(repo)

        ctk.CTkButton(
            buttons,
            text="Open" if local else "Clone",
            width=90,
            height=31,
            fg_color=PURPLE,
            hover_color=PURPLE_HOVER,
            command=lambda r=repo: (
                self.open_github_repository(r)
                if self.find_local_repository(r)
                else self.clone_github_repository(r)
            )
        ).pack(side="left", padx=(0, 8))

        url = repo.get("url", "")

        if url:
            ctk.CTkButton(
                buttons,
                text="View on GitHub ↗",
                width=125,
                height=31,
                fg_color="transparent",
                hover_color=PANEL_HOVER,
                text_color="#C8B5FF",
                command=lambda u=url: self.open_url(u)
            ).pack(side="right")

    def open_github_repository(self, repo):
        local = self.find_local_repository(repo)

        if not local:
            self.dialog_info(
                "Repository not cloned",
                "Use Clone to download this repository first."
            )
            return

        self.select_repository(local)

        self.dialog_success(
            "Repository opened",
            repo["name"] + " has been opened in GitSync."
        )

    def clone_github_repository(self, repo):
        existing = self.find_local_repository(repo)

        if existing:
            self.select_repository(existing)
            self.dialog_info(
                "Already cloned",
                "This repository is already downloaded."
            )
            return

        destination = filedialog.askdirectory(
            title="Choose where to clone the repository"
        )

        if not destination:
            return

        folder_name = repo["name"]
        clone_path = os.path.join(destination, folder_name)

        if os.path.exists(clone_path):
            self.dialog_error(
                "Folder already exists",
                "A folder with that repository name already exists."
            )
            return

        self.gh_path = find_github_cli()

        if not self.gh_path:
            self.dialog_error(
                "GitHub CLI missing",
                "GitHub CLI could not be found."
            )
            return

        code, output, error = run_command([
            self.gh_path,
            "repo",
            "clone",
            repo["url"],
            clone_path
        ], timeout=300)

        if code != 0:
            self.dialog_error(
                "Clone failed",
                error or output
            )
            return

        self.add_repository_path(clone_path)

        self.dialog_success(
            "Repository cloned",
            repo["name"] + " has been downloaded and added to GitSync."
        )

    def open_url(self, url):
        import webbrowser
        webbrowser.open(url)


# ============================================================
# START GITSYNC
# ============================================================

if __name__ == "__main__":
    app = GitSyncApp()
    app.mainloop()
