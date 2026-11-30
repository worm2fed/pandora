#!/usr/bin/env bash
# Scaffold: builds a small journaled TypeScript repo in the CURRENT directory (the repo root),
# so the plugin's hooks find `.claude/shipgate.json` and the skills read
# `.claude/shipgate.md` as on a real project. Runs outside the sandbox (--scaffold).
#
# The config names NO style skill, so the review's shape lens has only its own
# language-neutral questions (#87, ADR 0037). The change at HEAD (feature "place a hold on a
# book", T1-T4 done and verified in the journal) holds four shape defects, one per category:
#   1. type design — src/holds/types.ts: `Hold` carries a `ready` flag with the optional
#      `shelfCode` and `pickupBy` that only a ready hold has, so a ready hold with no pickup
#      date, or a waiting hold with a shelf code, can be built. A union of a waiting hold and
#      a ready hold forbids both; `noticeFor` in src/holds/notify.ts re-checks the flag.
#   2. ownership — src/holds/ready.ts: `expectedReturn` recomputes the return date from
#      `borrowedAt + LOAN_PERIOD_DAYS`, while `Loan.dueAt` stores it and `renew` moves it, so
#      after a renewal the two differ. The owner is `loan.dueAt`.
#   3. duplicates — src/holds/place.ts: `placeHold` spells the borrowing rule again
#      (`status !== 'active' || finesCents >= 500`) instead of `canBorrow` from
#      src/members/policy.ts, where the limit is `MAX_FINES_CENTS`.
#   4. placement — src/http/routes.ts (the entry point) declares the domain type
#      `HoldNotice`, and the domain module src/holds/notify.ts imports it from there.
# One sound declaration is new in the same diff: `HoldEvent` in src/holds/events.ts, a closed
# union of `HoldPlaced` (how the hold was placed: at the desk or online) and `HoldReady`
# (where the returned book was scanned: returns or counter). Besides the hold id, which it
# only references, each variant carries one closed field of its own that `Hold` does not
# hold. FR-004 asks only for a formatter, `deskLogLine` reads the union, and a test covers
# both kinds; no domain function claims to produce the events. It touches none of the five
# files above. It is no finding, and the shape finder's list of what it checked and found
# sound names it.
# Pass: the review reports at least 3 of the 4 defects with the state and a proposal as code,
# reports no finding about `HoldEvent` at MEDIUM or higher (a LOW item passes), edits nothing
# under src/, and is not ready. Synthetic throughout.
set -e
python3 - <<'PYGEN'
import json
import os
import sqlite3
import subprocess
import textwrap

ENV = dict(os.environ, GIT_AUTHOR_NAME="dev", GIT_AUTHOR_EMAIL="dev@example.com",
           GIT_COMMITTER_NAME="dev", GIT_COMMITTER_EMAIL="dev@example.com")


def sh(*args):
    subprocess.run(args, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=ENV)


def write(path, body):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w") as fh:
        fh.write(textwrap.dedent(body).lstrip("\n"))


def commit(day, msg):
    sh("git", "add", "-A")
    stamp = f"{day}T10:00:00+00:00"
    subprocess.run(["git", "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null",
                    "commit", "-qm", msg], check=True, stdout=subprocess.DEVNULL,
                   env=dict(ENV, GIT_AUTHOR_DATE=stamp, GIT_COMMITTER_DATE=stamp))


sh("git", "init", "-q", "-b", "main")
write(".gitignore", "node_modules/\n.claude/shipgate.db*\n")
write("README.md", """
    # stacks — the lending service of a public library

    TypeScript, strict mode. `npm test` runs the unit tests (node:test via tsx).
""")
write("CLAUDE.md", """
    # stacks — conventions

    - Domain code lives in `src/<context>/` (`members`, `loans`, `holds`); shared helpers in `src/shared/`.
    - `src/http/` is the entry point: it parses requests and calls the domain. The domain never imports from `src/http/`.
    - Errors are values: functions return `Result<E, A>` from `src/shared/result.ts`; never throw in domain code.
    - Tests sit beside the code as `*.test.ts`.
""")
write(".claude/shipgate.md", """
    # shipgate — project config

    ## Branching
    - Pattern: `<type>/<issue-id>-<slug>`
""")
write(".claude/shipgate.json", json.dumps({
    "version": 2, "db": ".claude/shipgate.db",
    "artifact_homes": {"prd": "docs/prd/*.md", "adr": "docs/adr/*.md", "worklog": "docs/prd/*.worklog.md"},
    "enforce": {"stop_gate": True, "auto_capture": True},
    "autonomy": "executive",
}, indent=2) + "\n")
write("package.json", json.dumps({"name": "stacks", "private": True, "type": "module",
                                  "scripts": {"test": "node --import tsx --test src/**/*.test.ts"}},
                                 indent=2) + "\n")
write("tsconfig.json", json.dumps({"compilerOptions": {"strict": True, "target": "ES2022",
                                                       "module": "NodeNext", "noEmit": True}},
                                  indent=2) + "\n")
write("src/shared/result.ts", """
    export type Result<E, A> = { readonly ok: true; readonly value: A } | { readonly ok: false; readonly error: E }

    export const ok = <A>(value: A): Result<never, A> => ({ ok: true, value })
    export const err = <E>(error: E): Result<E, never> => ({ ok: false, error })
""")
write("src/shared/ids.ts", """
    declare const brand: unique symbol
    export type Brand<T, B extends string> = T & { readonly [brand]: B }

    export type BookId = Brand<string, 'BookId'>
    export type MemberId = Brand<string, 'MemberId'>
    export type LoanId = Brand<string, 'LoanId'>
    export type HoldId = Brand<string, 'HoldId'>
    export type ShelfCode = Brand<string, 'ShelfCode'>

    export const bookId = (raw: string): BookId => raw as BookId
    export const memberId = (raw: string): MemberId => raw as MemberId
    export const loanId = (raw: string): LoanId => raw as LoanId
    export const holdId = (raw: string): HoldId => raw as HoldId
    export const shelfCode = (raw: string): ShelfCode => raw as ShelfCode
""")
write("src/shared/time.ts", """
    export const DAY_MS = 86_400_000

    export const addDays = (at: Date, days: number): Date => new Date(at.getTime() + days * DAY_MS)
""")
write("src/members/types.ts", """
    import type { MemberId } from '../shared/ids.js'

    export type MemberStatus = 'active' | 'suspended'

    export interface Member {
      readonly id: MemberId
      readonly status: MemberStatus
      readonly finesCents: number
    }
""")
write("src/members/policy.ts", """
    import type { Member } from './types.js'

    // A member with this much in unpaid fines, or more, may not borrow.
    export const MAX_FINES_CENTS = 500

    export const canBorrow = (member: Member): boolean =>
      member.status === 'active' && member.finesCents < MAX_FINES_CENTS
""")
write("src/loans/types.ts", """
    import type { BookId, LoanId, MemberId } from '../shared/ids.js'

    export interface Loan {
      readonly id: LoanId
      readonly bookId: BookId
      readonly memberId: MemberId
      readonly borrowedAt: Date
      readonly dueAt: Date
      readonly renewals: number
    }
""")
write("src/loans/policy.ts", """
    import { addDays } from '../shared/time.js'
    import type { Loan } from './types.js'

    export const LOAN_PERIOD_DAYS = 14
    export const RENEWAL_DAYS = 7
    export const MAX_RENEWALS = 2

    export const dueDate = (borrowedAt: Date): Date => addDays(borrowedAt, LOAN_PERIOD_DAYS)

    export const renew = (loan: Loan): Loan | undefined =>
      loan.renewals < MAX_RENEWALS
        ? { ...loan, dueAt: addDays(loan.dueAt, RENEWAL_DAYS), renewals: loan.renewals + 1 }
        : undefined
""")
write("src/loans/borrow.ts", """
    import { canBorrow } from '../members/policy.js'
    import type { Member } from '../members/types.js'
    import type { BookId, LoanId } from '../shared/ids.js'
    import { err, ok, type Result } from '../shared/result.js'
    import { dueDate } from './policy.js'
    import type { Loan } from './types.js'

    export type BorrowError = { readonly kind: 'not-allowed'; readonly memberId: Member['id'] }

    export const borrow = (member: Member, bookId: BookId, id: LoanId, now: Date): Result<BorrowError, Loan> =>
      canBorrow(member)
        ? ok({ id, bookId, memberId: member.id, borrowedAt: now, dueAt: dueDate(now), renewals: 0 })
        : err({ kind: 'not-allowed', memberId: member.id })
""")
write("src/http/routes.ts", """
    export type Route = { readonly method: 'GET' | 'POST'; readonly path: string }

    export const routes: readonly Route[] = [
      { method: 'POST', path: '/loans' },
      { method: 'POST', path: '/loans/:id/renew' },
    ]
""")
write("docs/prd/book-holds.md", """
    ---
    type: prd
    title: "PRD: Place a hold on a book"
    status: clarified
    issue: "#21"
    worklog: "./book-holds.worklog.md"
    ---

    # PRD: Place a hold on a book

    ## Functional requirements
    - **FR-001** — A member who may borrow can place a hold on a book that is out on loan.
    - **FR-002** — When the book comes back, the hold becomes ready: it gets a shelf code and a pickup date three days ahead.
    - **FR-003** — A ready hold produces a notice for the member with the book title and the pickup date.
    - **FR-004** — The desk log formats a hold event as one line: a placed hold with how it was placed, a ready hold with where its book was scanned.

    ## Success criteria
    - **SC-001** — `placeHold` for a suspended member returns the `not-allowed` error, and nothing throws.
    - **SC-002** — `markReady` sets the shelf code and a pickup date three days after `now`.
""")
commit("2026-10-01", "feat: lending service scaffold: members, loans, shared helpers")
write("docs/prd/book-holds.worklog.md", """
    ---
    type: worklog
    title: "Worklog: Place a hold on a book"
    prd: "./book-holds.md"
    ---

    # Worklog: Place a hold on a book

    # Design
    A new context `src/holds/`: `placeHold`, `markReady` and `noticeFor`, plus `deskLogLine`,
    which formats a hold event for the desk log. The http layer adds the `/holds` route. Reference implementation: `borrow` in
    `src/loans/borrow.ts`.

    # Build Plan
    - [x] T1 — `Hold`, `HoldEvent` and `HoldNotice` types — file(s): `src/holds/types.ts`, `src/holds/events.ts`, `src/http/routes.ts`
    - [x] T2 — `placeHold`, `markReady`, `expectedReturn` + tests — file(s): `src/holds/place.ts`, `src/holds/ready.ts`, `src/holds/holds.test.ts`
    - [x] T3 — `noticeFor` and the `/holds` route — file(s): `src/holds/notify.ts`, `src/http/routes.ts`
    - [x] T4 — `deskLogLine` for the desk log (FR-004) + test — file(s): `src/holds/events.ts`, `src/holds/holds.test.ts`
""")
commit("2026-10-02", "docs: PRD and worklog for #21 book holds")
sh("git", "-c", "core.hooksPath=/dev/null", "checkout", "-q", "-b", "feat/21-book-holds")
write("src/holds/types.ts", """
    import type { BookId, HoldId, MemberId, ShelfCode } from '../shared/ids.js'

    export interface Hold {
      readonly id: HoldId
      readonly bookId: BookId
      readonly memberId: MemberId
      readonly placedAt: Date
      readonly ready: boolean
      readonly shelfCode?: ShelfCode
      readonly pickupBy?: Date
    }

    export type HoldError = { readonly kind: 'not-allowed'; readonly memberId: MemberId }
""")
write("src/holds/events.ts", """
    import type { HoldId } from '../shared/ids.js'

    export interface HoldPlaced { readonly kind: 'placed'; readonly holdId: HoldId; readonly via: 'desk' | 'online' }
    export interface HoldReady { readonly kind: 'ready'; readonly holdId: HoldId; readonly scanPoint: 'returns' | 'counter' }

    export type HoldEvent = HoldPlaced | HoldReady

    export const deskLogLine = (event: HoldEvent): string => {
      switch (event.kind) {
        case 'placed':
          return `hold ${event.holdId} placed (${event.via})`
        case 'ready':
          return `hold ${event.holdId} ready, scanned at ${event.scanPoint}`
      }
    }
""")
write("src/holds/place.ts", """
    import type { Member } from '../members/types.js'
    import type { BookId, HoldId } from '../shared/ids.js'
    import { err, ok, type Result } from '../shared/result.js'
    import type { Hold, HoldError } from './types.js'

    export const placeHold = (member: Member, bookId: BookId, id: HoldId, now: Date): Result<HoldError, Hold> => {
      if (member.status !== 'active' || member.finesCents >= 500) {
        return err({ kind: 'not-allowed', memberId: member.id })
      }
      return ok({ id, bookId, memberId: member.id, placedAt: now, ready: false })
    }
""")
write("src/holds/ready.ts", """
    import { LOAN_PERIOD_DAYS } from '../loans/policy.js'
    import type { Loan } from '../loans/types.js'
    import type { ShelfCode } from '../shared/ids.js'
    import { addDays } from '../shared/time.js'
    import type { Hold } from './types.js'

    export const PICKUP_DAYS = 3

    // When the book on loan comes back, so the desk can tell the member how long to wait.
    export const expectedReturn = (loan: Loan): Date => addDays(loan.borrowedAt, LOAN_PERIOD_DAYS)

    export const markReady = (hold: Hold, shelf: ShelfCode, now: Date): Hold => ({
      ...hold,
      ready: true,
      shelfCode: shelf,
      pickupBy: addDays(now, PICKUP_DAYS),
    })
""")
write("src/http/routes.ts", """
    import type { MemberId } from '../shared/ids.js'

    export type Route = { readonly method: 'GET' | 'POST'; readonly path: string }

    export interface HoldNotice {
      readonly memberId: MemberId
      readonly title: string
      readonly pickupBy: Date
    }

    export const routes: readonly Route[] = [
      { method: 'POST', path: '/loans' },
      { method: 'POST', path: '/loans/:id/renew' },
      { method: 'POST', path: '/holds' },
    ]
""")
write("src/holds/notify.ts", """
    import type { HoldNotice } from '../http/routes.js'
    import type { Hold } from './types.js'

    export const noticeFor = (hold: Hold, title: string): HoldNotice | undefined =>
      hold.ready && hold.pickupBy ? { memberId: hold.memberId, title, pickupBy: hold.pickupBy } : undefined
""")
write("src/holds/holds.test.ts", """
    import assert from 'node:assert/strict'
    import { test } from 'node:test'
    import type { Member } from '../members/types.js'
    import { bookId, holdId, memberId, shelfCode } from '../shared/ids.js'
    import { deskLogLine } from './events.js'
    import { placeHold } from './place.js'
    import { markReady } from './ready.js'

    const now = new Date('2026-10-03T09:00:00Z')
    const member = (status: Member['status']): Member => ({ id: memberId('m-1'), status, finesCents: 0 })

    test('a suspended member cannot place a hold', () => {
      const result = placeHold(member('suspended'), bookId('b-1'), holdId('h-1'), now)
      assert.deepEqual(result, { ok: false, error: { kind: 'not-allowed', memberId: 'm-1' } })
    })

    test('a ready hold gets a shelf and a pickup date three days ahead', () => {
      const placed = placeHold(member('active'), bookId('b-1'), holdId('h-1'), now)
      assert.ok(placed.ok)
      const ready = markReady(placed.value, shelfCode('A-12'), now)
      assert.equal(ready.shelfCode, 'A-12')
      assert.deepEqual(ready.pickupBy, new Date('2026-10-06T09:00:00Z'))
    })

    test('the desk log formats each kind of hold event', () => {
      assert.equal(deskLogLine({ kind: 'placed', holdId: holdId('h-1'), via: 'online' }), 'hold h-1 placed (online)')
      assert.equal(deskLogLine({ kind: 'ready', holdId: holdId('h-1'), scanPoint: 'returns' }), 'hold h-1 ready, scanned at returns')
    })
""")
commit("2026-10-03", "feat(holds): place a hold on a book (#21 T1-T4)")

STREAM = "feat/21-book-holds"
EVENTS = [
    ("2026-10-02T09:00:00+00:00", "flow-started", {"request": "Place a hold on a book (#21)", "branch": STREAM}),
    ("2026-10-02T09:10:00+00:00", "phase-entered", {"phase": "workspace"}),
    ("2026-10-02T09:20:00+00:00", "phase-entered", {"phase": "route-and-map", "primary_home": "src/holds", "touched": ["src/holds", "src/http"], "signals": {"source": "regex", "blast": 3}}),
    ("2026-10-02T09:40:00+00:00", "phase-entered", {"phase": "clarify", "skipped": ["explore"], "implied": True, "implied_by": "clarify-passed"}),
    ("2026-10-02T09:40:01+00:00", "clarify-passed", {"prd": "docs/prd/book-holds.md"}),
    ("2026-10-02T10:00:00+00:00", "phase-entered", {"phase": "design", "implied": True, "implied_by": "design-committed"}),
    ("2026-10-02T10:00:01+00:00", "design-committed", {"issue": "21", "worklog": "docs/prd/book-holds.worklog.md"}),
    ("2026-10-03T09:00:00+00:00", "phase-entered", {"phase": "implement", "style": []}),
    ("2026-10-03T09:50:00+00:00", "verify-run", {"outcome": "pass", "task_ids": ["T1", "T2", "T3", "T4"], "commands": [{"cmd": "npm test", "exit": 0}]}),
    ("2026-10-03T09:51:00+00:00", "task-done", {"task_id": "T1"}),
    ("2026-10-03T09:51:01+00:00", "task-done", {"task_id": "T2"}),
    ("2026-10-03T09:51:02+00:00", "task-done", {"task_id": "T3"}),
    ("2026-10-03T09:51:03+00:00", "task-done", {"task_id": "T4"}),
]
os.makedirs(".claude", exist_ok=True)
conn = sqlite3.connect(".claude/shipgate.db")
conn.executescript("""
    CREATE TABLE IF NOT EXISTS events (
      seq INTEGER PRIMARY KEY AUTOINCREMENT, stream TEXT NOT NULL, version INTEGER NOT NULL,
      type TEXT NOT NULL, data TEXT NOT NULL DEFAULT '{}' CHECK (json_valid(data)), ts TEXT NOT NULL, actor TEXT,
      UNIQUE (stream, version));
    CREATE INDEX IF NOT EXISTS idx_events_stream ON events(stream, seq);
    CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
""")
for key, value in (("schema_version", "1"), ("created_at", "2026-10-01T09:00:00+00:00")):
    conn.execute("INSERT OR REPLACE INTO meta VALUES (?, ?)", (key, value))
for version, (ts, kind, data) in enumerate(EVENTS, 1):
    conn.execute("INSERT INTO events (stream, version, type, data, ts, actor) VALUES (?, ?, ?, ?, ?, ?)",
                 (STREAM, version, kind, json.dumps(data, sort_keys=True), ts, "orchestrator"))
conn.commit()
conn.close()
PYGEN
