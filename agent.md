# Seminary Breakfast Signup — Project Context

Permanent context for this project. Read this file at the start of any new coding session so you do not need the full history restated.

---

## Purpose and background

The teacher runs **early-morning LDS seminary** for students at **Bentonville West High School** (Bentonville, Arkansas area).

Parents sign up to **bring breakfast for the class on Fridays**. This app is a simple signup board: pick an open Friday, enter contact info, and claim that date so only one family brings food that day.

Audience: parents/guardians (phones and desktops). Tone should stay **clean, professional, and family-friendly**.

---

## Business rules (must enforce)

| Rule | Detail |
|------|--------|
| Day of week | Breakfast is **only on Fridays**. |
| Date range | **August 21, 2026 → May 14, 2027**. |
| Capacity | **One parent/family per Friday**. Once claimed, the date is taken. |
| Calendar filter | Only Fridays that are **white (regular student instructional days)** on the official Bentonville West High School **2026–2027** calendar. |
| Non-student days | Holidays, breaks, Teacher Workday (TWD), Staff Development (SD), Virtual TWD, and any other non-student day are **unavailable**. |
| School year note | First day of school was **August 11, 2026**; breakfast signups begin **August 21, 2026**. |

Do **not** invent extra Fridays. Only offer the hard-coded list below.

---

## Available Fridays (hard-coded — exact list)

These are the only dates that may appear as signup options:

```
2026-08-21
2026-08-28
2026-09-04
2026-09-11
2026-09-18
2026-09-25
2026-10-02
2026-10-09
2026-10-23
2026-10-30
2026-11-06
2026-11-13
2026-11-20
2026-12-04
2026-12-11
2026-12-18
2027-01-08
2027-01-15
2027-01-22
2027-01-29
2027-02-05
2027-02-12
2027-02-19
2027-02-26
2027-03-05
2027-03-12
2027-03-19
2027-04-02
2027-04-09
2027-04-16
2027-04-30
2027-05-07
2027-05-14
```

**Count:** 33 Fridays.

In code, this list lives as `AVAILABLE_DATES` in `index.html`.

---

## Known excluded Fridays (reference only — do not offer)

| Date | Reason |
|------|--------|
| 2026-10-16 | SD / Virtual TWD |
| 2026-11-27 | Thanksgiving Break |
| 2027-01-01 | Holiday |
| 2027-03-26 | Spring Break |
| 2027-04-23 | Staff Development |

If a parent asks why a Friday is missing, these are the common explanations inside the signup window.

---

## Current tech decisions

| Choice | Decision |
|--------|----------|
| Delivery | Single self-contained file: **`index.html`** |
| Styling | **Tailwind CSS via CDN** (`cdn.tailwindcss.com`) |
| Logic | **Vanilla JavaScript** only (no React/Vue/build step) |
| Persistence | **`localStorage`** key: `seminaryBreakfastSignups` |
| Hosting | Works opened as a file or dropped on any static host / VPS |
| Secrets | **None** — no API keys, paid services, or accounts required |

### Storage shape

```json
{
  "2026-08-21": {
    "parentName": "Jane Doe",
    "email": "jane@example.com",
    "phone": "479-555-0100",
    "studentName": "Alex Doe",
    "notes": "muffins and juice",
    "signedUpAt": "2026-08-15T14:22:00.000Z"
  }
}
```

- Keys: ISO dates `YYYY-MM-DD`
- Values: one signup object per claimed Friday

### Data layer separation

In `index.html`, persistence is isolated in a `Storage` object with:

- `getAll()` — all signups
- `getByDate(dateISO)` — one signup or `null`
- `claim(dateISO, signup)` — validates + writes; returns `{ ok, signup }` or `{ ok: false, error }`

**UI code should only call `Storage.*`.** When moving to Supabase, Firebase, or a small API on a VPS, replace the body of `Storage` (or reimplement the same surface) and leave the modal/list rendering alone.

### Signup form fields

| Field | Required |
|-------|----------|
| Parent/Guardian full name | Yes |
| Email | Yes |
| Phone | No |
| Student’s name | Yes |
| Notes / what you plan to bring | No |

### UX behaviors

- Chronological card list of every available Friday
- Readable date labels (e.g. “Friday, August 21, 2026”)
- Status: green **Available** or muted **Taken by [Parent Name]**
- **Sign Up** only when available → modal form
- On submit: save, re-render as taken, success state, no further signup for that date
- On page load: re-hydrate from `localStorage`
- Responsive layout (phone-first)

---

## How to update available dates later

1. Confirm the new list against the official Bentonville West HS calendar (white student days only; Fridays only).
2. Update `AVAILABLE_DATES` in `index.html` (add/remove ISO strings; keep sorted).
3. Update the lists in **this** `agent.md` (available + excluded with reasons).
4. Optionally update footer copy if the school year range or first day of school changes.
5. **Do not** auto-generate Fridays from a date range — always maintain an explicit allow-list so holidays/TWD/SD stay out.

Existing signups in `localStorage` for removed dates will remain in storage but will not show in the UI (UI only iterates `AVAILABLE_DATES`). Clean them up only if you add an admin tool.

---

## File map

```
breakfast_signup/
├── index.html    # Entire app (HTML + Tailwind CDN + JS + localStorage)
└── agent.md      # This context document
```

---

## Suggested future improvements

These are intentionally **not** built yet. Prioritize when parents need shared state or the teacher needs ops tools.

1. **Shared backend** — Supabase, Firebase, or a tiny API on the teacher’s VPS so signups sync across devices/browsers (localStorage is per-browser only).
2. **Email notification to the teacher** when someone signs up (or cancels).
3. **Admin / teacher tools**
   - Password-protected (or simple secret) page to list all signups with contact info
   - Clear or reassign a single date (for cancellations)
   - Export CSV for the year
4. **Cancel / release flow** for parents (tokenized link or teacher-mediated only).
5. **Reminders** — optional email a few days before the claimed Friday.
6. **What to bring guidance** — suggested quantities or allergen notes in the How it works section.
7. **Offline / PWA** polish if hosting is unreliable — still keep the stack simple.
8. **ICS calendar download** for the family’s claimed Friday.

When implementing a backend, keep the `Storage` function signatures and the same signup object shape so the UI swap stays small.

---

## Important constraints for agents

- Do **not** require API keys, paid services, or external accounts for the current version.
- Do **not** invent calendar dates; only use the hard-coded allow-list.
- Keep the app **immediately usable** by opening `index.html` in a browser or serving it statically.
- Prefer small, focused changes over rewrites unless the user asks for a backend migration.
- Preserve the family-friendly, low-friction parent experience.
