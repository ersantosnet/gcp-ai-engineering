/* Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/) | SPDX-License-Identifier: Apache-2.0 */

import { spawn } from "node:child_process";
import fs from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import zlib from "node:zlib";

const SCRIPT_PATH = fileURLToPath(import.meta.url);
const VIDEO_DIR = path.dirname(SCRIPT_PATH);
const STRIDE_ROOT = path.resolve(VIDEO_DIR, "..");

const DEFAULT_WIDTH = 1080;
const DEFAULT_HEIGHT = 1920;
const DEFAULT_FPS = 30;
const DEFAULT_DURATION_SEC = 30;
const DEFAULT_POSTER_TIME_SEC = 2.0;
const DEFAULT_WORKERS = 3;
const DEFAULT_CRF = 21;
const MAX_MP4_BYTES = 5 * 1024 * 1024;
const PNG_SIGNATURE = Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);

/*
 * Clean-room Apache-2.0 deterministic GSAP 3.14.2-compatible timeline engine
 * fulfilled via CDP Fetch interception when offline inside the worker sandbox.
 */
export function installCleanRoomGsap() {
  "use strict";

  const RESERVED_KEYS = new Set([
    "duration", "delay", "ease", "stagger", "repeat", "yoyo", "repeatDelay",
    "immediateRender", "overwrite", "paused", "defaults", "onStart", "onUpdate",
    "onComplete", "onRepeat", "snap", "keyframes", "attr", "css", "id", "lazy",
    "runBackwards", "startAt", "reversed", "data"
  ]);

  const TRANSFORM_KEYS = new Set([
    "x", "y", "z", "xPercent", "yPercent",
    "scale", "scaleX", "scaleY",
    "rotation", "rotate", "skewX", "skewY"
  ]);

  const UNITLESS_CSS = new Set([
    "opacity", "autoAlpha", "zIndex", "fontWeight",
    "fillOpacity", "strokeOpacity", "flexGrow", "flexShrink", "scale"
  ]);

  const DEFAULT_PX_CSS = new Set([
    "width", "height", "minWidth", "maxWidth", "minHeight", "maxHeight",
    "top", "left", "right", "bottom", "borderRadius", "borderWidth",
    "padding", "paddingTop", "paddingRight", "paddingBottom", "paddingLeft",
    "margin", "marginTop", "marginRight", "marginBottom", "marginLeft",
    "gap", "fontSize", "letterSpacing", "strokeWidth"
  ]);

  function clamp(min, max, v) {
    return Math.min(max, Math.max(min, v));
  }

  function powerIn(p) {
    return (t) => Math.pow(clamp(0, 1, t), p);
  }
  function powerOut(p) {
    return (t) => 1 - Math.pow(1 - clamp(0, 1, t), p);
  }
  function powerInOut(p) {
    return (t) => {
      const x = clamp(0, 1, t);
      return x < 0.5 ? 0.5 * Math.pow(2 * x, p) : 1 - 0.5 * Math.pow(2 * (1 - x), p);
    };
  }

  function bounceOut(t) {
    let x = clamp(0, 1, t);
    const n1 = 7.5625;
    const d1 = 2.75;
    if (x < 1 / d1) return n1 * x * x;
    if (x < 2 / d1) { x -= 1.5 / d1; return n1 * x * x + 0.75; }
    if (x < 2.5 / d1) { x -= 2.25 / d1; return n1 * x * x + 0.9375; }
    x -= 2.625 / d1;
    return n1 * x * x + 0.984375;
  }

  function parseEase(spec) {
    if (typeof spec === "function") return spec;
    if (!spec || typeof spec !== "string") return powerOut(2);
    const raw = spec.trim();
    if (raw === "none" || raw === "linear" || raw === "power0" || raw === "power0.none") {
      return (t) => clamp(0, 1, t);
    }
    const m = /^([a-zA-Z0-9]+)(?:\.([a-zA-Z]+))?(?:\(([^)]*)\))?$/.exec(raw);
    if (!m) return powerOut(2);
    const family = m[1].toLowerCase();
    const mode = (m[2] || "out").toLowerCase();
    const args = m[3]
      ? m[3].split(",").map((s) => parseFloat(s.trim())).filter((n) => Number.isFinite(n))
      : [];

    const degMap = {
      power1: 2, quad: 2,
      power2: 3, cubic: 3,
      power3: 4, quart: 4,
      power4: 5, quint: 5, strong: 5
    };
    if (family in degMap) {
      const p = degMap[family];
      if (mode === "in") return powerIn(p);
      if (mode === "inout") return powerInOut(p);
      return powerOut(p);
    }
    if (family === "sine") {
      if (mode === "in") return (t) => 1 - Math.cos((clamp(0, 1, t) * Math.PI) / 2);
      if (mode === "inout") return (t) => -(Math.cos(Math.PI * clamp(0, 1, t)) - 1) / 2;
      return (t) => Math.sin((clamp(0, 1, t) * Math.PI) / 2);
    }
    if (family === "expo") {
      if (mode === "in") return (t) => (t <= 0 ? 0 : Math.pow(2, 10 * t - 10));
      if (mode === "inout") {
        return (t) => {
          if (t <= 0) return 0;
          if (t >= 1) return 1;
          return t < 0.5 ? Math.pow(2, 20 * t - 10) / 2 : (2 - Math.pow(2, -20 * t + 10)) / 2;
        };
      }
      return (t) => (t >= 1 ? 1 : 1 - Math.pow(2, -10 * t));
    }
    if (family === "circ") {
      if (mode === "in") return (t) => 1 - Math.sqrt(Math.max(0, 1 - t * t));
      if (mode === "inout") {
        return (t) => (t < 0.5
          ? (1 - Math.sqrt(Math.max(0, 1 - Math.pow(2 * t, 2)))) / 2
          : (Math.sqrt(Math.max(0, 1 - Math.pow(-2 * t + 2, 2))) + 1) / 2);
      }
      return (t) => Math.sqrt(Math.max(0, 1 - Math.pow(t - 1, 2)));
    }
    if (family === "back") {
      const s = args.length > 0 ? args[0] : 1.70158;
      if (mode === "in") {
        return (t) => {
          const x = clamp(0, 1, t);
          return (s + 1) * x * x * x - s * x * x;
        };
      }
      if (mode === "inout") {
        const c2 = s * 1.525;
        return (t) => {
          const x = clamp(0, 1, t);
          return x < 0.5
            ? (Math.pow(2 * x, 2) * ((c2 + 1) * 2 * x - c2)) / 2
            : (Math.pow(2 * x - 2, 2) * ((c2 + 1) * (x * 2 - 2) + c2) + 2) / 2;
        };
      }
      return (t) => {
        const x = clamp(0, 1, t) - 1;
        return 1 + (s + 1) * x * x * x + s * x * x;
      };
    }
    if (family === "elastic") {
      const amp = args.length > 0 ? Math.max(1, args[0]) : 1;
      const period = args.length > 1 && args[1] > 0 ? args[1] : 0.3;
      const s = (period / (2 * Math.PI)) * Math.asin(1 / amp);
      if (mode === "in") {
        return (t) => {
          const x = clamp(0, 1, t);
          if (x === 0 || x === 1) return x;
          return -(amp * Math.pow(2, 10 * (x - 1)) * Math.sin(((x - 1 - s) * 2 * Math.PI) / period));
        };
      }
      if (mode === "inout") {
        return (t) => {
          const x = clamp(0, 1, t);
          if (x === 0 || x === 1) return x;
          const twoX = x * 2;
          if (twoX < 1) {
            return -0.5 * (amp * Math.pow(2, 10 * (twoX - 1)) * Math.sin(((twoX - 1 - s) * 2 * Math.PI) / period));
          }
          return amp * Math.pow(2, -10 * (twoX - 1)) * Math.sin(((twoX - 1 - s) * 2 * Math.PI) / period) * 0.5 + 1;
        };
      }
      return (t) => {
        const x = clamp(0, 1, t);
        if (x === 0 || x === 1) return x;
        return amp * Math.pow(2, -10 * x) * Math.sin(((x - s) * 2 * Math.PI) / period) + 1;
      };
    }
    if (family === "bounce") {
      if (mode === "in") return (t) => 1 - bounceOut(1 - clamp(0, 1, t));
      if (mode === "inout") {
        return (t) => (t < 0.5 ? (1 - bounceOut(1 - 2 * t)) / 2 : (1 + bounceOut(2 * t - 1)) / 2);
      }
      return bounceOut;
    }
    if (family === "steps") {
      const n = Math.max(1, Math.round(args[0] || 1));
      return (t) => Math.min(1, Math.floor(clamp(0, 1, t) * n) / n);
    }
    return powerOut(2);
  }

  function resolveTargets(target) {
    if (target === null || target === undefined) return [];
    if (typeof target === "string") {
      const trimmed = target.trim();
      if (!trimmed) return [];
      return Array.from(document.querySelectorAll(trimmed));
    }
    if (target instanceof Element) return [target];
    if (Array.isArray(target) || (typeof NodeList !== "undefined" && target instanceof NodeList)) {
      const out = [];
      for (const item of Array.from(target)) {
        out.push(...resolveTargets(item));
      }
      return out;
    }
    if (typeof target === "object") return [target];
    return [];
  }

  function toKebab(prop) {
    return prop.replace(/[A-Z]/g, (m) => `-${m.toLowerCase()}`);
  }

  function parseColor(val) {
    if (typeof val !== "string") return null;
    const s = val.trim().toLowerCase();
    if (s === "transparent") return [0, 0, 0, 0];
    const hex = /^#([0-9a-f]{3,8})$/i.exec(s);
    if (hex) {
      const h = hex[1];
      if (h.length === 3 || h.length === 4) {
        const r = parseInt(h[0] + h[0], 16);
        const g = parseInt(h[1] + h[1], 16);
        const b = parseInt(h[2] + h[2], 16);
        const a = h.length === 4 ? parseInt(h[3] + h[3], 16) / 255 : 1;
        return [r, g, b, a];
      }
      if (h.length === 6 || h.length === 8) {
        const r = parseInt(h.slice(0, 2), 16);
        const g = parseInt(h.slice(2, 4), 16);
        const b = parseInt(h.slice(4, 6), 16);
        const a = h.length === 8 ? parseInt(h.slice(6, 8), 16) / 255 : 1;
        return [r, g, b, a];
      }
    }
    const rgb = /^rgba?\(\s*([+-]?\d*\.?\d+)\s*,\s*([+-]?\d*\.?\d+)\s*,\s*([+-]?\d*\.?\d+)(?:\s*[,/]\s*([+-]?\d*\.?\d+))?\s*\)$/.exec(s);
    if (rgb) {
      return [
        parseFloat(rgb[1]),
        parseFloat(rgb[2]),
        parseFloat(rgb[3]),
        rgb[4] !== undefined ? parseFloat(rgb[4]) : 1
      ];
    }
    return null;
  }

  function formatColor(rgba) {
    const r = Math.round(clamp(0, 255, rgba[0]));
    const g = Math.round(clamp(0, 255, rgba[1]));
    const b = Math.round(clamp(0, 255, rgba[2]));
    const a = clamp(0, 1, rgba[3]);
    if (Math.abs(a - 1) < 1e-4) return `rgb(${r}, ${g}, ${b})`;
    return `rgba(${r}, ${g}, ${b}, ${Number(a.toFixed(4))})`;
  }

  function parseNumericUnit(v) {
    if (typeof v === "number" && Number.isFinite(v)) {
      return { num: v, unit: "" };
    }
    if (typeof v !== "string") return null;
    const m = /^\s*([+-]?\d*\.?\d+(?:e[+-]?\d+)?)\s*([a-z%]*)\s*$/i.exec(v);
    if (!m) return null;
    return { num: parseFloat(m[1]), unit: m[2] || "" };
  }

  function normalizeHexInString(str) {
    return String(str).replace(/#[0-9a-f]{3,8}\b/gi, (match) => {
      const c = parseColor(match);
      return c ? formatColor(c) : match;
    });
  }

  function ensureTransformState(el) {
    if (!el.__strideGsapTf) {
      el.__strideGsapTf = {
        x: 0, xUnit: "px",
        y: 0, yUnit: "px",
        z: 0,
        xPercent: 0,
        yPercent: 0,
        scaleX: 1,
        scaleY: 1,
        rotation: 0,
        skewX: 0,
        skewY: 0
      };
    }
    return el.__strideGsapTf;
  }

  function applyTransform(el) {
    const tf = ensureTransformState(el);
    if (typeof SVGElement !== "undefined" && el instanceof SVGElement) {
      if (!el.style.transformBox) el.style.transformBox = "fill-box";
      if (!el.style.transformOrigin) el.style.transformOrigin = "50% 50%";
    }
    const parts = [];
    if (tf.xPercent !== 0 || tf.yPercent !== 0) {
      parts.push(`translate(${Number(tf.xPercent.toFixed(4))}%, ${Number(tf.yPercent.toFixed(4))}%)`);
    }
    const xStr = typeof tf.x === "string" ? tf.x : `${Number(tf.x.toFixed(4))}${tf.xUnit || "px"}`;
    const yStr = typeof tf.y === "string" ? tf.y : `${Number(tf.y.toFixed(4))}${tf.yUnit || "px"}`;
    const zStr = `${Number((tf.z || 0).toFixed(4))}px`;
    if (tf.x !== 0 || tf.y !== 0 || tf.z !== 0 || typeof tf.x === "string" || typeof tf.y === "string") {
      parts.push(`translate3d(${xStr}, ${yStr}, ${zStr})`);
    }
    if (tf.rotation !== 0) {
      parts.push(`rotate(${Number(tf.rotation.toFixed(4))}deg)`);
    }
    if (tf.skewX !== 0) {
      parts.push(`skewX(${Number(tf.skewX.toFixed(4))}deg)`);
    }
    if (tf.skewY !== 0) {
      parts.push(`skewY(${Number(tf.skewY.toFixed(4))}deg)`);
    }
    if (tf.scaleX !== 1 || tf.scaleY !== 1) {
      parts.push(`scale(${Number(tf.scaleX.toFixed(5))}, ${Number(tf.scaleY.toFixed(5))})`);
    }
    el.style.transform = parts.length > 0 ? parts.join(" ") : "none";
  }

  function extractAnimProps(vars) {
    const out = {};
    if (!vars || typeof vars !== "object") return out;
    const merged = { ...vars };
    if (merged.css && typeof merged.css === "object") {
      Object.assign(merged, merged.css);
    }
    for (const [k, v] of Object.entries(merged)) {
      if (RESERVED_KEYS.has(k) || v === undefined) continue;
      if (k === "scale") {
        if (!("scaleX" in merged)) out.scaleX = v;
        if (!("scaleY" in merged)) out.scaleY = v;
      } else if (k === "rotate") {
        out.rotation = v;
      } else {
        out[k] = v;
      }
    }
    if (vars.attr && typeof vars.attr === "object") {
      for (const [ak, av] of Object.entries(vars.attr)) {
        if (av !== undefined) out[`@attr:${ak}`] = av;
      }
    }
    return out;
  }

  function readBaseProp(target, prop, hintVal) {
    if (!(target instanceof Element)) {
      const cur = target[prop];
      return typeof cur === "number" ? cur : (cur ?? 0);
    }
    if (TRANSFORM_KEYS.has(prop)) {
      const tf = ensureTransformState(target);
      const cur = tf[prop];
      if (prop === "x" || prop === "y") {
        const unit = prop === "x" ? tf.xUnit : tf.yUnit;
        return unit && unit !== "px" ? `${cur}${unit}` : Number(cur);
      }
      return Number(cur);
    }
    if (prop.startsWith("@attr:")) {
      const attrName = prop.slice(6);
      const raw = target.getAttribute(attrName);
      if (raw === null) return 0;
      const num = Number(raw);
      return Number.isFinite(num) && raw.trim() !== "" ? num : raw;
    }
    if (prop === "textContent" || prop === "innerText") {
      const raw = (target.textContent || "").trim();
      const num = Number(raw);
      return Number.isFinite(num) && raw !== "" ? num : raw;
    }
    if (prop === "autoAlpha") {
      const cs = window.getComputedStyle(target);
      return parseFloat(cs.opacity || "1");
    }
    const kebab = toKebab(prop);
    const inlineVal = target.style.getPropertyValue(kebab).trim();
    if (inlineVal) return inlineVal;

    const attrFallback = target.getAttribute(kebab);
    const cs = window.getComputedStyle(target);
    let computed = cs.getPropertyValue(kebab).trim();
    if ((!computed || computed === "none") && attrFallback !== null) {
      computed = attrFallback.trim();
    }
    if (!computed) {
      return prop === "opacity" ? 1 : 0;
    }
    const hintParsed = parseNumericUnit(hintVal);
    const compParsed = parseNumericUnit(computed);
    if (hintParsed && compParsed && hintParsed.unit === "%" && compParsed.unit === "px") {
      const parent = target.parentElement;
      if (parent) {
        const horiz = prop === "width" || prop === "left" || prop === "right";
        const vert = prop === "height" || prop === "top" || prop === "bottom";
        const denom = horiz ? parent.clientWidth : (vert ? parent.clientHeight : 0);
        if (denom > 0) {
          return `${Number(((compParsed.num / denom) * 100).toFixed(4))}%`;
        }
      }
    }
    if (typeof hintVal === "number" && compParsed) {
      if (UNITLESS_CSS.has(prop) || prop === "strokeDashoffset") {
        return compParsed.num;
      }
    }
    return computed;
  }

  function resolveRelativeValue(baseVal, rawVal) {
    if (typeof rawVal === "string") {
      const rel = /^\s*([+-])=\s*(-?\d*\.?\d+)\s*([a-z%]*)\s*$/i.exec(rawVal);
      if (rel) {
        const sign = rel[1] === "-" ? -1 : 1;
        const delta = parseFloat(rel[2]) * sign;
        const baseParsed = parseNumericUnit(baseVal) || { num: 0, unit: rel[3] || "" };
        const unit = rel[3] || baseParsed.unit;
        if (typeof baseVal === "number" && !unit) return baseParsed.num + delta;
        return unit ? `${baseParsed.num + delta}${unit}` : baseParsed.num + delta;
      }
    }
    return rawVal;
  }

  function reconcileUnits(target, prop, a, b) {
    const pa = parseNumericUnit(a);
    const pb = parseNumericUnit(b);
    if (!pa || !pb) return [a, b];
    if (pa.unit === pb.unit) return [a, b];
    if (pa.num === 0 && !pa.unit && pb.unit) {
      return [`0${pb.unit}`, b];
    }
    if (pb.num === 0 && !pb.unit && pa.unit) {
      return [a, `0${pa.unit}`];
    }
    if ((pa.unit === "%" && pb.unit === "px") || (pa.unit === "px" && pb.unit === "%")) {
      if (pa.num === 0) return [`0${pb.unit}`, b];
      if (pb.num === 0) return [a, `0${pa.unit}`];
      if (target instanceof Element && target.parentElement) {
        const horiz = prop === "width" || prop === "left" || prop === "right";
        const vert = prop === "height" || prop === "top" || prop === "bottom";
        const denom = horiz ? target.parentElement.clientWidth : (vert ? target.parentElement.clientHeight : 0);
        if (denom > 0) {
          if (pa.unit === "%") return [`${(pa.num / 100) * denom}px`, b];
          return [a, `${(pb.num / 100) * denom}px`];
        }
      }
    }
    const chosenUnit = pb.unit || pa.unit;
    if (!chosenUnit) return [pa.num, pb.num];
    return [`${pa.num}${chosenUnit}`, `${pb.num}${chosenUnit}`];
  }

  function applySnap(num, snapSpec, prop) {
    if (!snapSpec) return num;
    let step = 0;
    if (typeof snapSpec === "number") step = snapSpec;
    else if (typeof snapSpec === "object" && typeof snapSpec[prop] === "number") step = snapSpec[prop];
    if (step > 0) {
      const snapped = Math.round(num / step) * step;
      const decimals = (String(step).split(".")[1] || "").length;
      return Number(snapped.toFixed(decimals));
    }
    return num;
  }

  function interpolateProp(target, prop, fromRaw, toRaw, p, snapSpec) {
    if (p <= 0) return fromRaw;
    if (p >= 1) return toRaw;

    if (typeof fromRaw === "number" && typeof toRaw === "number") {
      return applySnap(fromRaw + (toRaw - fromRaw) * p, snapSpec, prop);
    }

    const cFrom = parseColor(String(fromRaw));
    const cTo = parseColor(String(toRaw));
    if (cFrom && cTo) {
      return formatColor([
        cFrom[0] + (cTo[0] - cFrom[0]) * p,
        cFrom[1] + (cTo[1] - cFrom[1]) * p,
        cFrom[2] + (cTo[2] - cFrom[2]) * p,
        cFrom[3] + (cTo[3] - cFrom[3]) * p
      ]);
    }

    const [ra, rb] = reconcileUnits(target, prop, fromRaw, toRaw);
    const na = parseNumericUnit(ra);
    const nb = parseNumericUnit(rb);
    if (na && nb) {
      const val = applySnap(na.num + (nb.num - na.num) * p, snapSpec, prop);
      const unit = nb.unit || na.unit;
      if (!unit && typeof fromRaw === "number" && typeof toRaw === "number") return val;
      return unit ? `${Number(val.toFixed(4))}${unit}` : val;
    }

    const sa = normalizeHexInString(ra);
    const sb = normalizeHexInString(rb);
    const numRe = /[+-]?\d*\.?\d+/g;
    const numsA = sa.match(numRe);
    const numsB = sb.match(numRe);
    if (numsA && numsB && numsA.length === numsB.length) {
      let idx = 0;
      return sb.replace(numRe, () => {
        const aVal = parseFloat(numsA[idx]);
        const bVal = parseFloat(numsB[idx]);
        idx += 1;
        return String(Number((aVal + (bVal - aVal) * p).toFixed(4)));
      });
    }
    return p < 1 ? fromRaw : toRaw;
  }

  function writeProp(target, prop, val, touchedTransforms) {
    if (!(target instanceof Element)) {
      target[prop] = val;
      return;
    }
    if (TRANSFORM_KEYS.has(prop)) {
      const tf = ensureTransformState(target);
      if (prop === "x" || prop === "y") {
        const parsed = parseNumericUnit(val);
        if (parsed) {
          tf[prop] = parsed.num;
          tf[prop === "x" ? "xUnit" : "yUnit"] = parsed.unit || "px";
        } else {
          tf[prop] = val;
        }
      } else {
        const parsed = parseNumericUnit(val);
        tf[prop] = parsed ? parsed.num : Number(val) || 0;
      }
      touchedTransforms.add(target);
      return;
    }
    if (prop.startsWith("@attr:")) {
      target.setAttribute(prop.slice(6), String(val));
      return;
    }
    if (prop === "textContent" || prop === "innerText") {
      target.textContent = String(val);
      return;
    }
    if (prop === "autoAlpha") {
      const n = typeof val === "number" ? val : parseFloat(String(val));
      target.style.opacity = String(Number(n.toFixed(4)));
      target.style.visibility = n > 0.0001 ? "inherit" : "hidden";
      return;
    }
    const kebab = toKebab(prop);
    if (typeof val === "number") {
      if (UNITLESS_CSS.has(prop)) {
        target.style.setProperty(kebab, String(Number(val.toFixed(5))));
      } else if (DEFAULT_PX_CSS.has(prop)) {
        target.style.setProperty(kebab, `${Number(val.toFixed(4))}px`);
      } else {
        target.style.setProperty(kebab, String(Number(val.toFixed(4))));
      }
    } else {
      target.style.setProperty(kebab, String(val));
    }
  }

  function computeStaggerOffset(index, count, staggerSpec) {
    if (!staggerSpec) return 0;
    if (typeof staggerSpec === "number") {
      return staggerSpec >= 0 ? index * staggerSpec : (count - 1 - index) * Math.abs(staggerSpec);
    }
    if (typeof staggerSpec === "function") {
      return Number(staggerSpec(index, null, [])) || 0;
    }
    if (typeof staggerSpec === "object") {
      const from = staggerSpec.from ?? "start";
      let dist = index;
      if (from === "end") dist = count - 1 - index;
      else if (from === "center") dist = Math.abs(index - (count - 1) / 2);
      else if (from === "edges") dist = Math.max(0, (count - 1) / 2 - Math.abs(index - (count - 1) / 2));
      else if (typeof from === "number") dist = Math.abs(index - from);

      if (typeof staggerSpec.each === "number") {
        return dist * staggerSpec.each;
      }
      if (typeof staggerSpec.amount === "number") {
        if (count <= 1) return 0;
        const maxDist = (from === "center" || from === "edges") ? (count - 1) / 2 : (count - 1);
        return maxDist > 0 ? (dist / maxDist) * staggerSpec.amount : 0;
      }
    }
    return 0;
  }

  function evaluateSegmentProgress(seg, t) {
    const d = seg.duration;
    const totalCycles = 1 + seg.repeat;
    const rd = seg.repeatDelay;
    const totalSpan = totalCycles * d + Math.max(0, totalCycles - 1) * rd;
    const local = t - seg.startTime;

    if (d === 0 || totalSpan === 0) {
      return local >= 0 ? 1 : 0;
    }
    if (local <= 0) return 0;
    if (local >= totalSpan) {
      const lastCycle = totalCycles - 1;
      return seg.yoyo && lastCycle % 2 === 1 ? 0 : 1;
    }
    const stride = d + rd;
    const cycle = Math.min(totalCycles - 1, Math.floor(local / stride));
    const inCycle = Math.min(d, local - cycle * stride);
    const linear = clamp(0, 1, inCycle / d);
    const directed = seg.yoyo && cycle % 2 === 1 ? 1 - linear : linear;
    return seg.easeFn(directed);
  }

  class CleanRoomTimeline {
    constructor(opts = {}) {
      this._defaults = (opts && opts.defaults) ? { ...opts.defaults } : {};
      this._labels = new Map();
      this._entries = [];
      this._callbacks = [];
      this._compiledTracks = null;
      this._baseCache = new WeakMap();
      this._primitiveBase = new Map();
      this._duration = 0;
      this._time = 0;
      this._lastStart = 0;
      this._lastEnd = 0;
      this._seq = 0;
      this._onUpdate = typeof opts.onUpdate === "function" ? opts.onUpdate : null;
    }

    _getBase(target, prop, hintVal) {
      if (typeof target === "object" && target !== null) {
        let map = this._baseCache.get(target);
        if (!map) {
          map = new Map();
          this._baseCache.set(target, map);
        }
        if (!map.has(prop)) {
          map.set(prop, readBaseProp(target, prop, hintVal));
        }
        return map.get(prop);
      }
      const key = `${String(target)}::${prop}`;
      if (!this._primitiveBase.has(key)) {
        this._primitiveBase.set(key, 0);
      }
      return this._primitiveBase.get(key);
    }

    _resolvePosition(pos) {
      if (pos === undefined || pos === null) return this._duration;
      if (typeof pos === "number" && Number.isFinite(pos)) return Math.max(0, pos);
      if (typeof pos !== "string") return this._duration;
      const s = pos.trim();
      if (/^[+-]?\d*\.?\d+$/.test(s)) return Math.max(0, parseFloat(s));
      if (s.startsWith("+=") || s.startsWith("-=")) {
        const sign = s[0] === "-" ? -1 : 1;
        return Math.max(0, this._duration + sign * (parseFloat(s.slice(2)) || 0));
      }
      if (s.startsWith("<") || s.startsWith(">")) {
        const anchor = s[0] === "<" ? this._lastStart : this._lastEnd;
        const rest = s.slice(1).trim();
        if (!rest) return Math.max(0, anchor);
        if (rest.startsWith("+=") || rest.startsWith("-=")) {
          const sign = rest[0] === "-" ? -1 : 1;
          return Math.max(0, anchor + sign * (parseFloat(rest.slice(2)) || 0));
        }
        return Math.max(0, anchor + (parseFloat(rest) || 0));
      }
      const labelMatch = /^([a-zA-Z0-9_-]+)(?:\s*([+-]=)\s*(-?\d*\.?\d+))?$/.exec(s);
      if (labelMatch && this._labels.has(labelMatch[1])) {
        const base = this._labels.get(labelMatch[1]);
        if (!labelMatch[2]) return base;
        const sign = labelMatch[2][0] === "-" ? -1 : 1;
        return Math.max(0, base + sign * (parseFloat(labelMatch[3]) || 0));
      }
      return this._duration;
    }

    _addTween(kind, target, fromVarsRaw, toVarsRaw, position) {
      const mergedTo = { ...this._defaults, ...(toVarsRaw || {}) };
      const mergedFrom = fromVarsRaw ? { ...fromVarsRaw } : null;
      const baseStart = this._resolvePosition(position);
      const delay = Number(mergedTo.delay || (mergedFrom && mergedFrom.delay) || 0) || 0;
      const dur = kind === "set"
        ? 0
        : Math.max(0, Number(mergedTo.duration ?? 0.5));
      const repeat = Math.max(0, Math.floor(Number(mergedTo.repeat || 0)));
      const yoyo = Boolean(mergedTo.yoyo);
      const repeatDelay = Math.max(0, Number(mergedTo.repeatDelay || 0));
      const easeSpec = kind === "set" ? "none" : (mergedTo.ease ?? (mergedFrom && mergedFrom.ease) ?? "power1.out");
      const easeFn = parseEase(easeSpec);
      const staggerSpec = mergedTo.stagger ?? (mergedFrom && mergedFrom.stagger) ?? 0;
      const snapSpec = mergedTo.snap ?? null;

      const targets = resolveTargets(target);
      const toProps = extractAnimProps(mergedTo);
      const fromProps = mergedFrom ? extractAnimProps(mergedFrom) : {};
      const allPropNames = Array.from(new Set([...Object.keys(fromProps), ...Object.keys(toProps)]));

      let batchMaxEnd = baseStart + delay + (1 + repeat) * dur + Math.max(0, repeat) * repeatDelay;

      if (targets.length > 0 && allPropNames.length > 0) {
        for (let i = 0; i < targets.length; i += 1) {
          const tgt = targets[i];
          const stag = computeStaggerOffset(i, targets.length, staggerSpec);
          const segStart = Math.max(0, baseStart + delay + stag);
          const totalSpan = (1 + repeat) * dur + Math.max(0, repeat) * repeatDelay;
          const segEnd = segStart + totalSpan;
          if (segEnd > batchMaxEnd) batchMaxEnd = segEnd;

          for (const prop of allPropNames) {
            const hint = prop in toProps ? toProps[prop] : fromProps[prop];
            this._getBase(tgt, prop, hint);
            this._entries.push({
              seq: this._seq++,
              kind,
              target: tgt,
              prop,
              fromSpec: fromProps[prop],
              toSpec: toProps[prop],
              startTime: segStart,
              endTime: segEnd,
              duration: dur,
              repeat,
              yoyo,
              repeatDelay,
              easeFn,
              snapSpec,
              immediateRender: mergedTo.immediateRender !== undefined
                ? Boolean(mergedTo.immediateRender)
                : (mergedFrom && mergedFrom.immediateRender !== undefined
                  ? Boolean(mergedFrom.immediateRender)
                  : (kind === "from" || kind === "fromTo"))
            });
          }
        }
      }

      if (typeof mergedTo.onUpdate === "function") {
        this._callbacks.push({
          startTime: baseStart + delay,
          endTime: batchMaxEnd,
          onUpdate: mergedTo.onUpdate
        });
      }

      this._lastStart = baseStart + delay;
      this._lastEnd = batchMaxEnd;
      if (batchMaxEnd > this._duration) {
        this._duration = batchMaxEnd;
      }
      this._compiledTracks = null;
      return this;
    }

    to(target, vars, position) {
      return this._addTween("to", target, null, vars, position);
    }

    from(target, vars, position) {
      return this._addTween("from", target, vars, {
        duration: vars && vars.duration,
        delay: vars && vars.delay,
        ease: vars && vars.ease,
        stagger: vars && vars.stagger,
        repeat: vars && vars.repeat,
        yoyo: vars && vars.yoyo,
        repeatDelay: vars && vars.repeatDelay,
        immediateRender: vars && vars.immediateRender,
        snap: vars && vars.snap,
        onUpdate: vars && vars.onUpdate
      }, position);
    }

    fromTo(target, fromVars, toVars, position) {
      return this._addTween("fromTo", target, fromVars, toVars, position);
    }

    set(target, vars, position) {
      return this._addTween("set", target, null, { ...(vars || {}), duration: 0 }, position);
    }

    addLabel(label, position) {
      this._labels.set(String(label), this._resolvePosition(position));
      return this;
    }

    call(fn, params = [], position) {
      const at = this._resolvePosition(position);
      if (typeof fn === "function") {
        this._callbacks.push({ startTime: at, endTime: at, onCall: () => fn(...params) });
      }
      if (at > this._duration) this._duration = at;
      return this;
    }

    add(child, position) {
      if (typeof child === "string") return this.addLabel(child, position);
      if (typeof child === "function") return this.call(child, [], position);
      return this;
    }

    _compile() {
      if (this._compiledTracks) return this._compiledTracks;
      const byTarget = new Map();
      const targetList = [];

      for (const entry of this._entries) {
        let propMap = byTarget.get(entry.target);
        if (!propMap) {
          propMap = new Map();
          byTarget.set(entry.target, propMap);
          targetList.push(entry.target);
        }
        let list = propMap.get(entry.prop);
        if (!list) {
          list = [];
          propMap.set(entry.prop, list);
        }
        list.push(entry);
      }

      const tracks = [];
      for (const target of targetList) {
        const propMap = byTarget.get(target);
        for (const [prop, rawList] of propMap.entries()) {
          rawList.sort((a, b) => (a.startTime - b.startTime) || (a.seq - b.seq));
          const baseVal = this._getBase(target, prop, rawList[0].toSpec ?? rawList[0].fromSpec);
          let running = baseVal;
          const segments = [];

          for (const item of rawList) {
            let fromVal = running;
            let toVal = running;
            if (item.kind === "set" || item.kind === "to") {
              fromVal = running;
              toVal = resolveRelativeValue(running, item.toSpec);
            } else if (item.kind === "from") {
              fromVal = resolveRelativeValue(running, item.fromSpec);
              toVal = running;
            } else if (item.kind === "fromTo") {
              fromVal = resolveRelativeValue(running, item.fromSpec);
              toVal = resolveRelativeValue(fromVal, item.toSpec);
            }
            const totalCycles = 1 + item.repeat;
            const restingEnd = (item.yoyo && (totalCycles - 1) % 2 === 1) ? fromVal : toVal;
            segments.push({
              ...item,
              fromVal,
              toVal,
              restingEnd
            });
            running = restingEnd;
          }

          const preInitial = segments[0] && segments[0].immediateRender
            ? segments[0].fromVal
            : baseVal;
          tracks.push({ target, prop, baseVal, preInitial, segments });
        }
      }

      this._compiledTracks = tracks;
      return tracks;
    }

    seek(time) {
      const t = clamp(0, Math.max(0, this._duration), Number(time) || 0);
      this._time = t;
      const tracks = this._compile();
      const touchedTransforms = new Set();

      for (const track of tracks) {
        const segs = track.segments;
        let val = track.preInitial;
        for (let i = 0; i < segs.length; i += 1) {
          const seg = segs[i];
          if (t < seg.startTime) {
            break;
          }
          if (seg.duration === 0 || t >= seg.endTime) {
            val = seg.restingEnd;
          } else {
            const p = evaluateSegmentProgress(seg, t);
            val = interpolateProp(track.target, track.prop, seg.fromVal, seg.toVal, p, seg.snapSpec);
          }
        }
        writeProp(track.target, track.prop, val, touchedTransforms);
      }

      for (const el of touchedTransforms) {
        applyTransform(el);
      }

      for (const cb of this._callbacks) {
        if (cb.onUpdate && t >= cb.startTime && t <= cb.endTime) {
          cb.onUpdate();
        }
      }
      if (this._onUpdate) this._onUpdate();
      return this;
    }

    duration() { return this._duration; }
    totalDuration() { return this._duration; }
    time(v) {
      if (v === undefined) return this._time;
      return this.seek(v);
    }
    totalTime(v) { return this.time(v); }
    progress(v) {
      if (v === undefined) return this._duration > 0 ? this._time / this._duration : 0;
      return this.seek(clamp(0, 1, Number(v) || 0) * this._duration);
    }
    totalProgress(v) { return this.progress(v); }
    pause() { return this; }
    play() { return this; }
    paused() { return true; }
    kill() { return this; }
  }

  const gsap = {
    version: "3.14.2-cleanroom-stride",
    timeline(opts) {
      return new CleanRoomTimeline(opts);
    },
    set(target, vars) {
      const targets = resolveTargets(target);
      const props = extractAnimProps(vars);
      const touchedTransforms = new Set();
      for (const tgt of targets) {
        for (const [prop, rawVal] of Object.entries(props)) {
          const base = readBaseProp(tgt, prop, rawVal);
          const resolved = resolveRelativeValue(base, rawVal);
          writeProp(tgt, prop, resolved, touchedTransforms);
        }
      }
      for (const el of touchedTransforms) applyTransform(el);
      return gsap;
    },
    to(target, vars) {
      return new CleanRoomTimeline({ paused: true }).to(target, vars, 0);
    },
    from(target, vars) {
      return new CleanRoomTimeline({ paused: true }).from(target, vars, 0);
    },
    fromTo(target, fromVars, toVars) {
      return new CleanRoomTimeline({ paused: true }).fromTo(target, fromVars, toVars, 0);
    },
    registerPlugin() { return gsap; },
    parseEase,
    utils: {
      toArray: resolveTargets,
      clamp(min, max, v) {
        if (v === undefined) return (x) => clamp(min, max, x);
        return clamp(min, max, v);
      },
      interpolate(a, b, p) {
        if (p === undefined) return (x) => interpolateProp(null, "", a, b, x, null);
        return interpolateProp(null, "", a, b, p, null);
      },
      mapRange(inMin, inMax, outMin, outMax, v) {
        const fn = (x) => outMin + ((x - inMin) / (inMax - inMin || 1)) * (outMax - outMin);
        return v === undefined ? fn : fn(v);
      },
      snap(step, v) {
        const fn = (x) => Math.round(x / step) * step;
        return v === undefined ? fn : fn(v);
      }
    }
  };

  window.gsap = gsap;
  globalThis.gsap = gsap;
}

function installHeadlessNewDoc() {
  window.__HYPERFRAMES_HEADLESS__ = true;
  window.requestAnimationFrame = function () { return 0; };
  window.cancelAnimationFrame = function () {};
}

export function installPageSeekDriver() {
  const comp = document.querySelector("[data-composition-id]");
  if (!comp) {
    throw new Error("Missing HyperFrames root [data-composition-id]");
  }
  const compId = comp.getAttribute("data-composition-id");
  const width = parseInt(comp.getAttribute("data-width") || "0", 10);
  const height = parseInt(comp.getAttribute("data-height") || "0", 10);
  const timeline = window.__timelines && window.__timelines[compId];
  if (!timeline || typeof timeline.seek !== "function") {
    throw new Error(`Missing registered timeline window.__timelines[${JSON.stringify(compId)}]`);
  }

  const rawClips = Array.from(comp.querySelectorAll(".clip")).filter(
    (c) => c.hasAttribute("data-start") && c.hasAttribute("data-duration")
  );
  const byId = new Map();
  for (const c of rawClips) {
    if (c.id) byId.set(c.id, c);
  }

  const resolvedBounds = new Map();
  function resolveClipBounds(clip, stack = new Set()) {
    if (resolvedBounds.has(clip)) return resolvedBounds.get(clip);
    const rawStart = (clip.dataset.start || "0").trim();
    const dur = parseFloat(clip.dataset.duration || "0") || 0;
    let start = parseFloat(rawStart);
    if (!Number.isFinite(start) || !/^[+-]?\d*\.?\d+$/.test(rawStart)) {
      const refMatch = /^([a-zA-Z0-9_-]+)(?:\s*([+-])\s*(\d*\.?\d+))?$/.exec(rawStart);
      if (refMatch && byId.has(refMatch[1]) && !stack.has(refMatch[1])) {
        stack.add(refMatch[1]);
        const refBounds = resolveClipBounds(byId.get(refMatch[1]), stack);
        const offset = refMatch[2]
          ? (refMatch[2] === "-" ? -1 : 1) * parseFloat(refMatch[3])
          : 0;
        start = refBounds.end + offset;
      } else {
        start = 0;
      }
    }
    const bounds = { start, duration: dur, end: start + dur };
    resolvedBounds.set(clip, bounds);
    return bounds;
  }

  const clipEntries = rawClips.map((clip) => ({
    clip,
    ...resolveClipBounds(clip)
  }));

  window.__strideSeekToTime = function (t) {
    for (let i = 0; i < clipEntries.length; i += 1) {
      const item = clipEntries[i];
      item.clip.style.visibility = (t >= item.start && t < item.end) ? "visible" : "hidden";
    }
    timeline.seek(t);
    if (typeof document.getAnimations === "function") {
      const anims = document.getAnimations({ subtree: true });
      for (let i = 0; i < anims.length; i += 1) {
        try {
          anims[i].pause();
          anims[i].currentTime = t * 1000;
        } catch (_err) {
          /* ignore non-seekable animation */
        }
      }
    }
    void comp.offsetHeight;
    return true;
  };

  window.__strideSeekToTime(0);
  return {
    compId,
    width,
    height,
    duration: typeof timeline.duration === "function" ? timeline.duration() : 30,
    clipCount: clipEntries.length
  };
}

const CLEAN_ROOM_GSAP_ENGINE_SOURCE = `(${installCleanRoomGsap.toString()})();`;
const HEADLESS_NEW_DOC_SCRIPT = `(${installHeadlessNewDoc.toString()})();`;
const PAGE_DRIVER_BOOTSTRAP_SCRIPT = `(${installPageSeekDriver.toString()})();`;

export class CliUsageError extends Error {
  constructor(message) {
    super(message);
    this.name = "CliUsageError";
  }
}

const USAGE_TEXT =
  "Usage: node video/render_hyperframes.mjs [--html <path>] [--soundtrack-script <path>] [--mp4 <path>] [--poster <path>] [--wav <path>] [--fps <num>] [--duration <sec>] [--poster-time <sec>] [--workers <int>] [--crf <0..51>]";

function validateNumericRenderOptions(opts, ErrorCtor = Error) {
  if (!Number.isInteger(opts.width) || opts.width <= 0 || opts.width > 8192) {
    throw new ErrorCtor(`Invalid width: expected positive integer <= 8192, got ${opts.width}`);
  }
  if (!Number.isInteger(opts.height) || opts.height <= 0 || opts.height > 8192) {
    throw new ErrorCtor(`Invalid height: expected positive integer <= 8192, got ${opts.height}`);
  }
  if (!Number.isFinite(opts.duration) || opts.duration <= 0 || opts.duration > 600) {
    throw new ErrorCtor(`Invalid --duration: expected 0 < duration <= 600, got ${opts.duration}`);
  }
  if (!Number.isFinite(opts.fps) || opts.fps <= 0 || opts.fps > 120) {
    throw new ErrorCtor(`Invalid --fps: expected 0 < fps <= 120, got ${opts.fps}`);
  }
  if (
    !Number.isFinite(opts.posterTime) ||
    opts.posterTime < 0 ||
    opts.posterTime > opts.duration
  ) {
    throw new ErrorCtor(
      `Invalid --poster-time: expected 0 <= posterTime <= duration (${opts.duration}), got ${opts.posterTime}`
    );
  }
  if (!Number.isInteger(opts.workers) || opts.workers < 1 || opts.workers > 64) {
    throw new ErrorCtor(
      `Invalid --workers: expected integer in [1, 64], got ${opts.workers}`
    );
  }
  if (!Number.isFinite(opts.crf) || opts.crf < 0 || opts.crf > 51) {
    throw new ErrorCtor(`Invalid --crf: expected 0 <= crf <= 51, got ${opts.crf}`);
  }
}

function requirePathArg(flag, next) {
  if (next === undefined || String(next).trim() === "" || String(next).startsWith("-")) {
    throw new CliUsageError(`Option ${flag} requires a non-flag file path value.`);
  }
  return path.resolve(String(next));
}

function requireNumberArg(flag, next, integerOnly = false) {
  if (
    next === undefined ||
    String(next).trim() === "" ||
    /^--/.test(String(next)) ||
    /^-[a-zA-Z]/.test(String(next))
  ) {
    throw new CliUsageError(`Option ${flag} requires a numeric value.`);
  }
  const num = Number(next);
  if (!Number.isFinite(num) || (integerOnly && !Number.isInteger(num))) {
    throw new CliUsageError(
      `Option ${flag} expected a ${integerOnly ? "valid integer" : "finite number"}, got ${JSON.stringify(next)}.`
    );
  }
  return num;
}

export function parseArgs(argv = []) {
  if (!Array.isArray(argv)) {
    throw new CliUsageError("CLI argv must be an array.");
  }
  const opts = {
    help: false,
    html: path.join(VIDEO_DIR, "stride_explainer_30s.html"),
    soundtrackScript: path.join(VIDEO_DIR, "synthesize_soundtrack.py"),
    mp4: path.join(STRIDE_ROOT, "static", "media", "stride-overview-30s.mp4"),
    poster: path.join(STRIDE_ROOT, "static", "media", "stride-overview-poster.png"),
    wav: null,
    width: DEFAULT_WIDTH,
    height: DEFAULT_HEIGHT,
    fps: DEFAULT_FPS,
    duration: DEFAULT_DURATION_SEC,
    posterTime: DEFAULT_POSTER_TIME_SEC,
    workers: DEFAULT_WORKERS,
    crf: DEFAULT_CRF,
  };
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    const next = argv[i + 1];
    if (arg === "-h" || arg === "--help") {
      opts.help = true;
      return opts;
    }
    if (arg === "--html") {
      opts.html = requirePathArg(arg, next);
      i += 1;
    } else if (arg === "--soundtrack-script") {
      opts.soundtrackScript = requirePathArg(arg, next);
      i += 1;
    } else if (arg === "--mp4") {
      opts.mp4 = requirePathArg(arg, next);
      i += 1;
    } else if (arg === "--poster") {
      opts.poster = requirePathArg(arg, next);
      i += 1;
    } else if (arg === "--wav") {
      opts.wav = requirePathArg(arg, next);
      i += 1;
    } else if (arg === "--fps") {
      opts.fps = requireNumberArg(arg, next, false);
      i += 1;
    } else if (arg === "--duration") {
      opts.duration = requireNumberArg(arg, next, false);
      i += 1;
    } else if (arg === "--poster-time") {
      opts.posterTime = requireNumberArg(arg, next, false);
      i += 1;
    } else if (arg === "--workers") {
      opts.workers = requireNumberArg(arg, next, true);
      i += 1;
    } else if (arg === "--crf") {
      opts.crf = requireNumberArg(arg, next, false);
      i += 1;
    } else {
      throw new CliUsageError(`Unknown CLI option: ${arg}`);
    }
  }
  validateNumericRenderOptions(opts, CliUsageError);
  return opts;
}

async function isExecutableFile(filePath) {
  if (!filePath) return false;
  try {
    const st = await fs.stat(filePath);
    return st.isFile();
  } catch {
    return false;
  }
}

function numericRevision(dirName) {
  const m = /-(\d+)$/.exec(dirName);
  return m ? parseInt(m[1], 10) : 0;
}

async function discoverChromiumBinary() {
  const explicitBin = process.env.CHROMIUM_BIN;
  if (explicitBin !== undefined && String(explicitBin).trim() !== "") {
    if (await isExecutableFile(explicitBin)) {
      return explicitBin;
    }
    throw new Error(
      `Explicit CHROMIUM_BIN does not exist or is not a file: ${explicitBin}`
    );
  }

  const homeCandidates = new Set([os.homedir()]);
  try {
    const pwHome = os.userInfo().homedir;
    if (pwHome) homeCandidates.add(pwHome);
  } catch {
    /* ignore missing passwd entry */
  }

  const cacheRoots = [];
  if (process.env.PLAYWRIGHT_BROWSERS_PATH) {
    cacheRoots.push(process.env.PLAYWRIGHT_BROWSERS_PATH);
  }
  for (const h of homeCandidates) {
    if (h) cacheRoots.push(path.join(h, ".cache", "ms-playwright"));
  }

  const shellSubpaths = [
    ["chrome-headless-shell-linux64", "chrome-headless-shell"],
    ["chrome-headless-shell-mac-arm64", "chrome-headless-shell"],
    ["chrome-headless-shell-mac-x64", "chrome-headless-shell"],
  ];
  const fullSubpaths = [
    ["chrome-linux64", "chrome"],
    ["chrome-mac-arm64", "Google Chrome for Testing.app", "Contents", "MacOS", "Google Chrome for Testing"],
  ];

  for (const root of cacheRoots) {
    const entries = await fs.readdir(root).catch(() => []);
    const headlessDirs = entries
      .filter((e) => e.startsWith("chromium_headless_shell-"))
      .sort((a, b) => numericRevision(b) - numericRevision(a));
    for (const dir of headlessDirs) {
      for (const sub of shellSubpaths) {
        const candidate = path.join(root, dir, ...sub);
        if (await isExecutableFile(candidate)) return candidate;
      }
    }
    const fullDirs = entries
      .filter((e) => e.startsWith("chromium-"))
      .sort((a, b) => numericRevision(b) - numericRevision(a));
    for (const dir of fullDirs) {
      for (const sub of fullSubpaths) {
        const candidate = path.join(root, dir, ...sub);
        if (await isExecutableFile(candidate)) return candidate;
      }
    }
  }

  for (const sysBin of ["/usr/bin/chromium", "/usr/bin/chromium-browser", "/usr/bin/google-chrome"]) {
    if (await isExecutableFile(sysBin)) return sysBin;
  }
  throw new Error(
    "Unable to locate chrome-headless-shell in Playwright cache (~/.cache/ms-playwright) or CHROMIUM_BIN."
  );
}

async function discoverToolBinary(preferredPath, fallbackName) {
  if (await isExecutableFile(preferredPath)) return preferredPath;
  return fallbackName;
}

function runProcess(bin, args, options = {}) {
  return new Promise((resolve, reject) => {
    const child = spawn(bin, args, {
      stdio: ["ignore", "pipe", "pipe"],
      ...options,
    });
    let stdout = "";
    let stderr = "";
    child.stdout.on("data", (chunk) => { stdout += chunk.toString("utf8"); });
    child.stderr.on("data", (chunk) => { stderr += chunk.toString("utf8"); });
    child.on("error", reject);
    child.on("close", (code) => {
      if (code === 0) {
        resolve({ stdout, stderr });
      } else {
        reject(new Error(`${bin} exited with code ${code}: ${stderr || stdout}`));
      }
    });
  });
}

function connectCdp(wsUrl) {
  return new Promise((resolve, reject) => {
    const ws = new WebSocket(wsUrl);
    let nextId = 1;
    const pending = new Map();
    const listeners = new Map();

    ws.addEventListener("message", (event) => {
      const msg = JSON.parse(String(event.data));
      if (msg.id) {
        const entry = pending.get(msg.id);
        if (entry) {
          pending.delete(msg.id);
          if (msg.error) {
            entry.reject(new Error(`CDP ${entry.method} failed: ${JSON.stringify(msg.error)}`));
          } else {
            entry.resolve(msg.result);
          }
        }
      } else if (msg.method) {
        const list = listeners.get(msg.method);
        if (list) {
          for (const handler of list) handler(msg.params);
        }
      }
    });

    ws.addEventListener("close", () => {
      for (const entry of pending.values()) {
        entry.reject(new Error(`CDP socket closed while awaiting ${entry.method}`));
      }
      pending.clear();
    });

    ws.addEventListener("error", (err) => {
      reject(new Error(`CDP WebSocket connection error on ${wsUrl}: ${err?.message || "unknown"}`));
    });

    ws.addEventListener("open", () => {
      resolve({
        send(method, params = {}) {
          const id = nextId++;
          return new Promise((res, rej) => {
            pending.set(id, { method, resolve: res, reject: rej });
            ws.send(JSON.stringify({ id, method, params }));
          });
        },
        on(method, fn) {
          if (!listeners.has(method)) listeners.set(method, []);
          listeners.get(method).push(fn);
        },
        close() {
          try { ws.close(); } catch { /* ignore */ }
        },
      });
    });
  });
}

async function launchHeadlessShell(chromiumBin, tmpDir, width, height) {
  const userDataDir = path.join(tmpDir, "chrome-profile");
  const homeDir = path.join(tmpDir, "chrome-home");
  await fs.mkdir(userDataDir, { recursive: true });
  await fs.mkdir(homeDir, { recursive: true });

  const child = spawn(
    chromiumBin,
    [
      "--no-sandbox",
      "--disable-setuid-sandbox",
      "--disable-gpu",
      "--disable-dev-shm-usage",
      "--disable-background-timer-throttling",
      "--disable-backgrounding-occluded-windows",
      "--disable-renderer-backgrounding",
      "--force-color-profile=srgb",
      "--font-render-hinting=none",
      "--hide-scrollbars",
      `--window-size=${width},${height}`,
      "--remote-debugging-port=0",
      `--user-data-dir=${userDataDir}`,
      "about:blank",
    ],
    {
      env: {
        ...process.env,
        HOME: homeDir,
        XDG_CONFIG_HOME: homeDir,
        XDG_CACHE_HOME: homeDir,
        XDG_RUNTIME_DIR: homeDir,
      },
      stdio: ["ignore", "pipe", "pipe"],
    }
  );

  const browserWsUrl = await new Promise((resolve, reject) => {
    let stderrBuf = "";
    const timer = setTimeout(() => {
      reject(new Error(`Timed out starting chrome-headless-shell: ${stderrBuf}`));
    }, 15000);

    child.stderr.on("data", (chunk) => {
      stderrBuf += chunk.toString("utf8");
      const match = /DevTools listening on (ws:\/\/[^\s]+)/.exec(stderrBuf);
      if (match) {
        clearTimeout(timer);
        resolve(match[1]);
      }
    });
    child.on("error", (err) => {
      clearTimeout(timer);
      reject(err);
    });
    child.on("exit", (code) => {
      clearTimeout(timer);
      reject(new Error(`chrome-headless-shell exited early (${code}): ${stderrBuf}`));
    });
  });

  return { child, browserWsUrl };
}

export function verifyRgbaPngBytes(data, expectedWidth, expectedHeight) {
  if (data.length < 33 || !data.subarray(0, 8).equals(PNG_SIGNATURE)) {
    throw new Error("Poster PNG verification failed: invalid 8-byte PNG signature");
  }
  let pos = 8;
  const chunkTypes = [];
  const idatParts = [];
  let width = -1;
  let height = -1;
  let bitDepth = -1;
  let colorType = -1;
  let interlace = -1;

  while (pos < data.length) {
    if (pos + 8 > data.length) {
      throw new Error(`Poster PNG truncated chunk header at ${pos}`);
    }
    const length = data.readUInt32BE(pos);
    const ctype = data.subarray(pos + 4, pos + 8).toString("ascii");
    const endPayload = pos + 8 + length;
    if (endPayload + 4 > data.length) {
      throw new Error(`Poster PNG truncated payload in ${ctype}`);
    }
    const crcInput = data.subarray(pos + 4, endPayload);
    const expectedCrc = data.readUInt32BE(endPayload);
    const actualCrc = zlib.crc32(crcInput) >>> 0;
    if (actualCrc !== expectedCrc) {
      throw new Error(`Poster PNG CRC32 mismatch in chunk ${ctype}`);
    }
    chunkTypes.push(ctype);
    if (ctype === "IHDR") {
      const payload = data.subarray(pos + 8, endPayload);
      width = payload.readUInt32BE(0);
      height = payload.readUInt32BE(4);
      bitDepth = payload.readUInt8(8);
      colorType = payload.readUInt8(9);
      const compression = payload.readUInt8(10);
      const filterMethod = payload.readUInt8(11);
      interlace = payload.readUInt8(12);
      if (compression !== 0 || filterMethod !== 0 || (interlace !== 0 && interlace !== 1)) {
        throw new Error("Poster PNG invalid IHDR compression/filter/interlace");
      }
    } else if (ctype === "IDAT") {
      idatParts.push(data.subarray(pos + 8, endPayload));
    }
    pos = endPayload + 4;
  }

  if (chunkTypes[0] !== "IHDR" || chunkTypes[chunkTypes.length - 1] !== "IEND") {
    throw new Error("Poster PNG missing IHDR start or IEND trailer");
  }
  if (bitDepth !== 8 || colorType !== 6) {
    throw new Error(`Poster PNG must be 8-bit RGBA (color_type=6), got bit_depth=${bitDepth}, color_type=${colorType}`);
  }
  if (width !== expectedWidth || height !== expectedHeight) {
    throw new Error(`Poster PNG dimensions ${width}x${height} != ${expectedWidth}x${expectedHeight}`);
  }
  const decompressed = zlib.inflateSync(Buffer.concat(idatParts));
  if (interlace === 0) {
    const expectedRawBytes = height * (1 + width * 4);
    if (decompressed.length !== expectedRawBytes) {
      throw new Error(`Poster PNG scanline byte count ${decompressed.length} != ${expectedRawBytes}`);
    }
  }
  return { width, height, bitDepth, colorType };
}

export function verifyMp4FastStartBoxes(data) {
  if (data.length < 16 || data.subarray(4, 8).toString("ascii") !== "ftyp") {
    throw new Error("MP4 verification failed: missing ISO-BMFF ftyp header at bytes [4..8]");
  }
  if (data.length > MAX_MP4_BYTES) {
    throw new Error(`MP4 exceeds 5 MB cap (${data.length} bytes)`);
  }
  let offset = 0;
  let moovOffset = -1;
  let mdatOffset = -1;
  while (offset + 8 <= data.length) {
    let boxSize = data.readUInt32BE(offset);
    const boxType = data.subarray(offset + 4, offset + 8).toString("ascii");
    if (boxSize === 1) {
      if (offset + 16 > data.length) break;
      boxSize = Number(data.readBigUInt64BE(offset + 8));
    } else if (boxSize === 0) {
      boxSize = data.length - offset;
    }
    if (boxSize < 8) break;
    if (boxType === "moov" && moovOffset < 0) moovOffset = offset;
    if (boxType === "mdat" && mdatOffset < 0) mdatOffset = offset;
    offset += boxSize;
  }
  if (moovOffset < 0 || mdatOffset < 0 || moovOffset >= mdatOffset) {
    throw new Error(
      `MP4 fast-start verification failed: expected moov before mdat (moov=${moovOffset}, mdat=${mdatOffset})`
    );
  }
  return { moovOffset, mdatOffset, byteLength: data.length };
}

async function verifyMp4WithFfprobe(ffprobeBin, mp4Path, expectedWidth, expectedHeight, expectedDuration) {
  const { stdout } = await runProcess(ffprobeBin, [
    "-v", "error",
    "-print_format", "json",
    "-show_format",
    "-show_streams",
    mp4Path,
  ]);
  const info = JSON.parse(stdout);
  const streams = Array.isArray(info.streams) ? info.streams : [];
  const video = streams.find((s) => s.codec_type === "video");
  const audio = streams.find((s) => s.codec_type === "audio");
  if (!video) throw new Error("ffprobe verification failed: missing video stream");
  if (!audio) throw new Error("ffprobe verification failed: missing audio stream");
  if (video.codec_name !== "h264") {
    throw new Error(`Expected video codec h264, got ${video.codec_name}`);
  }
  if (Number(video.width) !== expectedWidth || Number(video.height) !== expectedHeight) {
    throw new Error(`Expected ${expectedWidth}x${expectedHeight}, got ${video.width}x${video.height}`);
  }
  if (video.pix_fmt !== "yuv420p") {
    throw new Error(`Expected pix_fmt yuv420p, got ${video.pix_fmt}`);
  }
  if (audio.codec_name !== "aac") {
    throw new Error(`Expected audio codec aac, got ${audio.codec_name}`);
  }
  const duration = parseFloat(info.format?.duration || video.duration || "0");
  if (!Number.isFinite(duration) || Math.abs(duration - expectedDuration) > 0.15) {
    throw new Error(`Expected duration ${expectedDuration}s ± 0.15s, got ${duration}s`);
  }
  return { duration, videoCodec: video.codec_name, audioCodec: audio.codec_name, pixFmt: video.pix_fmt };
}

async function createWorkerTab(port, targetId, htmlHref, gsapBase64, width, height) {
  const pageCdp = await connectCdp(`ws://127.0.0.1:${port}/devtools/page/${targetId}`);
  await pageCdp.send("Page.enable");
  await pageCdp.send("Runtime.enable");
  await pageCdp.send("Emulation.setDeviceMetricsOverride", {
    width,
    height,
    deviceScaleFactor: 1,
    mobile: false,
    screenWidth: width,
    screenHeight: height,
  });
  await pageCdp.send("Emulation.setDefaultBackgroundColorOverride", {
    color: { r: 247, g: 246, b: 242, a: 1 },
  });

  pageCdp.on("Fetch.requestPaused", (params) => {
    const reqUrl = params.request?.url || "";
    if (/gsap/i.test(reqUrl)) {
      pageCdp.send("Fetch.fulfillRequest", {
        requestId: params.requestId,
        responseCode: 200,
        responseHeaders: [
          { name: "Content-Type", value: "application/javascript; charset=utf-8" },
          { name: "Cache-Control", value: "no-store" },
        ],
        body: gsapBase64,
      }).catch(() => {});
    } else {
      pageCdp.send("Fetch.failRequest", {
        requestId: params.requestId,
        errorReason: "BlockedByClient",
      }).catch(() => {});
    }
  });

  await pageCdp.send("Fetch.enable", {
    patterns: [{ urlPattern: "https://*" }, { urlPattern: "http://*" }],
  });
  await pageCdp.send("Page.addScriptToEvaluateOnNewDocument", {
    source: HEADLESS_NEW_DOC_SCRIPT,
  });

  const loadFired = new Promise((resolve) => pageCdp.on("Page.loadEventFired", resolve));
  await pageCdp.send("Page.navigate", { url: htmlHref });
  await loadFired;

  await pageCdp.send("Runtime.evaluate", {
    expression: "document.fonts && document.fonts.ready ? document.fonts.ready.then(() => true) : Promise.resolve(true)",
    awaitPromise: true,
    returnByValue: true,
  });

  const bootRes = await pageCdp.send("Runtime.evaluate", {
    expression: PAGE_DRIVER_BOOTSTRAP_SCRIPT,
    returnByValue: true,
  });
  if (bootRes.exceptionDetails) {
    throw new Error(
      `Composition bootstrap failed: ${bootRes.exceptionDetails.exception?.description || bootRes.exceptionDetails.text}`
    );
  }
  const meta = bootRes.result?.value;
  if (!meta || meta.width !== width || meta.height !== height) {
    throw new Error(`Unexpected composition metadata: ${JSON.stringify(meta)}`);
  }
  return { pageCdp, meta };
}

async function validateRenderOptions(opts) {
  validateNumericRenderOptions(opts, Error);
  if (typeof opts.html !== "string" || !opts.html.trim()) {
    throw new Error("HyperFrames composition HTML path must be a non-empty string.");
  }
  const htmlStat = await fs.stat(opts.html).catch(() => null);
  if (!htmlStat || !htmlStat.isFile()) {
    throw new Error(`HyperFrames composition HTML not found at ${opts.html}`);
  }
  if (typeof opts.mp4 !== "string" || !opts.mp4.trim()) {
    throw new Error("Output MP4 path must be a non-empty string.");
  }
  if (typeof opts.poster !== "string" || !opts.poster.trim()) {
    throw new Error("Output poster PNG path must be a non-empty string.");
  }
  if (opts.wav !== null && opts.wav !== undefined) {
    if (typeof opts.wav !== "string" || !opts.wav.trim()) {
      throw new Error("Explicit --wav path must be a non-empty file path.");
    }
    const wavStat = await fs.stat(opts.wav).catch(() => null);
    if (!wavStat || !wavStat.isFile()) {
      throw new Error(`Explicit WAV soundtrack file not found at ${opts.wav}`);
    }
  }
}

export async function renderHyperframes(rawOptions = {}) {
  const opts = { ...parseArgs([]), ...rawOptions };
  await validateRenderOptions(opts);

  const totalFrames = Math.round(opts.duration * opts.fps);
  if (!Number.isInteger(totalFrames) || totalFrames < 1) {
    throw new Error(`Computed totalFrames must be >= 1, got ${totalFrames}`);
  }
  const posterFrame = Math.min(totalFrames - 1, Math.max(0, Math.round(opts.posterTime * opts.fps)));
  const workerCount = Math.min(opts.workers, totalFrames);

  const chromiumBin = await discoverChromiumBinary();
  const ffmpegBin = await discoverToolBinary("/usr/bin/ffmpeg", "ffmpeg");
  const ffprobeBin = await discoverToolBinary("/usr/bin/ffprobe", "ffprobe");
  const strideVenvPy = path.join(STRIDE_ROOT, ".venv", "bin", "python");
  const pythonBin = await discoverToolBinary(strideVenvPy, "python3");

  await fs.mkdir(path.dirname(opts.mp4), { recursive: true });
  await fs.mkdir(path.dirname(opts.poster), { recursive: true });

  const tmpDir = await fs.mkdtemp(path.join(os.tmpdir(), "stride-hyperframes-"));
  const framesDir = path.join(tmpDir, "frames");
  await fs.mkdir(framesDir, { recursive: true });

  let chromeProc = null;
  let browserCdp = null;
  const workerTabs = [];
  const t0 = Date.now();

  try {
    const wavPath = opts.wav || path.join(tmpDir, "soundtrack.wav");
    const soundtrackPromise = opts.wav
      ? Promise.resolve()
      : runProcess(pythonBin, [opts.soundtrackScript, "--output", wavPath]);

    const launched = await launchHeadlessShell(chromiumBin, tmpDir, opts.width, opts.height);
    chromeProc = launched.child;
    const browserPort = new URL(launched.browserWsUrl).port;
    browserCdp = await connectCdp(launched.browserWsUrl);

    const targetIds = [];
    for (let i = 0; i < workerCount; i += 1) {
      const { targetId } = await browserCdp.send("Target.createTarget", { url: "about:blank" });
      targetIds.push(targetId);
    }

    const htmlHref = pathToFileURL(path.resolve(opts.html)).href;
    const gsapBase64 = Buffer.from(CLEAN_ROOM_GSAP_ENGINE_SOURCE, "utf8").toString("base64");

    const createdTabs = await Promise.all(
      targetIds.map((tid) => createWorkerTab(browserPort, tid, htmlHref, gsapBase64, opts.width, opts.height))
    );
    workerTabs.push(...createdTabs);

    const rawPosterPath = path.join(tmpDir, "raw_poster.png");
    const chunkSize = Math.ceil(totalFrames / workerCount);

    await Promise.all(
      workerTabs.map(async (tab, workerIdx) => {
        const startFrame = workerIdx * chunkSize;
        const endFrame = Math.min(totalFrames, startFrame + chunkSize);
        const clip = { x: 0, y: 0, width: opts.width, height: opts.height, scale: 1 };
        const pendingWrites = [];

        for (let frame = startFrame; frame < endFrame; frame += 1) {
          const timeSec = frame / opts.fps;
          const seekRes = await tab.pageCdp.send("Runtime.evaluate", {
            expression: `window.__strideSeekToTime(${timeSec})`,
            returnByValue: true,
          });
          if (seekRes.exceptionDetails) {
            throw new Error(
              `Frame ${frame} seek failed: ${seekRes.exceptionDetails.exception?.description || seekRes.exceptionDetails.text}`
            );
          }

          const shot = await tab.pageCdp.send("Page.captureScreenshot", {
            format: "jpeg",
            quality: 95,
            clip,
            optimizeForSpeed: true,
          });
          const framePath = path.join(framesDir, `frame_${String(frame).padStart(4, "0")}.jpg`);
          pendingWrites.push(fs.writeFile(framePath, Buffer.from(shot.data, "base64")));
          if (pendingWrites.length >= 16) {
            await Promise.all(pendingWrites.splice(0, pendingWrites.length));
          }

          if (frame === posterFrame) {
            const posterShot = await tab.pageCdp.send("Page.captureScreenshot", {
              format: "png",
              clip,
            });
            await fs.writeFile(rawPosterPath, Buffer.from(posterShot.data, "base64"));
          }
        }
        if (pendingWrites.length > 0) {
          await Promise.all(pendingWrites);
        }
      })
    );

    await soundtrackPromise;

    await runProcess(ffmpegBin, [
      "-y",
      "-loglevel", "error",
      "-i", rawPosterPath,
      "-frames:v", "1",
      "-pix_fmt", "rgba",
      opts.poster,
    ]);

    const posterBytes = await fs.readFile(opts.poster);
    verifyRgbaPngBytes(posterBytes, opts.width, opts.height);

    await runProcess(ffmpegBin, [
      "-y",
      "-loglevel", "error",
      "-framerate", String(opts.fps),
      "-i", path.join(framesDir, "frame_%04d.jpg"),
      "-i", wavPath,
      "-map", "0:v:0",
      "-map", "1:a:0",
      "-vf", "scale=in_range=pc:out_range=tv,format=yuv420p",
      "-c:v", "libx264",
      "-preset", "medium",
      "-profile:v", "high",
      "-level", "4.1",
      "-crf", String(opts.crf),
      "-pix_fmt", "yuv420p",
      "-color_range", "tv",
      "-r", String(opts.fps),
      "-c:a", "aac",
      "-b:a", "128k",
      "-ar", "44100",
      "-ac", "2",
      "-shortest",
      "-movflags", "+faststart",
      opts.mp4,
    ]);

    const mp4Bytes = await fs.readFile(opts.mp4);
    const boxSummary = verifyMp4FastStartBoxes(mp4Bytes);
    const probeSummary = await verifyMp4WithFfprobe(
      ffprobeBin,
      opts.mp4,
      opts.width,
      opts.height,
      opts.duration
    );

    const elapsedSec = ((Date.now() - t0) / 1000).toFixed(2);
    return {
      framesRendered: totalFrames,
      elapsedSec: Number(elapsedSec),
      mp4Path: opts.mp4,
      mp4Bytes: boxSummary.byteLength,
      moovOffset: boxSummary.moovOffset,
      mdatOffset: boxSummary.mdatOffset,
      posterPath: opts.poster,
      posterBytes: posterBytes.length,
      ...probeSummary,
    };
  } finally {
    for (const tab of workerTabs) {
      tab.pageCdp.close();
    }
    if (browserCdp) browserCdp.close();
    if (chromeProc && chromeProc.exitCode === null) {
      chromeProc.kill("SIGKILL");
      await new Promise((res) => chromeProc.once("close", res));
    }
    await fs.rm(tmpDir, { recursive: true, force: true }).catch(() => {});
  }
}

const isDirectMain = process.argv[1] && path.resolve(process.argv[1]) === SCRIPT_PATH;
if (isDirectMain) {
  try {
    const cliOpts = parseArgs(process.argv.slice(2));
    if (cliOpts.help) {
      process.stdout.write(`${USAGE_TEXT}\n`);
      process.exit(0);
    }
    renderHyperframes(cliOpts)
      .then((summary) => {
        process.stdout.write(`${JSON.stringify(summary, null, 2)}\n`);
      })
      .catch((err) => {
        process.stderr.write(`render_hyperframes failed: ${err?.stack || err}\n`);
        process.exitCode = err instanceof CliUsageError ? 2 : 1;
      });
  } catch (err) {
    process.stderr.write(`${err?.message || err}\n${USAGE_TEXT}\n`);
    process.exit(err instanceof CliUsageError ? 2 : 1);
  }
}
