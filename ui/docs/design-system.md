# Design System v0.1 (working identity)

Files: `ui/static/tokens.css` (tokens) and `ui/static/app.css` (components). Plain CSS, no build step — consistent with contract v1 (Python stdlib, server-rendered HTML).

**Identity note.** The commercial name and visual identity are not approved. This system is a deliberately neutral *working* identity, independent of the Accounting SaaS. All brand-level choices (accent hue, logo mark, font) live in tokens so a final identity is a token swap, not a rewrite.

## 1. Principles
1. **RTL-first, direction-agnostic.** Layout uses logical properties only (`margin-inline-start`, `inset-inline-end`, `text-align: start`). Never `left`/`right`. Icons that imply direction (back, next) flip with `[dir=rtl]`.
2. **Decision clarity over decoration.** The most important element on any screen is what the human must decide, and what will happen when they do.
3. **Provenance is visible.** Actual / Estimate / Recommendation are distinguishable without colour (label + border style + icon).
4. **State is never implicit.** Every async surface has loading, empty, error, permission-denied, pending, failed and completed designs.
5. **Readable Arabic.** Arabic body text at 16px minimum, line-height 1.7; no letter-spacing on Arabic; no all-caps.

## 2. Tokens
| Group | Tokens | Notes |
|---|---|---|
| Font | `--font-sans` | IBM Plex Sans Arabic → Noto Sans Arabic → Segoe UI → Tahoma → system-ui. Local/system fonts only (no CDN dependency). |
| Type scale | `--text-xs` 12 · `sm` 14 · `md` 16 · `lg` 18 · `xl` 22 · `2xl` 28 | Body = `md`. `xs` only for metadata in Latin digits. |
| Space | `--space-1`…`--space-8` = 4·8·12·16·24·32·48·64 | 4px base. |
| Radius | `--radius-sm` 6 · `md` 10 · `lg` 14 · `pill` | |
| Neutral | `--ink-900`…`--ink-50` | `--ink-600` is the lightest colour allowed for text on white (≥ 4.5:1). |
| Accent | `--accent`, `--accent-strong`, `--accent-subtle` | Working indigo. Replaceable. |
| Semantic | `--success`, `--warning`, `--danger`, `--info` (+ `-subtle`) | Text colours all ≥ 4.5:1 on their subtle background. |
| Provenance | `--prov-actual`, `--prov-estimate`, `--prov-reco` | See §6. |
| Focus | `--focus-ring` | 3px outline, offset 2px; never removed. |

## 3. Layout
- **Shell:** top bar (brand switcher · language · user) + side nav (lifecycle groups) + main. Side nav becomes a drawer below 960px.
- **Review layout:** content column (max 72ch) + decision panel (sticky aside, 320px). Below 960px the decision panel becomes a sticky bottom bar.
- **Breakpoints:** 600 (phone → tablet), 960 (tablet → desktop), 1280 (wide).
- Touch targets ≥ 44×44px.

## 4. Components
| Component | Class | Variants / notes |
|---|---|---|
| Button | `.btn` | `.btn-primary` (one per view, the commit action), `.btn-secondary`, `.btn-danger-quiet` (request changes), `.btn-ghost`. `aria-busy="true"` shows the in-flight spinner. |
| Status chip | `.chip` + `data-status` | Values map 1:1 to contract statuses: `draft`, `in_review`, `changes_requested`, `approved`, `open`, `resolved`, `todo`, `in_progress`, `done`, plus `failed`, `pending`. Always text + dot, never colour alone. |
| Provenance tag | `.prov` + `data-prov` | `actual`, `estimate`, `reco`. |
| Card | `.card` | `.card-link` makes the whole card a single link (heading carries the `<a>`). |
| Brand card | `.brand-card` | Name, business-model chip, pending count. |
| Field | `.field` | Label always visible, hint, counter, error (`aria-describedby`, `aria-invalid`). |
| Alert / banner | `.alert` + `data-tone` | `info`, `success`, `warning`, `danger`. `.data-banner` is the non-dismissable synthetic-data banner. |
| State panel | `.state` + `data-state` | `loading`, `empty`, `error`, `denied`, `pending`, `failed`, `completed`: icon, title, one-line explanation, one recovery action. |
| Timeline | `.timeline` | Version history and agent activity. |
| Dialog | `<dialog class="dialog">` | Native dialog: focus trap and Esc handled by the browser. |
| Meter | `.meter` | Profile completeness; has text value. |
| Table | `.table` | Wrapped in `.table-wrap` for horizontal scroll on mobile. |

## 5. States vocabulary (copy pattern)
| State | Title pattern (EN / AR) | Recovery |
|---|---|---|
| Loading | "Loading proposals…" / «جارٍ تحميل المقترحات…» | — (skeletons, `aria-busy`) |
| Empty | "No proposals yet" / «لا توجد مقترحات بعد» | Primary creation action |
| Error | "Couldn't load proposals" / «تعذّر تحميل المقترحات» | Retry |
| Permission denied | "You can view but not approve" / «يمكنك العرض دون الاعتماد» | Who can approve |
| Pending approval | "Waiting for approval" / «بانتظار الاعتماد» | Open review |
| Execution failed | "Approval wasn't saved" / «لم يُحفظ الاعتماد» | Retry; states that nothing changed |
| Completed | "All tasks done" / «اكتملت كل المهام» | Next step |

## 6. Actual vs Estimate vs Recommendation
| Type | Label EN / AR | Visual | Required metadata |
|---|---|---|---|
| Actual | Actual / فعلي | Solid ink border, ● icon | Source + timestamp ("Meta Ads · 10 Dec") |
| Estimate | Estimate / تقديري | Dashed amber border, ≈ icon | Basis ("based on 3 similar campaigns") |
| Recommendation | AI recommendation / توصية ذكية | Violet left/start bar, ✦ icon | What decision it asks for |

Rules: never sum Actual and Estimate into one figure; an Estimate never uses the same typographic weight as an Actual KPI; a Recommendation is never pre-selected as the default decision.

## 7. Localisation
- `lang` + `dir` on `<html>`; strings in `ui/prototype/i18n.js` keyed by id, AR and EN complete.
- Numbers: Western digits by default in both languages (business users in the pilot markets read both; consistent with ad-platform exports). Currency code shown (`EGP`, `SAR`) rather than symbol. **Open question for PO.**
- Dates: `Intl.DateTimeFormat(locale)`; Gregorian calendar.
- Mixed-direction strings (brand names in Latin inside Arabic) are wrapped in `<bdi>`.

## 8. Accessibility baseline (WCAG 2.2 AA target)
Contrast ≥ 4.5:1 text / 3:1 UI; visible focus; skip link; landmarks (`header`, `nav`, `main`, `aside`); one `h1` per page; form errors linked by `aria-describedby`; live region for async results; `prefers-reduced-motion` honoured; no information by colour alone.
