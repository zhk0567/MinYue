(() => {
  "use strict";

  const state = {
    catalog: null,
    selectedKey: null,
    selectedSampleIndex: 0,
  };

  const els = {
    modeLabel: document.getElementById("modeLabel"),
    metaChips: document.getElementById("metaChips"),
    progressText: document.getElementById("progressText"),
    statusFilter: document.getElementById("statusFilter"),
    instrumentList: document.getElementById("instrumentList"),
    emptyState: document.getElementById("emptyState"),
    detailPanel: document.getElementById("detailPanel"),
    detailTitle: document.getElementById("detailTitle"),
    detailFamily: document.getElementById("detailFamily"),
    sampleTabs: document.getElementById("sampleTabs"),
    player: document.getElementById("player"),
    trackPicker: document.getElementById("trackPicker"),
    facts: document.getElementById("facts"),
    promptBox: document.getElementById("promptBox"),
    lyricsBlock: document.getElementById("lyricsBlock"),
    lyricsBox: document.getElementById("lyricsBox"),
    oosList: document.getElementById("oosList"),
  };

  function familyLabel(family) {
    const map = {
      plucked: "弹拨",
      bowed: "拉弦",
      wind: "吹管",
      struck: "击弦",
      percussion: "打击",
    };
    return map[family] || family;
  }

  function chip(text) {
    const span = document.createElement("span");
    span.className = "chip";
    span.textContent = text;
    return span;
  }

  function selectedInstrument() {
    return (state.catalog?.instruments || []).find((item) => item.key === state.selectedKey);
  }

  function renderMeta() {
    const c = state.catalog;
    els.modeLabel.textContent = c.mode_label || "单一乐器独奏听评";
    els.metaChips.replaceChildren(
      chip(`模型 ${c.model}`),
      chip(`运行 ${c.run_label}`),
      chip(`${c.progress.with_audio}/${c.progress.instrument_total} 有样例`),
    );
    els.progressText.textContent =
      `可试听 ${c.progress.with_audio} · 暂无 ${c.progress.empty}`;
  }

  function renderList() {
    const filter = els.statusFilter.value;
    const items = (state.catalog.instruments || []).filter((item) => {
      if (filter === "all") return true;
      return item.status === filter;
    });
    els.instrumentList.replaceChildren();
    for (const item of items) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = `inst-btn ${item.status}${item.key === state.selectedKey ? " active" : ""}`;
      btn.innerHTML =
        `<span class="name">${item.label}</span>` +
        `<span class="status">${item.status_label}</span>`;
      btn.addEventListener("click", () => selectInstrument(item.key));
      els.instrumentList.appendChild(btn);
    }
  }

  function renderOos() {
    const rows = state.catalog.out_of_scope_multi || [];
    els.oosList.replaceChildren();
    if (!rows.length) {
      const li = document.createElement("li");
      li.textContent = "无";
      els.oosList.appendChild(li);
      return;
    }
    for (const row of rows) {
      const li = document.createElement("li");
      const n = (row.audio_files || []).length;
      li.textContent = `${row.eval_id} — ${row.reason}` + (n ? `（磁盘仍有 ${n} 个文件，本台不展示）` : "");
      els.oosList.appendChild(li);
    }
  }

  function setPromptFromMeta(sample) {
    const meta = sample.task_meta || {};
    let prompt = "";
    try {
      const raw = meta.result;
      if (typeof raw === "string") {
        const parsed = JSON.parse(raw);
        if (Array.isArray(parsed) && parsed[0]) {
          prompt = parsed[0].prompt || "";
        }
      }
    } catch (_) {
      prompt = "";
    }
    if (!prompt) {
      prompt = [
        `instrument: ${sample.instrument}`,
        `texture: solo`,
        `mood: ${sample.mood || "—"}`,
        `genre: ${sample.genre || "—"}`,
      ].join("\n");
    }
    els.promptBox.textContent = prompt;
    const lyrics = sample.lyrics || "";
    if (lyrics && sample.genre === "guofeng_vocal") {
      els.lyricsBlock.classList.remove("hidden");
      els.lyricsBox.textContent = lyrics;
    } else {
      els.lyricsBlock.classList.add("hidden");
      els.lyricsBox.textContent = "";
    }
  }

  function renderFacts(sample) {
    const rows = [
      ["乐器", sample.instrument],
      ["织体", "solo（单一乐器）"],
      ["曲风", sample.genre || "—"],
      ["情绪", sample.mood || "—"],
      ["时长", sample.duration != null ? `${sample.duration}s` : "—"],
      ["BPM", sample.bpm != null ? String(sample.bpm) : "—"],
      ["调式", sample.key_scale || "—"],
      ["task_id", sample.task_id],
    ];
    els.facts.replaceChildren();
    for (const [k, v] of rows) {
      const wrap = document.createElement("div");
      const dt = document.createElement("dt");
      const dd = document.createElement("dd");
      dt.textContent = k;
      dd.textContent = v;
      wrap.append(dt, dd);
      els.facts.appendChild(wrap);
    }
  }

  function playTrack(url) {
    els.player.src = url;
    els.player.play().catch(() => {});
  }

  function renderTracks(sample) {
    const files = sample.audio_files || [];
    els.trackPicker.replaceChildren();
    files.forEach((file, index) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.textContent = `音轨 ${file.index || index + 1}`;
      btn.className = index === 0 ? "active" : "";
      btn.addEventListener("click", () => {
        [...els.trackPicker.querySelectorAll("button")].forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        playTrack(file.url);
      });
      els.trackPicker.appendChild(btn);
    });
    if (files[0]) {
      playTrack(files[0].url);
    } else {
      els.player.removeAttribute("src");
    }
  }

  function renderSample(sample) {
    renderFacts(sample);
    setPromptFromMeta(sample);
    renderTracks(sample);
  }

  function renderDetail() {
    const item = selectedInstrument();
    if (!item) return;

    els.detailTitle.textContent = item.label;
    els.detailFamily.textContent = `类别：${familyLabel(item.family)} · ${item.en}`;

    if (item.empty) {
      els.emptyState.classList.remove("hidden");
      els.detailPanel.classList.add("hidden");
      els.player.removeAttribute("src");
      return;
    }

    els.emptyState.classList.add("hidden");
    els.detailPanel.classList.remove("hidden");

    const samples = item.samples.filter((s) => !s.missing_audio);
    els.sampleTabs.replaceChildren();
    samples.forEach((sample, index) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.textContent = sample.note || sample.eval_id;
      if (index === state.selectedSampleIndex) btn.classList.add("active");
      btn.addEventListener("click", () => {
        state.selectedSampleIndex = index;
        renderDetail();
      });
      els.sampleTabs.appendChild(btn);
    });

    const sample = samples[state.selectedSampleIndex] || samples[0];
    if (sample) renderSample(sample);
  }

  function selectInstrument(key) {
    state.selectedKey = key;
    state.selectedSampleIndex = 0;
    renderList();
    renderDetail();
  }

  async function boot() {
    const res = await fetch("/api/catalog");
    if (!res.ok) throw new Error(`catalog ${res.status}`);
    state.catalog = await res.json();
    renderMeta();
    renderOos();
    const firstReady = state.catalog.instruments.find((i) => i.status === "ready");
    state.selectedKey = (firstReady || state.catalog.instruments[0] || {}).key;
    renderList();
    renderDetail();
  }

  els.statusFilter.addEventListener("change", renderList);
  boot().catch((err) => {
    els.modeLabel.textContent = `加载失败：${err.message}`;
  });
})();
