/**
 * AI College Knowledge Assistant — Phase 1 Dashboard Shell Controller
 */

const VIEW_METADATA = {
  chat: {
    title: "Chat Assistant",
    subtitle: "Ask grounded questions across college syllabi, exam schedules, and regulations.",
  },
  knowledge: {
    title: "Knowledge Base Manager",
    subtitle: "Upload and organize academic documents with department and semester metadata.",
  },
  tools: {
    title: "Academic Calculators & Tools",
    subtitle: "Credit-weighted SGPA/CGPA calculators, attendance thresholds, and exam timelines.",
  },
  analytics: {
    title: "Analytics & Logs",
    subtitle: "Monitor document coverage, query volume, and grounded citation confidence.",
  },
};

document.addEventListener("DOMContentLoaded", () => {
  if (window.lucide) {
    window.lucide.createIcons();
  }

  const appShell = document.querySelector(".app-shell");
  const sidebar = document.getElementById("sidebar");
  const navItems = document.querySelectorAll(".nav-item");
  const viewPanels = document.querySelectorAll(".view-panel");
  const pageTitle = document.getElementById("pageTitle");
  const pageSubtitle = document.getElementById("pageSubtitle");

  const departmentFilter = document.getElementById("departmentFilter");
  const semesterFilter = document.getElementById("semesterFilter");
  const activeScopeLabel = document.getElementById("activeScopeLabel");

  const themeToggleBtn = document.getElementById("themeToggleBtn");
  const toggleDrawerBtn = document.getElementById("toggleDrawerBtn");
  const closeDrawerBtn = document.getElementById("closeDrawerBtn");
  const openSidebarBtn = document.getElementById("openSidebarBtn");
  const closeSidebarBtn = document.getElementById("closeSidebarBtn");

  const chatForm = document.getElementById("chatForm");
  const chatInput = document.getElementById("chatInput");
  const chatMessages = document.getElementById("chatMessages");

  let queryCount = 0;

  // Navigation switching
  navItems.forEach((btn) => {
    btn.addEventListener("click", () => {
      const targetView = btn.dataset.view;
      navItems.forEach((item) => item.classList.remove("active"));
      btn.classList.add("active");

      viewPanels.forEach((panel) => {
        panel.classList.toggle("active", panel.id === `view-${targetView}`);
      });

      const meta = VIEW_METADATA[targetView];
      if (meta) {
        pageTitle.textContent = meta.title;
        pageSubtitle.textContent = meta.subtitle;
      }

      sidebar.classList.remove("open");
    });
  });

  // Mobile sidebar toggles
  if (openSidebarBtn) {
    openSidebarBtn.addEventListener("click", () => sidebar.classList.add("open"));
  }
  if (closeSidebarBtn) {
    closeSidebarBtn.addEventListener("click", () => sidebar.classList.remove("open"));
  }

  // Right-hand Citation Drawer toggles
  const toggleDrawer = (forceOpen = null) => {
    if (forceOpen === true) {
      appShell.classList.remove("drawer-collapsed");
    } else if (forceOpen === false) {
      appShell.classList.add("drawer-collapsed");
    } else {
      appShell.classList.toggle("drawer-collapsed");
    }
  };

  toggleDrawerBtn?.addEventListener("click", () => toggleDrawer());
  closeDrawerBtn?.addEventListener("click", () => toggleDrawer(false));

  // Theme toggle (dark / light)
  const savedTheme = localStorage.getItem("scholar_rag_theme") || "dark";
  document.documentElement.setAttribute("data-theme", savedTheme);

  themeToggleBtn?.addEventListener("click", () => {
    const current = document.documentElement.getAttribute("data-theme");
    const next = current === "dark" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", next);
    localStorage.setItem("scholar_rag_theme", next);
  });

  // Scope filter updates
  const updateScopeLabel = () => {
    const deptText = departmentFilter.options[departmentFilter.selectedIndex].text;
    const semText = semesterFilter.options[semesterFilter.selectedIndex].text;
    activeScopeLabel.textContent = `${deptText} · ${semText}`;
  };

  departmentFilter?.addEventListener("change", updateScopeLabel);
  semesterFilter?.addEventListener("change", updateScopeLabel);

  // Citation pill click -> populate Right-Hand Drawer
  const bindCitationClicks = (root = document) => {
    root.querySelectorAll(".citation-pill").forEach((pill) => {
      pill.addEventListener("click", () => {
        document.getElementById("drawerSourceName").textContent = pill.dataset.source || "Unknown source";
        document.getElementById("drawerPageTag").textContent = `Page ${pill.dataset.page || 1}`;
        document.getElementById("drawerDeptTag").textContent = pill.dataset.dept || "GENERAL";
        document.getElementById("drawerSemTag").textContent = `Sem: ${pill.dataset.sem || "All"}`;
        document.getElementById("drawerSnippet").textContent = pill.dataset.snippet || "";
        toggleDrawer(true);
      });
    });
  };

  bindCitationClicks();

  // Prompt chip autofill
  document.querySelectorAll(".prompt-chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      chatInput.value = chip.dataset.prompt || "";
      chatInput.focus();
    });
  });

  // Phase 1 Chat Preview handler
  const appendMessage = (role, text, citation = null) => {
    const wrapper = document.createElement("div");
    wrapper.className = `message ${role}`;

    const avatar = document.createElement("div");
    avatar.className = "message-avatar";
    avatar.innerHTML = role === "user" ? '<i data-lucide="user"></i>' : '<i data-lucide="bot"></i>';

    const body = document.createElement("div");
    body.className = "message-body";

    const meta = document.createElement("div");
    meta.className = "message-meta";
    meta.innerHTML =
      role === "user"
        ? `<span class="sender">Student</span>`
        : `<span class="sender">ScholarRAG Assistant</span><span class="badge-grounded">Phase 1 Preview</span>`;

    const p = document.createElement("p");
    p.textContent = text;

    if (citation) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "citation-pill";
      btn.textContent = `[${citation.source}, Page ${citation.page}]`;
      btn.dataset.source = citation.source;
      btn.dataset.page = citation.page;
      btn.dataset.dept = citation.dept;
      btn.dataset.sem = citation.sem;
      btn.dataset.snippet = citation.snippet;
      p.appendChild(btn);
    }

    body.appendChild(meta);
    body.appendChild(p);
    wrapper.appendChild(avatar);
    wrapper.appendChild(body);
    chatMessages.appendChild(wrapper);

    bindCitationClicks(wrapper);
    if (window.lucide) {
      window.lucide.createIcons();
    }
    chatMessages.scrollTop = chatMessages.scrollHeight;
  };

  chatForm?.addEventListener("submit", (event) => {
    event.preventDefault();
    const question = chatInput.value.trim();
    if (!question) return;

    appendMessage("user", question);
    chatInput.value = "";
    queryCount += 1;
    document.getElementById("kpiQueryCount").textContent = String(queryCount);

    const scope = activeScopeLabel.textContent;
    appendMessage(
      "assistant",
      `Query received under scope (${scope}). Vector retrieval and strict LLM grounding connect in Phase 3; meanwhile, inspect the staged sample document via the citation pill.`,
      {
        source: "campus_quick_reference.md",
        page: "1",
        dept: departmentFilter.value.toUpperCase(),
        sem: semesterFilter.value,
        snippet:
          "Credit & Grading Scale (10-Point CBCS): O = 10 pts (90–100%), A+ = 9 pts (80–89%), A = 8 pts (70–79%), B+ = 7 pts (60–69%), P = 4 pts (40–49%).",
      }
    );
  });

  // Live /api/health polling on boot
  const checkHealth = async () => {
    const dot = document.getElementById("sidebarHealthDot");
    const sideText = document.getElementById("sidebarHealthText");
    const kpiStatus = document.getElementById("kpiHealthStatus");
    const kpiDocs = document.getElementById("kpiDocCount");

    try {
      const res = await fetch("/api/health");
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();

      dot.classList.add("online");
      sideText.textContent = `FastAPI Online · v${data.version}`;
      kpiStatus.textContent = "Healthy";
      kpiDocs.textContent = String(data.raw_documents_count);
    } catch (err) {
      sideText.textContent = "Backend unreachable";
      kpiStatus.textContent = "Offline";
    }
  };

  checkHealth();
});
