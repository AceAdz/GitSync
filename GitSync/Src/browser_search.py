
import os
import json
import shutil
import subprocess
import customtkinter as ctk
from tkinter import filedialog

BG = "#111116"
PANEL = "#1D1D27"
PANEL_HOVER = "#292936"
BORDER = "#30303D"
TEXT = "#F4F4F8"
MUTED = "#9292A5"
PURPLE = "#8B5CF6"
PURPLE_HOVER = "#7545DF"
GREEN = "#35C98A"
RED = "#F16C75"
FONT = "Segoe UI"


class GitHubBrowserPage(ctk.CTkFrame):

    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")

        self.app = app
        self.repositories = []
        self.filtered_repositories = []

        self.gh_path = self.find_github_cli()

        self.create_page()
        self.load_repositories()

    def find_github_cli(self):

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

    def create_page(self):

        ctk.CTkLabel(
            self,
            text="Browse and manage repositories from your GitHub account.",
            font=(FONT, 12),
            text_color=MUTED
        ).pack(anchor="w", pady=(0, 18))

        toolbar = ctk.CTkFrame(
            self,
            fg_color="transparent"
        )
        toolbar.pack(fill="x", pady=(0, 15))

        self.search_entry = ctk.CTkEntry(
            toolbar,
            placeholder_text="Search your repositories...",
            height=39,
            fg_color=PANEL,
            border_color=BORDER,
            text_color=TEXT,
            corner_radius=9
        )
        self.search_entry.pack(
            side="left",
            fill="x",
            expand=True,
            padx=(0, 10)
        )

        self.search_entry.bind(
            "<KeyRelease>",
            lambda event: self.filter_repositories()
        )

        ctk.CTkButton(
            toolbar,
            text="Refresh",
            width=90,
            height=39,
            fg_color=PANEL,
            hover_color=PANEL_HOVER,
            text_color=TEXT,
            command=self.load_repositories
        ).pack(side="right")

        self.account_label = ctk.CTkLabel(
            self,
            text="Loading GitHub repositories...",
            font=(FONT, 11),
            text_color=MUTED
        )
        self.account_label.pack(anchor="w", pady=(0, 12))

        self.repository_list = ctk.CTkScrollableFrame(
            self,
            fg_color="transparent",
            corner_radius=0
        )
        self.repository_list.pack(
            fill="both",
            expand=True
        )

    def load_repositories(self):

        self.gh_path = self.find_github_cli()

        if not self.gh_path:
            self.account_label.configure(
                text="GitHub CLI could not be found.",
                text_color=RED
            )
            return

        self.account_label.configure(
            text="Loading repositories...",
            text_color=MUTED
        )

        try:
            result = subprocess.run(
                [
                    self.gh_path,
                    "repo",
                    "list",
                    "--limit",
                    "100",
                    "--json",
                    "name,description,isPrivate,updatedAt,url"
                ],
                capture_output=True,
                text=True,
                timeout=30
            )

            if result.returncode != 0:
                self.account_label.configure(
                    text="Could not load repositories. Check your GitHub login.",
                    text_color=RED
                )

                self.app.dialog_error(
                    "Could not load repositories",
                    result.stderr.strip() or
                    "GitHub CLI could not retrieve your repositories."
                )
                return

            self.repositories = json.loads(result.stdout)

            self.filter_repositories()

            account = subprocess.run(
                [
                    self.gh_path,
                    "api",
                    "user",
                    "--jq",
                    ".login"
                ],
                capture_output=True,
                text=True,
                timeout=15
            )

            username = account.stdout.strip()

            self.account_label.configure(
                text=f"Showing {len(self.repositories)} repositories"
                + (f" for @{username}" if username else ""),
                text_color=GREEN
            )

        except (subprocess.TimeoutExpired, OSError, json.JSONDecodeError) as error:

            self.account_label.configure(
                text="Unable to retrieve repositories.",
                text_color=RED
            )

            self.app.dialog_error(
                "GitHub Browser Error",
                str(error)
            )

    def filter_repositories(self):

        search = self.search_entry.get().strip().lower()

        self.filtered_repositories = [
            repo for repo in self.repositories
            if search in repo.get("name", "").lower()
        ]

        self.display_repositories()

    def display_repositories(self):

        for widget in self.repository_list.winfo_children():
            widget.destroy()

        if not self.filtered_repositories:

            ctk.CTkLabel(
                self.repository_list,
                text="No repositories found.",
                text_color=MUTED,
                font=(FONT, 13)
            ).pack(pady=40)

            return

        for repo in self.filtered_repositories:

            self.create_repository_card(repo)

    def create_repository_card(self, repo):

        card = ctk.CTkFrame(
            self.repository_list,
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

        name = repo.get("name", "Unknown")

        ctk.CTkLabel(
            top,
            text=name,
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
        ).pack(side="right", padx=(5, 0))

        description = repo.get("description") or "No description provided."

        ctk.CTkLabel(
            card,
            text=description,
            font=(FONT, 11),
            text_color=MUTED,
            wraplength=650,
            justify="left"
        ).pack(anchor="w", padx=16, pady=(4, 9))

        updated = repo.get("updatedAt", "")

        if updated:
            updated = updated[:10]

        ctk.CTkLabel(
            card,
            text=f"Last updated: {updated or 'Unknown'}",
            font=(FONT, 9),
            text_color=MUTED
        ).pack(anchor="w", padx=16, pady=(0, 10))

        buttons = ctk.CTkFrame(
            card,
            fg_color="transparent"
        )
        buttons.pack(fill="x", padx=13, pady=(0, 13))

        ctk.CTkButton(
            buttons,
            text="Clone",
            width=90,
            height=31,
            fg_color=PURPLE,
            hover_color=PURPLE_HOVER,
            command=lambda r=repo: self.clone_repository(r)
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            buttons,
            text="Open",
            width=90,
            height=31,
            fg_color=PANEL_HOVER,
            hover_color=BORDER,
            text_color=TEXT,
            command=lambda r=repo: self.open_repository(r)
        ).pack(side="left")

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

    def open_url(self, url):

        import webbrowser
        webbrowser.open(url)

    def find_local_repository(self, repo):

        target_url = repo.get("url", "").rstrip("/").lower()

        for local_path in self.app.repositories:

            if not os.path.isdir(local_path):
                continue

            try:
                result = subprocess.run(
                    [
                        "git",
                        "-C",
                        local_path,
                        "remote",
                        "get-url",
                        "origin"
                    ],
                    capture_output=True,
                    text=True,
                    timeout=10
                )

                if result.returncode == 0:

                    remote = result.stdout.strip()
                    remote = remote.removesuffix(".git").rstrip("/").lower()

                    if remote == target_url:
                        return local_path

            except (subprocess.TimeoutExpired, OSError):
                pass

        return None

    def open_repository(self, repo):

        local_path = self.find_local_repository(repo)

        if not local_path:
            self.app.dialog_info(
                "Repository not cloned",
                "This repository is not currently downloaded "
                "on your computer.\n\nUse Clone to download it first."
            )
            return

        self.app.select_repository(local_path)

        self.app.dialog_success(
            "Repository opened",
            f"{repo['name']} has been opened in GitSync."
        )

    def clone_repository(self, repo):

        existing = self.find_local_repository(repo)

        if existing:
            self.app.dialog_info(
                "Already cloned",
                "This repository is already downloaded on your computer."
            )
            self.app.select_repository(existing)
            return

        destination = filedialog.askdirectory(
            title="Choose where to clone the repository"
        )

        if not destination:
            return

        folder_name = repo["name"]
        clone_path = os.path.join(destination, folder_name)

        if os.path.exists(clone_path):
            self.app.dialog_error(
                "Folder already exists",
                "A folder with that repository name already exists "
                "in the selected location."
            )
            return

        try:
            result = subprocess.run(
                [
                    self.gh_path,
                    "repo",
                    "clone",
                    repo["url"],
                    clone_path
                ],
                capture_output=True,
                text=True,
                timeout=300
            )

            if result.returncode != 0:
                self.app.dialog_error(
                    "Clone failed",
                    result.stderr.strip() or
                    "GitHub could not clone this repository."
                )
                return

            self.app.add_repository_path(clone_path)

            self.app.dialog_success(
                "Repository cloned",
                f"{repo['name']} has been downloaded and added to GitSync."
            )

        except (subprocess.TimeoutExpired, OSError) as error:
            self.app.dialog_error(
                "Clone error",
                str(error)
            )
