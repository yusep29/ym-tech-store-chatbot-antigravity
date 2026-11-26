// Frontend SPA state & UI controller for YM-Tech Store Customer Support Chatbot

const STORAGE_KEYS = {
  SESSION_ID: "ymtech_session_id",
  MESSAGES: "ymtech_chat_messages",
  THEME: "ymtech_theme",
};

const state = {
  sessionId: "",
  messages: [],
  isLoading: false,
  theme: "light",
  knowledgeBase: {
    store_name: "YM-Tech Store",
    products: [],
    faqs: [],
  },
  selectedCategory: "Semua",
  activePanel: {
    kbOpen: false,
    tab: "products", // "products" | "faqs"
    mode: "view", // "view" | "create" | "edit"
    editingId: null,
    search: "",
  },
  activeProduct: null,
};

const els = {
  sidebar: document.getElementById("sidebar"),
  sidebarBackdrop: document.getElementById("sidebarBackdrop"),
  openSidebarBtn: document.getElementById("openSidebarBtn"),
  closeSidebarBtn: document.getElementById("closeSidebarBtn"),
  storeNameTitle: document.getElementById("storeNameTitle"),
  statProductCount: document.getElementById("statProductCount"),
  statFaqCount: document.getElementById("statFaqCount"),
  categoryFilterPills: document.getElementById("categoryFilterPills"),
  sidebarProductList: document.getElementById("sidebarProductList"),
  chatMessages: document.getElementById("chatMessages"),
  chatForm: document.getElementById("chatForm"),
  chatInput: document.getElementById("chatInput"),
  sendBtn: document.getElementById("sendBtn"),
  quickPromptsBar: document.getElementById("quickPromptsBar"),
  newChatSidebarBtn: document.getElementById("newChatSidebarBtn"),
  resetChatBtn: document.getElementById("resetChatBtn"),
  themeToggleBtn: document.getElementById("themeToggleBtn"),
  themeIconSun: document.getElementById("themeIconSun"),
  themeIconMoon: document.getElementById("themeIconMoon"),
  openKbBtn: document.getElementById("openKbBtn"),
  headerKbBtn: document.getElementById("headerKbBtn"),
  kbModal: document.getElementById("kbModal"),
  closeKbModalBtn: document.getElementById("closeKbModalBtn"),
  tabProductsBtn: document.getElementById("tabProductsBtn"),
  tabFaqsBtn: document.getElementById("tabFaqsBtn"),
  tabProdCount: document.getElementById("tabProdCount"),
  tabFaqCount: document.getElementById("tabFaqCount"),
  kbSearchInput: document.getElementById("kbSearchInput"),
  addKbItemBtn: document.getElementById("addKbItemBtn"),
  kbFormContainer: document.getElementById("kbFormContainer"),
  kbListContainer: document.getElementById("kbListContainer"),
  productModal: document.getElementById("productModal"),
  closeProductModalBtn: document.getElementById("closeProductModalBtn"),
  productModalCategory: document.getElementById("productModalCategory"),
  productModalTitle: document.getElementById("productModalTitle"),
  productModalBody: document.getElementById("productModalBody"),
  askAboutProductBtn: document.getElementById("askAboutProductBtn"),
  toastContainer: document.getElementById("toastContainer"),
};

function generateId() {
  if (window.crypto && typeof window.crypto.randomUUID === "function") {
    return window.crypto.randomUUID();
  }
  return `sess-${Date.now()}-${Math.random().toString(16).slice(2, 10)}`;
}

function escapeHtml(text) {
  return String(text)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function formatPrice(amount) {
  return `Rp ${Number(amount || 0).toLocaleString("id-ID")}`;
}

function formatTime(isoString) {
  const d = isoString ? new Date(isoString) : new Date();
  return d.toLocaleTimeString("id-ID", { hour: "2-digit", minute: "2-digit" });
}

function renderFormattedText(rawText) {
  const safe = escapeHtml(rawText || "");
  const lines = safe.split("\n");
  let html = "";
  let inList = false;

  const formatInline = (line) =>
    line.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");

  for (const line of lines) {
    const trimmed = line.trim();
    if (trimmed === "---") {
      if (inList) {
        html += "</ul>";
        inList = false;
      }
      html += "<hr />";
      continue;
    }

    if (trimmed.startsWith("- ")) {
      if (!inList) {
        html += "<ul>";
        inList = true;
      }
      html += `<li>${formatInline(trimmed.slice(2))}</li>`;
      continue;
    }

    if (inList) {
      html += "</ul>";
      inList = false;
    }

    if (trimmed === "") {
      continue;
    }

    html += `<p>${formatInline(line)}</p>`;
  }

  if (inList) {
    html += "</ul>";
  }

  return html || "<p></p>";
}

function showToast(message, type = "info") {
  const toast = document.createElement("div");
  toast.className = `toast ${type}`;
  toast.textContent = message;
  els.toastContainer.appendChild(toast);
  setTimeout(() => {
    toast.remove();
  }, 3200);
}

function applyTheme(theme) {
  state.theme = theme === "dark" ? "dark" : "light";
  document.documentElement.setAttribute("data-theme", state.theme);
  localStorage.setItem(STORAGE_KEYS.THEME, state.theme);
  els.themeIconSun.classList.toggle("hidden", state.theme === "light");
  els.themeIconMoon.classList.toggle("hidden", state.theme === "dark");
}

function saveMessages() {
  try {
    localStorage.setItem(STORAGE_KEYS.MESSAGES, JSON.stringify(state.messages));
  } catch {
    // Ignore storage quota errors cleanly
  }
}

function createWelcomeMessage() {
  return {
    role: "bot",
    text:
      `Halo! Selamat datang di **${state.knowledgeBase.store_name}**.\n\n` +
      "Saya siap membantu menjawab pertanyaan Anda seputar produk, harga, stok, spesifikasi, " +
      "maupun kebijakan pengiriman, pembayaran, garansi, dan retur. Silakan pilih pertanyaan cepat " +
      "di bawah atau ketik pertanyaan Anda langsung.",
    timestamp: new Date().toISOString(),
    citations: [],
    faqCitations: [],
    suggestedFollowups: [
      "Produk apa saja yang tersedia?",
      "Apakah ada headphone wireless di bawah 1 juta?",
      "Bagaimana kebijakan pengiriman & ongkir?",
    ],
    isFallback: false,
  };
}

function loadSession() {
  const savedTheme = localStorage.getItem(STORAGE_KEYS.THEME) || "light";
  applyTheme(savedTheme);

  let sessionId = localStorage.getItem(STORAGE_KEYS.SESSION_ID);
  if (!sessionId) {
    sessionId = generateId();
    localStorage.setItem(STORAGE_KEYS.SESSION_ID, sessionId);
  }
  state.sessionId = sessionId;

  try {
    const raw = localStorage.getItem(STORAGE_KEYS.MESSAGES);
    const parsed = raw ? JSON.parse(raw) : null;
    if (Array.isArray(parsed) && parsed.length > 0) {
      state.messages = parsed;
      return;
    }
  } catch {
    // Fallback to fresh welcome message
  }
  state.messages = [createWelcomeMessage()];
  saveMessages();
}

function resetConversation() {
  state.sessionId = generateId();
  localStorage.setItem(STORAGE_KEYS.SESSION_ID, state.sessionId);
  state.messages = [createWelcomeMessage()];
  saveMessages();
  renderMessages();
  closeSidebar();
  showToast("Percakapan baru dimulai.", "success");
}

function openSidebar() {
  els.sidebar.classList.add("open");
  els.sidebarBackdrop.classList.remove("hidden");
}

function closeSidebar() {
  els.sidebar.classList.remove("open");
  els.sidebarBackdrop.classList.add("hidden");
}

function renderMessages() {
  els.chatMessages.innerHTML = "";

  state.messages.forEach((msg, index) => {
    const row = document.createElement("div");
    row.className = `message-row ${msg.role}`;

    if (msg.role === "bot") {
      const avatar = document.createElement("div");
      avatar.className = "msg-avatar";
      avatar.textContent = "CS";
      row.appendChild(avatar);
    }

    const col = document.createElement("div");
    col.className = "message-col";

    const bubble = document.createElement("div");
    bubble.className = "bubble";
    if (msg.isFallback) {
      bubble.classList.add("fallback-bubble");
    }
    bubble.innerHTML = renderFormattedText(msg.text);
    col.appendChild(bubble);

    // Product citations
    if (Array.isArray(msg.citations) && msg.citations.length > 0) {
      const grid = document.createElement("div");
      grid.className = "citations-grid";
      msg.citations.forEach((prod) => {
        const card = document.createElement("button");
        card.type = "button";
        card.className = "citation-card";
        const stockClass = prod.stock > 0 ? "stock-in" : "stock-out";
        const stockLabel = prod.stock > 0 ? `Stok: ${prod.stock}` : "Habis";
        card.innerHTML = `
          <div class="citation-cat">${escapeHtml(prod.category)}</div>
          <div class="citation-name">${escapeHtml(prod.name)}</div>
          <div class="citation-bottom">
            <span class="citation-price">${escapeHtml(formatPrice(prod.price))}</span>
            <span class="stock-pill ${stockClass}">${escapeHtml(stockLabel)}</span>
          </div>
        `;
        card.addEventListener("click", () => openProductModal(prod));
        grid.appendChild(card);
      });
      col.appendChild(grid);
    }

    // FAQ citations
    if (Array.isArray(msg.faqCitations) && msg.faqCitations.length > 0) {
      const faqWrap = document.createElement("div");
      faqWrap.className = "faq-citations";
      msg.faqCitations.forEach((faq) => {
        const pill = document.createElement("span");
        pill.className = "faq-pill";
        pill.textContent = `Referensi FAQ: ${faq.category}`;
        faqWrap.appendChild(pill);
      });
      col.appendChild(faqWrap);
    }

    // Suggested follow-ups only on the last bot message
    const isLast = index === state.messages.length - 1;
    if (
      msg.role === "bot" &&
      isLast &&
      !state.isLoading &&
      Array.isArray(msg.suggestedFollowups) &&
      msg.suggestedFollowups.length > 0
    ) {
      const chipWrap = document.createElement("div");
      chipWrap.className = "followup-chips";
      msg.suggestedFollowups.forEach((q) => {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "followup-chip";
        btn.textContent = q;
        btn.addEventListener("click", () => sendMessage(q));
        chipWrap.appendChild(btn);
      });
      col.appendChild(chipWrap);
    }

    const meta = document.createElement("div");
    meta.className = "msg-meta";
    meta.innerHTML = `<span>${escapeHtml(formatTime(msg.timestamp))}</span>`;
    if (msg.role === "bot") {
      const copyBtn = document.createElement("button");
      copyBtn.type = "button";
      copyBtn.className = "copy-btn";
      copyBtn.textContent = "Salin";
      copyBtn.addEventListener("click", async () => {
        try {
          await navigator.clipboard.writeText(msg.text);
          showToast("Jawaban disalin ke clipboard.", "success");
        } catch {
          showToast("Gagal menyalin teks.", "error");
        }
      });
      meta.appendChild(copyBtn);
    }
    col.appendChild(meta);

    row.appendChild(col);
    els.chatMessages.appendChild(row);
  });

  if (state.isLoading) {
    const typingRow = document.createElement("div");
    typingRow.className = "message-row bot";
    typingRow.innerHTML = `
      <div class="msg-avatar">CS</div>
      <div class="message-col">
        <div class="bubble">
          <div class="typing-dots" aria-label="Sedang mengetik">
            <span></span><span></span><span></span>
          </div>
        </div>
      </div>
    `;
    els.chatMessages.appendChild(typingRow);
  }

  els.chatMessages.scrollTop = els.chatMessages.scrollHeight;
}

async function sendMessage(text) {
  const trimmed = (text || "").trim();
  if (!trimmed || state.isLoading) return;

  state.messages.push({
    role: "user",
    text: trimmed,
    timestamp: new Date().toISOString(),
  });
  state.isLoading = true;
  els.chatInput.value = "";
  autoResizeTextarea();
  els.sendBtn.disabled = true;
  saveMessages();
  renderMessages();

  try {
    const response = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        session_id: state.sessionId,
        message: trimmed,
      }),
    });

    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }

    const data = await response.json();
    state.messages.push({
      role: "bot",
      text: data.reply,
      timestamp: new Date().toISOString(),
      citations: data.citations || [],
      faqCitations: data.faq_citations || [],
      suggestedFollowups: data.suggested_followups || [],
      isFallback: Boolean(data.is_fallback),
    });
  } catch (err) {
    state.messages.push({
      role: "bot",
      text: "Maaf, terjadi gangguan koneksi ke server chatbot. Silakan coba kirim ulang pertanyaan Anda.",
      timestamp: new Date().toISOString(),
      citations: [],
      faqCitations: [],
      suggestedFollowups: [],
      isFallback: true,
    });
    showToast("Gagal menghubungi server chatbot.", "error");
  } finally {
    state.isLoading = false;
    els.sendBtn.disabled = false;
    saveMessages();
    renderMessages();
    els.chatInput.focus();
  }
}

function autoResizeTextarea() {
  els.chatInput.style.height = "auto";
  els.chatInput.style.height = `${Math.min(els.chatInput.scrollHeight, 130)}px`;
}

// Knowledge Base Loading & Sidebar Rendering
async function fetchKnowledgeBase() {
  try {
    const res = await fetch("/api/kb");
    if (!res.ok) throw new Error("Failed to load KB");
    state.knowledgeBase = await res.json();
    renderSidebarCatalog();
    if (state.activePanel.kbOpen) {
      renderKbPanel();
    }
  } catch {
    showToast("Gagal memuat data knowledge base.", "error");
  }
}

function renderSidebarCatalog() {
  const { store_name, products, faqs } = state.knowledgeBase;
  els.storeNameTitle.textContent = store_name || "YM-Tech Store";
  els.statProductCount.textContent = String(products.length);
  els.statFaqCount.textContent = String(faqs.length);
  els.tabProdCount.textContent = String(products.length);
  els.tabFaqCount.textContent = String(faqs.length);

  const categories = ["Semua", ...new Set(products.map((p) => p.category))];
  if (!categories.includes(state.selectedCategory)) {
    state.selectedCategory = "Semua";
  }

  els.categoryFilterPills.innerHTML = "";
  categories.forEach((cat) => {
    const pill = document.createElement("button");
    pill.type = "button";
    pill.className = `category-pill ${state.selectedCategory === cat ? "active" : ""}`;
    pill.textContent = cat;
    pill.addEventListener("click", () => {
      state.selectedCategory = cat;
      renderSidebarCatalog();
    });
    els.categoryFilterPills.appendChild(pill);
  });

  const filtered =
    state.selectedCategory === "Semua"
      ? products
      : products.filter((p) => p.category === state.selectedCategory);

  els.sidebarProductList.innerHTML = "";
  if (filtered.length === 0) {
    els.sidebarProductList.innerHTML = `<p class="kb-item-desc">Belum ada produk.</p>`;
    return;
  }

  filtered.forEach((prod) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "sidebar-product-item";
    const stockText = prod.stock > 0 ? `Stok ${prod.stock}` : "Habis";
    btn.innerHTML = `
      <div class="sidebar-prod-title">${escapeHtml(prod.name)}</div>
      <div class="sidebar-prod-meta">
        <span>${escapeHtml(formatPrice(prod.price))}</span>
        <span>${escapeHtml(stockText)}</span>
      </div>
    `;
    btn.addEventListener("click", () => {
      openProductModal(prod);
      closeSidebar();
    });
    els.sidebarProductList.appendChild(btn);
  });
}

// Product Detail Modal
function openProductModal(prod) {
  state.activeProduct = prod;
  els.productModalCategory.textContent = prod.category;
  els.productModalTitle.textContent = prod.name;

  const stockLabel =
    prod.stock > 0 ? `Tersedia (${prod.stock} unit)` : "Stok Habis (0 unit)";
  const stockClass = prod.stock > 0 ? "stock-in" : "stock-out";
  const variants = prod.variants && prod.variants.length ? prod.variants.join(", ") : "Standar";

  const specsRows = Object.entries(prod.specs || {})
    .map(
      ([k, v]) =>
        `<tr><td>${escapeHtml(k)}</td><td>${escapeHtml(v)}</td></tr>`
    )
    .join("");

  els.productModalBody.innerHTML = `
    <p class="kb-item-desc">${escapeHtml(prod.description)}</p>
    <div style="display:flex;align-items:center;justify-content:space-between;margin:14px 0;">
      <strong style="font-size:20px;">${escapeHtml(formatPrice(prod.price))}</strong>
      <span class="stock-pill ${stockClass}">${escapeHtml(stockLabel)}</span>
    </div>
    <table class="specs-table">
      <tr><td>Varian</td><td>${escapeHtml(variants)}</td></tr>
      <tr><td>Garansi</td><td>${escapeHtml(prod.warranty)}</td></tr>
      ${specsRows}
    </table>
  `;

  els.productModal.classList.remove("hidden");
}

function closeProductModal() {
  els.productModal.classList.add("hidden");
  state.activeProduct = null;
}

// Knowledge Base Manager Panel (CRUD)
function openKbModal() {
  state.activePanel.kbOpen = true;
  state.activePanel.mode = "view";
  state.activePanel.editingId = null;
  els.kbModal.classList.remove("hidden");
  closeSidebar();
  renderKbPanel();
}

function closeKbModal() {
  state.activePanel.kbOpen = false;
  els.kbModal.classList.add("hidden");
}

function parseSpecsText(text) {
  const specs = {};
  (text || "")
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean)
    .forEach((line) => {
      const idx = line.indexOf(":");
      if (idx > 0) {
        const key = line.slice(0, idx).trim();
        const val = line.slice(idx + 1).trim();
        if (key && val) specs[key] = val;
      }
    });
  return specs;
}

function formatApiError(errBody, fallbackMsg) {
  if (!errBody || !errBody.detail) return fallbackMsg;
  if (typeof errBody.detail === "string") return errBody.detail;
  if (Array.isArray(errBody.detail)) {
    return errBody.detail
      .map((item) => item?.msg || item?.message || JSON.stringify(item))
      .join("; ");
  }
  return fallbackMsg;
}

function renderKbForm() {
  const { tab, mode, editingId } = state.activePanel;
  if (mode === "view") {
    els.kbFormContainer.classList.add("hidden");
    els.kbFormContainer.innerHTML = "";
    return;
  }

  els.kbFormContainer.classList.remove("hidden");
  els.kbFormContainer.scrollIntoView({ behavior: "smooth", block: "nearest" });

  if (tab === "products") {
    const existing =
      mode === "edit"
        ? state.knowledgeBase.products.find((p) => p.id === editingId)
        : null;
    const specsText = existing
      ? Object.entries(existing.specs || {})
        .map(([k, v]) => `${k}: ${v}`)
        .join("\n")
      : "";

    els.kbFormContainer.innerHTML = `
      <form id="kbEntityForm">
        <div class="kb-form-grid">
          <div class="form-field">
            <label for="prodName">Nama Produk *</label>
            <input id="prodName" required value="${escapeHtml(existing?.name || "")}" />
          </div>
          <div class="form-field">
            <label for="prodCategory">Kategori *</label>
            <input id="prodCategory" required value="${escapeHtml(existing?.category || "")}" />
          </div>
          <div class="form-field">
            <label for="prodPrice">Harga (IDR) *</label>
            <input id="prodPrice" type="number" min="0" required value="${existing ? existing.price : ""}" />
          </div>
          <div class="form-field">
            <label for="prodStock">Stok *</label>
            <input id="prodStock" type="number" min="0" required value="${existing ? existing.stock : 10}" />
          </div>
          <div class="form-field">
            <label for="prodWarranty">Garansi</label>
            <input id="prodWarranty" value="${escapeHtml(existing?.warranty || "Garansi Resmi 1 Tahun")}" />
          </div>
          <div class="form-field">
            <label for="prodVariants">Varian (pisahkan koma)</label>
            <input id="prodVariants" value="${escapeHtml((existing?.variants || []).join(", "))}" />
          </div>
          <div class="form-field full">
            <label for="prodTags">Tag Pencarian (pisahkan koma)</label>
            <input id="prodTags" value="${escapeHtml((existing?.tags || []).join(", "))}" />
          </div>
          <div class="form-field full">
            <label for="prodSpecs">Spesifikasi (satu per baris, format Key: Value)</label>
            <textarea id="prodSpecs" rows="3" placeholder="Prosesor: Intel i5&#10;RAM: 16GB">${escapeHtml(specsText)}</textarea>
          </div>
          <div class="form-field full">
            <label for="prodDesc">Deskripsi *</label>
            <textarea id="prodDesc" rows="2" required>${escapeHtml(existing?.description || "")}</textarea>
          </div>
        </div>
        <div class="form-actions">
          <button type="button" id="cancelKbFormBtn" class="btn btn-secondary btn-sm">Batal</button>
          <button type="submit" class="btn btn-primary btn-sm">${mode === "edit" ? "Simpan Perubahan" : "Tambah Produk"}</button>
        </div>
      </form>
    `;

    document.getElementById("cancelKbFormBtn").addEventListener("click", () => {
      state.activePanel.mode = "view";
      state.activePanel.editingId = null;
      renderKbPanel();
    });

    document.getElementById("kbEntityForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const payload = {
        name: document.getElementById("prodName").value.trim(),
        category: document.getElementById("prodCategory").value.trim(),
        price: Number(document.getElementById("prodPrice").value),
        stock: Number(document.getElementById("prodStock").value),
        warranty: document.getElementById("prodWarranty").value.trim(),
        variants: document
          .getElementById("prodVariants")
          .value.split(",")
          .map((s) => s.trim())
          .filter(Boolean),
        tags: document
          .getElementById("prodTags")
          .value.split(",")
          .map((s) => s.trim())
          .filter(Boolean),
        specs: parseSpecsText(document.getElementById("prodSpecs").value),
        description: document.getElementById("prodDesc").value.trim(),
      };

      try {
        const url =
          mode === "edit"
            ? `/api/kb/products/${encodeURIComponent(editingId)}`
            : "/api/kb/products";
        const method = mode === "edit" ? "PUT" : "POST";
        const res = await fetch(url, {
          method,
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        if (!res.ok) {
          const err = await res.json().catch(() => ({}));
          throw new Error(formatApiError(err, "Gagal menyimpan produk"));
        }
        state.activePanel.mode = "view";
        state.activePanel.editingId = null;
        await fetchKnowledgeBase();
        showToast(
          mode === "edit"
            ? "Produk diperbarui & indeks chatbot disegarkan."
            : "Produk baru ditambahkan ke knowledge base.",
          "success"
        );
      } catch (err) {
        showToast(err.message, "error");
      }
    });
    return;
  }

  // FAQ form
  const existingFaq =
    mode === "edit"
      ? state.knowledgeBase.faqs.find((f) => f.id === editingId)
      : null;

  els.kbFormContainer.innerHTML = `
    <form id="kbEntityForm">
      <div class="kb-form-grid">
        <div class="form-field">
          <label for="faqCategory">Kategori *</label>
          <input id="faqCategory" required value="${escapeHtml(existingFaq?.category || "")}" />
        </div>
        <div class="form-field">
          <label for="faqTags">Tag (pisahkan koma)</label>
          <input id="faqTags" value="${escapeHtml((existingFaq?.tags || []).join(", "))}" />
        </div>
        <div class="form-field full">
          <label for="faqQuestion">Pertanyaan *</label>
          <input id="faqQuestion" required value="${escapeHtml(existingFaq?.question || "")}" />
        </div>
        <div class="form-field full">
          <label for="faqAnswer">Jawaban *</label>
          <textarea id="faqAnswer" rows="3" required>${escapeHtml(existingFaq?.answer || "")}</textarea>
        </div>
      </div>
      <div class="form-actions">
        <button type="button" id="cancelKbFormBtn" class="btn btn-secondary btn-sm">Batal</button>
        <button type="submit" class="btn btn-primary btn-sm">${mode === "edit" ? "Simpan Perubahan" : "Tambah FAQ"}</button>
      </div>
    </form>
  `;

  document.getElementById("cancelKbFormBtn").addEventListener("click", () => {
    state.activePanel.mode = "view";
    state.activePanel.editingId = null;
    renderKbPanel();
  });

  document.getElementById("kbEntityForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = {
      category: document.getElementById("faqCategory").value.trim(),
      question: document.getElementById("faqQuestion").value.trim(),
      answer: document.getElementById("faqAnswer").value.trim(),
      tags: document
        .getElementById("faqTags")
        .value.split(",")
        .map((s) => s.trim())
        .filter(Boolean),
    };

    try {
      const url =
        mode === "edit"
          ? `/api/kb/faqs/${encodeURIComponent(editingId)}`
          : "/api/kb/faqs";
      const method = mode === "edit" ? "PUT" : "POST";
      const res = await fetch(url, {
        method,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(formatApiError(err, "Gagal menyimpan FAQ"));
      }
      state.activePanel.mode = "view";
      state.activePanel.editingId = null;
      await fetchKnowledgeBase();
      showToast(
        mode === "edit" ? "FAQ diperbarui." : "FAQ baru ditambahkan ke knowledge base.",
        "success"
      );
    } catch (err) {
      showToast(err.message, "error");
    }
  });
}

function renderKbPanel() {
  const { tab, search } = state.activePanel;
  els.tabProductsBtn.classList.toggle("active", tab === "products");
  els.tabFaqsBtn.classList.toggle("active", tab === "faqs");

  renderKbForm();

  const query = search.trim().toLowerCase();
  els.kbListContainer.innerHTML = "";

  if (tab === "products") {
    const items = state.knowledgeBase.products.filter(
      (p) =>
        !query ||
        p.name.toLowerCase().includes(query) ||
        p.category.toLowerCase().includes(query) ||
        p.description.toLowerCase().includes(query)
    );

    if (items.length === 0) {
      els.kbListContainer.innerHTML = `<p class="kb-item-desc">Tidak ada produk yang cocok.</p>`;
      return;
    }

    items.forEach((prod) => {
      const card = document.createElement("div");
      card.className = "kb-item-card";
      card.innerHTML = `
        <div class="kb-item-main">
          <span class="badge">${escapeHtml(prod.category)}</span>
          <h3>${escapeHtml(prod.name)}</h3>
          <div class="kb-item-meta">${escapeHtml(formatPrice(prod.price))} · Stok: ${prod.stock} · ${escapeHtml(prod.warranty)}</div>
          <p class="kb-item-desc">${escapeHtml(prod.description)}</p>
        </div>
        <div class="kb-item-actions">
          <button type="button" class="btn btn-secondary btn-sm edit-btn">Edit</button>
          <button type="button" class="btn btn-danger btn-sm delete-btn">Hapus</button>
        </div>
      `;

      card.querySelector(".edit-btn").addEventListener("click", () => {
        state.activePanel.mode = "edit";
        state.activePanel.editingId = prod.id;
        renderKbPanel();
      });

      card.querySelector(".delete-btn").addEventListener("click", async () => {
        if (!window.confirm(`Hapus produk "${prod.name}" dari knowledge base?`)) return;
        try {
          const res = await fetch(`/api/kb/products/${encodeURIComponent(prod.id)}`, {
            method: "DELETE",
          });
          if (!res.ok) throw new Error("Gagal menghapus produk");
          await fetchKnowledgeBase();
          showToast("Produk dihapus dari knowledge base.", "success");
        } catch (err) {
          showToast(err.message, "error");
        }
      });

      els.kbListContainer.appendChild(card);
    });
    return;
  }

  const faqs = state.knowledgeBase.faqs.filter(
    (f) =>
      !query ||
      f.category.toLowerCase().includes(query) ||
      f.question.toLowerCase().includes(query) ||
      f.answer.toLowerCase().includes(query)
  );

  if (faqs.length === 0) {
    els.kbListContainer.innerHTML = `<p class="kb-item-desc">Tidak ada FAQ yang cocok.</p>`;
    return;
  }

  faqs.forEach((faq) => {
    const card = document.createElement("div");
    card.className = "kb-item-card";
    card.innerHTML = `
      <div class="kb-item-main">
        <span class="badge">${escapeHtml(faq.category)}</span>
        <h3>${escapeHtml(faq.question)}</h3>
        <p class="kb-item-desc">${escapeHtml(faq.answer)}</p>
      </div>
      <div class="kb-item-actions">
        <button type="button" class="btn btn-secondary btn-sm edit-btn">Edit</button>
        <button type="button" class="btn btn-danger btn-sm delete-btn">Hapus</button>
      </div>
    `;

    card.querySelector(".edit-btn").addEventListener("click", () => {
      state.activePanel.mode = "edit";
      state.activePanel.editingId = faq.id;
      renderKbPanel();
    });

    card.querySelector(".delete-btn").addEventListener("click", async () => {
      if (!window.confirm(`Hapus FAQ "${faq.question}"?`)) return;
      try {
        const res = await fetch(`/api/kb/faqs/${encodeURIComponent(faq.id)}`, {
          method: "DELETE",
        });
        if (!res.ok) throw new Error("Gagal menghapus FAQ");
        await fetchKnowledgeBase();
        showToast("FAQ dihapus dari knowledge base.", "success");
      } catch (err) {
        showToast(err.message, "error");
      }
    });

    els.kbListContainer.appendChild(card);
  });
}

function bindEvents() {
  els.chatForm.addEventListener("submit", (e) => {
    e.preventDefault();
    sendMessage(els.chatInput.value);
  });

  els.chatInput.addEventListener("input", autoResizeTextarea);
  els.chatInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendMessage(els.chatInput.value);
    }
  });

  els.quickPromptsBar.addEventListener("click", (e) => {
    const chip = e.target.closest(".prompt-chip");
    if (chip && chip.dataset.prompt) {
      sendMessage(chip.dataset.prompt);
    }
  });

  els.newChatSidebarBtn.addEventListener("click", resetConversation);
  els.resetChatBtn.addEventListener("click", resetConversation);

  els.themeToggleBtn.addEventListener("click", () => {
    applyTheme(state.theme === "light" ? "dark" : "light");
  });

  els.openSidebarBtn.addEventListener("click", openSidebar);
  els.closeSidebarBtn.addEventListener("click", closeSidebar);
  els.sidebarBackdrop.addEventListener("click", closeSidebar);

  els.openKbBtn.addEventListener("click", openKbModal);
  els.headerKbBtn.addEventListener("click", openKbModal);
  els.closeKbModalBtn.addEventListener("click", closeKbModal);

  els.tabProductsBtn.addEventListener("click", () => {
    state.activePanel.tab = "products";
    state.activePanel.mode = "view";
    state.activePanel.editingId = null;
    renderKbPanel();
  });

  els.tabFaqsBtn.addEventListener("click", () => {
    state.activePanel.tab = "faqs";
    state.activePanel.mode = "view";
    state.activePanel.editingId = null;
    renderKbPanel();
  });

  els.kbSearchInput.addEventListener("input", (e) => {
    state.activePanel.search = e.target.value;
    renderKbPanel();
  });

  els.addKbItemBtn.addEventListener("click", () => {
    state.activePanel.mode = "create";
    state.activePanel.editingId = null;
    renderKbPanel();
  });

  els.closeProductModalBtn.addEventListener("click", closeProductModal);
  els.askAboutProductBtn.addEventListener("click", () => {
    if (state.activeProduct) {
      const name = state.activeProduct.name;
      closeProductModal();
      sendMessage(`Ceritakan detail harga, stok, dan spesifikasi ${name}`);
    }
  });

  // Close modals on backdrop click or Escape
  [els.kbModal, els.productModal].forEach((modal) => {
    modal.addEventListener("click", (e) => {
      if (e.target === modal) {
        if (modal === els.kbModal) closeKbModal();
        if (modal === els.productModal) closeProductModal();
      }
    });
  });

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      if (!els.productModal.classList.contains("hidden")) closeProductModal();
      if (!els.kbModal.classList.contains("hidden")) closeKbModal();
    }
  });
}

async function init() {
  loadSession();
  bindEvents();
  renderMessages();
  await fetchKnowledgeBase();
}

init();
