/* Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/) | SPDX-License-Identifier: Apache-2.0 */
/* Sign-In Screen: Server-Side Google OAuth PKCE Entry & Local-Dev Persona Switcher */

import { clearChildren, el } from "../ui/dom.js";

export function renderSignInView(
  container,
  { state, actions, doc = globalThis.document } = {}
) {
  if (!container) {
    return;
  }
  clearChildren(container);

  const heroCard = el(
    "article",
    { className: "card" },
    [
      el("h2", { className: "card-title", text: "Turn goals into weekly execution" }, [], doc),
      el(
        "p",
        {
          className: "muted-copy",
          text: "Break big objectives into phased plans, log daily habits in two taps, run honest periodic check-ins, and stay consistent with calm household accountability.",
        },
        [],
        doc
      ),
      el(
        "div",
        { className: "pill-row" },
        [
          el(
            "a",
            {
              className: "btn-link btn-link--primary",
              href: "/api/auth/google/start",
              text: "Continue with Google",
            },
            [],
            doc
          ),
        ],
        doc
      ),
      el(
        "p",
        {
          className: "caption-copy",
          text: "Invite-only access: sign in with an invited household Google account or a configured bootstrap administrator email.",
        },
        [],
        doc
      ),
    ],
    doc
  );

  const children = [heroCard];

  if (state?.localDevAuth) {
    const personas =
      Array.isArray(state.personas) && state.personas.length > 0
        ? state.personas
        : [
            { user_id: "user_ana", name: "Ana (Dev Admin)" },
            { user_id: "user_eri", name: "Eri (Dev Partner)" },
          ];

    const personaButtons = personas.map((p) =>
      el(
        "button",
        {
          type: "button",
          className: "pill-btn",
          text: `Sign in as ${p.name || p.user_id}`,
          dataset: { userId: p.user_id },
          on: {
            click: () => {
              if (actions && typeof actions.onDevLogin === "function") {
                actions.onDevLogin({ user_id: p.user_id, name: p.name });
              }
            },
          },
        },
        [],
        doc
      )
    );

    children.push(
      el(
        "article",
        { className: "card" },
        [
          el(
            "div",
            { className: "card-header" },
            [
              el("h2", { className: "card-title", text: "Local development personas" }, [], doc),
              el("span", { className: "badge-chip badge-chip--info", text: "LOCAL_DEV_AUTH" }, [], doc),
            ],
            doc
          ),
          el(
            "p",
            {
              className: "muted-copy",
              text: "Switch between seeded household personas locally without live Google OAuth credentials.",
            },
            [],
            doc
          ),
          el("div", { className: "form-stack" }, personaButtons, doc),
        ],
        doc
      )
    );
  }

  container.appendChild(el("div", { className: "signin-wrap" }, children, doc));
}
