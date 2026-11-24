/* Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/) | SPDX-License-Identifier: Apache-2.0 */
/* Canvas Confetti Burst & Gesture-Unlocked Web Audio Chime (Respects prefers-reduced-motion & user settings) */

const CALM_DAYLIGHT_CONFETTI = [
  "#2F66D0",
  "#E09B2D",
  "#6C9E78",
  "#D15F3B",
  "#7A4B9E",
  "#1E7A7A",
];

export function shouldAnimateMotion(userPrefs = {}, win = globalThis.window) {
  if (userPrefs && userPrefs.motion_enabled === false) {
    return false;
  }
  if (win && typeof win.matchMedia === "function") {
    const mq = win.matchMedia("(prefers-reduced-motion: reduce)");
    if (mq && mq.matches) {
      return false;
    }
  }
  return true;
}

export function shouldPlaySound(userPrefs = {}) {
  if (userPrefs && userPrefs.sound_enabled === false) {
    return false;
  }
  return true;
}

export function playChime(userPrefs = {}, win = globalThis.window) {
  if (!shouldPlaySound(userPrefs) || !win) {
    return false;
  }
  const AudioCtx = win.AudioContext || win.webkitAudioContext;
  if (typeof AudioCtx !== "function") {
    return false;
  }
  try {
    const ctx = new AudioCtx();
    const now = ctx.currentTime;

    const notes = [
      { freq: 523.25, start: now, dur: 0.16 },
      { freq: 783.99, start: now + 0.11, dur: 0.24 },
    ];

    for (const note of notes) {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = "triangle";
      osc.frequency.setValueAtTime(note.freq, note.start);

      gain.gain.setValueAtTime(0.0001, note.start);
      gain.gain.exponentialRampToValueAtTime(0.09, note.start + 0.02);
      gain.gain.exponentialRampToValueAtTime(0.0001, note.start + note.dur);

      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(note.start);
      osc.stop(note.start + note.dur + 0.02);
    }

    setTimeout(() => {
      if (typeof ctx.close === "function") {
        ctx.close().catch(() => {});
      }
    }, 460);
    return true;
  } catch (_err) {
    return false;
  }
}

export function burstConfetti(
  userPrefs = {},
  doc = globalThis.document,
  win = globalThis.window
) {
  if (!shouldAnimateMotion(userPrefs, win) || !doc) {
    return false;
  }
  const canvas = doc.getElementById("confetti-canvas");
  if (!canvas || typeof canvas.getContext !== "function") {
    return false;
  }
  const ctx = canvas.getContext("2d");
  if (!ctx) {
    return false;
  }

  const width = Math.max(320, Number(win?.innerWidth) || 390);
  const height = Math.max(480, Number(win?.innerHeight) || 844);
  canvas.setAttribute("width", String(width));
  canvas.setAttribute("height", String(height));
  canvas.removeAttribute("hidden");

  const particles = Array.from({ length: 28 }, (_, idx) => {
    const angle = -Math.PI / 2 + ((idx / 27) - 0.5) * 1.45;
    const speed = 5.2 + (idx % 5) * 1.35;
    return {
      x: width * 0.5 + ((idx % 7) - 3) * 14,
      y: height * 0.42,
      vx: Math.cos(angle) * speed,
      vy: Math.sin(angle) * speed - 2.2,
      w: 7 + (idx % 3) * 2,
      h: 5 + (idx % 2) * 3,
      rot: (idx * 0.4) % (Math.PI * 2),
      vrot: ((idx % 2 === 0 ? 1 : -1) * 0.14),
      color: CALM_DAYLIGHT_CONFETTI[idx % CALM_DAYLIGHT_CONFETTI.length],
    };
  });

  const raf =
    win && typeof win.requestAnimationFrame === "function"
      ? win.requestAnimationFrame.bind(win)
      : (cb) => setTimeout(() => cb(Date.now()), 16);

  const startMs = Date.now();
  const durationMs = 880;

  function step() {
    const elapsed = Date.now() - startMs;
    ctx.clearRect(0, 0, width, height);
    if (elapsed >= durationMs) {
      canvas.setAttribute("hidden", "");
      return;
    }
    const alpha = Math.max(0, 1 - elapsed / durationMs);
    ctx.globalAlpha = alpha;
    for (const p of particles) {
      p.x += p.vx;
      p.y += p.vy;
      p.vy += 0.24;
      p.rot += p.vrot;
      ctx.save();
      ctx.translate(p.x, p.y);
      ctx.rotate(p.rot);
      ctx.fillStyle = p.color;
      ctx.fillRect(-p.w / 2, -p.h / 2, p.w, p.h);
      ctx.restore();
    }
    ctx.globalAlpha = 1;
    raf(step);
  }

  raf(step);
  return true;
}

export function celebrate(
  opts = {},
  doc = globalThis.document,
  win = globalThis.window
) {
  const userPrefs = opts.userPrefs || {};
  if (opts.outcome === "slip") {
    return { soundPlayed: false, confettiShown: false };
  }
  const soundPlayed = playChime(userPrefs, win);
  const confettiShown = burstConfetti(userPrefs, doc, win);
  return { soundPlayed, confettiShown };
}
