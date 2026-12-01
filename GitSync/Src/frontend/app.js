
const $ = id => document.getElementById(id);

let state = {
    repositories: [],
    selected: null,
    user: null,
    repo: null,
    selected_editor: null
};

let page = "overview";
let reposCache = [];
let contextPath = null;
let loginTimer = null;
let overviewMarkup = "";

async function call(method, ...args) {
    if (!window.pywebview?.api?.[method]) {
        throw new Error("Backend method unavailable: " + method);
    }

    return await window.pywebview.api[method](...args);
}


// HELPERS

function toast(message) {
    const container = $("toastContainer");
    if (!container) return;

    const item = document.createElement("div");
    item.className = "toast";
    item.textContent = message;
    container.appendChild(item);

    setTimeout(() => item.remove(), 3500);
}

function date(value) {
    if (!value) return "";

    try {
        return new Date(value).toLocaleString();
    } catch {
        return String(value);
    }
}

function esc(value) {
    return String(value ?? "").replace(/[&<>"']/g, char => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;"
    })[char]);
}

function escJs(value) {
    return String(value ?? "")
        .replace(/\\/g, "\\\\")
        .replace(/'/g, "\\'")
        .replace(/\r/g, "")
        .replace(/\n/g, "");
}

function getRepoName(path) {
    return String(path || "").split(/[\\/]/).pop();
}

function setText(id, value) {
    const element = $(id);
    if (element) element.textContent = value ?? "";
}

function setHTML(id, value) {
    const element = $(id);
    if (element) element.innerHTML = value;
}

function setDisabled(id, disabled) {
    const element = $(id);
    if (element) element.disabled = disabled;
}

function resultError(result, fallback) {
    return result?.error || fallback;
}


// INITIALISATION

async function init() {
    if (window.gitSyncInitialised) return;
    window.gitSyncInitialised = true;

    const content = $("pageContent");

    if (content) {
        overviewMarkup = content.innerHTML;

        content.addEventListener("click", event => {
            if (
                event.target.closest("#openRepoButton") ||
                event.target.closest("#quickAdd")
            ) {
                addRepo();
            }

            if (event.target.closest("#pullButton")) pull();
            if (event.target.closest("#pushButton")) push();

            if (event.target.closest("#overviewOpenEditor")) {
                openInEditor();
            }
        });
    }

    $("addRepo")?.addEventListener("click", addRepo);
    $("refreshButton")?.addEventListener("click", refreshState);

    $("accountMenu")?.addEventListener("click", accountMenu);
    $("contextSelect")?.addEventListener("click", openRepoContext);
    $("contextClose")?.addEventListener("click", closeRepoContext);

    document.querySelectorAll("[data-page]").forEach(button => {
        button.addEventListener("click", () => {
            showPage(button.dataset.page);
        });
    });

    $("contextMenu")?.addEventListener("mouseleave", () => {
        $("contextMenu").style.display = "none";
    });

    document.addEventListener("click", event => {
        if (!event.target.closest("#contextMenu")) {
            const menu = $("contextMenu");
            if (menu) menu.style.display = "none";
        }
    });

    await refreshState();
}

async function refreshState() {
    try {
        state = await call("state");
        state.repositories = state.repositories || [];

        renderSidebar();
        renderAccount();
        renderConnection();
        renderPage();

    } catch (error) {
        toast("Could not load GitSync: " + error.message);
    }
}


// SIDEBAR

function renderSidebar() {
    const list = $("repoList");
    if (!list) return;

    list.innerHTML = "";

    (state.repositories || []).forEach(path => {
        const button = document.createElement("div");

        button.className =
            "repo-item" +
            (path === state.selected ? " selected" : "");

        button.innerHTML = `
            <span class="repo-symbol">◈</span>
            <span>${esc(getRepoName(path))}</span>
        `;

        button.onclick = () => selectRepo(path);

        button.oncontextmenu = event => {
            event.preventDefault();

            contextPath = path;

            const menu = $("contextMenu");
            if (!menu) return;

            menu.style.display = "block";

            menu.style.left =
                Math.min(event.clientX, window.innerWidth - 190) + "px";

            menu.style.top =
                Math.min(event.clientY, window.innerHeight - 100) + "px";
        };

        list.appendChild(button);
    });

    setText("repoCount", state.repositories.length);
}

function renderAccount() {
    const user = state.user;
    const avatar = $("accountAvatar");

    if (!avatar) return;

    if (user) {
        setText("accountName", "@" + user.login);
        setText("accountStatus", "GitHub connected");

        if (user.avatar) {
            avatar.innerHTML = "";

            const image = document.createElement("img");
            image.src = user.avatar;
            image.alt = user.login || "GitHub avatar";

            avatar.appendChild(image);
        } else {
            avatar.textContent = (user.login || "?")[0].toUpperCase();
        }

    } else {
        avatar.innerHTML = "";
        avatar.textContent = "?";

        setText("accountName", "Not connected");

        setText(
            "accountStatus",
            state.gh_installed
                ? "GitHub disconnected"
                : "GitHub CLI not installed"
        );
    }
}

function renderConnection() {
    const connected = Boolean(state.user);

    $("connectionDot")?.classList.toggle("connected", connected);

    setText(
        "connectionLabel",
        connected ? "Connected to GitHub" : "Disconnected"
    );

    setText("githubStat", connected ? "Connected" : "Offline");

    setText(
        "githubStatDetail",
        connected ? "GitHub account active" : "Connect your account"
    );
}


// REPOSITORIES

async function selectRepo(path) {
    try {
        const result = await call("select_repo", path);

        if (result.ok) {
            state = result.state;

            renderSidebar();
            renderAccount();
            renderConnection();
            renderPage();

            toast("Repository selected");
        } else {
            toast(resultError(result, "Could not select repository"));
        }

    } catch (error) {
        toast(error.message);
    }
}

async function addRepo() {
    try {
        const result = await call("choose_repo");

        if (result.ok) {
            state = result.state;

            renderSidebar();
            renderAccount();
            renderConnection();
            renderPage();

            toast("Repository added");

        } else if (result.error) {
            toast(result.error);
        }

    } catch (error) {
        toast(error.message);
    }
}

async function closeRepoContext() {
    const menu = $("contextMenu");
    if (menu) menu.style.display = "none";

    if (!contextPath) return;

    try {
        const result = await call("close_repo", contextPath);

        contextPath = null;

        if (result && result.ok === false) {
            toast(result.error || "Could not close repository");
            return;
        }

        await refreshState();
        toast("Repository closed");

    } catch (error) {
        toast(error.message);
    }
}

async function openRepoContext() {
    const menu = $("contextMenu");
    if (menu) menu.style.display = "none";

    if (contextPath) {
        await selectRepo(contextPath);
    }
}


// EDITOR SYSTEM

function editorName() {
    if (!state.selected_editor) return "No editor selected";

    const path = state.selected_editor;
    return getRepoName(path).replace(/\.exe$/i, "");
}

async function scanEditors() {
    const button = $("scanEditorsButton");
    const list = $("editorResults");

    if (button) {
        button.disabled = true;
        button.textContent = "Scanning...";
    }

    if (list) {
        list.innerHTML = `
            <div class="empty-state">
                Searching your computer for code editors...
            </div>
        `;
    }

    try {
        const editors = await call("scan_editors");

        renderEditorResults(editors || []);

        toast(
            editors.length
                ? editors.length + " editor(s) found"
                : "No editors detected"
        );

    } catch (error) {
        if (list) {
            list.innerHTML = `
                <div class="empty-state">
                    Could not scan for editors: ${esc(error.message)}
                </div>
            `;
        }

        toast(error.message);

    } finally {
        if (button) {
            button.disabled = false;
            button.textContent = "Scan for editors";
        }
    }
}

function renderEditorResults(editors) {
    const list = $("editorResults");
    if (!list) return;

    if (!editors.length) {
        list.innerHTML = `
            <div class="empty-state">
                No editors were found.
                Try browsing for an editor manually.
            </div>
        `;
        return;
    }

    list.innerHTML = editors.map((editor, index) => {
        const selected =
            state.selected_editor &&
            state.selected_editor.toLowerCase() ===
            editor.path.toLowerCase();

        return `
            <div class="activity-item editor-result">
                <div class="avatar">
                    <span>⌘</span>
                </div>

                <div class="commit-info">
                    <div class="commit-message">
                        ${esc(editor.name)}
                        ${selected
                            ? '<span class="badge public">SELECTED</span>'
                            : ''}
                    </div>

                    <div class="commit-meta">
                        ${esc(editor.path)}
                    </div>
                </div>

                <button
                    class="${selected ? "topbar-button" : "primary-button"}"
                    data-editor-index="${index}"
                >
                    ${selected ? "Selected" : "Select"}
                </button>
            </div>
        `;
    }).join("");

    list.querySelectorAll("[data-editor-index]").forEach(button => {
        button.addEventListener("click", () => {
            const index = Number(button.dataset.editorIndex);
            const editor = editors[index];

            if (editor) chooseDetectedEditor(editor.path);
        });
    });
}

async function chooseDetectedEditor(path) {
    try {
        const result = await call("set_editor", path);

        if (!result.ok) {
            toast(result.error || "Could not select editor");
            return;
        }

        state = result.state || state;

        toast("Editor selected: " + editorName());

        connectPage();

    } catch (error) {
        toast(error.message);
    }
}

async function selectEditor() {
    try {
        const result = await call("select_editor");

        if (result.cancelled) return;

        if (!result.ok) {
            toast(result.error || "Could not select editor");
            return;
        }

        state = result.state || state;

        toast("Editor selected: " + editorName());

        renderPage();

    } catch (error) {
        toast(error.message);
    }
}

async function openInEditor(path = null) {
    if (!state.selected_editor) {
        toast("Select an editor first in Connections");
        showPage("connections");
        return;
    }

    if (!path && !state.selected) {
        toast("Select a repository first");
        return;
    }

    try {
        const result = await call("open_in_editor", path);

        if (result.ok) {
            toast("Opened in " + editorName());
        } else {
            toast(result.error || "Could not open editor");
        }

    } catch (error) {
        toast(error.message);
    }
}

function addOverviewEditorControls() {
    const content = $("pageContent");
    if (!content) return;

    $("editorOverviewPanel")?.remove();

    const panel = document.createElement("div");
    panel.id = "editorOverviewPanel";
    panel.className = "panel";
    panel.style.marginTop = "18px";

    panel.innerHTML = `
        <div class="panel-heading">
            <div>
                <div class="eyebrow">CODE EDITOR</div>
                <h3>Open your project</h3>
                <p>${esc(editorName())}</p>
            </div>

            <button
                class="primary-button"
                id="overviewOpenEditor"
                ${!state.selected || !state.selected_editor ? "disabled" : ""}
            >
                Open in Editor →
            </button>
        </div>
    `;

    content.appendChild(panel);
}


// NAVIGATION

function showPage(newPage) {
    const allowedPages = [
        "overview",
        "history",
        "branches",
        "browser",
        "connections"
    ];

    if (!allowedPages.includes(newPage)) return;

    page = newPage;

    document.querySelectorAll(".nav-item").forEach(button => {
        button.classList.toggle(
            "active",
            button.dataset.page === newPage
        );
    });

    renderPage();
}

function renderPage() {
    const titles = {
        overview: "Overview",
        history: "Commit History",
        branches: "Branches",
        browser: "GitHub Browser",
        connections: "Connections"
    };

    setText("breadcrumbPage", titles[page] || "Overview");

    if (page === "overview") {
        setHTML("pageContent", overviewMarkup);
        updateOverview();
        addOverviewEditorControls();

    } else if (page === "history") {
        historyPage();

    } else if (page === "branches") {
        branchPage();

    } else if (page === "browser") {
        browserPage();

    } else if (page === "connections") {
        connectPage();
    }
}


// OVERVIEW

function updateOverview() {
    const repo = state.repo;

    if (!repo) {
        setText("repoName", "No repository selected");
        setText("repoDescription", "Add or select a repository to get started.");
        setText("currentBranch", "⑂ No branch");
        setText("repoPath", "No repository path");

        setText("repoStatus", "—");
        setText("repoStatusDetail", "Waiting for repository");
        setText("branchStat", "—");

        setHTML("recentCommits", `
            <div class="empty-state">
                Select a repository to view recent commits.
            </div>
        `);

        return;
    }

    setText("repoName", repo.name || getRepoName(repo.path));
    setText("repoDescription", repo.path || "");
    setText("currentBranch", "⑂ " + (repo.branch || "Unknown"));
    setText("repoPath", repo.path || "");

    setText(
        "repoStatus",
        repo.changed ? "Changes" : "Clean"
    );

    setText(
        "repoStatusDetail",
        repo.changed
            ? "Uncommitted changes"
            : "Working directory clean"
    );

    setText("branchStat", repo.branch || "Unknown");

    const recent = $("recentCommits");
    const last = repo.last;

    if (!recent) return;

    if (last) {
        recent.innerHTML = `
            <div class="activity-item">
                <span class="commit-dot"></span>

                <div class="commit-info">
                    <div class="commit-message">${esc(last.message)}</div>

                    <div class="commit-meta">
                        ${esc(last.author)} · ${esc(date(last.date))}
                    </div>
                </div>

                <span class="commit-hash">${esc(last.short)}</span>
            </div>
        `;

    } else {
        recent.innerHTML = `
            <div class="empty-state">No commits found.</div>
        `;
    }
}


// HISTORY

async function historyPage() {
    const content = $("pageContent");
    if (!content) return;

    if (!state.selected) {
        content.innerHTML = noRepo();
        return;
    }

    content.innerHTML = `
        <div class="section-title-row">
            <h2>Commit history</h2>
            <p>Recent activity in ${esc(state.repo?.name || "your repository")}</p>
        </div>

        <div class="panel" id="historyList">
            <div class="empty-state">Loading commits...</div>
        </div>
    `;

    try {
        const rows = await call("history");
        const list = $("historyList");

        if (!list) return;

        if (!rows || !rows.length) {
            list.innerHTML = `
                <div class="empty-state">No commits found.</div>
            `;
            return;
        }

        list.innerHTML = rows.map(commit => `
            <div class="activity-item">
                <span class="commit-dot"></span>

                <div class="commit-info">
                    <div class="commit-message">${esc(commit.message)}</div>

                    <div class="commit-meta">
                        ${esc(commit.author)} · ${esc(date(commit.date))}
                    </div>
                </div>

                <span class="commit-hash">${esc(commit.short)}</span>
            </div>
        `).join("");

    } catch (error) {
        toast("Could not load history: " + error.message);
    }
}


// BRANCHES

async function branchPage() {
    const content = $("pageContent");
    if (!content) return;

    if (!state.selected) {
        content.innerHTML = noRepo();
        return;
    }

    content.innerHTML = `
        <div class="section-title-row">
            <h2>Branches</h2>
            <p>Create, switch and manage your repository branches.</p>
        </div>

        <div class="panel">
            <h3>Create a branch</h3>

            <div class="toolbar">
                <input
                    id="branchInput"
                    class="input"
                    placeholder="Enter branch name"
                >

                <button class="primary-button" id="createBranchButton">
                    Create branch
                </button>
            </div>
        </div>

        <div class="section-title-row" style="margin-top:25px">
            <h2>Local branches</h2>
            <p>Your available working branches.</p>
        </div>

        <div id="branchList" class="panel">
            <div class="empty-state">Loading branches...</div>
        </div>
    `;

    $("createBranchButton")?.addEventListener("click", createBranch);

    try {
        const branches = await call("branches");
        const current = state.repo?.branch;
        const list = $("branchList");

        if (!list) return;

        list.innerHTML = (branches || []).map(branch => `
            <div class="activity-item">
                <span class="commit-dot"></span>

                <div class="commit-info">
                    <div class="commit-message">
                        ${esc(branch)}

                        ${branch === current
                            ? '<span class="badge public">CURRENT</span>'
                            : ""}
                    </div>
                </div>

                ${branch !== current ? `
                    <button
                        class="topbar-button"
                        onclick="switchBranch('${escJs(branch)}')"
                    >
                        Switch
                    </button>

                    <button
                        class="topbar-button"
                        onclick="deleteBranch('${escJs(branch)}')"
                    >
                        Delete
                    </button>
                ` : ""}
            </div>
        `).join("") || `
            <div class="empty-state">No branches found.</div>
        `;

    } catch (error) {
        toast("Could not load branches: " + error.message);
    }
}

async function createBranch() {
    const input = $("branchInput");
    const name = input?.value.trim();

    if (!name) {
        toast("Enter a branch name first");
        return;
    }

    try {
        const result = await call("create_branch", name);

        if (result.ok) {
            toast("Branch created");
            await refreshState();
            showPage("branches");
        } else {
            toast(result.error || "Branch creation failed");
        }

    } catch (error) {
        toast(error.message);
    }
}

async function switchBranch(branch) {
    try {
        const result = await call("switch_branch", branch);

        if (result.ok) {
            toast("Switched to " + branch);
            await refreshState();
            showPage("branches");
        } else {
            toast(result.error || "Could not switch branch");
        }

    } catch (error) {
        toast(error.message);
    }
}

async function deleteBranch(branch) {
    if (!confirm("Delete branch " + branch + "?")) return;

    try {
        const result = await call("delete_branch", branch);

        if (result.ok) {
            toast("Branch deleted");
            await refreshState();
            showPage("branches");
        } else {
            toast(result.error || "Could not delete branch");
        }

    } catch (error) {
        toast(error.message);
    }
}


// GITHUB BROWSER

async function browserPage() {
    const content = $("pageContent");
    if (!content) return;

    if (!state.user) {
        content.innerHTML = `
            <div class="panel">
                <h2>Connect GitHub</h2>

                <p class="subtitle">
                    Connect your GitHub account to browse and clone repositories.
                </p>

                <button
                    class="primary-button"
                    onclick="showPage('connections')"
                >
                    Connect GitHub
                </button>
            </div>
        `;

        return;
    }

    content.innerHTML = `
        <div class="section-title-row">
            <h2>GitHub repositories</h2>
            <p>Browse your repositories and clone them locally.</p>
        </div>

        <div class="toolbar">
            <input
                id="repoSearch"
                class="input"
                placeholder="Search repositories..."
            >

            <button class="topbar-button" id="browserRefresh">
                ↻ Refresh
            </button>
        </div>

        <div id="repoCards"></div>

        <div
            id="browserMsg"
            class="subtitle"
            style="margin-top:15px"
        ></div>
    `;

    $("repoSearch")?.addEventListener("input", filterRepos);
    $("browserRefresh")?.addEventListener("click", loadRepos);

    await loadRepos();
}

async function loadRepos() {
    setText("browserMsg", "Loading repositories...");

    try {
        const result = await call("github_repos");

        if (!result.ok) {
            setText(
                "browserMsg",
                result.error || "Could not load repositories"
            );
            return;
        }

        reposCache = result.repos || [];
        filterRepos();

    } catch (error) {
        setText("browserMsg", error.message);
    }
}

function filterRepos() {
    const search = ($("repoSearch")?.value || "").toLowerCase();

    const results = reposCache.filter(repo =>
        (repo.name || "").toLowerCase().includes(search) ||
        (repo.description || "").toLowerCase().includes(search)
    );

    const cards = $("repoCards");
    if (!cards) return;

    cards.innerHTML = results.map(repo => `
        <div class="panel" style="margin-top:12px">
            <div class="panel-heading">
                <div>
                    <h3>${esc(repo.name)}</h3>
                    <p>${esc(repo.description || "No description")}</p>
                </div>

                <span class="badge ${repo.isPrivate ? "" : "public"}">
                    ${repo.isPrivate ? "PRIVATE" : "PUBLIC"}
                </span>
            </div>

            <div class="actions">
                <button
                    class="primary-button"
                    onclick="cloneRepo('${escJs(repo.url)}','${escJs(repo.name)}')"
                >
                    Clone repository
                </button>

                <button
                    class="topbar-button"
                    onclick="openUrl('${escJs(repo.url)}')"
                >
                    View on GitHub ↗
                </button>
            </div>
        </div>
    `).join("");

    setText("browserMsg", results.length + " repositories found");
}

async function cloneRepo(url, name) {
    try {
        const folder = await call("choose_clone_folder");

        if (!folder) return;

        const path = folder.replace(/[\\/]+$/, "") + "\\" + name;

        const result = await call("clone_repo", url, path);

        if (result.ok) {
            await refreshState();

            toast("Repository cloned successfully");

            if (state.selected_editor) {
                await openInEditor(path);
            } else {
                toast("Select an editor in Connections to open it");
                showPage("connections");
            }

        } else {
            toast(result.error || "Clone failed");
        }

    } catch (error) {
        toast(error.message);
    }
}

async function openUrl(url) {
    try {
        await call("open_url", url);
    } catch (error) {
        toast(error.message);
    }
}


// CONNECTIONS

function connectPage() {
    const user = state.user;
    const content = $("pageContent");

    if (!content) return;

    content.innerHTML = `
        <div class="section-title-row">
            <h2>Connections</h2>
            <p>Manage your GitHub authentication and code editor.</p>
        </div>

        <div class="panel">
            <div class="eyebrow">GITHUB AUTHENTICATION</div>

            <h2>${user ? "GitHub connected" : "Connect your account"}</h2>

            <p class="subtitle">
                GitSync uses the official GitHub CLI to authenticate.
                Your GitHub password is never collected by GitSync.
            </p>

            ${user ? `
                <div class="activity-item" style="margin-top:20px">
                    <div class="avatar">
                        ${user.avatar
                            ? `<img src="${esc(user.avatar)}" alt="GitHub avatar">`
                            : esc((user.login || "?")[0].toUpperCase())}
                    </div>

                    <div class="commit-info">
                        <div class="commit-message">@${esc(user.login)}</div>
                        <div class="commit-meta">Successfully connected</div>
                    </div>

                    <button
                        class="topbar-button danger-text"
                        id="signOutButton"
                    >
                        Sign out
                    </button>
                </div>
            ` : `
                <div style="margin:25px 0">
                    <div class="activity-item">
                        <span class="commit-dot"></span>
                        <div class="commit-info">
                            <div class="commit-message">01 — Start authentication</div>
                            <div class="commit-meta">
                                Launch the official GitHub CLI login.
                            </div>
                        </div>
                    </div>

                    <div class="activity-item">
                        <span class="commit-dot"></span>
                        <div class="commit-info">
                            <div class="commit-message">02 — Authorise GitSync</div>
                            <div class="commit-meta">
                                Complete the process in the browser.
                            </div>
                        </div>
                    </div>

                    <div class="activity-item">
                        <span class="commit-dot"></span>
                        <div class="commit-info">
                            <div class="commit-message">03 — You're connected</div>
                            <div class="commit-meta">
                                Your GitHub profile will appear here.
                            </div>
                        </div>
                    </div>
                </div>

                <button class="primary-button" id="loginButton">
                    Connect with GitHub →
                </button>
            `}

            <div
                id="loginOutput"
                class="subtitle"
                style="margin-top:18px"
            ></div>
        </div>

        <div class="panel" style="margin-top:18px">
            <div class="eyebrow">CODE EDITOR</div>

            <h2>External editor</h2>

            <p class="subtitle">
                GitSync can search your computer for installed code editors.
                Choose which one you want to use.
            </p>

            <div class="activity-item" style="margin-top:20px">
                <div class="avatar">⌘</div>

                <div class="commit-info">
                    <div class="commit-message" id="selectedEditorName">
                        ${esc(editorName())}
                    </div>

                    <div class="commit-meta" id="selectedEditorPath">
                        ${state.selected_editor
                            ? esc(state.selected_editor)
                            : "No editor has been selected yet."}
                    </div>
                </div>
            </div>

            <div class="actions" style="margin-top:18px">
                <button
                    class="primary-button"
                    id="scanEditorsButton"
                >
                    Scan for editors
                </button>

                <button
                    class="topbar-button"
                    id="selectEditorButton"
                >
                    Browse for another editor
                </button>
            </div>

            <div class="section-title-row" style="margin-top:25px">
                <h3>Detected editors</h3>
                <p>Select an editor to use with GitSync.</p>
            </div>

            <div id="editorResults">
                <div class="empty-state">
                    Click Scan for editors to search your computer.
                </div>
            </div>

            <div class="actions" style="margin-top:18px">
                <button
                    class="topbar-button"
                    id="connectionOpenEditor"
                    ${!state.selected_editor || !state.selected ? "disabled" : ""}
                >
                    Open Current Repository in Editor
                </button>
            </div>
        </div>
    `;

    if (user) {
        $("signOutButton")?.addEventListener("click", signout);
    } else {
        $("loginButton")?.addEventListener("click", startLogin);
    }

    $("scanEditorsButton")?.addEventListener("click", scanEditors);
    $("selectEditorButton")?.addEventListener("click", selectEditor);

    $("connectionOpenEditor")?.addEventListener("click", () => {
        openInEditor();
    });
}


// GITHUB LOGIN

async function startLogin() {
    try {
        const result = await call("start_login");

        if (!result.ok) {
            toast(result.error || "Could not start GitHub login");
            return;
        }

        toast(result.message || "GitHub login started");

        setText("loginOutput", "Waiting for GitHub authorisation...");

        if (loginTimer) clearInterval(loginTimer);

        loginTimer = setInterval(async () => {
            try {
                const status = await call("login_status");

                setText(
                    "loginOutput",
                    status.output || "Waiting for authorisation..."
                );

                if (status.connected) {
                    clearInterval(loginTimer);
                    loginTimer = null;

                    await refreshState();
                    showPage("connections");

                    toast("GitHub connected successfully");
                }

            } catch (error) {
                clearInterval(loginTimer);
                loginTimer = null;
                toast(error.message);
            }
        }, 1500);

    } catch (error) {
        toast(error.message);
    }
}

async function signout() {
    if (!confirm(
        "Sign out of GitHub? Your local repositories will remain on this computer."
    )) return;

    try {
        const result = await call("sign_out");

        if (result.ok) {
            if (loginTimer) {
                clearInterval(loginTimer);
                loginTimer = null;
            }

            await refreshState();
            showPage("connections");

            toast("Signed out of GitHub");
        } else {
            toast(result.error || "Sign out failed");
        }

    } catch (error) {
        toast(error.message);
    }
}

function accountMenu() {
    showPage("connections");
}


// GIT OPERATIONS

async function pull() {
    if (!state.selected) {
        toast("Select a repository first");
        return;
    }

    try {
        setDisabled("pullButton", true);
        setText("pullButton", "Pulling...");

        const result = await call("pull");

        if (result.ok) {
            toast("Pull completed successfully");
            await refreshState();
        } else {
            toast(result.error || "Pull failed");
        }

    } catch (error) {
        toast(error.message);
    } finally {
        setDisabled("pullButton", false);

        const button = $("pullButton");
        if (button) {
            button.innerHTML = 'Pull changes <span>→</span>';
        }
    }
}

async function push() {
    if (!state.selected) {
        toast("Select a repository first");
        return;
    }

    let message = "";

    if (state.repo?.changed) {
        message = prompt("Enter your commit message:");

        if (message === null) return;

        if (!message.trim()) {
            toast("A commit message is required");
            return;
        }
    }

    try {
        setDisabled("pushButton", true);
        setText("pushButton", "Pushing...");

        const result = await call("push_commit", message);

        if (result.ok) {
            toast("Push completed successfully");
            await refreshState();
        } else {
            toast(result.error || "Push failed");
        }

    } catch (error) {
        toast(error.message);
    } finally {
        setDisabled("pushButton", false);

        const button = $("pushButton");
        if (button) {
            button.innerHTML = 'Push changes <span>→</span>';
        }
    }
}


// EMPTY STATE

function noRepo() {
    return `
        <div class="panel" style="text-align:center;padding:55px 25px">
            <div class="eyebrow">YOUR WORKSPACE</div>

            <h2>No repository selected</h2>

            <p class="subtitle">
                Add a local repository to start using GitSync.
            </p>

            <button class="primary-button" onclick="addRepo()">
                + Add repository
            </button>
        </div>
    `;
}


// GLOBAL FUNCTIONS

window.addRepo = addRepo;
window.showPage = showPage;
window.pull = pull;
window.push = push;
window.createBranch = createBranch;
window.switchBranch = switchBranch;
window.deleteBranch = deleteBranch;
window.cloneRepo = cloneRepo;
window.openUrl = openUrl;
window.startLogin = startLogin;
window.signout = signout;
window.selectEditor = selectEditor;
window.openInEditor = openInEditor;
window.scanEditors = scanEditors;


// STARTUP

window.addEventListener("pywebviewready", init);
