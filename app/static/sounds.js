/* Synthesized sound effects using the Web Audio API. No audio files needed.
   Browsers only allow sound after a user tap, so unlock() is called on the
   first touch. The kiosk launcher also allows autoplay. */
(function () {
  "use strict";

  let ctx = null;
  let muted = false;

  function audio() {
    if (!ctx) {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return null;
      ctx = new AC();
    }
    if (ctx.state === "suspended") ctx.resume().catch(function () {});
    return ctx;
  }

  function unlock() {
    const c = audio();
    return !!(c && c.state === "running");
  }

  function isReady() {
    return !!(ctx && ctx.state === "running");
  }

  function setMuted(value) { muted = !!value; }
  function isMuted() { return muted; }

  /* One note with a simple envelope. */
  function tone(freq, start, duration, opts) {
    const c = audio();
    if (!c) return;
    opts = opts || {};
    const t0 = c.currentTime + start;
    const osc = c.createOscillator();
    const gain = c.createGain();
    osc.type = opts.type || "sine";
    osc.frequency.setValueAtTime(freq, t0);
    if (opts.slideTo) osc.frequency.exponentialRampToValueAtTime(opts.slideTo, t0 + duration);
    const peak = opts.gain == null ? 0.25 : opts.gain;
    gain.gain.setValueAtTime(0.0001, t0);
    gain.gain.exponentialRampToValueAtTime(peak, t0 + 0.012);
    gain.gain.exponentialRampToValueAtTime(0.0001, t0 + duration);
    osc.connect(gain).connect(c.destination);
    osc.start(t0);
    osc.stop(t0 + duration + 0.05);
  }

  /* Short burst of filtered noise, for metallic "clinks" and "cha". */
  function noise(start, duration, freq, gainPeak) {
    const c = audio();
    if (!c) return;
    const t0 = c.currentTime + start;
    const len = Math.floor(c.sampleRate * duration);
    const buffer = c.createBuffer(1, len, c.sampleRate);
    const data = buffer.getChannelData(0);
    for (let i = 0; i < len; i++) data[i] = (Math.random() * 2 - 1) * (1 - i / len);
    const src = c.createBufferSource();
    src.buffer = buffer;
    const filter = c.createBiquadFilter();
    filter.type = "bandpass";
    filter.frequency.value = freq;
    filter.Q.value = 1.2;
    const gain = c.createGain();
    gain.gain.value = gainPeak == null ? 0.3 : gainPeak;
    src.connect(filter).connect(gain).connect(c.destination);
    src.start(t0);
  }

  function coin() {
    if (muted) return;
    tone(1760, 0, 0.12, { type: "triangle", gain: 0.22 });
    tone(2637, 0.07, 0.28, { type: "triangle", gain: 0.2 });
    noise(0, 0.05, 6000, 0.12);
  }

  function bill() {
    if (muted) return;
    noise(0, 0.08, 2500, 0.25);                                   // "cha"
    tone(988, 0.08, 0.18, { type: "square", gain: 0.12 });        // "ching"
    tone(1319, 0.08, 0.35, { type: "triangle", gain: 0.22 });
    tone(1976, 0.2, 0.45, { type: "sine", gain: 0.18 });
  }

  function match() {
    if (muted) return;
    tone(659, 0, 0.16, { type: "triangle" });
    tone(880, 0.12, 0.16, { type: "triangle" });
    tone(1319, 0.24, 0.4, { type: "triangle" });
  }

  function fanfare() {
    if (muted) return;
    const notes = [523, 659, 784, 1047, 784, 1047, 1319];
    notes.forEach(function (f, i) {
      const last = i === notes.length - 1;
      tone(f, i * 0.13, last ? 0.9 : 0.2, { type: "square", gain: 0.1 });
      tone(f, i * 0.13, last ? 0.9 : 0.2, { type: "triangle", gain: 0.18 });
      if (last) {
        tone(f * 1.25, i * 0.13, 0.9, { type: "triangle", gain: 0.12 });
        tone(f * 1.5, i * 0.13, 0.9, { type: "triangle", gain: 0.1 });
      }
    });
    for (let i = 0; i < 6; i++) noise(0.9 + i * 0.05, 0.06, 5000 + i * 400, 0.08);
  }

  function key() {
    if (muted) return;
    tone(1200, 0, 0.06, { type: "sine", gain: 0.12 });
  }

  function error() {
    if (muted) return;
    tone(220, 0, 0.18, { type: "sawtooth", gain: 0.1, slideTo: 160 });
    tone(180, 0.18, 0.25, { type: "sawtooth", gain: 0.1, slideTo: 120 });
  }

  window.Sounds = { unlock: unlock, isReady: isReady, setMuted: setMuted, isMuted: isMuted,
                    coin: coin, bill: bill, match: match, fanfare: fanfare, key: key, error: error };
})();
