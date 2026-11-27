
<div align="center">

# GitSync

### A simpler way to manage your GitHub repositories.

A Windows desktop application for browsing repositories and managing everyday Git operations through a clean graphical interface.

[Features](#features) · [Installation](#installation) · [Build from Source](#build-from-source) · [License](#license)

</div>

---

> **Want to collaborate, suggest a feature or report an issue?**
>
> Create a ticket here: **[GitSync Issues](https://github.com/AceAdz/GitSync/issues)**

---

## Preview

<p align="center">
  <img src="docs/images/gitsync-preview.png" alt="GitSync Application Preview" width="850">
</p>

*Replace this image with a screenshot of your GitSync client.*

## Features

| Feature | Description |
|---|---|
| GitHub Integration | Connect your GitHub account |
| Repository Browser | Browse your GitHub repositories |
| Clone | Clone repositories locally |
| Commit | Commit your local changes |
| Push & Pull | Synchronise changes with GitHub |
| Branch Management | View and manage branches |
| Commit History | View previous commits |

## Installation

### Requirements

Before using GitSync, make sure you have:

- Windows
- A GitHub account
- [Git for Windows](https://git-scm.com/downloads/win)
- [GitHub CLI](https://cli.github.com/)

### Connecting GitHub

1. Open GitSync.
2. Select **Connect to GitHub**.
3. Follow the GitHub CLI sign-in instructions.
4. Authorise GitHub CLI in your browser.
5. Return to GitSync and refresh your connection status.

GitSync uses GitHub CLI for authentication. Never share your password or device verification code with anyone.

## Build from Source

Want to build your own copy?

**1. Clone the repository**

```bash
git clone https://github.com/AceAdz/GitSync.git
cd GitSync
```

**2. Install dependencies**

```bash
python -m pip install customtkinter pillow pyinstaller
```

**3. Build GitSync**

```bash
python -m PyInstaller --noconfirm --clean --onefile --windowed --name GitSync --collect-all customtkinter src\main.py
```

Your executable will be created at:

```text
dist\GitSync.exe
```

Git and GitHub CLI must also be installed separately for GitSync's GitHub functionality.

## Development Status

**GitSync is currently a work in progress.**

New features, improvements and fixes are still being developed. You may encounter bugs or unfinished functionality.

Contributions, suggestions and bug reports are welcome.

## License

GitSync is distributed under the [MIT License](LICENSE).

You are free to use, modify and redistribute the software, provided the original copyright and licence notice are retained.

---

<div align="center">

**GitSync**

Developed by **AceAdz**

[Repository](https://github.com/AceAdz/GitSync) · [Report an Issue](https://github.com/AceAdz/GitSync/issues)

</div>
