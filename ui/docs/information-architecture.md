# Information Architecture — Happiness Marketing (working name)

Owner: Claude (design + frontend). Status: **proposal v0.1**, for review with Codex (routes/contracts) and the Product Owner.
Source of truth for implemented behaviour: `docs/contract.ar.md` (v1). Anything here that goes beyond the contract is marked **[proposed]** and changes nothing until the contract is amended.

## 1. Object model the UI is organised around

```
Organization (agency or business)
└── Brand  (royal-fit-hub · maktab-almotakhasis · …)        ← every screen below is brand-scoped
    ├── Brand profile / intelligence  (context the AI and humans work from)
    ├── Proposal  (campaign proposal, versioned)             ← contract v1 / next phase
    │   ├── Revision  (change request on a version)
    │   ├── Approval  (human decision on one version)
    │   └── ProductionTask  (created once per kind on approval)
    │       └── Creative asset  (output of a task)  [proposed]
    ├── Calendar entries  [proposed]
    ├── Ad campaigns / spend  [proposed]
    └── Performance records  [proposed]
```

Brand is the primary scope. The contract already derives brand from the proposal for every child record; the UI mirrors that: **brand is always visible in the header and in the URL**, and no screen mixes brands except the organisation overview.

## 2. Navigation model

Two levels, identical in Arabic (RTL) and English (LTR); only direction mirrors.

| Level | Element | Content |
|---|---|---|
| Global (top bar) | Brand switcher | Current brand name + business model chip (E-commerce / Professional services). Opens a list of brands the user can access; keyboard-searchable. |
| | Language toggle | العربية ⇄ English; switches `lang` and `dir`. |
| | Data-mode banner | Shown whenever data is synthetic or not live ("Prototype — synthetic data"). Cannot be dismissed. |
| Brand (side nav, drawer on mobile) | Grouped modules | See table §3. Modules not built yet are listed as *Planned* and are not links. |

Side-nav groups follow the lifecycle (Brand intelligence → … → Optimization) so the navigation itself teaches the product's model:

1. **Overview** — Marketing Director workspace (home for a brand)
2. **Understand** — Brand Intelligence Center
3. **Plan** — Strategy & campaigns, Proposals & approvals
4. **Produce** — Production tasks, Creative Studio, Content Calendar
5. **Run** — Media Buying
6. **Measure** — Performance & profitability
7. **Operate** — AI agent activity, Settings (integrations, permissions, usage)

## 3. Module inventory (the 12 assigned areas)

| # | Module | Primary user | Core question it answers | Key objects | Phase |
|---|---|---|---|---|---|
| 1 | Organization & brand onboarding | Owner / agency admin | "Is my brand set up well enough for the AI to work?" | Organization, Brand, profile completeness | Design |
| 2 | Multi-brand workspace & switching | Agency marketer | "Which brand needs me now?" | Brand list, pending items per brand | **v1 (`GET /`)** |
| 3 | Brand Intelligence Center | Marketer, AI agents | "What do we know about this brand, and how sure are we?" | Profile, audience, offer, competitors, voice, sources | Prototype |
| 4 | Marketing Director workspace | Marketing lead | "What needs my decision today?" | Pending approvals, open revisions, task status, alerts | Prototype |
| 5 | Strategy & campaign planning | Marketer | "What are we going to do and why?" | Objectives, campaigns, proposals | Design |
| 6 | Proposal & approval workflow | Marketing lead (approver) | "Do I approve this version?" | Proposal, Revision, Approval | **v1 drafts (`GET/POST /brands/{id}`)**, review flow prototype |
| 7 | Creative Studio | Designer / copywriter / approver | "Is this asset on brief and ready?" | Asset, variant, feedback | Prototype |
| 8 | Content Calendar | Marketer | "What goes out when, where?" | Scheduled item, channel, state | Design |
| 9 | Media Buying | Media buyer | "Where is money going and what needs approval before spend?" | Ad account, campaign, budget change request | Design |
| 10 | Performance & profitability | Owner, lead | "Is marketing making money?" | Actual metrics, estimates, attribution notes | Design |
| 11 | AI agent activity & tasks | Lead, operator | "What did the AI do, what is it waiting on?" | Agent run, action, approval gate | Design |
| 12 | Settings, integrations, permissions, usage | Admin | "Who can do what, what is connected, what does it cost?" | Member, role, integration, usage meter | Design |

## 4. Routes

### Implemented by contract v1 (server-rendered, Arabic)
Canonical bindings: `docs/FRONTEND_CONTRACTS.md` (PR #1); UI mapping in `integration.md` §2. Templates live in `ui/` (wired after PR #1 merged).
| Route | Body template |
|---|---|
| `GET /` | joined `card.html` |
| `GET /brands/{brand_id}` | `brand.html` (+ `proposal.html` / `proposals_empty.html`; nav from `brand_nav_item.html`) |
| `POST /brands/{brand_id}/proposals` → 303 / validation 400 | 400 re-renders `brand.html` with submitted values, field errors and `form_errors.html` |
| 400 / 403 / 404 / 503 | `error.html` — server constants only, no brand data, no nav |

### [proposed] next-phase routes — for Codex to accept, amend, or reject
These map the contract's next-phase objects onto URLs. Names follow the contract's existing pattern (`/brands/{brand_id}/…`).

| Route | Purpose |
|---|---|
| `GET /brands/{brand_id}/proposals/{proposal_id}` | Proposal review: current version, history, revisions, decision panel |
| `POST /brands/{brand_id}/proposals/{proposal_id}/submit` | draft → in_review |
| `POST /brands/{brand_id}/proposals/{proposal_id}/revisions` | field `comment` (required) → changes_requested |
| `POST /brands/{brand_id}/proposals/{proposal_id}/approve` | field `version` (the version shown) → approved + tasks |
| `GET /brands/{brand_id}/tasks` | Production tasks across approved proposals |
| `POST /brands/{brand_id}/tasks/{task_id}/status` | field `status` ∈ todo/in_progress/done |
| `GET /static/{file}` | Optional later: serve `ui/static/*` (CSS is inline in `page.html` until then) |

## 5. Cross-cutting rules

- **Brand-scoped everything.** Brand name is in the page title, header, and breadcrumb. Switching brand never keeps a proposal open from another brand.
- **Human decisions are explicit.** Every action that commits (approve, publish, spend) is a separate, labelled button with a confirmation that restates *what* and *which version*. AI never appears as the actor of an approval.
- **Provenance on every number.** Each figure carries one of three labels: *Actual* (from a connected source, with source + timestamp), *Estimate* (model/assumption, with basis), *Recommendation* (AI suggestion, not yet decided). See design-system.md §6.
- **Synthetic data is always labelled.** Prototype and fixtures carry a non-dismissable banner.
- **Bilingual parity.** Every string has AR and EN; no hard-coded left/right in layout (CSS logical properties only).
