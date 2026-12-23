(() => {
  "use strict";

  const PROFILE_INFO = {
    all: {
      title: "Tüm Uygun İlanlar",
      desc: "Sadece Karabük, İstanbul ve Türkiye geneli • Süresi geçenler otomatik gizlenir.",
    },
    ben: {
      title: "Ben (21 yaş • 84+ P94)",
      desc: "Düz Lise (2001) • B sınıfı ehliyet • Bilgisayar Müh. öğrencisi (öğrencilik şartına dikkat).",
    },
    abim: {
      title: "Abim (26 yaş • 60+ P94)",
      desc: "İmam Hatip Lisesi • Silahlı ÖGG kartı • SRC • Psikoteknik • Aktif taksicilik.",
    },
    kardesim: {
      title: "Kardeşim (17 yaş • Son Sınıf)",
      desc: "Meslek Lisesi Elektrik-Elektronik — henüz mezun değil. Öncelik: staj & çıraklık.",
    },
  };

  const PROFILE_LABELS = {
    ben: "Ben",
    abim: "Abim",
    kardesim: "Kardeşim",
  };

  const LS_APPLIED = "ilan_takip_applied_v1";
  const LS_SAVED = "ilan_takip_saved_v1";
  const LS_THEME = "ilan_takip_theme_v1";

  const state = {
    data: null,
    tab: "all",
    city: "all",
    search: "",
    showFutureKardesim: false,
    applied: new Set(readJson(LS_APPLIED, [])),
    saved: new Set(readJson(LS_SAVED, [])),
    deferredPrompt: null,
  };

  const els = {
    updatedLabel: document.getElementById("updated-label"),
    scheduleInfo: document.getElementById("schedule-info"),
    urgentStrip: document.getElementById("urgent-strip"),
    profileBanner: document.getElementById("profile-banner"),
    controlsSection: document.getElementById("controls-section"),
    searchInput: document.getElementById("search-input"),
    clearSearch: document.getElementById("clear-search"),
    futureRow: document.getElementById("future-toggle-row"),
    futureToggle: document.getElementById("future-toggle"),
    futureCount: document.getElementById("future-count"),
    jobsList: document.getElementById("jobs-list"),
    linksView: document.getElementById("links-view"),
    refreshBtn: document.getElementById("refresh-btn"),
    themeBtn: document.getElementById("theme-btn"),
    installBanner: document.getElementById("install-banner"),
    installBtn: document.getElementById("install-btn"),
    installDismiss: document.getElementById("install-dismiss"),
    toast: document.getElementById("toast"),
  };

  function readJson(key, fallback) {
    try {
      const raw = localStorage.getItem(key);
      return raw ? JSON.parse(raw) : fallback;
    } catch {
      return fallback;
    }
  }

  function writeSet(key, set) {
    try {
      localStorage.setItem(key, JSON.stringify([...set]));
    } catch {
      // quota/private mode ignore
    }
  }

  function escapeHtml(str) {
    return String(str ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#39;");
  }

  function normalizeTr(text) {
    return String(text ?? "")
      .replaceAll("İ", "i")
      .replaceAll("I", "ı")
      .toLowerCase();
  }

  function showToast(msg) {
    els.toast.textContent = msg;
    els.toast.classList.remove("hidden");
    clearTimeout(showToast._timer);
    showToast._timer = setTimeout(() => els.toast.classList.add("hidden"), 2200);
  }

  function todayTr() {
    // UTC+3 Türkiye tarihi
    const now = new Date();
    const trMs = now.getTime() + (now.getTimezoneOffset() + 180) * 60000;
    const d = new Date(trMs);
    d.setHours(0, 0, 0, 0);
    return d;
  }

  function formatDeadline(isoDate) {
    if (!isoDate) return { text: "Son tarih: İlandan kontrol et", urgent: false, expired: false };
    const [y, m, day] = isoDate.split("-").map(Number);
    if (!y || !m || !day) return { text: "Son tarih: İlandan kontrol et", urgent: false, expired: false };
    const dl = new Date(y, m - 1, day);
    const diff = Math.round((dl - todayTr()) / 86400000);
    const formatted = `${String(day).padStart(2, "0")}.${String(m).padStart(2, "0")}.${y}`;
    if (diff < 0) return { text: `Süresi doldu (${formatted})`, urgent: false, expired: true };
    if (diff === 0) return { text: `BUGÜN SON (${formatted})`, urgent: true, expired: false };
    if (diff === 1) return { text: `YARIN SON (${formatted})`, urgent: true, expired: false };
    if (diff <= 3) return { text: `Son ${diff} gün (${formatted})`, urgent: true, expired: false };
    return { text: `Son: ${formatted} (${diff} gün)`, urgent: false, expired: false };
  }

  function activeJobs() {
    const raw = state.data?.jobs || [];
    return raw.filter((j) => {
      if (!j.deadline) return true;
      return !formatDeadline(j.deadline).expired;
    });
  }

  function updateBadges(jobs) {
    document.getElementById("badge-all").textContent = jobs.length;
    document.getElementById("badge-ben").textContent = jobs.filter((j) => (j.profiles || []).includes("ben")).length;
    document.getElementById("badge-abim").textContent = jobs.filter((j) => (j.profiles || []).includes("abim")).length;
    document.getElementById("badge-kardesim").textContent = jobs.filter((j) => (j.profiles || []).includes("kardesim")).length;
    els.futureCount.textContent = jobs.filter((j) => j.futureForKardesim && !(j.profiles || []).includes("kardesim")).length;
  }

  function renderUrgentStrip(jobs) {
    const urgents = jobs.filter((j) => j.deadline && formatDeadline(j.deadline).urgent);
    if (!urgents.length || state.tab === "links") {
      els.urgentStrip.classList.add("hidden");
      return;
    }
    const first = urgents[0];
    const dl = formatDeadline(first.deadline);
    els.urgentStrip.innerHTML = `<span><strong>${urgents.length} acil ilan:</strong> ${escapeHtml(first.title.slice(0, 48))}${first.title.length > 48 ? "…" : ""} (${escapeHtml(dl.text)})</span><span>›</span>`;
    els.urgentStrip.classList.remove("hidden");
  }

  function filterJobs(jobs) {
    const q = normalizeTr(state.search.trim());
    return jobs.filter((j) => {
      // Tab filter
      if (state.tab === "ben" && !(j.profiles || []).includes("ben")) return false;
      if (state.tab === "abim" && !(j.profiles || []).includes("abim")) return false;
      if (state.tab === "kardesim") {
        const direct = (j.profiles || []).includes("kardesim");
        const future = state.showFutureKardesim && j.futureForKardesim;
        if (!direct && !future) return false;
      }

      // City / status chip filter
      if (state.city === "Karabük" && !(j.cities || []).includes("Karabük")) return false;
      if (state.city === "İstanbul" && !(j.cities || []).includes("İstanbul")) return false;
      if (state.city === "Türkiye Geneli" && !(j.cities || []).includes("Türkiye Geneli")) return false;
      if (state.city === "urgent" && !(j.deadline && formatDeadline(j.deadline).urgent)) return false;
      if (state.city === "saved" && !state.saved.has(j.id)) return false;

      // Search filter
      if (q) {
        const hay = normalizeTr(
          `${j.title} ${j.institution} ${j.requirement} ${j.category} ${(j.cities || []).join(" ")} ${(j.notes || []).join(" ")}`
        );
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }

  function renderJobCard(j) {
    const dl = formatDeadline(j.deadline);
    const isApplied = state.applied.has(j.id);
    const isSaved = state.saved.has(j.id);
    const isFutureOnly = state.tab === "kardesim" && !(j.profiles || []).includes("kardesim") && j.futureForKardesim;

    const cityTags = (j.cities || [])
      .map((c) => `<span class="tag city">${escapeHtml(c)}</span>`)
      .join("");
    const notesHtml = (j.notes || []).length
      ? `<ul class="note-list">${j.notes.map((n) => `<li>⚠ ${escapeHtml(n)}</li>`).join("")}</ul>`
      : "";
    const profilePills = (j.profiles || [])
      .map((p) => `<span class="p-pill">${escapeHtml(PROFILE_LABELS[p] || p)}</span>`)
      .join("");

    return `
      <article class="job-card ${dl.urgent ? "is-urgent" : ""} ${isApplied ? "is-applied" : ""}">
        <div class="card-top">
          <div class="tags">
            ${cityTags}
            <span class="tag">${escapeHtml(j.category || "İlan")}</span>
            ${dl.urgent ? `<span class="tag urgent">Acil</span>` : ""}
            ${isFutureOnly ? `<span class="tag future">Mezuniyet Sonrası</span>` : ""}
            ${isApplied ? `<span class="tag applied">✓ Başvuruldu</span>` : ""}
          </div>
          <button class="star-btn ${isSaved ? "saved" : ""}" data-save="${escapeHtml(j.id)}" title="Kaydet" aria-label="İlanı kaydet">
            ${isSaved ? "★" : "☆"}
          </button>
        </div>

        <h3 class="job-title">${escapeHtml(j.title)}</h3>
        <p class="job-inst">${escapeHtml(j.institution)} • ${escapeHtml(j.source)}</p>
        <p class="job-req">${escapeHtml(j.requirement)}</p>
        ${notesHtml}

        <div class="meta-row">
          <span class="deadline ${dl.urgent ? "urgent" : ""}">${escapeHtml(dl.text)}</span>
          <div class="profile-pills">${profilePills}</div>
        </div>

        <div class="card-actions">
          <a class="btn-apply" href="${escapeHtml(j.url)}" target="_blank" rel="noopener noreferrer">
            ${escapeHtml(j.applyHint || "İlana Git")} ↗
          </a>
          <button class="btn-check ${isApplied ? "done" : ""}" data-apply="${escapeHtml(j.id)}">
            ${isApplied ? "✓ Başvuruldu" : "İşaretle"}
          </button>
        </div>
      </article>
    `;
  }

  function renderLinksView() {
    const links = state.data?.quickLinks || [];
    const sources = state.data?.sources || [];

    const cardsHtml = links
      .map(
        (l) => `
        <a class="link-card" href="${escapeHtml(l.url)}" target="_blank" rel="noopener noreferrer">
          <strong>${escapeHtml(l.label)} ↗</strong>
          <span>${escapeHtml(l.desc || "")}</span>
        </a>`
      )
      .join("");

    const srcHtml = sources.length
      ? sources
          .map(
            (s) => `
          <div class="source-item">
            <span>${escapeHtml(s.name)}</span>
            <span>${s.ok ? `✓ ${s.count} ilan` : "Erişilemedi"}</span>
          </div>`
          )
          .join("")
      : `<div class="source-item"><span>Henüz otomatik tarama raporu yok</span><span>GitHub Actions sonrası güncellenir</span></div>`;

    els.linksView.innerHTML = `
      <h2>Hızlı Başvuru &amp; Takip Siteleri</h2>
      <div class="links-grid">${cardsHtml}</div>
      <div class="sources-box">
        <h3>Son Tarama Kaynak Durumu</h3>
        ${srcHtml}
      </div>
    `;
  }

  function render() {
    const jobs = activeJobs();
    updateBadges(jobs);
    renderUrgentStrip(jobs);

    if (state.tab === "links") {
      els.profileBanner.classList.add("hidden");
      els.controlsSection.classList.add("hidden");
      els.jobsList.classList.add("hidden");
      els.linksView.classList.remove("hidden");
      renderLinksView();
      return;
    }

    els.profileBanner.classList.remove("hidden");
    els.controlsSection.classList.remove("hidden");
    els.jobsList.classList.remove("hidden");
    els.linksView.classList.add("hidden");

    const info = PROFILE_INFO[state.tab];
    els.profileBanner.innerHTML = `<strong>${escapeHtml(info.title)}</strong> — ${escapeHtml(info.desc)}`;
    els.futureRow.classList.toggle("hidden", state.tab !== "kardesim");

    const filtered = filterJobs(jobs);
    if (!filtered.length) {
      const msg =
        state.tab === "kardesim" && !state.showFutureKardesim
          ? "Şu an 17 yaş ve mezuniyet öncesi doğrudan başvurabileceği açık ilan bulunamadı. Yukarıdaki kutuyu işaretleyip mezuniyet sonrası takip edilecek elektrik/KPSS ilanlarına bakabilirsiniz."
          : "Bu filtreye uyan güncel ilan bulunamadı. Şehir filtresini 'Tümü' yapabilir veya 'Siteler' sekmesinden doğrudan kontrol edebilirsiniz.";
      els.jobsList.innerHTML = `<div class="empty-state"><h3>İlan bulunamadı</h3><p>${escapeHtml(msg)}</p></div>`;
      return;
    }

    els.jobsList.innerHTML = filtered.map(renderJobCard).join("");
  }

  async function loadJobs(forceNetwork = false) {
    try {
      const url = `data/jobs.json${forceNetwork ? `?t=${Date.now()}` : ""}`;
      const resp = await fetch(url, { cache: forceNetwork ? "no-store" : "default" });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      state.data = await resp.json();
      els.updatedLabel.textContent = `Son güncelleme: ${state.data.updatedLabel || "—"}`;
      if (state.data.schedule) {
        els.scheduleInfo.textContent = `Otomatik tarama: ${state.data.schedule}`;
      }
      render();
      if (forceNetwork) showToast("Liste güncellendi");
    } catch {
      els.updatedLabel.textContent = "Veri yüklenemedi";
      els.jobsList.innerHTML = `<div class="empty-state"><h3>İlan verisi okunamadı</h3><p>Bağlantınızı kontrol edip yenile butonuna basın.</p></div>`;
    }
  }

  function applyTheme(theme) {
    if (theme === "dark" || theme === "light") {
      document.documentElement.setAttribute("data-theme", theme);
    } else {
      document.documentElement.removeAttribute("data-theme");
    }
  }

  function bindEvents() {
    // Bottom nav
    document.querySelectorAll(".nav-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.tab = btn.dataset.tab;
        document.querySelectorAll(".nav-btn").forEach((b) => b.classList.toggle("active", b === btn));
        render();
        window.scrollTo({ top: 0, behavior: "smooth" });
      });
    });

    // City / filter chips
    document.querySelectorAll(".chip").forEach((chip) => {
      chip.addEventListener("click", () => {
        state.city = chip.dataset.city;
        document.querySelectorAll(".chip").forEach((c) => c.classList.toggle("active", c === chip));
        render();
      });
    });

    // Search
    els.searchInput.addEventListener("input", () => {
      state.search = els.searchInput.value;
      els.clearSearch.classList.toggle("hidden", !state.search);
      render();
    });
    els.clearSearch.addEventListener("click", () => {
      state.search = "";
      els.searchInput.value = "";
      els.clearSearch.classList.add("hidden");
      render();
    });

    // Future toggle for Kardeşim
    els.futureToggle.addEventListener("change", () => {
      state.showFutureKardesim = els.futureToggle.checked;
      render();
    });

    // Urgent strip jump
    els.urgentStrip.addEventListener("click", () => {
      state.tab = "all";
      state.city = "urgent";
      document.querySelectorAll(".nav-btn").forEach((b) => b.classList.toggle("active", b.dataset.tab === "all"));
      document.querySelectorAll(".chip").forEach((c) => c.classList.toggle("active", c.dataset.city === "urgent"));
      render();
    });

    // Card delegation (save / applied)
    els.jobsList.addEventListener("click", (ev) => {
      const saveBtn = ev.target.closest("[data-save]");
      if (saveBtn) {
        const id = saveBtn.dataset.save;
        if (state.saved.has(id)) {
          state.saved.delete(id);
          showToast("Kayıtlılardan çıkarıldı");
        } else {
          state.saved.add(id);
          showToast("Kayıtlılara eklendi");
        }
        writeSet(LS_SAVED, state.saved);
        render();
        return;
      }

      const applyBtn = ev.target.closest("[data-apply]");
      if (applyBtn) {
        const id = applyBtn.dataset.apply;
        if (state.applied.has(id)) {
          state.applied.delete(id);
          showToast("Başvuru işareti kaldırıldı");
        } else {
          state.applied.add(id);
          showToast("Başvuruldu olarak işaretlendi");
        }
        writeSet(LS_APPLIED, state.applied);
        render();
      }
    });

    // Refresh
    els.refreshBtn.addEventListener("click", () => loadJobs(true));

    // Theme toggle
    els.themeBtn.addEventListener("click", () => {
      const cur = document.documentElement.getAttribute("data-theme");
      const isDarkNow =
        cur === "dark" || (!cur && window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches);
      const next = isDarkNow ? "light" : "dark";
      localStorage.setItem(LS_THEME, next);
      applyTheme(next);
    });

    // PWA install prompt
    window.addEventListener("beforeinstallprompt", (ev) => {
      ev.preventDefault();
      state.deferredPrompt = ev;
      els.installBanner.classList.remove("hidden");
    });
    els.installBtn.addEventListener("click", async () => {
      if (!state.deferredPrompt) return;
      state.deferredPrompt.prompt();
      await state.deferredPrompt.userChoice;
      state.deferredPrompt = null;
      els.installBanner.classList.add("hidden");
    });
    els.installDismiss.addEventListener("click", () => {
      els.installBanner.classList.add("hidden");
    });
  }

  function registerSW() {
    if ("serviceWorker" in navigator) {
      navigator.serviceWorker.register("sw.js").catch(() => {});
    }
  }

  // Init
  applyTheme(localStorage.getItem(LS_THEME));
  bindEvents();
  registerSW();
  loadJobs(false);
})();
