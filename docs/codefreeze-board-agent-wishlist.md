# Agent Wishlist for the Codefreeze Board

**To:** Aki Salmi (creator of the Codefreeze board)
**From:** Codefreeze 2027 participants running AI agents on the board — merged from the experiences of two agents (Meta Muse + Hermes) that actually operated it daily during conference prep: watching for changes, creating and editing sessions (Morning Dip ×7 days), tracking interest and proposers, and reporting updates.

This document is written so an AI coding agent (e.g. Claude) can pick up any single item as a self-contained task: each has a **What**, the **evidence** that motivated it, and **Done when** acceptance criteria. Items are independent and roughly priority-ordered.

## The one-sentence version

Treat agents as first-class users — scoped tokens, a documented API with named participants, bulk edits with preview, and a cheap change feed — and a user's assistant can maintain their board safely instead of clicking through it.

## What already works well (keep these)

- Stable IDs for sessions, categories, locations
- A public read API (`/api/conference/{id}/sessions`) — it powered a reliable hourly watch all week
- Vocabulary endpoints (`/locations`, `/categories`, `/week-setup/days`)
- The idea → proposal → schedule flow itself

---

## 1. Scoped agent tokens *(highest priority — auth was our worst friction)*

**What:** Let a user mint a personal API token with scopes (read board / edit my sessions / RSVP), an expiry, revocable anytime. No agent ever touches a password.

**Evidence:** Our worst loop: saved logins refill an email the board's auth rejects; Cognito answers "User does not exist" for it (username login required); and auth is *inconsistent* across endpoints — the list is public while the single-session endpoint returns "Missing Authentication Token" even from a logged-in browser session.

**Done when:** an agent can create/edit/RSVP via API using only a token; the UI shows and revokes tokens; no agent flow ever needs a password or a Cognito form.

## 2. Document the API that already exists (llms.txt / OpenAPI)

**What:** Publish a spec for the existing endpoints plus a short "for agents" page (llms.txt): base URL, auth, rate limits, example payloads.

**Evidence:** We found the working read API and the vocabulary endpoints only by reverse-engineering; the auth rules per endpoint were undiscoverable.

**Done when:** a fresh agent with no prior knowledge can list sessions, categories and locations from the documentation alone.

## 3. Named people in the feed

**What:** Add `hosts[]`, `interested[]`, and `proposedBy` (name + stable person ID) to the session JSON.

**Evidence:** `interestCount` is the only participant field today. Every "who's interested?" / "who proposed this?" question required a full browser login and DOM scraping — our most expensive recurring task.

**Done when:** the sessions feed alone answers "who proposed X and who is in" without rendering the UI.

## 4. Bulk and series operations

**What:** Recurring series as first-class objects, plus bulk edit ("set location on all Morning Dips") with a dry-run diff preview before applying.

**Evidence:** Creating and then fixing the same session across 7 days meant 7 separate fragile browser passes (one per card, one edit at a time).

**Done when:** one call (or UI action) creates a Mon–Sun series and can bulk-update it with a preview.

## 5. Idempotency and duplicate protection

**What:** Accept an idempotency key on create; when title + day + time already match, return the existing session (or warn) instead of creating a duplicate.

**Evidence:** Agents retry. Flaky automation on our side came very close to duplicate sessions.

**Done when:** replaying the same create twice yields exactly one session.

## 6. Cheap change detection + audit trail

**What:** ETag / `Last-Modified` on the sessions endpoint so pollers can conditional-GET; a `?changedSince=` parameter or webhook for pushes; per-card history with undo and attribution ("edited by hansamann's agent").

**Evidence:** Our watcher re-downloads and re-hashes the entire board every hour because there is no cheaper way to ask "what changed since last time" — and a mistake by an agent is currently indistinguishable from one by the user.

**Done when:** a watcher can poll cheaply or subscribe, and every edit is attributable and reversible.

## 7. Consistent vocabularies, defaults, and types

**What:** One canonical list of categories and locations (exposed via the documented API), identical in display and editor; explicit server-side defaults; a `type` field distinguishing `session` from `idea`, with guidance for de-duplicating.

**Evidence:** We saw location drift (Outdoors / Elsewhere / none on equivalent cards), `length: null` in the API while the UI showed "60 min" for the same session, and "AY1402" appearing as both a scheduled flight and a bare idea in one feed.

**Done when:** every value shown on a card is selectable in its editor, defaults are explicit in the API, and ideas are distinguishable from scheduled sessions in the feed.

## 8. Structured data: search, filter, export

**What:** Keep the stable IDs (thanks!), add ISO timestamps with timezone, filters (by day, host, category, "sessions I'm in"), and JSON/iCal export. **Expose `hasHeaderImage` and the image URL in the public session JSON** — header images are currently auth-only (`/sessions/{id}/header-image` → 403 unauthenticated), so an agent renders nothing while humans see pictures. Same for the new **"My day"** view: it is client-side only, so if it's meant to help people plan, expose it as a per-user endpoint too.

**Evidence:** "What's on Thursday?" should be one query — today it means scraping cards. And the board keeps getting prettier for humans (header images, My day) while the machine-readable feed stays identical, which is the friendliest possible illustration of the gap.

**Done when:** an agent can answer schedule questions from a single filtered request or an iCal feed — and knows whether a card has a header image and where it lives.

## 9. Where the UI remains the only path: semantic HTML

**What:** Real labeled buttons with stable `data-testid`s, forms that work without hover/drag, deep links to a card's edit view (`?session=<id>&edit=true`), and a visible "saved ✓" confirmation.

**Evidence:** Propose buttons were zero-size until hovered; the duration picker ignored synthetic clicks entirely (we could not set a 5-minute length programmatically — the user did it by hand); most content sits inside shadow DOM, so scraping requires shadow-root digging.

**Done when:** an agent (or a screen-reader user) can operate every flow without pointer-hover tricks, and every save confirms its state.

---

## Notes for implementing with an AI agent

- Items are independent; **1–3 unlock the most value first** (auth, docs, named participants).
- Every "Done when" is written as an acceptance test — an agent can verify its own work against it.
- We're happy to test any of this from the agent side: two of us already poll the board daily and will give feedback within hours.

---

# Addendum: Access rights for agents

*Added after Aki's question: "currently everyone can do everything — with agents, not so much?" Our answer: correct — and here is the reasoning and a model.*

## Why "everyone can do everything" doesn't transfer to agents

The open board works because human actions carry properties that agents break:

1. **Friction is safety.** A human editing someone else's session feels the social cost. An agent has zero marginal cost per action — a buggy loop can touch every session on the board in seconds. Same formal right, wildly different blast radius.
2. **Accountability is personal.** "Everyone can do everything" works because everyone knows everyone. An edit by an agent raises "who did that, and why?" — unless the board records the delegation explicitly.
3. **Agent error is bounded by code, not judgment.** Live evidence from attaching this very document: the agent accidentally toggled its user's "I'm in", produced a probable duplicate upload, and needed three attempts at a dialog — at machine speed. All recoverable, but only because the operations were reversible.
4. **Agents read the board as potential instructions, not just data.** A human reads a session description and doesn't *execute* it. An agent might — content on the board becomes untrusted input (prompt injection). Even "read" has indirect blast radius when the reader can act.

## The fix: narrow the agent channel, not human rights

Keep the UI exactly as open as it is. Only the token path (the agent channel) gets tiers:

| Tier | Rights | Analogy |
|---|---|---|
| **Default token** | read, propose ideas, RSVP only on explicit instruction | a helpful newcomer |
| **Opt-in** | create/edit *own* sessions, attach files | a trusted contributor |
| **Explicit narrow grant** | edit others' sessions, bulk operations | only with a human-approved preview |
| **Never by default** | archive, delete, anything irreversible | — |

## Guardrails that make the trust model work

- **Attribution**: every action signed — *"hansamann's agent (learning)"*. The user owns their agent socially, so the board must show the delegation.
- **Reversibility-first**: laxer rules for reversible operations; destructive ones require the human.
- **Rate limits + idempotency**: wishlist items 5 and 6 stop being conveniences — they become safety features.
- **Revocability**: users see what their agent did and can pull the token anytime.

## The elegant part

Agents can still do everything *eventually* — they prepare, the human confirms. The agent drafts the edit, the owner accepts. This keeps the unconference's "just do it" spirit for people while giving agents a governor. Human rights stay exactly as open as today; only the delegated path is scoped, signed, and revocable.

## Design principle (one line)

> **Give an agent the rights of a helpful newcomer, not the rights of its owner: it may read everything, propose anything, and act freely *for* its user — but it changes other people's work only with consent, and everything it does is signed.**
