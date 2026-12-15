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

  departmentFilter?.addEventListener("change", () => {
    updateScopeLabel();
    loadDocuments();
  });
  semesterFilter?.addEventListener("change", () => {
    updateScopeLabel();
    loadDocuments();
  });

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

  // Grounded RAG Chat Handler (Phase 3)
  const renderCitationPill = (cit) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "citation-pill";
    btn.textContent = `[${cit.source}, Page ${cit.page}]`;
    btn.dataset.source = cit.source;
    btn.dataset.page = String(cit.page);
    btn.dataset.dept = cit.department || "GENERAL";
    btn.dataset.sem = cit.semester || "all";
    btn.dataset.snippet = cit.snippet || "";
    btn.title = cit.score !== undefined ? `Relevance: ${Math.round(cit.score * 100)}%` : "Inspect source";
    return btn;
  };

  const appendRagMessage = ({ role, text, grounded = true, confidence = 0, citations = [] }) => {
    const wrapper = document.createElement("div");
    wrapper.className = `message ${role}`;

    const avatar = document.createElement("div");
    avatar.className = "message-avatar";
    avatar.innerHTML = role === "user" ? '<i data-lucide="user"></i>' : '<i data-lucide="bot"></i>';

    const body = document.createElement("div");
    body.className = "message-body";

    const meta = document.createElement("div");
    meta.className = "message-meta";
    if (role === "user") {
      meta.innerHTML = '<span class="sender">Student</span>';
    } else if (grounded) {
      const confPct = Math.round(confidence * 100);
      meta.innerHTML = `<span class="sender">ScholarRAG Assistant</span><span class="badge-grounded">Grounded · ${confPct}% match</span>`;
    } else {
      meta.innerHTML = '<span class="sender">ScholarRAG Assistant</span><span class="badge-unverified">No Verified Match</span>';
    }

    const content = document.createElement("div");
    content.className = "answer-lines";

    const lines = String(text).split("\n").filter((l) => l.trim().length > 0);
    lines.forEach((line) => {
      const p = document.createElement("p");
      p.textContent = line;
      content.appendChild(p);
    });

    body.appendChild(meta);
    body.appendChild(content);

    if (citations.length > 0) {
      const strip = document.createElement("div");
      strip.className = "citation-strip";
      citations.forEach((cit) => strip.appendChild(renderCitationPill(cit)));
      body.appendChild(strip);
    }

    wrapper.appendChild(avatar);
    wrapper.appendChild(body);
    chatMessages.appendChild(wrapper);

    bindCitationClicks(wrapper);
    if (window.lucide) {
      window.lucide.createIcons();
    }
    chatMessages.scrollTop = chatMessages.scrollHeight;
  };

  chatForm?.addEventListener("submit", async (event) => {
    event.preventDefault();
    const question = chatInput.value.trim();
    if (!question) return;

    appendRagMessage({ role: "user", text: question });
    chatInput.value = "";
    const sendBtn = document.getElementById("sendChatBtn");
    if (sendBtn) sendBtn.disabled = true;

    try {
      const res = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question,
          department: departmentFilter?.value || "all",
          semester: semesterFilter?.value || "all",
          top_k: 4,
        }),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();

      queryCount += 1;
      document.getElementById("kpiQueryCount").textContent = String(queryCount);

      appendRagMessage({
        role: "assistant",
        text: data.answer,
        grounded: data.grounded,
        confidence: data.confidence,
        citations: data.citations || [],
      });

      if (data.citations && data.citations.length > 0) {
        const topCit = data.citations[0];
        document.getElementById("drawerSourceName").textContent = topCit.source;
        document.getElementById("drawerPageTag").textContent = `Page ${topCit.page}`;
        document.getElementById("drawerDeptTag").textContent = topCit.department;
        document.getElementById("drawerSemTag").textContent = `Sem: ${topCit.semester}`;
        document.getElementById("drawerSnippet").textContent = topCit.snippet;
      }
    } catch (err) {
      appendRagMessage({
        role: "assistant",
        text: `Unable to reach /api/chat (${err.message}).`,
        grounded: false,
      });
    } finally {
      if (sendBtn) sendBtn.disabled = false;
      chatInput.focus();
    }
  });

  // Knowledge Base Manager (Phase 2)
  const uploadForm = document.getElementById("uploadForm");
  const uploadFileInput = document.getElementById("uploadFileInput");
  const uploadFileLabel = document.getElementById("uploadFileLabel");
  const uploadStatus = document.getElementById("uploadStatus");
  const documentsTableBody = document.getElementById("documentsTableBody");
  const reindexBtn = document.getElementById("reindexBtn");

  uploadFileInput?.addEventListener("change", () => {
    const file = uploadFileInput.files?.[0];
    uploadFileLabel.textContent = file ? file.name : "Choose PDF, TXT, or Markdown file...";
  });

  const escapeHtml = (str) =>
    String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");

  const inspectDocumentChunks = async (filename) => {
    try {
      const res = await fetch(`/api/documents/${encodeURIComponent(filename)}/chunks`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      const first = data.chunks?.[0];
      if (!first) return;

      document.getElementById("drawerSourceName").textContent = `${filename} (${data.chunk_count} chunks)`;
      document.getElementById("drawerPageTag").textContent = `Page ${first.page}`;
      document.getElementById("drawerDeptTag").textContent = first.department;
      document.getElementById("drawerSemTag").textContent = `Sem: ${first.semester}`;
      document.getElementById("drawerSnippet").textContent = first.text;
      toggleDrawer(true);
    } catch (err) {
      if (uploadStatus) {
        uploadStatus.className = "upload-status error";
        uploadStatus.textContent = `Could not load chunks for ${filename}.`;
      }
    }
  };

  const loadDocuments = async () => {
    if (!documentsTableBody) return;
    const dept = departmentFilter?.value || "all";
    const sem = semesterFilter?.value || "all";
    const params = new URLSearchParams({ department: dept, semester: sem });

    try {
      const res = await fetch(`/api/documents?${params.toString()}`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();

      document.getElementById("kpiDocCount").textContent = String(data.total_documents);
      document.getElementById("kpiChunkCount").textContent = String(data.total_chunks);

      if (!data.documents.length) {
        documentsTableBody.innerHTML =
          '<tr><td colspan="7">No documents match the current Department/Semester filter.</td></tr>';
        return;
      }

      documentsTableBody.innerHTML = data.documents
        .map(
          (doc) => `
          <tr>
            <td><code>${escapeHtml(doc.filename)}</code></td>
            <td>${escapeHtml(doc.department)}</td>
            <td>${escapeHtml(doc.category)}</td>
            <td>${escapeHtml(doc.semester)}</td>
            <td>${doc.page_count}</td>
            <td><span class="pill pill-ready">${doc.chunk_count} chunks</span></td>
            <td>
              <button class="btn-outline btn-table inspect-doc-btn" type="button" data-filename="${escapeHtml(doc.filename)}">
                Inspect
              </button>
            </td>
          </tr>`
        )
        .join("");

      documentsTableBody.querySelectorAll(".inspect-doc-btn").forEach((btn) => {
        btn.addEventListener("click", () => inspectDocumentChunks(btn.dataset.filename));
      });
    } catch (err) {
      documentsTableBody.innerHTML =
        '<tr><td colspan="7">Failed to fetch indexed documents.</td></tr>';
    }
  };

  uploadForm?.addEventListener("submit", async (event) => {
    event.preventDefault();
    const file = uploadFileInput?.files?.[0];
    if (!file) {
      uploadStatus.className = "upload-status error";
      uploadStatus.textContent = "Please choose a PDF, TXT, or Markdown file first.";
      return;
    }

    const formData = new FormData();
    formData.append("file", file);
    formData.append("department", document.getElementById("uploadDepartment").value);
    formData.append("category", document.getElementById("uploadCategory").value);
    formData.append("semester", document.getElementById("uploadSemester").value);

    uploadStatus.className = "upload-status";
    uploadStatus.textContent = `Indexing ${file.name}...`;

    try {
      const res = await fetch("/api/documents/upload", {
        method: "POST",
        body: formData,
      });
      const payload = await res.json();
      if (!res.ok) throw new Error(payload.detail || `HTTP ${res.status}`);

      uploadStatus.className = "upload-status success";
      uploadStatus.textContent = payload.message;
      uploadForm.reset();
      uploadFileLabel.textContent = "Choose PDF, TXT, or Markdown file...";
      await loadDocuments();
      await checkHealth();
    } catch (err) {
      uploadStatus.className = "upload-status error";
      uploadStatus.textContent = `Upload failed: ${err.message}`;
    }
  });

  reindexBtn?.addEventListener("click", async () => {
    uploadStatus.className = "upload-status";
    uploadStatus.textContent = "Re-indexing data/raw/ directory...";
    try {
      const res = await fetch("/api/documents/reindex", { method: "POST" });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const payload = await res.json();
      uploadStatus.className = "upload-status success";
      uploadStatus.textContent = `Re-indexed ${payload.indexed_count} file(s). Total chunks: ${payload.total_chunks}.`;
      await loadDocuments();
      await checkHealth();
    } catch (err) {
      uploadStatus.className = "upload-status error";
      uploadStatus.textContent = `Re-index failed: ${err.message}`;
    }
  });

  // Live /api/health polling on boot
  const checkHealth = async () => {
    const dot = document.getElementById("sidebarHealthDot");
    const sideText = document.getElementById("sidebarHealthText");
    const kpiStatus = document.getElementById("kpiHealthStatus");
    const kpiDocs = document.getElementById("kpiDocCount");
    const kpiChunks = document.getElementById("kpiChunkCount");

    try {
      const res = await fetch("/api/health");
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();

      dot.classList.add("online");
      sideText.textContent = `FastAPI Online · v${data.version}`;
      kpiStatus.textContent = "Healthy";
      kpiDocs.textContent = String(data.indexed_documents_count ?? data.raw_documents_count);
      if (kpiChunks && data.total_chunks_count !== undefined) {
        kpiChunks.textContent = String(data.total_chunks_count);
      }
    } catch (err) {
      sideText.textContent = "Backend unreachable";
      kpiStatus.textContent = "Offline";
    }
  };

  checkHealth();
  loadDocuments();
});
