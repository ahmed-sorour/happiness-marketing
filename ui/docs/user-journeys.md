# User Journeys

Status: v0.1. Journey J1 is the priority and is the one built in `ui/prototype/`.

## Personas
| Persona | Example | Needs |
|---|---|---|
| **Business owner** (non-technical) | Royal Fit Hub founder | Quick setup, plain language, clear "what will happen if I click this", sees money in/out. |
| **Marketing lead / approver** | مسؤول التسويق in the contract | Reviews and approves versions, requests changes with reasons, sees what the AI and team are doing. |
| **Agency marketer** | Manages both pilot brands | Fast brand switching, never confuses brands, batch view of what is pending. |
| **Producer** (designer / copywriter) | Assigned a production task | Clear brief from the approved version, one owner per task, status updates. |

## J1 — First usable journey (priority)
**Select brand → Review brand context → Review campaign proposal → Request changes or approve → Production tasks generated → Review creative assets.**

| Step | Screen | What the user sees | Primary action | States that must be designed |
|---|---|---|---|---|
| 1 | Brands (`GET /`) | Brand cards: name, business model, items awaiting the user (pending reviews, open revisions). | Open brand | loading, empty (no brands → onboarding CTA), error |
| 2 | Brand overview (Director workspace) | "Needs your decision" list first; then brand context summary with completeness meter; then recent activity. | Open proposal awaiting review | empty ("nothing waiting"), permission-denied (viewer cannot decide) |
| 3 | Brand context (Intelligence) | Audience, offer, voice, competitors, each with source and confidence. Gaps flagged. | Back to proposal (context is read-only in J1) | partial profile (gaps), stale source |
| 4 | Proposal review | Title, brief, version N of M, status chip, version history, open/resolved revisions. AI-supplied figures are labelled *Estimate* / *Recommendation*. Decision panel is fixed beside the content on desktop and at the bottom of the screen on mobile. | **Request changes** (reason required) or **Approve version N** | in_review (actions enabled), draft (submit for review), changes_requested (actions disabled, shows open revision), approved (read-only, approval record), pending (request in flight), failed (submission failed → retry, nothing lost) |
| 5a | Request changes | Dialog with required reason (1–3000 chars). Confirms the version the comment applies to. | Send request | validation error (empty reason) |
| 5b | Approve | Confirmation restating brand, proposal, **version number**, and that production tasks will be created. | Confirm approval | in flight, failure (nothing approved, retry) |
| 6 | Production tasks | One task per kind (e.g. copy, design, video, ads setup), each with one owner and status todo → in_progress → done, linked to the approved version. | Open task / update status | empty (no approved proposals), completed (all done) |
| 7 | Creative review | Assets per task, shown in the channel frame (feed/story/ad), with the approved brief beside them. | Accept / request changes on asset | pending generation, generation failed, completed |

### J1 decisions
- The **approve button names the version** ("Approve version 2") because the contract approves a specific version; it prevents approving something other than what was read.
- **Request changes requires a reason**, mirroring the contract (Revision.comment required). The button stays enabled; validation explains what is missing on submit rather than silently disabling.
- Production tasks **appear as a consequence of approval**, not a separate button, because the contract creates them in the same transaction. The confirmation dialog says so before the user commits.
- While a revision is **open**, approval is unavailable and the screen says why ("A change request is open on version 1. A new version must be submitted before approval.").

## J2 — Organization & brand onboarding (design only)
1. Create organization (name, type: business / agency) → 2. Add first brand (name, business model: e-commerce / services / other, market, languages) → 3. Brand context wizard in short steps (offer, audience, voice, competitors, website / store link) with "skip for now" on every step → 4. Completeness meter and "what the AI can and can't do yet with this profile" → 5. Invite approver.
Design rule: never block entry for missing optional fields; instead show the gap where it matters (e.g. Strategy says "Audience missing — recommendations will be generic").

## J3 — Agency switching between brands (design + v1)
Brand switcher in the header everywhere; switching lands on the brand's Director workspace, never on a sub-page from another brand. Per-brand pending count on the brand list. Brand business-model chip in header so e-commerce vs services is always visible.

## J4 — Media spend approval (design only)
AI recommends a budget change (Recommendation) → shows Estimate of impact with basis → human approves with an explicit amount and account → execution state: pending → executed / failed with platform error → Actual results appear later with source and timestamp. Nothing is spent without the explicit approval step; in the current phase no live account is connected at all.

## J5 — Performance review (design only)
Actual vs Estimate side by side, never blended in one number. Profitability requires cost inputs; if missing, the dashboard says so instead of showing a misleading ROAS.
