/**
 * Tone.js sampler engine for single-instrument ICH Band playback.
 */
(function (global) {
  "use strict";

  const NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"];

  function midiToNote(midi) {
    const n = ((midi % 12) + 12) % 12;
    const octave = Math.floor(midi / 12) - 1;
    return NOTE_NAMES[n] + octave;
  }

  function noteToMidi(note) {
    const match = String(note).match(/^([A-G])(#|b)?(-?\d+)$/i);
    if (!match) return null;
    let name = match[1].toUpperCase();
    const accidental = match[2] || "";
    const octave = parseInt(match[3], 10);
    const base = { C: 0, D: 2, E: 4, F: 5, G: 7, A: 9, B: 11 }[name];
    let semitone = base;
    if (accidental === "#") semitone += 1;
    if (accidental === "b") semitone -= 1;
    return (octave + 1) * 12 + semitone;
  }

  class IchBandEngine {
    constructor() {
      this.ready = false;
      this.instrumentId = null;
      this.sampler = null;
      this.sustain = false;
      this.held = new Set();
      this.sustained = new Set();
      this.onNote = null;
      this.loading = false;
    }

    async enableAudio() {
      if (typeof Tone === "undefined") {
        throw new Error("Tone.js 未加载");
      }
      await Tone.start();
      this.ready = true;
    }

    async loadInstrument(instrument, mapPayload) {
      if (!this.ready) {
        throw new Error("请先启用音频");
      }
      this.loading = true;
      this.releaseAll(true);
      if (this.sampler) {
        this.sampler.dispose();
        this.sampler = null;
      }
      this.instrumentId = instrument.id;

      const urls = {};
      Object.entries(mapPayload.urls || {}).forEach(([note, url]) => {
        urls[note] = url.startsWith("/") ? url : "/" + url.replace(/^\.\//, "");
      });

      await new Promise((resolve, reject) => {
        try {
          this.sampler = new Tone.Sampler({
            urls,
            release: 0.8,
            baseUrl: "",
            onload: resolve,
            onerror: reject,
          }).toDestination();
        } catch (err) {
          reject(err);
        }
      });
      this.loading = false;
    }

    clearInstrument() {
      this.releaseAll(true);
      if (this.sampler) {
        this.sampler.dispose();
        this.sampler = null;
      }
      this.instrumentId = null;
    }

    noteOn(noteOrMidi, velocity = 0.75) {
      if (!this.sampler || this.loading) return;
      const note = typeof noteOrMidi === "number" ? midiToNote(noteOrMidi) : noteOrMidi;
      const vel = Math.max(0.05, Math.min(1, velocity));
      this.held.add(note);
      this.sustained.delete(note);
      this.sampler.triggerAttack(note, Tone.now(), vel);
      if (this.onNote) this.onNote(note, true);
    }

    noteOff(noteOrMidi) {
      if (!this.sampler) return;
      const note = typeof noteOrMidi === "number" ? midiToNote(noteOrMidi) : noteOrMidi;
      this.held.delete(note);
      if (this.sustain) {
        this.sustained.add(note);
        if (this.onNote) this.onNote(note, true);
        return;
      }
      this.sampler.triggerRelease(note, Tone.now());
      if (this.onNote) this.onNote(note, false);
    }

    setSustain(on) {
      this.sustain = Boolean(on);
      if (!this.sustain && this.sampler) {
        this.sustained.forEach((note) => {
          if (!this.held.has(note)) {
            this.sampler.triggerRelease(note, Tone.now());
            if (this.onNote) this.onNote(note, false);
          }
        });
        this.sustained.clear();
      }
    }

    releaseAll(force = false) {
      if (!this.sampler) {
        this.held.clear();
        this.sustained.clear();
        return;
      }
      const notes = new Set([...this.held, ...this.sustained]);
      notes.forEach((note) => {
        this.sampler.triggerRelease(note, Tone.now());
        if (this.onNote) this.onNote(note, false);
      });
      this.held.clear();
      this.sustained.clear();
      if (force) {
        // no-op; dispose handled by caller
      }
    }
  }

  global.IchBandEngine = IchBandEngine;
  global.IchBandMusic = { midiToNote, noteToMidi, NOTE_NAMES };
})(window);
