
import os
import shutil
import subprocess
import customtkinter as ctk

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


class GitHubConnectionsPage(ctk.CTkFrame):

    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")

        self.app = app
        self.gh_path = self.find_github_cli()

        self.create_page()
        self.refresh_status()

    def find_github_cli(self):
        # First, check Windows PATH.
        found = shutil.which("gh") or shutil.which("gh.exe")

        if found:
            return found

        # Check common Windows installation locations.
        candidates = [
            r"C:\Program Files\GitHub CLI\gh.exe",
            os.path.join(
                os.environ.get("LOCALAPPDATA", ""),
                "Programs",
                "GitHub CLI",
                "gh.exe"
            ),
            os.path.join(
                os.environ.get("ProgramFiles", r"C:\Program Files"),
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
            text="Connect and manage your GitHub account.",
            font=(FONT, 12),
            text_color=MUTED
        ).pack(anchor="w", pady=(0, 20))

        panel = ctk.CTkFrame(
            self,
            fg_color=PANEL,
            corner_radius=14,
            border_width=1,
            border_color=BORDER
        )
        panel.pack(fill="x", pady=(0, 18))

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

        self.status_label = ctk.CTkLabel(
            panel,
            text="Checking connection...",
            font=(FONT, 12),
            text_color=MUTED
        )
        self.status_label.pack(anchor="w", padx=20, pady=(8, 4))

        self.username_label = ctk.CTkLabel(
            panel,
            text="",
            font=(FONT, 11),
            text_color=GREEN
        )
        self.username_label.pack(anchor="w", padx=20, pady=(0, 20))

        buttons = ctk.CTkFrame(
            panel,
            fg_color="transparent"
        )
        buttons.pack(fill="x", padx=20, pady=(0, 20))

        ctk.CTkButton(
            buttons,
            text="Connect to GitHub",
            width=155,
            height=38,
            fg_color=PURPLE,
            hover_color=PURPLE_HOVER,
            command=self.connect
        ).pack(side="left", padx=(0, 10))

        ctk.CTkButton(
            buttons,
            text="Refresh status",
            width=120,
            height=38,
            fg_color=PANEL_HOVER,
            hover_color=BORDER,
            text_color=TEXT,
            command=self.refresh_status
        ).pack(side="left")

        info = ctk.CTkFrame(
            self,
            fg_color=PANEL,
            corner_radius=12
        )
        info.pack(fill="x")

        ctk.CTkLabel(
            info,
            text="ABOUT THE CONNECTION",
            font=(FONT, 10, "bold"),
            text_color=MUTED
        ).pack(anchor="w", padx=17, pady=(15, 7))

        ctk.CTkLabel(
            info,
            text=(
                "GitSync uses GitHub CLI to authenticate your account.\n"
                "Once connected, GitSync can use your account for "
                "GitHub features."
            ),
            font=(FONT, 11),
            text_color=TEXT,
            justify="left",
            wraplength=650
        ).pack(anchor="w", padx=17, pady=(0, 17))

    def refresh_status(self):

        self.gh_path = self.find_github_cli()

        if not self.gh_path:
            self.status_label.configure(
                text="GitHub CLI is not installed",
                text_color=RED
            )
            self.username_label.configure(text="")
            return

        try:
            result = subprocess.run(
                [self.gh_path, "auth", "status"],
                capture_output=True,
                text=True,
                timeout=15
            )

            if result.returncode != 0:
                self.status_label.configure(
                    text="Not connected to GitHub",
                    text_color=MUTED
                )
                self.username_label.configure(text="")
                return

            account = subprocess.run(
                [self.gh_path, "api", "user", "--jq", ".login"],
                capture_output=True,
                text=True,
                timeout=15
            )

            username = account.stdout.strip()

            if account.returncode != 0 or not username:
                self.status_label.configure(
                    text="Could not verify GitHub account",
                    text_color=RED
                )
                self.username_label.configure(text="")
                return

            self.status_label.configure(
                text="Successfully connected",
                text_color=GREEN
            )

            self.username_label.configure(
                text=f"Signed in as @{username}"
            )

        except (subprocess.TimeoutExpired, OSError) as error:
            self.status_label.configure(
                text="Could not check connection",
                text_color=RED
            )
            self.username_label.configure(text="")

    def connect(self):

        self.gh_path = self.find_github_cli()

        if not self.gh_path:
            self.app.dialog_error(
                "GitHub CLI missing",
                "GitHub CLI could not be found. "
                "Please check its installation."
            )
            return

        try:
            # Check whether the account is already connected.
            result = subprocess.run(
                [self.gh_path, "auth", "status"],
                capture_output=True,
                text=True,
                timeout=15
            )

            if result.returncode == 0:
                self.refresh_status()
                self.app.dialog_success(
                    "Already connected",
                    "Your GitHub account is already connected!"
                )
                return

            # Start login if not authenticated.
            subprocess.Popen(
                [self.gh_path, "auth", "login", "--web"]
            )

            self.app.dialog_info(
                "GitHub login started",
                "Follow the instructions in Command Prompt "
                "and your browser to finish signing in.\n\n"
                "When finished, return to GitSync and click "
                "Refresh status."
            )

        except (subprocess.TimeoutExpired, OSError) as error:
            self.app.dialog_error(
                "GitHub connection error",
                str(error)
            )
