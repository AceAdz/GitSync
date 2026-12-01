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
  <img src="image.png" alt="GitSync Application Preview" width="850">
</p>

## Features

| Feature | Description |
|---|---|
| GitHub Integration | Connect your GitHub account |
| Repository Browser | Browse your GitHub repositories |
| Repository Management | Add and switch between local repositories |
| Clone | Clone repositories locally |
| Commit | Commit local changes |
| Push & Pull | Synchronise changes with GitHub |
| Branch Management | View and manage repository branches |
| Commit History | Browse previous commits |
| Code Editor Integration | Detect editors and open repositories directly |
| Dashboard | View repository information and activity |

## Installation

### Requirements

Before using GitSync, make sure you have:

- Windows 10 or Windows 11
- Python 3 (required when running from source)
- A GitHub account
- [Git for Windows](https://git-scm.com/downloads/win)
- [GitHub CLI](https://cli.github.com/)

### Connecting GitHub

1. Open GitSync.
2. Navigate to **Connections**.
3. Select the GitHub connection option.
4. Follow the GitHub CLI sign-in instructions.
5. Authorise GitHub CLI in your browser.
6. Return to GitSync and refresh your connection status.

GitSync uses GitHub CLI for authentication. Never share your password or device verification code with anyone.

## Build from Source

Want to build your own copy?

**1. Clone the repository**

```bash
git clone https://github.com/AceAdz/GitSync.git
cd GitSync
