/* Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/) | SPDX-License-Identifier: Apache-2.0 */
/* Safe DOM & SVG Construction Helpers (Zero unsafe HTML sinks, zero inline style attributes) */

export const SVG_NS = "http://www.w3.org/2000/svg";
export const HEX_COLOR_RE = /^#[0-9a-fA-F]{6}$/;

const URL_ATTRS = new Set([
  "href",
  "src",
  "srcset",
  "imagesrcset",
  "action",
  "formaction",
  "xlink:href",
  "data",
  "ping",
  "poster",
  "background",
]);
const SAFE_RASTER_DATA_IMAGE_RE =
  /^data:image\/(?:png|jpeg|gif|webp);base64,[a-z0-9+/=]+$/i;
const ALLOWED_URL_SCHEMES = new Set(["https:", "http:", "mailto:", "blob:"]);

const BOOL_PROPS = new Set([
  "disabled",
  "checked",
  "hidden",
  "required",
  "selected",
  "readOnly",
  "multiple",
  "autofocus",
]);

function isSafeSingleUrlToken(attrLower, token) {
  if (/[\u0000-\u001f\u007f]/.test(token)) {
    return false;
  }
  if (token === "") {
    return true;
  }
  if (
    token.startsWith("#") ||
    token.startsWith("?") ||
    token.startsWith("./") ||
    token.startsWith("../") ||
    token === "." ||
    token === ".."
  ) {
    return true;
  }
  if (token.startsWith("/")) {
    return !token.startsWith("//") && !token.startsWith("/\\");
  }
  if (!token.includes(":") && !token.startsWith("\\")) {
    return true;
  }
  if (attrLower === "src" && SAFE_RASTER_DATA_IMAGE_RE.test(token)) {
    return true;
  }
  let parsed;
  try {
    parsed = new URL(token);
  } catch (_err) {
    return false;
  }
  const proto = parsed.protocol.toLowerCase();
  if (!ALLOWED_URL_SCHEMES.has(proto)) {
    return false;
  }
  if ((proto === "https:" || proto === "http:") && !/^https?:\/\//i.test(token)) {
    return false;
  }
  return true;
}

function isSafeUrlAttrValue(attrLower, rawStr) {
  if (typeof rawStr !== "string") {
    return false;
  }
  if (/[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f]/.test(rawStr)) {
    return false;
  }
  const trimmed = rawStr.trim();
  if (trimmed === "") {
    return true;
  }
  if (attrLower === "ping") {
    return trimmed.split(/\s+/).every((tok) => isSafeSingleUrlToken("ping", tok));
  }
  if (attrLower === "srcset" || attrLower === "imagesrcset") {
    const candidates = [];
    const n = rawStr.length;
    let i = 0;
    const ws = " \t\n\r\f";
    while (i < n) {
      while (i < n && (ws.includes(rawStr[i]) || rawStr[i] === ",")) i += 1;
      if (i >= n) break;
      const start = i;
      while (i < n && !ws.includes(rawStr[i])) i += 1;
      let urlTok = rawStr.slice(start, i);
      const trailingComma = urlTok.endsWith(",");
      urlTok = urlTok.replace(/,+$/, "");
      if (urlTok) {
        if (!urlTok.toLowerCase().startsWith("data:") && urlTok.includes(",")) {
          for (const part of urlTok.split(",")) {
            if (part) candidates.push(part);
          }
        } else {
          candidates.push(urlTok);
        }
      }
      if (!trailingComma) {
        let inParens = false;
        while (i < n) {
          const ch = rawStr[i];
          if (inParens) {
            if (ch === ")") inParens = false;
          } else if (ch === "(") {
            inParens = true;
          } else if (ch === ",") {
            i += 1;
            break;
          }
          i += 1;
        }
      }
    }
    return candidates.every((tok) => isSafeSingleUrlToken("src", tok));
  }
  return isSafeSingleUrlToken(attrLower, trimmed);
}

export function sanitizeHexColor(hex, fallback = "#2F66D0") {
  if (typeof hex === "string" && HEX_COLOR_RE.test(hex.trim())) {
    return hex.trim();
  }
  return HEX_COLOR_RE.test(fallback) ? fallback : "#2F66D0";
}

export function setSafeAttr(node, key, val) {
  if (!node || typeof key !== "string" || key.length === 0) {
    throw new Error("setSafeAttr requires an element node and non-empty attribute name.");
  }
  const lower = key.toLowerCase().trim();
  if (lower === "style") {
    throw new Error("Inline style attributes are prohibited by Stride CSP.");
  }
  if (lower === "srcdoc") {
    throw new Error('Inline "srcdoc" attributes are prohibited by Stride CSP.');
  }
  if (lower.startsWith("on")) {
    throw new Error(`Inline event attribute "${key}" is prohibited by Stride CSP.`);
  }
  if (val === null || val === undefined || val === false) {
    if (typeof node.removeAttribute === "function") {
      node.removeAttribute(key);
    }
    return;
  }
  const strVal = val === true ? "" : String(val);
  if (URL_ATTRS.has(lower) && !isSafeUrlAttrValue(lower, strVal)) {
    throw new Error(`Unsafe URL scheme rejected for attribute "${key}".`);
  }
  node.setAttribute(key, strVal);
}

function appendChildren(parent, children, doc) {
  if (children === null || children === undefined) {
    return;
  }
  const list = Array.isArray(children) ? children : [children];
  for (const child of list) {
    if (child === null || child === undefined || child === false) {
      continue;
    }
    if (Array.isArray(child)) {
      appendChildren(parent, child, doc);
    } else if (typeof child === "string" || typeof child === "number") {
      parent.appendChild(doc.createTextNode(String(child)));
    } else {
      parent.appendChild(child);
    }
  }
}

export function el(tag, opts = {}, children = [], doc = globalThis.document) {
  if (!doc || typeof doc.createElement !== "function") {
    throw new Error("A valid Document instance is required by el().");
  }
  const node = doc.createElement(tag);
  const options = opts && typeof opts === "object" ? opts : {};

  if (options.className || options.class) {
    setSafeAttr(node, "class", options.className || options.class);
  }
  if (options.id) {
    setSafeAttr(node, "id", options.id);
  }
  if (options.text !== undefined && options.text !== null) {
    node.textContent = String(options.text);
  }
  if (options.ariaLabel) {
    setSafeAttr(node, "aria-label", options.ariaLabel);
  }
  if (options.role) {
    setSafeAttr(node, "role", options.role);
  }
  if (options.title) {
    setSafeAttr(node, "title", options.title);
  }
  if (options.type) {
    setSafeAttr(node, "type", options.type);
  }
  if (options.name) {
    setSafeAttr(node, "name", options.name);
  }
  if (options.placeholder !== undefined) {
    setSafeAttr(node, "placeholder", options.placeholder);
  }
  if (options.href !== undefined) {
    setSafeAttr(node, "href", options.href);
  }
  if (options.src !== undefined) {
    setSafeAttr(node, "src", options.src);
  }
  if (options.action !== undefined) {
    setSafeAttr(node, "action", options.action);
  }
  if (options.for) {
    setSafeAttr(node, "for", options.for);
  }
  if (options.tabIndex !== undefined) {
    setSafeAttr(node, "tabindex", options.tabIndex);
  }
  for (const numAttr of ["min", "max", "step", "rows", "cols", "maxlength"]) {
    if (options[numAttr] !== undefined) {
      setSafeAttr(node, numAttr, options[numAttr]);
    }
  }
  if (options.download !== undefined) {
    setSafeAttr(node, "download", options.download);
  }
  if (options.target) {
    setSafeAttr(node, "target", options.target);
  }
  if (options.rel) {
    setSafeAttr(node, "rel", options.rel);
  }
  for (const prop of BOOL_PROPS) {
    if (options[prop] !== undefined) {
      const boolVal = Boolean(options[prop]);
      node[prop] = boolVal;
      const attrName = prop === "readOnly" ? "readonly" : prop.toLowerCase();
      if (boolVal) {
        setSafeAttr(node, attrName, "");
      } else if (typeof node.removeAttribute === "function") {
        node.removeAttribute(attrName);
      }
    }
  }
  if (options.dataset && typeof options.dataset === "object") {
    for (const [dKey, dVal] of Object.entries(options.dataset)) {
      if (dVal !== undefined && dVal !== null) {
        const kebab = dKey.replace(/[A-Z]/g, (m) => `-${m.toLowerCase()}`);
        setSafeAttr(node, `data-${kebab}`, dVal);
      }
    }
  }
  if (options.attrs && typeof options.attrs === "object") {
    for (const [aKey, aVal] of Object.entries(options.attrs)) {
      setSafeAttr(node, aKey, aVal);
    }
  }
  if (options.on && typeof options.on === "object") {
    for (const [evtName, handler] of Object.entries(options.on)) {
      if (typeof handler === "function") {
        node.addEventListener(evtName, handler);
      }
    }
  }

  appendChildren(node, children, doc);

  if (options.value !== undefined && options.value !== null) {
    const strVal = String(options.value);
    node.value = strVal;
    if (tag.toLowerCase() !== "select" && tag.toLowerCase() !== "textarea") {
      setSafeAttr(node, "value", strVal);
    }
  }

  return node;
}

export function svgEl(tag, attrs = {}, children = [], doc = globalThis.document) {
  if (!doc || typeof doc.createElementNS !== "function") {
    throw new Error("A valid Document instance is required by svgEl().");
  }
  const node = doc.createElementNS(SVG_NS, tag);
  const attributes = attrs && typeof attrs === "object" ? attrs : {};
  for (const [key, val] of Object.entries(attributes)) {
    if (key === "text") {
      if (val !== undefined && val !== null) {
        node.textContent = String(val);
      }
    } else if (key === "className") {
      setSafeAttr(node, "class", val);
    } else if (val !== undefined && val !== null) {
      setSafeAttr(node, key, val);
    }
  }
  appendChildren(node, children, doc);
  return node;
}

export function clearChildren(node) {
  if (!node) {
    return;
  }
  if (typeof node.replaceChildren === "function") {
    node.replaceChildren();
    return;
  }
  while (node.firstChild) {
    node.removeChild(node.firstChild);
  }
}

export function renderCategoryDot(color, size = 11, doc = globalThis.document) {
  const safeColor = sanitizeHexColor(color, "#2F66D0");
  const r = Math.max(2, Math.round((size / 2) * 10) / 10 - 0.5);
  const half = size / 2;
  return svgEl(
    "svg",
    {
      width: size,
      height: size,
      viewBox: `0 0 ${size} ${size}`,
      "aria-hidden": "true",
      class: "cat-dot-svg",
    },
    [svgEl("circle", { cx: half, cy: half, r, fill: safeColor }, [], doc)],
    doc
  );
}

export function renderProgressBar(
  {
    value = 0,
    max = 100,
    color = "#6C9E78",
    width = 320,
    height = 8,
    className = "progress-svg",
    fillClass = "",
    id = "",
    label = "",
  } = {},
  doc = globalThis.document
) {
  const safeMax = Number.isFinite(max) && max > 0 ? max : 100;
  const safeVal = Number.isFinite(value) ? Math.max(0, value) : 0;
  const ratio = Math.min(1, safeVal / safeMax);
  const fillWidth = Math.round(width * ratio * 100) / 100;
  const rx = Math.round((height / 2) * 10) / 10;

  const rectAttrs = {
    x: 0,
    y: 0,
    width: fillWidth,
    height,
    rx,
  };
  if (id) {
    rectAttrs.id = id;
  }
  if (fillClass) {
    rectAttrs.class = fillClass;
  } else {
    rectAttrs.fill = sanitizeHexColor(color, "#6C9E78");
  }

  const svgAttrs = {
    class: className,
    viewBox: `0 0 ${width} ${height}`,
  };
  if (label) {
    svgAttrs.role = "img";
    svgAttrs["aria-label"] = label;
  } else {
    svgAttrs["aria-hidden"] = "true";
  }

  return svgEl(
    "svg",
    svgAttrs,
    [
      svgEl(
        "rect",
        { x: 0, y: 0, width, height, rx, class: "progress-svg__track" },
        [],
        doc
      ),
      svgEl("rect", rectAttrs, [], doc),
    ],
    doc
  );
}

export function renderNavIcon(kind, doc = globalThis.document) {
  const baseAttrs = {
    viewBox: "0 0 24 24",
    class: "nav-tab__icon",
    "aria-hidden": "true",
  };
  if (kind === "today") {
    return svgEl(
      "svg",
      baseAttrs,
      [
        svgEl("rect", { x: 3, y: 4, width: 18, height: 17, rx: 3 }, [], doc),
        svgEl("line", { x1: 8, y1: 2, x2: 8, y2: 6 }, [], doc),
        svgEl("line", { x1: 16, y1: 2, x2: 16, y2: 6 }, [], doc),
        svgEl("line", { x1: 3, y1: 9, x2: 21, y2: 9 }, [], doc),
      ],
      doc
    );
  }
  if (kind === "checkins" || kind === "plan") {
    return svgEl(
      "svg",
      baseAttrs,
      [
        svgEl("rect", { x: 5, y: 4, width: 14, height: 17, rx: 2 }, [], doc),
        svgEl("path", { d: "M9 4.5h6v2H9z" }, [], doc),
        svgEl("path", { d: "M9 12.5l2 2 4-4" }, [], doc),
        svgEl("line", { x1: 8.5, y1: 17, x2: 15.5, y2: 17 }, [], doc),
      ],
      doc
    );
  }
  if (kind === "goals") {
    return svgEl(
      "svg",
      baseAttrs,
      [
        svgEl("circle", { cx: 12, cy: 12, r: 9 }, [], doc),
        svgEl("circle", { cx: 12, cy: 12, r: 5 }, [], doc),
        svgEl("circle", { cx: 12, cy: 12, r: 1.5 }, [], doc),
      ],
      doc
    );
  }
  if (kind === "family") {
    return svgEl(
      "svg",
      baseAttrs,
      [
        svgEl("circle", { cx: 9, cy: 8.5, r: 3 }, [], doc),
        svgEl("path", { d: "M3.5 19c0-3 2.5-5 5.5-5s5.5 2 5.5 5" }, [], doc),
        svgEl("circle", { cx: 16.5, cy: 9.5, r: 2.3 }, [], doc),
        svgEl("path", { d: "M15.5 14.5c2.4.3 4.5 1.9 4.5 4.5" }, [], doc),
      ],
      doc
    );
  }
  return svgEl(
    "svg",
    baseAttrs,
    [
      svgEl("circle", { cx: 12, cy: 12, r: 9 }, [], doc),
      svgEl("circle", { cx: 12, cy: 9.5, r: 3 }, [], doc),
      svgEl("path", { d: "M6.8 18.4c1.2-2.2 3.1-3.4 5.2-3.4s4 1.2 5.2 3.4" }, [], doc),
    ],
    doc
  );
}

/* Lightweight W3C-compatible Memory Document for zero-dependency Node v22 tests */
export function createMemoryDocument() {
  class MemTextNode {
    constructor(text) {
      this.nodeType = 3;
      this.data = String(text);
      this.parentNode = null;
    }
    get textContent() {
      return this.data;
    }
    set textContent(v) {
      this.data = String(v);
    }
  }

  class MemClassList {
    constructor(owner) {
      this._owner = owner;
    }
    _tokens() {
      const raw = this._owner.getAttribute("class") || "";
      return raw.split(/\s+/).filter(Boolean);
    }
    _write(tokens) {
      if (tokens.length === 0) {
        this._owner.removeAttribute("class");
      } else {
        this._owner.setAttribute("class", tokens.join(" "));
      }
    }
    add(...names) {
      const set = new Set(this._tokens());
      for (const n of names) {
        if (n) set.add(n);
      }
      this._write(Array.from(set));
    }
    remove(...names) {
      const drop = new Set(names);
      this._write(this._tokens().filter((t) => !drop.has(t)));
    }
    contains(name) {
      return this._tokens().includes(name);
    }
    toggle(name, force) {
      const has = this.contains(name);
      const next = force !== undefined ? Boolean(force) : !has;
      if (next) this.add(name);
      else this.remove(name);
      return next;
    }
  }

  class MemElement {
    constructor(tagName, namespaceURI = "http://www.w3.org/1999/xhtml", ownerDoc = null) {
      this.nodeType = 1;
      this.tagName = namespaceURI === SVG_NS ? tagName : String(tagName).toUpperCase();
      this.namespaceURI = namespaceURI;
      this.ownerDocument = ownerDoc;
      this.parentNode = null;
      this.childNodes = [];
      this._attrs = new Map();
      this._listeners = new Map();
      this.classList = new MemClassList(this);
      this.open = false;
      this._value = "";
      this._valueAssigned = false;
      this._selectUnselected = false;
      this.dataset = new Proxy(
        {},
        {
          get: (_t, prop) => {
            if (typeof prop !== "string") return undefined;
            const kebab = prop.replace(/[A-Z]/g, (m) => `-${m.toLowerCase()}`);
            return this._attrs.get(`data-${kebab}`);
          },
          set: (_t, prop, val) => {
            if (typeof prop === "string") {
              const kebab = prop.replace(/[A-Z]/g, (m) => `-${m.toLowerCase()}`);
              this.setAttribute(`data-${kebab}`, String(val));
            }
            return true;
          },
        }
      );
    }
    get children() {
      return this.childNodes.filter((c) => c.nodeType === 1);
    }
    get firstChild() {
      return this.childNodes[0] || null;
    }
    get value() {
      if (this.tagName === "SELECT") {
        const opts = this.querySelectorAll("option");
        if (opts.length === 0) {
          return "";
        }
        let selectedOpt = null;
        for (const opt of opts) {
          if (
            opt.selected === true ||
            (opt.selected !== false && opt.hasAttribute("selected"))
          ) {
            selectedOpt = opt;
          }
        }
        if (selectedOpt) {
          return selectedOpt.value;
        }
        if (this._selectUnselected === true) {
          return "";
        }
        return opts[0].value;
      }
      if (this.tagName === "OPTION") {
        if (this._valueAssigned) {
          return this._value;
        }
        return this.hasAttribute("value")
          ? this.getAttribute("value")
          : this.textContent.trim();
      }
      return this._value;
    }
    set value(v) {
      const str = v === null || v === undefined ? "" : String(v);
      if (this.tagName === "SELECT") {
        const opts = this.querySelectorAll("option");
        if (opts.length > 0) {
          const match = opts.find((o) => o.value === str) || null;
          for (const o of opts) {
            o.selected = o === match;
          }
          this._selectUnselected = match === null;
        }
        return;
      }
      this._value = str;
      this._valueAssigned = true;
    }
    get id() {
      return this._attrs.get("id") || "";
    }
    set id(v) {
      this.setAttribute("id", String(v));
    }
    get className() {
      return this._attrs.get("class") || "";
    }
    set className(v) {
      this.setAttribute("class", String(v));
    }
    get textContent() {
      return this.childNodes.map((c) => c.textContent).join("");
    }
    set textContent(v) {
      this.childNodes = [];
      const s = v === null || v === undefined ? "" : String(v);
      if (s.length > 0) {
        const tn = new MemTextNode(s);
        tn.parentNode = this;
        this.childNodes.push(tn);
      }
    }
    setAttribute(k, v) {
      this._attrs.set(String(k), String(v));
    }
    getAttribute(k) {
      return this._attrs.has(String(k)) ? this._attrs.get(String(k)) : null;
    }
    hasAttribute(k) {
      return this._attrs.has(String(k));
    }
    removeAttribute(k) {
      this._attrs.delete(String(k));
    }
    appendChild(child) {
      if (child.parentNode) {
        child.parentNode.removeChild(child);
      }
      child.parentNode = this;
      this.childNodes.push(child);
      return child;
    }
    removeChild(child) {
      const idx = this.childNodes.indexOf(child);
      if (idx >= 0) {
        this.childNodes.splice(idx, 1);
        child.parentNode = null;
      }
      return child;
    }
    replaceChildren(...nodes) {
      for (const c of this.childNodes) {
        c.parentNode = null;
      }
      this.childNodes = [];
      for (const n of nodes) {
        if (typeof n === "string") {
          this.appendChild(new MemTextNode(n));
        } else if (n) {
          this.appendChild(n);
        }
      }
    }
    remove() {
      if (this.parentNode) {
        this.parentNode.removeChild(this);
      }
    }
    addEventListener(type, fn) {
      if (!this._listeners.has(type)) {
        this._listeners.set(type, []);
      }
      this._listeners.get(type).push(fn);
    }
    removeEventListener(type, fn) {
      const list = this._listeners.get(type);
      if (!list) return;
      const idx = list.indexOf(fn);
      if (idx >= 0) list.splice(idx, 1);
    }
    dispatchEvent(evt) {
      const eventObj = evt && typeof evt === "object" ? evt : { type: String(evt) };
      if (!eventObj.target) eventObj.target = this;
      if (!eventObj.currentTarget) eventObj.currentTarget = this;
      if (!eventObj.preventDefault) eventObj.preventDefault = () => {};
      const list = this._listeners.get(eventObj.type) || [];
      for (const fn of [...list]) {
        fn.call(this, eventObj);
      }
      return true;
    }
    click() {
      this.dispatchEvent({ type: "click" });
    }
    focus() {}
    showModal() {
      this.open = true;
      this.setAttribute("open", "");
    }
    close() {
      this.open = false;
      this.removeAttribute("open");
      this.dispatchEvent({ type: "close" });
    }
    querySelectorAll(selector) {
      const results = [];
      const matchNode = (elNode) => {
        if (selector.startsWith("#")) {
          return elNode.id === selector.slice(1);
        }
        if (selector.startsWith(".")) {
          return elNode.classList.contains(selector.slice(1));
        }
        if (selector.startsWith("[") && selector.endsWith("]")) {
          const inner = selector.slice(1, -1);
          const eqIdx = inner.indexOf("=");
          if (eqIdx < 0) {
            return elNode.hasAttribute(inner);
          }
          const aName = inner.slice(0, eqIdx);
          const aVal = inner.slice(eqIdx + 1).replace(/^["']|["']$/g, "");
          return elNode.getAttribute(aName) === aVal;
        }
        return elNode.tagName.toLowerCase() === selector.toLowerCase();
      };
      const walk = (root) => {
        for (const ch of root.children) {
          if (matchNode(ch)) results.push(ch);
          walk(ch);
        }
      };
      walk(this);
      return results;
    }
    querySelector(selector) {
      return this.querySelectorAll(selector)[0] || null;
    }
  }

  for (const unsafeProp of [["inner", "HTML"].join(""), ["outer", "HTML"].join("")]) {
    Object.defineProperty(MemElement.prototype, unsafeProp, {
      get() {
        throw new Error(`Unsafe sink ${unsafeProp} accessed.`);
      },
      set() {
        throw new Error(`Unsafe sink ${unsafeProp} mutated.`);
      },
    });
  }

  const docListeners = new Map();
  const doc = {
    visibilityState: "visible",
    createElement(tag) {
      return new MemElement(tag, "http://www.w3.org/1999/xhtml", doc);
    },
    createElementNS(ns, tag) {
      return new MemElement(tag, ns, doc);
    },
    createTextNode(text) {
      return new MemTextNode(text);
    },
    getElementById(id) {
      return doc.documentElement.querySelector(`#${id}`);
    },
    querySelector(sel) {
      return doc.documentElement.querySelector(sel);
    },
    querySelectorAll(sel) {
      return doc.documentElement.querySelectorAll(sel);
    },
    addEventListener(type, fn) {
      if (!docListeners.has(type)) docListeners.set(type, []);
      docListeners.get(type).push(fn);
    },
    removeEventListener(type, fn) {
      const list = docListeners.get(type);
      if (!list) return;
      const idx = list.indexOf(fn);
      if (idx >= 0) list.splice(idx, 1);
    },
    dispatchEvent(evt) {
      const eventObj = evt && typeof evt === "object" ? evt : { type: String(evt) };
      const list = docListeners.get(eventObj.type) || [];
      for (const fn of [...list]) {
        fn.call(doc, eventObj);
      }
      return true;
    },
  };
  doc.documentElement = doc.createElement("html");
  doc.head = doc.createElement("head");
  doc.body = doc.createElement("body");
  doc.documentElement.appendChild(doc.head);
  doc.documentElement.appendChild(doc.body);
  return doc;
}

export const createFakeDocument = createMemoryDocument;
