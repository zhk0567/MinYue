/**
 * ICH Band UI: instrument browser + on-screen keyboard + MIDI/computer keys.
 */
(function () {
  "use strict";

  const WHITE = ["C", "D", "E", "F", "G", "A", "B"];
  const BLACK_OFFSET = { C: 0.68, D: 1.68, F: 3.68, G: 4.68, A: 5.68 };
  const KEY_WIDTH = 48;

  // Two octave computer-keyboard layout starting at C3 / C4
  const PC_KEYS_LOW = {
    KeyZ: 48, KeyS: 49, KeyX: 50, KeyD: 51, KeyC: 52, KeyV: 53,
    KeyG: 54, KeyB: 55, KeyH: 56, KeyN: 57, KeyJ: 58, KeyM: 59,
  };
  const PC_KEYS_HIGH = {
    KeyQ: 60, Digit2: 61, KeyW: 62, Digit3: 63, KeyE: 64, KeyR: 65,
    Digit5: 66, KeyT: 67, Digit6: 68, KeyY: 69, Digit7: 70, KeyU: 71,
  };

  const engine = new IchBandEngine();
  let manifest = null;
  let current = null;
  let audioEnabled = false;
  let pointerNote = null;

  const els = {
    list: document.getElementById("instrument-list"),
    summary: document.getElementById("rail-summary"),
    name: document.getElementById("current-name"),
    meta: document.getElementById("current-meta"),
    note: document.getElementById("note-display"),
    empty: document.getElementById("empty-banner"),
    approx: document.getElementById("approx-banner"),
    load: document.getElementById("load-banner"),
    keyboard: document.getElementById("keyboard"),
    license: document.getElementById("license-foot"),
    enable: document.getElementById("enable-audio"),
    velocity: document.getElementById("velocity"),
    pill: document.getElementById("status-pill"),
  };

  function velocityNorm() {
    return Number(els.velocity.value) / 127;
  }

  function setPill(text) {
    els.pill.textContent = text;
  }

  function renderList() {
    const instruments = manifest.instruments || [];
    const ready = instruments.filter((i) => i.status === "ready").length;
    els.summary.textContent = `${instruments.length} 件 · 可弹 ${ready} · 空位 ${instruments.length - ready}`;
    els.list.innerHTML = "";
    instruments.forEach((inst) => {
      const li = document.createElement("li");
      const btn = document.createElement("button");
      btn.type = "button";
      btn.dataset.id = inst.id;
      if (current && current.id === inst.id) btn.classList.add("active");
      const badgeClass = inst.status === "ready" ? (inst.approximate ? "approx" : "ready") : "empty";
      const badgeText = inst.status === "ready" ? (inst.approximate ? "近似" : "可弹") : "空位";
      btn.innerHTML =
        `<div class="title"><span>${inst.zh}</span><span class="badge ${badgeClass}">${badgeText}</span></div>` +
        `<div class="sub">${inst.en} · ${inst.family}</div>`;
      btn.addEventListener("click", () => selectInstrument(inst.id));
      li.appendChild(btn);
      els.list.appendChild(li);
    });
  }

  function buildKeyboard(range) {
    els.keyboard.innerHTML = "";
    const low = IchBandMusic.noteToMidi(range.low || "C3") ?? 48;
    const high = IchBandMusic.noteToMidi(range.high || "C5") ?? 72;
    const start = Math.floor(low / 12) * 12;
    const end = Math.ceil((high + 1) / 12) * 12 - 1;

    let whiteIndex = 0;
    for (let midi = start; midi <= end; midi += 1) {
      const note = IchBandMusic.midiToNote(midi);
      const isBlack = note.includes("#");
      if (!isBlack) {
        const key = document.createElement("div");
        key.className = "key white";
        key.dataset.midi = String(midi);
        key.dataset.note = note;
        key.style.left = `${whiteIndex * KEY_WIDTH}px`;
        bindKey(key, midi, note);
        els.keyboard.appendChild(key);
        whiteIndex += 1;
      }
    }
    els.keyboard.style.width = `${whiteIndex * KEY_WIDTH}px`;

    whiteIndex = 0;
    for (let midi = start; midi <= end; midi += 1) {
      const note = IchBandMusic.midiToNote(midi);
      const isBlack = note.includes("#");
      if (!isBlack) {
        whiteIndex += 1;
        continue;
      }
      const natural = note[0];
      const octave = parseInt(note.slice(note.search(/-?\d/)), 10);
      // Find left of owning white key group within octave.
      const whitesBefore = (() => {
        let count = 0;
        for (let m = start; m < midi; m += 1) {
          if (!IchBandMusic.midiToNote(m).includes("#")) count += 1;
        }
        return count;
      })();
      const offset = BLACK_OFFSET[natural];
      if (offset == null) continue;
      const key = document.createElement("div");
      key.className = "key black";
      key.dataset.midi = String(midi);
      key.dataset.note = note;
      key.style.left = `${(whitesBefore - 1) * KEY_WIDTH + KEY_WIDTH * 0.68}px`;
      bindKey(key, midi, note);
      els.keyboard.appendChild(key);
      void octave;
    }
  }

  function bindKey(el, midi, note) {
    const down = (ev) => {
      ev.preventDefault();
      if (!current || current.status !== "ready" || !audioEnabled) return;
      pointerNote = note;
      el.classList.add("active");
      engine.noteOn(note, velocityNorm());
      els.note.textContent = note;
    };
    const up = (ev) => {
      ev.preventDefault();
      if (pointerNote !== note) return;
      pointerNote = null;
      el.classList.remove("active");
      engine.noteOff(note);
    };
    el.addEventListener("pointerdown", down);
    el.addEventListener("pointerup", up);
    el.addEventListener("pointerleave", up);
    el.addEventListener("pointercancel", up);
  }

  function setKeysDisabled(disabled) {
    els.keyboard.querySelectorAll(".key").forEach((el) => {
      el.classList.toggle("disabled", disabled);
    });
  }

  async function selectInstrument(id) {
    const inst = (manifest.instruments || []).find((i) => i.id === id);
    if (!inst) return;
    current = inst;
    renderList();
    els.name.textContent = `${inst.zh}（${inst.en}）`;
    els.meta.textContent = `家族：${inst.family} · 音域 ${inst.range.low}–${inst.range.high}`;
    buildKeyboard(inst.range);

    const empty = inst.status !== "ready";
    els.empty.classList.toggle("hidden", !empty);
    els.approx.classList.toggle("hidden", !(inst.approximate && !empty));
    setKeysDisabled(empty || !audioEnabled);

    if (empty) {
      engine.clearInstrument();
      els.license.textContent = "暂无开源采样。保留空位，后续可直接接入 CC0/开源库。";
      setPill(audioEnabled ? "空位 · 不可弹" : "未启用音频");
      return;
    }

    if (!audioEnabled) {
      els.license.textContent = "请先点击「启用音频」，再加载采样。";
      return;
    }

    els.load.classList.remove("hidden");
    setPill("加载采样中…");
    try {
      const mapRes = await fetch("/" + inst.map_file.replace(/^\//, ""));
      if (!mapRes.ok) throw new Error(`缺少 tone_map：${inst.map_file}`);
      const mapPayload = await mapRes.json();
      await engine.loadInstrument(inst, mapPayload);
      setKeysDisabled(false);
      setPill("可演奏");
      const approx = inst.approximate ? "（近似音色）" : "";
      els.license.textContent =
        `来源：${inst.source || "—"} · 许可：${inst.license || "—"} ${approx} ` +
        (inst.source_url ? `· ${inst.source_url}` : "");
    } catch (err) {
      console.error(err);
      setPill("加载失败");
      els.empty.classList.remove("hidden");
      els.empty.textContent = `采样未就绪：${err.message || err}。请先运行 scripts/ich_band_fetch_samples.py`;
      setKeysDisabled(true);
      engine.clearInstrument();
    } finally {
      els.load.classList.add("hidden");
    }
  }

  function highlightMidi(midi, on) {
    const el = els.keyboard.querySelector(`.key[data-midi="${midi}"]`);
    if (el) el.classList.toggle("active", on);
  }

  function setupComputerKeys() {
    const down = new Set();
    window.addEventListener("keydown", (ev) => {
      if (ev.code === "Space") {
        ev.preventDefault();
        engine.setSustain(true);
        return;
      }
      if (!current || current.status !== "ready" || !audioEnabled) return;
      if (down.has(ev.code)) return;
      const midi = PC_KEYS_LOW[ev.code] ?? PC_KEYS_HIGH[ev.code];
      if (midi == null) return;
      down.add(ev.code);
      const note = IchBandMusic.midiToNote(midi);
      engine.noteOn(note, velocityNorm());
      highlightMidi(midi, true);
      els.note.textContent = note;
    });
    window.addEventListener("keyup", (ev) => {
      if (ev.code === "Space") {
        engine.setSustain(false);
        return;
      }
      down.delete(ev.code);
      const midi = PC_KEYS_LOW[ev.code] ?? PC_KEYS_HIGH[ev.code];
      if (midi == null) return;
      const note = IchBandMusic.midiToNote(midi);
      engine.noteOff(note);
      highlightMidi(midi, false);
    });
  }

  async function setupMidi() {
    if (!navigator.requestMIDIAccess) return;
    try {
      const access = await navigator.requestMIDIAccess();
      access.inputs.forEach((input) => {
        input.onmidimessage = (msg) => {
          if (!current || current.status !== "ready" || !audioEnabled) return;
          const [status, data1, data2] = msg.data;
          const cmd = status & 0xf0;
          if (cmd === 0x90 && data2 > 0) {
            engine.noteOn(data1, data2 / 127);
            highlightMidi(data1, true);
            els.note.textContent = IchBandMusic.midiToNote(data1);
          } else if (cmd === 0x80 || (cmd === 0x90 && data2 === 0)) {
            engine.noteOff(data1);
            highlightMidi(data1, false);
          } else if (cmd === 0xb0 && data1 === 64) {
            engine.setSustain(data2 >= 64);
          }
        };
      });
    } catch (_err) {
      // MIDI optional
    }
  }

  els.enable.addEventListener("click", async () => {
    try {
      await engine.enableAudio();
      audioEnabled = true;
      setPill("音频已启用");
      els.enable.textContent = "音频已启用";
      els.enable.disabled = true;
      if (current) await selectInstrument(current.id);
    } catch (err) {
      setPill("启用失败");
      alert(String(err.message || err));
    }
  });

  engine.onNote = (note, on) => {
    if (on) els.note.textContent = note;
  };

  async function boot() {
    const res = await fetch("/api/manifest");
    manifest = await res.json();
    renderList();
    setupComputerKeys();
    setupMidi();
    const firstReady = (manifest.instruments || []).find((i) => i.status === "ready");
    await selectInstrument((firstReady || manifest.instruments[0]).id);
  }

  boot().catch((err) => {
    els.summary.textContent = "清单加载失败";
    console.error(err);
  });
})();
