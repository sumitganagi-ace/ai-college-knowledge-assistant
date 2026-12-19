
/**
 * AI College Knowledge Assistant — Phase 5 Dashboard Controller
 * Includes PDF citation navigation, chat history, RAG, tools and analytics.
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
  if (window.lucide) window.lucide.createIcons();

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
  let activeSessionId = localStorage.getItem("scholar_rag_session_id") || null;

  const welcomeBannerTemplate =
    chatMessages?.querySelector(".welcome-banner")?.outerHTML || "";

  // --------------------------------------------------
  // Navigation
  // --------------------------------------------------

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

      sidebar?.classList.remove("open");
    });
  });

  openSidebarBtn?.addEventListener("click", () => {
    sidebar?.classList.add("open");
  });

  closeSidebarBtn?.addEventListener("click", () => {
    sidebar?.classList.remove("open");
  });

  // --------------------------------------------------
  // Citation Drawer
  // --------------------------------------------------

  const toggleDrawer = (forceOpen = null) => {
    if (!appShell) return;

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

  // --------------------------------------------------
  // PDF Citation Navigation
  // --------------------------------------------------

  const drawerOpenPdfBtn = document.getElementById("drawerOpenPdfBtn");

  const updatePdfLink = (filename, page) => {
    if (!drawerOpenPdfBtn) return;

    const source = String(filename || "").trim();
    const pageNumber = Math.max(1, Number.parseInt(page, 10) || 1);

    if (source.toLowerCase().endsWith(".pdf")) {
      drawerOpenPdfBtn.href =
        `/api/documents/${encodeURIComponent(source)}/file#page=${pageNumber}`;

      drawerOpenPdfBtn.hidden = false;
      drawerOpenPdfBtn.style.display = "inline-flex";
    } else {
      drawerOpenPdfBtn.href = "#";
      drawerOpenPdfBtn.hidden = true;
      drawerOpenPdfBtn.style.display = "none";
    }

    if (window.lucide) {
      window.lucide.createIcons();
    }
  };

  // --------------------------------------------------
  // Theme
  // --------------------------------------------------

  const savedTheme = localStorage.getItem("scholar_rag_theme") || "dark";
  document.documentElement.setAttribute("data-theme", savedTheme);

  themeToggleBtn?.addEventListener("click", () => {
    const current = document.documentElement.getAttribute("data-theme");
    const next = current === "dark" ? "light" : "dark";

    document.documentElement.setAttribute("data-theme", next);
    localStorage.setItem("scholar_rag_theme", next);
  });

  // --------------------------------------------------
  // Department and Semester Filters
  // --------------------------------------------------

  const updateScopeLabel = () => {
    if (!departmentFilter || !semesterFilter || !activeScopeLabel) return;

    const deptText =
      departmentFilter.options[departmentFilter.selectedIndex].text;

    const semText =
      semesterFilter.options[semesterFilter.selectedIndex].text;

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

  // --------------------------------------------------
  // Citation Click Handling
  // --------------------------------------------------

  const bindCitationClicks = (root = document) => {
    root.querySelectorAll(".citation-pill").forEach((pill) => {
      if (pill.dataset.bound === "true") return;

      pill.dataset.bound = "true";

      pill.addEventListener("click", () => {
        const source = pill.dataset.source || "Unknown source";
        const page = pill.dataset.page || 1;

        document.getElementById("drawerSourceName").textContent = source;
        document.getElementById("drawerPageTag").textContent = `Page ${page}`;

        document.getElementById("drawerDeptTag").textContent =
          pill.dataset.dept || "GENERAL";

        document.getElementById("drawerSemTag").textContent =
          `Sem: ${pill.dataset.sem || "All"}`;

        document.getElementById("drawerSnippet").textContent =
          pill.dataset.snippet || "";

        updatePdfLink(source, page);
        toggleDrawer(true);
      });
    });
  };

  bindCitationClicks();

  // --------------------------------------------------
  // Prompt Chips
  // --------------------------------------------------

  const bindPromptChips = (root = document) => {
    root.querySelectorAll(".prompt-chip").forEach((chip) => {
      if (chip.dataset.bound === "true") return;

      chip.dataset.bound = "true";

      chip.addEventListener("click", () => {
        if (!chatInput) return;

        chatInput.value = chip.dataset.prompt || "";
        chatInput.focus();
      });
    });
  };

  bindPromptChips();

  // --------------------------------------------------
  // RAG Chat Rendering
  // --------------------------------------------------

  const renderCitationPill = (cit) => {
    const btn = document.createElement("button");

    btn.type = "button";
    btn.className = "citation-pill";
    btn.textContent = `[${cit.source}, Page ${cit.page}]`;

    btn.dataset.source = cit.source || "";
    btn.dataset.page = String(cit.page || 1);
    btn.dataset.dept = cit.department || "GENERAL";
    btn.dataset.sem = cit.semester || "all";
    btn.dataset.snippet = cit.snippet || "";

    btn.title =
      cit.score !== undefined
        ? `Relevance: ${Math.round(cit.score * 100)}%`
        : "Inspect source";

    return btn;
  };

  const appendRagMessage = ({
    role,
    text,
    grounded = true,
    confidence = 0,
    citations = [],
  }) => {
    if (!chatMessages) return;

    const wrapper = document.createElement("div");
    wrapper.className = `message ${role}`;

    const avatar = document.createElement("div");
    avatar.className = "message-avatar";

    avatar.innerHTML =
      role === "user"
        ? '<i data-lucide="user"></i>'
        : '<i data-lucide="bot"></i>';

    const body = document.createElement("div");
    body.className = "message-body";

    const meta = document.createElement("div");
    meta.className = "message-meta";

    if (role === "user") {
      meta.innerHTML = '<span class="sender">Student</span>';
    } else if (grounded) {
      const confPct = Math.round(confidence * 100);

      meta.innerHTML = `
        <span class="sender">ScholarRAG Assistant</span>
        <span class="badge-grounded">Grounded · ${confPct}% match</span>
      `;
    } else {
      meta.innerHTML = `
        <span class="sender">ScholarRAG Assistant</span>
        <span class="badge-unverified">No Verified Match</span>
      `;
    }

    const content = document.createElement("div");
    content.className = "answer-lines";

    const lines = String(text).split("\n").filter((line) => line.trim());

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

      citations.forEach((cit) => {
        strip.appendChild(renderCitationPill(cit));
      });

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

  const showTypingIndicator = () => {
    const el = document.createElement("div");

    el.className = "message assistant";
    el.id = "typingIndicator";

    el.innerHTML = `
      <div class="message-avatar">
        <i data-lucide="bot"></i>
      </div>
      <div class="message-body">
        <span class="typing-indicator">
          Searching indexed documents & verifying citations...
        </span>
      </div>
    `;

    chatMessages.appendChild(el);

    if (window.lucide) window.lucide.createIcons();

    chatMessages.scrollTop = chatMessages.scrollHeight;
  };

  const removeTypingIndicator = () => {
    document.getElementById("typingIndicator")?.remove();
  };

  const resetChatCanvas = () => {
    if (!chatMessages) return;

    chatMessages.innerHTML = welcomeBannerTemplate;

    bindPromptChips();
    bindCitationClicks();

    if (window.lucide) window.lucide.createIcons();
  };

  // --------------------------------------------------
  // Chat Input and Keyboard Shortcuts
  // --------------------------------------------------

  chatInput?.addEventListener("input", () => {
    chatInput.style.height = "auto";
    chatInput.style.height = `${Math.min(chatInput.scrollHeight, 140)}px`;
  });

  chatInput?.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      chatForm?.requestSubmit();
    }
  });

  document.addEventListener("keydown", (event) => {
    if (
      (event.ctrlKey || event.metaKey) &&
      event.key.toLowerCase() === "k"
    ) {
      event.preventDefault();

      document.querySelector('.nav-item[data-view="chat"]')?.click();
      chatInput?.focus();
    } else if (event.key === "Escape") {
      sidebar?.classList.remove("open");

      if (window.innerWidth <= 1180) {
        toggleDrawer(false);
      }
    }
  });

  // --------------------------------------------------
  // Chat API
  // --------------------------------------------------

  chatForm?.addEventListener("submit", async (event) => {
    event.preventDefault();

    const question = chatInput.value.trim();
    if (!question) return;

    appendRagMessage({
      role: "user",
      text: question,
    });

    chatInput.value = "";
    chatInput.style.height = "auto";

    const sendBtn = document.getElementById("sendChatBtn");

    if (sendBtn) sendBtn.disabled = true;

    showTypingIndicator();

    try {
      const res = await fetch("/api/chat", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          question,
          department: departmentFilter?.value || "all",
          semester: semesterFilter?.value || "all",
          top_k: 4,
          session_id: activeSessionId,
        }),
      });

      if (!res.ok) {
        throw new Error(`HTTP ${res.status}`);
      }

      const data = await res.json();

      removeTypingIndicator();

      if (data.session_id) {
        activeSessionId = data.session_id;

        localStorage.setItem(
          "scholar_rag_session_id",
          activeSessionId
        );
      }

      queryCount += 1;

      const queryCountElement =
        document.getElementById("kpiQueryCount");

      if (queryCountElement) {
        queryCountElement.textContent = String(queryCount);
      }

      appendRagMessage({
        role: "assistant",
        text: data.answer,
        grounded: data.grounded,
        confidence: data.confidence,
        citations: data.citations || [],
      });

      if (data.citations && data.citations.length > 0) {
        const topCit = data.citations[0];

        document.getElementById("drawerSourceName").textContent =
          topCit.source || "Unknown source";

        document.getElementById("drawerPageTag").textContent =
          `Page ${topCit.page || 1}`;

        document.getElementById("drawerDeptTag").textContent =
          topCit.department || "GENERAL";

        document.getElementById("drawerSemTag").textContent =
          `Sem: ${topCit.semester || "all"}`;

        document.getElementById("drawerSnippet").textContent =
          topCit.snippet || "";

        updatePdfLink(topCit.source, topCit.page);
      } else {
        updatePdfLink("", 1);
      }

      await loadAnalytics();
      await loadSessions();

    } catch (err) {
      removeTypingIndicator();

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

  // --------------------------------------------------
  // Knowledge Base Manager
  // --------------------------------------------------

  const uploadForm = document.getElementById("uploadForm");
  const uploadFileInput = document.getElementById("uploadFileInput");
  const uploadFileLabel = document.getElementById("uploadFileLabel");
  const uploadStatus = document.getElementById("uploadStatus");
  const documentsTableBody = document.getElementById("documentsTableBody");
  const reindexBtn = document.getElementById("reindexBtn");

  uploadFileInput?.addEventListener("change", () => {
    const file = uploadFileInput.files?.[0];

    if (uploadFileLabel) {
      uploadFileLabel.textContent = file
        ? file.name
        : "Choose PDF, TXT, or Markdown file...";
    }
  });

  const escapeHtml = (str) =>
    String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");

  // --------------------------------------------------
  // Inspect Document Chunks
  // --------------------------------------------------

  const inspectDocumentChunks = async (filename) => {
    try {
      const res = await fetch(
        `/api/documents/${encodeURIComponent(filename)}/chunks`
      );

      if (!res.ok) {
        throw new Error(`HTTP ${res.status}`);
      }

      const data = await res.json();
      const first = data.chunks?.[0];

      if (!first) return;

      document.getElementById("drawerSourceName").textContent =
        `${filename} (${data.chunk_count} chunks)`;

      document.getElementById("drawerPageTag").textContent =
        `Page ${first.page}`;

      document.getElementById("drawerDeptTag").textContent =
        first.department || "GENERAL";

      document.getElementById("drawerSemTag").textContent =
        `Sem: ${first.semester || "all"}`;

      document.getElementById("drawerSnippet").textContent =
        first.text || "";

      updatePdfLink(filename, first.page);

      toggleDrawer(true);

    } catch (err) {
      if (uploadStatus) {
        uploadStatus.className = "upload-status error";
        uploadStatus.textContent =
          `Could not load chunks for ${filename}.`;
      }
    }
  };

  // --------------------------------------------------
  // Load Documents
  // --------------------------------------------------

  const loadDocuments = async () => {
    if (!documentsTableBody) return;

    const dept = departmentFilter?.value || "all";
    const sem = semesterFilter?.value || "all";

    const params = new URLSearchParams({
      department: dept,
      semester: sem,
    });

    try {
      const res = await fetch(`/api/documents?${params.toString()}`);

      if (!res.ok) {
        throw new Error(`HTTP ${res.status}`);
      }

      const data = await res.json();

      document.getElementById("kpiDocCount").textContent =
        String(data.total_documents);

      document.getElementById("kpiChunkCount").textContent =
        String(data.total_chunks);

      if (!data.documents.length) {
        documentsTableBody.innerHTML = `
          <tr>
            <td colspan="7">
              No documents match the current Department/Semester filter.
            </td>
          </tr>
        `;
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
              <td>
                <span class="pill pill-ready">
                  ${doc.chunk_count} chunks
                </span>
              </td>
              <td>
                <button
                  class="btn-outline btn-table inspect-doc-btn"
                  type="button"
                  data-filename="${escapeHtml(doc.filename)}"
                >
                  Inspect
                </button>
              </td>
            </tr>
          `
        )
        .join("");

      documentsTableBody
        .querySelectorAll(".inspect-doc-btn")
        .forEach((btn) => {
          btn.addEventListener("click", () => {
            inspectDocumentChunks(btn.dataset.filename);
          });
        });

    } catch (err) {
      documentsTableBody.innerHTML = `
        <tr>
          <td colspan="7">Failed to fetch indexed documents.</td>
        </tr>
      `;
    }
  };

  // --------------------------------------------------
  // Upload Document
  // --------------------------------------------------

  uploadForm?.addEventListener("submit", async (event) => {
    event.preventDefault();

    const file = uploadFileInput?.files?.[0];

    if (!file) {
      uploadStatus.className = "upload-status error";
      uploadStatus.textContent =
        "Please choose a PDF, TXT, or Markdown file first.";
      return;
    }

    const formData = new FormData();

    formData.append("file", file);
    formData.append(
      "department",
      document.getElementById("uploadDepartment").value
    );
    formData.append(
      "category",
      document.getElementById("uploadCategory").value
    );
    formData.append(
      "semester",
      document.getElementById("uploadSemester").value
    );

    uploadStatus.className = "upload-status";
    uploadStatus.textContent = `Indexing ${file.name}...`;

    try {
      const res = await fetch("/api/documents/upload", {
        method: "POST",
        body: formData,
      });

      const payload = await res.json();

      if (!res.ok) {
        throw new Error(payload.detail || `HTTP ${res.status}`);
      }

      uploadStatus.className = "upload-status success";
      uploadStatus.textContent = payload.message;

      uploadForm.reset();

      uploadFileLabel.textContent =
        "Choose PDF, TXT, or Markdown file...";

      await loadDocuments();
      await checkHealth();
      await loadAnalytics();

    } catch (err) {
      uploadStatus.className = "upload-status error";
      uploadStatus.textContent = `Upload failed: ${err.message}`;
    }
  });

  // --------------------------------------------------
  // Reindex Documents
  // --------------------------------------------------

  reindexBtn?.addEventListener("click", async () => {
    uploadStatus.className = "upload-status";
    uploadStatus.textContent = "Re-indexing data/raw/ directory...";

    try {
      const res = await fetch("/api/documents/reindex", {
        method: "POST",
      });

      if (!res.ok) {
        throw new Error(`HTTP ${res.status}`);
      }

      const payload = await res.json();

      uploadStatus.className = "upload-status success";

      uploadStatus.textContent =
        `Re-indexed ${payload.indexed_count} file(s). ` +
        `Total chunks: ${payload.total_chunks}.`;

      await loadDocuments();
      await checkHealth();
      await loadAnalytics();

    } catch (err) {
      uploadStatus.className = "upload-status error";
      uploadStatus.textContent =
        `Re-index failed: ${err.message}`;
    }
  });

  // --------------------------------------------------
  // Backend Health
  // --------------------------------------------------

  const checkHealth = async () => {
    const dot = document.getElementById("sidebarHealthDot");
    const sideText = document.getElementById("sidebarHealthText");
    const kpiStatus = document.getElementById("kpiHealthStatus");
    const kpiDocs = document.getElementById("kpiDocCount");
    const kpiChunks = document.getElementById("kpiChunkCount");

    try {
      const res = await fetch("/api/health");

      if (!res.ok) {
        throw new Error(`HTTP ${res.status}`);
      }

      const data = await res.json();

      dot?.classList.add("online");

      if (sideText) {
        sideText.textContent = `FastAPI Online · v${data.version}`;
      }

      if (kpiStatus) {
        kpiStatus.textContent = "Healthy";
      }

      if (kpiDocs) {
        kpiDocs.textContent = String(
          data.indexed_documents_count ?? data.raw_documents_count
        );
      }

      if (
        kpiChunks &&
        data.total_chunks_count !== undefined
      ) {
        kpiChunks.textContent = String(data.total_chunks_count);
      }

    } catch (err) {
      if (sideText) sideText.textContent = "Backend unreachable";
      if (kpiStatus) kpiStatus.textContent = "Offline";
      dot?.classList.remove("online");
    }
  };

  // --------------------------------------------------
  // Academic Calculators
  // --------------------------------------------------

  const sgpaRows = document.getElementById("sgpaRows");
  const cgpaRows = document.getElementById("cgpaRows");

  const sgpaResultBox = document.getElementById("sgpaResultBox");
  const cgpaResultBox = document.getElementById("cgpaResultBox");

  const attendanceForm = document.getElementById("attendanceForm");
  const attendanceResultBox =
    document.getElementById("attendanceResultBox");

  const countdownGrid = document.getElementById("countdownGrid");

  const GRADE_OPTIONS = ["O", "A+", "A", "B+", "B", "C", "P", "F"];

  const addCourseRow = (
    name = "Machine Learning",
    credits = 4,
    grade = "A+"
  ) => {
    if (!sgpaRows) return;

    const row = document.createElement("div");
    row.className = "calc-row";

    row.innerHTML = `
      <input
        type="text"
        class="form-control course-name"
        value="${escapeHtml(name)}"
        placeholder="Course title"
      />

      <input
        type="number"
        class="form-control course-credits"
        value="${credits}"
        min="0.5"
        max="20"
        step="0.5"
      />

      <select class="form-control course-grade">
        ${GRADE_OPTIONS.map(
          (g) => `
            <option value="${g}" ${g === grade ? "selected" : ""}>
              ${g}
            </option>
          `
        ).join("")}
      </select>

      <button
        type="button"
        class="icon-btn remove-row-btn"
        title="Remove row"
        aria-label="Remove row"
      >
        ×
      </button>
    `;

    row.querySelector(".remove-row-btn").addEventListener("click", () => {
      if (sgpaRows.children.length > 1) row.remove();
    });

    sgpaRows.appendChild(row);
  };

  const addSemesterRow = (sem = 1, credits = 22, sgpa = 8.6) => {
    if (!cgpaRows) return;

    const row = document.createElement("div");
    row.className = "calc-row";

    row.innerHTML = `
      <input
        type="number"
        class="form-control sem-num"
        value="${sem}"
        min="1"
        max="10"
        placeholder="Semester"
      />

      <input
        type="number"
        class="form-control sem-credits"
        value="${credits}"
        min="1"
        max="60"
        step="0.5"
        placeholder="Credits"
      />

      <input
        type="number"
        class="form-control sem-sgpa"
        value="${sgpa}"
        min="0"
        max="10"
        step="0.01"
        placeholder="SGPA"
      />

      <button
        type="button"
        class="icon-btn remove-row-btn"
        title="Remove row"
        aria-label="Remove row"
      >
        ×
      </button>
    `;

    row.querySelector(".remove-row-btn").addEventListener("click", () => {
      if (cgpaRows.children.length > 1) row.remove();
    });

    cgpaRows.appendChild(row);
  };

  if (sgpaRows) {
    addCourseRow("22AM501 Machine Learning", 4, "O");
    addCourseRow("22AM502 Deep Learning", 4, "A+");
    addCourseRow("22AM503 NLP & Transformers", 3, "A");
    addCourseRow("22AM507 ML/DL Lab", 2, "O");
  }

  if (cgpaRows) {
    addSemesterRow(1, 20, 8.45);
    addSemesterRow(2, 20, 8.80);
    addSemesterRow(3, 22, 9.05);
    addSemesterRow(4, 22, 8.95);
  }

  document.querySelectorAll("[data-gpa-tab]").forEach((tab) => {
    tab.addEventListener("click", () => {
      document
        .querySelectorAll("[data-gpa-tab]")
        .forEach((t) => t.classList.remove("active"));

      tab.classList.add("active");

      const mode = tab.dataset.gpaTab;

      document.getElementById("sgpaPanel").style.display =
        mode === "sgpa" ? "block" : "none";

      document.getElementById("cgpaPanel").style.display =
        mode === "cgpa" ? "block" : "none";
    });
  });

  document
    .getElementById("addCourseRowBtn")
    ?.addEventListener("click", () => {
      addCourseRow("New Course", 3, "A");
    });

  document
    .getElementById("addSemesterRowBtn")
    ?.addEventListener("click", () => {
      addSemesterRow(cgpaRows.children.length + 1, 22, 8.5);
    });

  // --------------------------------------------------
  // SGPA Calculator
  // --------------------------------------------------

  const computeSgpa = async () => {
    if (!sgpaRows || !sgpaResultBox) return;

    try {
      const courses = Array.from(
        sgpaRows.querySelectorAll(".calc-row")
      ).map((row) => ({
        course_name:
          row.querySelector(".course-name").value.trim() || "Course",
        credits:
          Number(row.querySelector(".course-credits").value) || 1,
        grade: row.querySelector(".course-grade").value,
      }));

      const res = await fetch("/api/tools/sgpa", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ courses }),
      });

      const data = await res.json();

      if (!res.ok) {
        throw new Error(data.detail || "Invalid SGPA input.");
      }

      sgpaResultBox.innerHTML = `
        <div class="result-grid">
          <div class="result-stat">
            <span>Computed SGPA</span>
            <strong>${data.sgpa.toFixed(2)} / 10</strong>
          </div>

          <div class="result-stat">
            <span>Credits (Earned / Total)</span>
            <strong>${data.earned_credits} / ${data.total_credits}</strong>
          </div>

          <div class="result-stat">
            <span>% ((SGPA - 0.75) × 10)</span>
            <strong>${data.percentage_deducted.toFixed(2)}%</strong>
          </div>

          <div class="result-stat">
            <span>% (SGPA × 9.5)</span>
            <strong>${data.percentage_factor.toFixed(2)}%</strong>
          </div>
        </div>
      `;

    } catch (err) {
      sgpaResultBox.textContent = err.message;
    }
  };

  // --------------------------------------------------
  // CGPA Calculator
  // --------------------------------------------------

  const computeCgpa = async () => {
    if (!cgpaRows || !cgpaResultBox) return;

    try {
      const semesters = Array.from(
        cgpaRows.querySelectorAll(".calc-row")
      ).map((row) => ({
        semester: Number(row.querySelector(".sem-num").value) || 1,
        credits: Number(row.querySelector(".sem-credits").value) || 1,
        sgpa: Number(row.querySelector(".sem-sgpa").value) || 0,
      }));

      const res = await fetch("/api/tools/cgpa", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ semesters }),
      });

      const data = await res.json();

      if (!res.ok) {
        throw new Error(data.detail || "Invalid CGPA input.");
      }

      cgpaResultBox.innerHTML = `
        <div class="result-grid">
          <div class="result-stat">
            <span>Cumulative CGPA</span>
            <strong>${data.cgpa.toFixed(2)} / 10</strong>
          </div>

          <div class="result-stat">
            <span>Total Credits</span>
            <strong>${data.total_credits}</strong>
          </div>

          <div class="result-stat">
            <span>% ((CGPA - 0.75) × 10)</span>
            <strong>${data.percentage_deducted.toFixed(2)}%</strong>
          </div>

          <div class="result-stat">
            <span>% (CGPA × 9.5)</span>
            <strong>${data.percentage_factor.toFixed(2)}%</strong>
          </div>
        </div>
      `;

    } catch (err) {
      cgpaResultBox.textContent = err.message;
    }
  };

  document
    .getElementById("calcSgpaBtn")
    ?.addEventListener("click", computeSgpa);

  document
    .getElementById("calcCgpaBtn")
    ?.addEventListener("click", computeCgpa);

  // --------------------------------------------------
  // Attendance Calculator
  // --------------------------------------------------

  const evaluateAttendanceUi = async () => {
    if (!attendanceResultBox) return;

    try {
      const attended = Number(
        document.getElementById("attendedInput")?.value ?? 0
      );

      const total = Number(
        document.getElementById("totalClassesInput")?.value ?? 1
      );

      const res = await fetch("/api/tools/attendance", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          attended_classes: attended,
          total_classes: total,
        }),
      });

      const data = await res.json();

      if (!res.ok) {
        throw new Error(data.detail || "Invalid attendance values.");
      }

      const barWidth = Math.min(
        100,
        Math.max(0, data.current_percentage)
      );

      attendanceResultBox.innerHTML = `
        <div class="countdown-top">
          <strong>${data.current_percentage.toFixed(2)}% Attendance</strong>
          <span class="pill pill-ready">${escapeHtml(data.status)}</span>
        </div>

        <div class="progress-track">
          <div
            class="progress-fill tone-${escapeHtml(data.status_tone)}"
            style="width: ${barWidth}%"
          ></div>
        </div>

        <div class="result-grid">
          <div class="result-stat">
            <span>75% Mandatory Threshold</span>
            <strong>
              ${
                data.needed_for_75 > 0
                  ? `Attend ${data.needed_for_75} more`
                  : `Can miss ${data.safe_bunks_75} classes`
              }
            </strong>
          </div>

          <div class="result-stat">
            <span>85% Distinction Threshold</span>
            <strong>
              ${
                data.needed_for_85 > 0
                  ? `Attend ${data.needed_for_85} more`
                  : `Can miss ${data.safe_bunks_85} classes`
              }
            </strong>
          </div>
        </div>
      `;

    } catch (err) {
      attendanceResultBox.textContent = err.message;
    }
  };

  attendanceForm?.addEventListener("submit", (event) => {
    event.preventDefault();
    evaluateAttendanceUi();
  });

  // --------------------------------------------------
  // Exam Countdowns
  // --------------------------------------------------

  const loadCountdowns = async () => {
    if (!countdownGrid) return;

    try {
      const res = await fetch("/api/tools/countdowns");

      if (!res.ok) {
        throw new Error(`HTTP ${res.status}`);
      }

      const items = await res.json();

      if (!items.length) {
        countdownGrid.innerHTML = `
          <p class="muted-copy">
            No schedule items found in exam_schedule_2026.md.
          </p>
        `;
        return;
      }

      countdownGrid.innerHTML = items
        .map((item) => {
          const daysText =
            item.days_remaining === 0
              ? "Today"
              : item.days_remaining > 0
                ? `${item.days_remaining}d left`
                : `${Math.abs(item.days_remaining)}d ago`;

          const metaParts = [
            item.date,
            item.course_code,
            item.venue,
          ].filter(Boolean).join(" · ");

          return `
            <div class="countdown-card">
              <div class="countdown-top">
                <span class="meta-tag">
                  ${escapeHtml(item.category.toUpperCase())}
                </span>

                <span class="countdown-days">${daysText}</span>
              </div>

              <div class="countdown-title">
                ${escapeHtml(item.title)}
              </div>

              <div class="countdown-meta">
                ${escapeHtml(metaParts)}
              </div>
            </div>
          `;
        })
        .join("");

    } catch (err) {
      countdownGrid.innerHTML = `
        <p class="muted-copy">
          Failed to load exam countdowns.
        </p>
      `;
    }
  };

  document
    .getElementById("refreshCountdownsBtn")
    ?.addEventListener("click", loadCountdowns);

  // --------------------------------------------------
  // Analytics
  // --------------------------------------------------

  const loadAnalytics = async () => {
    try {
      const res = await fetch("/api/analytics");

      if (!res.ok) return;

      const data = await res.json();

      document.getElementById("kpiDocCount").textContent =
        String(data.total_documents);

      document.getElementById("kpiChunkCount").textContent =
        String(data.total_chunks);

      document.getElementById("kpiQueryCount").textContent =
        String(data.total_queries);

      queryCount = data.total_queries;

      const elTotal = document.getElementById("statTotalQueries");
      if (elTotal) {
        elTotal.textContent = String(data.total_queries);
      }

      const elGrounded = document.getElementById("statGroundedQueries");
      if (elGrounded) {
        elGrounded.textContent = String(data.grounded_queries);
      }

      const elConf = document.getElementById("statAvgConfidence");
      if (elConf) {
        elConf.textContent =
          `${Math.round(data.avg_confidence * 100)}%`;
      }

      const elGuard = document.getElementById("statGuardrailTriggers");
      if (elGuard) {
        elGuard.textContent = String(data.guardrail_triggers);
      }

      const logsBody = document.getElementById("analyticsLogsBody");

      if (logsBody) {
        if (!data.recent_logs.length) {
          logsBody.innerHTML = `
            <tr>
              <td colspan="7">
                No queries logged yet. Ask a question in Chat Assistant
                to generate telemetry.
              </td>
            </tr>
          `;
        } else {
          logsBody.innerHTML = data.recent_logs
            .map((log) => {
              const timeStr = new Date(log.timestamp)
                .toISOString()
                .slice(11, 19);

              const statusHtml = log.grounded
                ? '<span class="pill pill-ready">Grounded</span>'
                : '<span class="badge-unverified">Guardrail</span>';

              return `
                <tr>
                  <td><code>${timeStr}</code></td>
                  <td>${escapeHtml(log.question)}</td>
                  <td>
                    ${escapeHtml(log.department_scope)}
                    /
                    ${escapeHtml(log.semester_scope)}
                  </td>
                  <td>${statusHtml}</td>
                  <td>${Math.round(log.confidence * 100)}%</td>
                  <td>
                    ${
                      log.top_source
                        ? `<code>${escapeHtml(log.top_source)}</code>`
                        : "—"
                    }
                  </td>
                  <td>${log.latency_ms} ms</td>
                </tr>
              `;
            })
            .join("");
        }
      }

    } catch (err) {
      // Ignore transient boot errors.
    }
  };

  document
    .getElementById("refreshAnalyticsBtn")
    ?.addEventListener("click", loadAnalytics);

  // --------------------------------------------------
  // Chat Session Persistence
  // --------------------------------------------------

  const sessionListEl = document.getElementById("sessionList");
  const newChatBtn = document.getElementById("newChatBtn");
  const clearHistoryBtn = document.getElementById("clearHistoryBtn");
  const exportBriefBtn = document.getElementById("exportBriefBtn");

  const loadSessionMessages = async (sessionId) => {
    try {
      const res = await fetch(
        `/api/chat/sessions/${encodeURIComponent(sessionId)}`
      );

      if (!res.ok) return false;

      const detail = await res.json();

      activeSessionId = detail.id;

      localStorage.setItem(
        "scholar_rag_session_id",
        activeSessionId
      );

      resetChatCanvas();

      detail.messages.forEach((msg) => {
        appendRagMessage({
          role: msg.role,
          text: msg.content,
          grounded: msg.grounded,
          confidence: msg.confidence,
          citations: msg.citations || [],
        });
      });

      await loadSessions();

      return true;

    } catch (err) {
      return false;
    }
  };

  const loadSessions = async () => {
    if (!sessionListEl) return;

    try {
      const res = await fetch("/api/chat/sessions");

      if (!res.ok) return;

      const sessions = await res.json();

      if (!sessions.length) {
        sessionListEl.innerHTML = `
          <p class="session-empty">No saved sessions yet.</p>
        `;
        return;
      }

      sessionListEl.innerHTML = sessions
        .map(
          (s) => `
            <button
              type="button"
              class="session-item ${
                s.id === activeSessionId ? "active" : ""
              }"
              data-session-id="${escapeHtml(s.id)}"
              title="${escapeHtml(s.title)}"
            >
              <span class="session-title">
                ${escapeHtml(s.title)}
              </span>
              <span class="session-count">${s.message_count}</span>
            </button>
          `
        )
        .join("");

      sessionListEl
        .querySelectorAll(".session-item")
        .forEach((btn) => {
          btn.addEventListener("click", () => {
            document
              .querySelector('.nav-item[data-view="chat"]')
              ?.click();

            loadSessionMessages(btn.dataset.sessionId);
          });
        });

    } catch (err) {
      // Ignore transient errors.
    }
  };

  newChatBtn?.addEventListener("click", async () => {
    try {
      const res = await fetch("/api/chat/sessions", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          department_scope: departmentFilter?.value || "all",
          semester_scope: semesterFilter?.value || "all",
        }),
      });

      if (!res.ok) {
        throw new Error(`HTTP ${res.status}`);
      }

      const created = await res.json();

      activeSessionId = created.id;

      localStorage.setItem(
        "scholar_rag_session_id",
        activeSessionId
      );

      resetChatCanvas();

      document
        .querySelector('.nav-item[data-view="chat"]')
        ?.click();

      await loadSessions();

      chatInput?.focus();

    } catch (err) {
      alert(`Could not create a new chat: ${err.message}`);
    }
  });

  clearHistoryBtn?.addEventListener("click", async () => {
    if (!confirm("Delete all saved chat sessions?")) return;

    try {
      const res = await fetch("/api/chat/sessions", {
        method: "DELETE",
      });

      if (!res.ok) {
        throw new Error(`HTTP ${res.status}`);
      }

      activeSessionId = null;

      localStorage.removeItem("scholar_rag_session_id");

      resetChatCanvas();

      await loadSessions();

    } catch (err) {
      alert(`Could not clear chat history: ${err.message}`);
    }
  });

  exportBriefBtn?.addEventListener("click", () => {
    const targetUrl = activeSessionId
      ? `/api/chat/export?session_id=${encodeURIComponent(activeSessionId)}`
      : "/api/chat/export";

    window.location.href = targetUrl;
  });

  // --------------------------------------------------
  // Initialize Dashboard
  // --------------------------------------------------

  updateScopeLabel();

  checkHealth();
  loadDocuments();
  computeSgpa();
  computeCgpa();
  evaluateAttendanceUi();
  loadCountdowns();
  loadAnalytics();

  if (activeSessionId) {
    loadSessionMessages(activeSessionId).then((loaded) => {
      if (!loaded) {
        activeSessionId = null;

        localStorage.removeItem("scholar_rag_session_id");

        loadSessions();
      }
    });
  } else {
    loadSessions();
  }
});
