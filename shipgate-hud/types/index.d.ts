// The $.state contract of shipgate-hud: every value the module keeps in $.state, declared
// under the plugin's name, and the vocabulary those values share with the hook modules.
// `claude plugin validate` holds each atom to it. The contract must be self-contained (no
// import, no runtime declaration), so the brand and the shared unions live here and the
// hook modules import them; their runtime lists and smart constructors live in the hooks.
// Every shape is a `type`, never an `interface`: the engine's JsonValue needs an index
// signature, which only a type alias gives.

// ---------------------------------------------------------------------------------------
// Brands
// ---------------------------------------------------------------------------------------

/**
 * A primitive tagged with what it means, so two meanings never mix at compile time. The tag
 * is a phantom: no value carries it. A string key, not a `unique symbol`: the contract may
 * not declare a value. Each brand has one smart constructor in the hooks, holding the one
 * commented cast to it.
 */
export type Brand<T, B extends string> = T & { readonly __brand: B }

/** A journal stream name as journal.py prints it (`feature/x`, `fix/1290-date-off-by-one`). Built by `streamName` (journal.ts). */
export type StreamName = Brand<string, 'StreamName'>

/** A git branch name, never `HEAD`. Built by `branchName` (journal.ts). */
export type BranchName = Brand<string, 'BranchName'>

/** A journal event's `seq`: a non-negative integer, unique and increasing in one journal. Built by `eventSeq` (journal.ts). */
export type EventSeq = Brand<number, 'EventSeq'>

/** An ISO 8601 timestamp that `Date.parse` reads. Built by `isoTime` (journal.ts). */
export type IsoTime = Brand<string, 'IsoTime'>

/** A Build Plan task id: `T` and digits (`T002`), as `check`'s grammar reads it (never `T001a`). Built by `taskId` (journal.ts). */
export type TaskId = Brand<string, 'TaskId'>

/** A PRD success criterion id: `SC-` and digits. Built by `criterionId` (journal.ts). */
export type CriterionId = Brand<string, 'CriterionId'>

/** A project-relative path the HUD may read: relative, no `..` segment, no drive or scheme. Built by `projectPath` (journal.ts). */
export type ProjectPath = Brand<string, 'ProjectPath'>

/**
 * A review round's identity across streams, built from the board's stream and round by
 * `roundId` (review.ts). Opaque: only compared for equality, never parsed back.
 */
export type RoundId = Brand<string, 'RoundId'>

// ---------------------------------------------------------------------------------------
// The journal's vocabulary (journal.py prints these; the HUD decodes and draws them)
// ---------------------------------------------------------------------------------------

/** The flow's phases, in flow order (journal.py PHASES). */
export type Phase =
  | 'workspace'
  | 'route-and-map'
  | 'explore'
  | 'clarify'
  | 'design'
  | 'implement'
  | 'review'
  | 'capture'

/**
 * A phase's mark on the timeline, as journal.py computes it. Before the current phase: `done`
 * (entered) or `skipped` (never entered). After it: `revisited` (entered before the stream
 * moved back past it) or `todo` (never entered). With no phase entered, every phase is `todo`.
 */
export type PhaseMark = 'done' | 'skipped' | 'current' | 'revisited' | 'todo'

/** A stream's lifecycle: `live`; `dormant` (no event for the dormant window); `terminal` (finished). */
export type Lifecycle = 'live' | 'dormant' | 'terminal'

/** Who raised a gate decision (`gate-decision.raised_by`; journal.py applies `orchestrator` as the default). */
export type RaisedBy = 'user' | 'orchestrator'

/** How a gate decision was taken (`gate-decision.mode`). */
export type GateMode = 'ask' | 'executive'

/** A verify-run's outcome. */
export type VerifyOutcome = 'pass' | 'fail'

/** A review verdict's value. */
export type VerdictValue = 'ready' | 'not-ready'

/** A success criterion's status in a review verdict (`review-verdict.criteria`). */
export type CriterionStatus = 'met' | 'unmet'

/** The orchestrator's word on a review finding in a verdict (`review-verdict.dispositions`). */
export type Disposition = 'fixed' | 'rejected' | 'deferred'

/**
 * A finding's current state, as `position --json` folds it (shipgate ADR 0014): a verdict's
 * closed word, or `fixing`, which only a `review-disposition` records (a fix is in progress).
 */
export type FindingState = Disposition | 'fixing'

/** The event that authorized a publish. */
export type AuthorizedBy = 'review-verdict' | 'gate-decision'

/** How `position` found the stream's worklog: an event names it (`event`), or it is the slug-named worklog no other live stream claims (`name`). */
export type WorklogFrom = 'event' | 'name'

/** The phase a stream is in: since when, and whether an implied jump (not a `phase-entered`) put it there. */
export type CurrentPhase = {
  readonly phase: Phase
  readonly enteredAt: IsoTime
  readonly isImplied: boolean
}

/** Why a stream that records a briefed security pass holds its publish (shipgate ADR 0023, amendment C; HUD ADR 0005, amendment B1). */
export type PublishHoldReason = 'security-review' | 'builtin-finding' | 'not-ready'

/**
 * May the stream publish? Computed by journal.py with the helper `mr-opened` uses: held, or
 * authorized by the event at `seq`, recorded at `at`. A held stream may carry `reason`
 * (shipgate 0.61.0): absent is a stream that lacks review. The key is optional, so a view
 * stored under `shipgate-hud.view-v6` by 0.14.2, with no `reason`, still reads as itself.
 */
export type PublishAuthorization =
  | { readonly kind: 'held'; readonly reason?: PublishHoldReason }
  | { readonly kind: 'authorized'; readonly by: AuthorizedBy; readonly seq: EventSeq; readonly at: IsoTime }

/**
 * One gate decision, as journal.py prints it. `gate` is an open vocabulary (a project may
 * name its own gates). `gate`, `question` and `decision` are null on a row from before the
 * canonical shape that lacks the key or holds a non-string; `mode` is null when absent or
 * outside GateMode.
 */
export type Decision = {
  readonly seq: EventSeq
  readonly gate: string | null
  readonly question: string | null
  readonly decision: string | null
  readonly raisedBy: RaisedBy
  readonly mode: GateMode | null
  readonly at: IsoTime
}

/** The last verify-run of the stream: its outcome, the tasks it covered, when. */
export type Verify = {
  readonly outcome: VerifyOutcome
  readonly taskIds: readonly TaskId[]
  readonly at: IsoTime
}

/**
 * The stream's last review verdict. `criteria` maps an SC id to its status (a criterion the
 * verdict did not judge has no key). `dispositions` is the verdict's own map, keyed by text,
 * `<path>:<line or ?>` (full or short path, no leading `./`); the cards read the folded
 * `Position.dispositions`, not this map. `note` is the verdict's note (null: none).
 * `verdictCount` is how many verdicts the stream holds up to and including this one (1 or
 * more; `position --json` prints it as `round`). `reviewRound` is the verdict's own round
 * (`ReviewRound`); only it is called a round, so the two cannot be read for each other. A tick made against another
 * `seq` is ignored.
 */
export type Verdict = {
  readonly seq: EventSeq
  readonly at: IsoTime
  readonly verdict: VerdictValue
  readonly criteria: Readonly<Partial<Record<CriterionId, CriterionStatus>>>
  readonly dispositions: Readonly<Record<string, Disposition>>
  readonly note: string | null
  readonly verdictCount: number
  readonly reviewRound: ReviewRound
}

/**
 * A verdict's own review round, as `position --json` prints its `review_round` (shipgate
 * 0.52.0): `Own` holds the round the verdict recorded (an integer, 0 or more); `None` is a
 * verdict that recorded none (null); `Unprinted` is a journal.py older than 0.52.0, which
 * prints no such key.
 */
export type ReviewRound =
  | { readonly kind: 'Own'; readonly round: number }
  | { readonly kind: 'None' }
  | { readonly kind: 'Unprinted' }

/**
 * One finding key's current state, folded by journal.py from every `review-disposition` and
 * the newest verdict's map (shipgate ADR 0014): the latest event wins, and `seq` and `at` are
 * that event's. A board captured after `at` does not draw it: it judged an earlier round.
 * `label` is the newest short name a `review-disposition` gave the key (shipgate 0.22.0), null
 * when none did or journal.py is 0.21.0 (it prints no `label`).
 */
export type FoldedDisposition = {
  readonly state: FindingState
  readonly seq: EventSeq
  readonly at: IsoTime
  readonly label: string | null
}

// ---------------------------------------------------------------------------------------
// The trace: what shipgate 0.20.0 records about the style canon and the code signals (HUD ADR 0007),
// as `position --json` prints it from shipgate 0.21.0 on
// ---------------------------------------------------------------------------------------

/** A `signals.py` label: a quartile over the repository. */
export type SignalLabel = 'low' | 'mid' | 'high' | 'top'

/** Where the structure half of the signals came from: the code graph, the regex scanner, or nothing. */
export type SignalSource = 'graph' | 'regex' | 'none'

/** One file of a risk ranking, in the ranking's order. A label is null when it has no value. */
export type RankedFile = {
  readonly path: string
  readonly fix: SignalLabel | null
  readonly churn: SignalLabel | null
  readonly fanIn: SignalLabel | null
}

/**
 * A recorded risk ranking (shipgate ADR 0013). `Ranked`: the files in risk order, and the
 * structure source. `Unavailable`: the signals were not computed, for `reason`
 * (`no-git`, `shallow`). `Unreadable`: the event's `ranking` has another shape (a row
 * written before shipgate 0.20.0 validated it), so nothing is drawn but the fact.
 */
export type Ranking =
  | { readonly kind: 'Ranked'; readonly source: SignalSource; readonly files: readonly RankedFile[] }
  | { readonly kind: 'Unavailable'; readonly reason: string }
  | { readonly kind: 'Unreadable' }

/** A ranking with the event that recorded it. */
export type RecordedRanking = {
  readonly seq: EventSeq
  readonly at: IsoTime
  readonly ranking: Ranking
}

/** A `deviation` that `append` wrote because a route-and-map entry carried no `signals` (shipgate ADR 0011). */
export type SignalsGap = {
  readonly seq: EventSeq
  readonly at: IsoTime
}

/**
 * The trace values `position --json` prints (HUD ADR 0007, amended): the newest
 * `review-verdict` and `design-committed` that carry a `ranking` (null: none does), and every
 * `signals-missing` deviation, oldest first.
 */
export type Trace = {
  readonly reviewRanking: RecordedRanking | null
  readonly designRanking: RecordedRanking | null
  readonly signalsGaps: readonly SignalsGap[]
}

// ---------------------------------------------------------------------------------------
// A journal run's failure (stored by HudView.Failed and HudView.Outdated, so declared here)
// ---------------------------------------------------------------------------------------

/** Where a decoded value did not have the expected shape: a JSON path (`$.features[2].stream`) and what was expected there. */
export type ShapeError = {
  readonly path: string
  readonly expected: string
}

/**
 * The certain sign that journal.py is older than the shipgate this HUD needs
 * (`MIN_SHIPGATE_VERSION`, journal.ts); journal.py has no version command. `UnknownArgument`:
 * a run exited 2 with argparse's usage text naming an argument this journal.py does not know
 * (`position`, `--session`, `--nested-branch`); only that text makes an exit 2 a sign, as
 * python3 also exits 2 for a script it cannot open. `MissingMarker`: `status --json` printed
 * an object with no top-level `nested_matches` key, which every journal.py from 0.18.0 on
 * prints (shipgate ruling R3). `MissingTrace`: `position --json` printed an object with no
 * top-level `trace` key, which every journal.py from 0.21.0 on prints. A key that is present
 * with a wrong value is no sign.
 */
export type OutdatedSign =
  | { readonly kind: 'UnknownArgument'; readonly argument: string }
  | { readonly kind: 'MissingMarker' }
  | { readonly kind: 'MissingTrace' }

/**
 * Why a journal.py run gave no value. `Cut`: the person denied or interrupted the call the
 * hook ran in. `CannotStart`: the process did not start. `Exited`: a non-zero exit, exit 1
 * for a stream `position` does not know among them. `Outdated`: journal.py is older than the
 * shipgate this HUD needs, and `sign` says how the run showed it; a known state, never read
 * as a failed read. `Truncated`: stdout over the engine's limit. `NotJson`: stdout did not
 * parse. `BadShape`: it parsed into another shape, the marker present.
 */
export type RunFailure =
  | { readonly kind: 'Cut' }
  | { readonly kind: 'CannotStart'; readonly message: string }
  | { readonly kind: 'Exited'; readonly exitCode: number; readonly stderr: string }
  | { readonly kind: 'Outdated'; readonly sign: OutdatedSign }
  | { readonly kind: 'Truncated' }
  | { readonly kind: 'NotJson'; readonly message: string }
  | { readonly kind: 'BadShape'; readonly error: ShapeError }

/**
 * A run failure that says nothing certain about journal.py's version: the journal could not
 * be read. The publish gate holds on one (`Hold.Unreadable`); an `Outdated` run never gets here.
 */
export type ReadFailure = Exclude<RunFailure, { readonly kind: 'Outdated' }>

/** A read failure other than a cut, as `HudView.Failed` stores it: a cut refresh writes nothing, so it is never a failure to show. */
export type RefreshFailure = Exclude<ReadFailure, { readonly kind: 'Cut' }>

// ---------------------------------------------------------------------------------------
// Position v2: the stream the session is bound to, as the band and the pane draw it
// ---------------------------------------------------------------------------------------

/**
 * A Build Plan task's state, first match wins: `failed` (the last verify-run that covered it
 * failed), `done` (a `task-done` recorded), `debt` (ticked in the worklog, no `task-done`),
 * `open`.
 */
export type TaskState = 'done' | 'failed' | 'debt' | 'open'

/** A Build Plan task's line: its id, its title (null when the line has none), and the nearest heading above it in the Build Plan (null when none). */
export type TaskLine = {
  readonly id: TaskId
  readonly title: string | null
  readonly section: string | null
}

/**
 * A Build Plan task as the Plan tab draws it. `lastVerifyAt` is when the last verify-run that
 * covered the task ran: a failing one for `failed` (so never null there), a passing one, or
 * none, for the others.
 */
export type Task =
  | (TaskLine & { readonly state: 'failed'; readonly lastVerifyAt: IsoTime })
  | (TaskLine & { readonly state: Exclude<TaskState, 'failed'>; readonly lastVerifyAt: IsoTime | null })

/** An ADR the design committed to: its title (the file name when the frontmatter has none) and its frontmatter status (null when none). */
export type Adr = {
  readonly path: ProjectPath
  readonly title: string
  readonly status: string | null
}

/** One `##` section of the worklog's Design section, its body reflowed; `lead` / `Design` for the lead-in. */
export type DesignSection = {
  readonly slug: string
  readonly title: string
  readonly markdown: string
}

/** The design as the Design tab draws it: the committed ADRs and the worklog's Design sections. */
export type Design = {
  readonly adrs: readonly Adr[]
  readonly sections: readonly DesignSection[]
}

/** One `- **SC-NNN** — text` line of a PRD's Success criteria section. */
export type Criterion = {
  readonly id: CriterionId
  readonly text: string
}

/** The stream's worklog, how `position` found it, and its Build Plan tasks ([] when the Build Plan lists none). */
export type Plan = {
  readonly worklog: ProjectPath
  readonly from: WorklogFrom
  readonly tasks: readonly Task[]
}

/**
 * One list item of the worklog's review section (HUD ADR 0009), for display only: its first
 * backticked `<path>:<line|?>` location (null: it names none; the path with `./` dropped, the
 * line null for `?`), the first sentence after that location, and the whole item text, its
 * whitespace collapsed.
 */
export type ReviewNote = {
  readonly location: { readonly path: string; readonly line: number | null } | null
  readonly sentence: string
  readonly body: string
}

/**
 * The stream's position, mapped from journal.py's `position --json` and the artifacts it
 * names. `plan` is null when the stream has no worklog (or it could not be read); `criteria`
 * is empty when no PRD is named or it lists none; `reviewNotes` is empty when there is no
 * worklog or its review section lists no item.
 */
export type Position = {
  readonly stream: StreamName
  readonly version: number
  readonly lifecycle: Lifecycle
  /** Null when the stream has entered no phase yet. */
  readonly current: CurrentPhase | null
  readonly phases: Readonly<Record<Phase, PhaseMark>>
  /** Newest first. */
  readonly decisions: readonly Decision[]
  readonly plan: Plan | null
  readonly lastVerify: Verify | null
  readonly design: Design
  readonly publish: PublishAuthorization
  readonly criteria: readonly Criterion[]
  readonly lastVerdict: Verdict | null
  /** Each finding key's current state, folded by journal.py (shipgate ADR 0014); {} when none was recorded. */
  readonly dispositions: Readonly<Record<string, FoldedDisposition>>
  /** The ranking and signals values `position` prints (HUD ADR 0007, amended). */
  readonly trace: Trace
  /** The items of the worklog's review section, in worklog order (HUD ADR 0009); [] when none. */
  readonly reviewNotes: readonly ReviewNote[]
}

/** How the session is bound to its stream: it wrote to it (`Session`), or a checkout's branch names it (`Branch`). */
export type BindingVia = 'Session' | 'Branch'

/**
 * What the band and the pane show. `Off`: no journaled project (the hooks read any other kind
 * as journaled). `NoJournalScript`: a journaled project, but journal.py was not found.
 * `Unbound`: the session drives no stream; `nearby` are the live streams the checkout names.
 * `Bound`: the session's stream. `Failed`: the last refresh could not read the journal; the
 * text is built from `failure` when drawn (`failureText`); `stale` is the position shown
 * before it, null when none. `Outdated`: journal.py is older than the shipgate this HUD
 * needs, so the HUD reads nothing and the publish gate is off; `sign` is how the last
 * refresh showed it, drawn as the pane's detail line (`outdatedText`).
 *
 * Stored under the shape tag `shipgate-hud.view-v6`: v5's `Position` has no `reviewNotes`
 * and its folded dispositions no `label`, so a v5 value reads as absent and the next refresh
 * derives it again (v4's `Position` has no `dispositions` and its `Trace` carries `isLogCut`;
 * v3's `Position` has no `trace`; v2's `Failed` could hold the removed `Unsupported` failure).
 */
export type HudView =
  | { readonly kind: 'Off' }
  | { readonly kind: 'NoJournalScript' }
  | { readonly kind: 'Unbound'; readonly nearby: readonly StreamName[] }
  | { readonly kind: 'Bound'; readonly via: BindingVia; readonly position: Position }
  | { readonly kind: 'Failed'; readonly failure: RefreshFailure; readonly stale: Position | null }
  | { readonly kind: 'Outdated'; readonly sign: OutdatedSign }

// ---------------------------------------------------------------------------------------
// ReviewState v2: the captured review rounds, the user's marks and ticks
// ---------------------------------------------------------------------------------------

/** The review workflow's severities, most severe first. */
export type Severity = 'BLOCKER' | 'HIGH' | 'MEDIUM' | 'LOW'

/** A finding's severity: one of the known four (any case on the wire), or another label as given, control characters out. */
export type FindingSeverity =
  | { readonly kind: 'known'; readonly severity: Severity }
  | { readonly kind: 'other'; readonly label: string }

/** A file's regression-risk label, as the review workflow's `fileRisk` argument names it. */
export type RiskLabel = 'top' | 'high' | 'mid' | 'low'

/** How a survivor was checked (review-workflow.js): its refuters held, some died, it was over the cap, or it was not targeted. */
export type Verification = 'held' | 'refuters-died' | 'unverified-cap' | 'not-targeted'

/** The fields every finding variant carries. `confidence` is null when the return's is not a finite number; `line` when the finding names none; `risk` when its file has no label. */
export type FindingCore = {
  readonly severity: FindingSeverity
  readonly confidence: number | null
  readonly file: string
  readonly line: number | null
  readonly summary: string
  readonly risk: RiskLabel | null
}

/** A refuter vote, the return's `quorum` text (`<refuting>/<asked>`) parsed: how many refuters counted as refuting, of how many asked. */
export type Quorum = {
  readonly refuting: number
  readonly asked: number
}

/** A finding that survived its refuters. */
export type SurvivorFinding = FindingCore & {
  readonly kind: 'survivor'
  readonly lenses: readonly string[]
  readonly verification: Verification
  readonly quorum: Quorum
}

/** A finding its refuters killed, lifted from the return's `killed[].finding`, with that entry's `quorum`. */
export type KilledFinding = FindingCore & {
  readonly kind: 'killed'
  readonly lenses: readonly string[]
  readonly quorum: Quorum
}

/** A finding under the confidence floor: never sent to refuters. */
export type BelowFloorFinding = FindingCore & {
  readonly kind: 'below-floor'
}

/** The user's word on a survivor, pressed in the pane. */
export type ReviewMark = 'accepted' | 'killed'

/** A survivor with the user's mark on it (null: none yet), so a mark stays with its finding. */
export type BoardSurvivor = {
  readonly finding: SurvivorFinding
  readonly mark: ReviewMark | null
}

/** The return's `counts`, the producer's keys; a key the return did not carry is null (drawn `?`). */
export type ReviewCounts = {
  readonly found: number | null
  readonly deduped: number | null
  readonly candidates: number | null
  readonly refuters: number | null
  readonly unverified: number | null
  readonly survivors: number | null
  readonly killed: number | null
}

/** The return's `coverage`: the refuter counts the board draws; null when the return did not carry one. */
export type ReviewCoverage = {
  readonly refutersRequested: number | null
  readonly refutersReported: number | null
  readonly unverified: number | null
}

/** The review workflow's return as the Review tab draws it, stamped with the stream it was captured under (null: none). */
export type ReviewBoard = {
  readonly stream: StreamName | null
  /** The round within its stream: 1 for the first return captured for it, then one more each time. */
  readonly round: number
  readonly runId: string | null
  readonly at: IsoTime
  readonly counts: ReviewCounts
  readonly coverage: ReviewCoverage
  readonly survivors: readonly BoardSurvivor[]
  readonly killed: readonly KilledFinding[]
  readonly belowFloor: readonly BelowFloorFinding[]
  readonly lensesRun: readonly string[]
  /** The return's `aborted` reason when the run stopped early; null otherwise. */
  readonly aborted: string | null
}

/** Which round the Review tab shows open: the newest, none (every round folded), or the one `id` names. */
export type OpenRound =
  | { readonly kind: 'newest' }
  | { readonly kind: 'folded' }
  | { readonly kind: 'round'; readonly id: RoundId }

/** The user's own word on a criterion, over the journal's: ticked (`on`) or unticked (`off`), made against the verdict `seq` (null: no verdict). */
export type TickOverride = {
  readonly state: 'on' | 'off'
  readonly seq: EventSeq | null
}

/** The user's tick on one criterion of one stream (null: a board captured with no stream). */
export type TickEntry = {
  readonly stream: StreamName | null
  readonly criterion: CriterionId
  readonly override: TickOverride
}

/**
 * The captured review rounds, newest first, at most five per stream, each holding its marks;
 * the tick overrides, at most one per stream and criterion (a criterion with no entry shows
 * the journal's status); and the open round.
 */
export type ReviewState = {
  readonly boards: readonly ReviewBoard[]
  readonly ticks: readonly TickEntry[]
  readonly open: OpenRound
}

// ---------------------------------------------------------------------------------------
// The context line (HUD ADR 0012): the session's context from the engine, the cap from shipgate
// ---------------------------------------------------------------------------------------

/**
 * The handoff cap, as `status --json` prints `settings.handoff.tokens` (shipgate 0.56.0).
 * `Tokens`: the cap in tokens, an integer above 0. `Off`: the `handoff` setting is `off`
 * (`tokens` null). `Unknown`: a shipgate that prints no `tokens` (older than 0.56.0), or no
 * status brief decoded yet. The context line has a cap part for `Tokens` only.
 */
export type HandoffCap =
  | { readonly kind: 'Unknown' }
  | { readonly kind: 'Off' }
  | { readonly kind: 'Tokens'; readonly tokens: number }

/**
 * The session's context as the engine reports it (`$.session.usage()`'s and `session.measure`'s
 * `context`). `tokens`: the input tokens the last main-thread response was answered over, 0 or
 * more; null until the first response of the live window (a fresh session, or one just
 * compacted). `window`: the context window of the session's model, in tokens, above 0. The
 * decoder reads it as a guard only (no window above 0: no figures); the context line does not
 * show it (HUD ADR 0012, amendment of 2026-12-13).
 */
export type ContextFigures = {
  readonly tokens: number | null
  readonly window: number
}

// ---------------------------------------------------------------------------------------
// The usage windows (HUD ADR 0013): the account's rate-limit windows from the engine
// ---------------------------------------------------------------------------------------

/** The windows the HUD can name: the engine's `five_hour`, `seven_day` and a gateway's `spend_limit`. */
export type UsageKind = 'FiveHour' | 'SevenDay' | 'SpendLimit'

/**
 * One usage window's reading, stored under its kind (`UsageWindows`). `percent`: the share
 * used, a finite number 0 or more (past 100 on an exceeded spend limit). `resetsAt`: when the
 * window resets, in epoch milliseconds; null when the engine gave none, or one that does not
 * parse.
 */
export type UsageReading = {
  readonly percent: number
  readonly resetsAt: number | null
}

/**
 * The usage windows of the engine's last reading, at most one per kind: the kind is the key.
 * `{}`: none. The order the HUD shows them in is the view's (`views.tsx`), not stored.
 */
export type UsageWindows = { readonly [K in UsageKind]?: UsageReading }

/**
 * The pane's header line (HUD ADR 0013): the context part and the usage parts, and whether it
 * draws in the warning colour (the context at or past the cap, or a window at 100% or more).
 */
export type PaneHeader = {
  readonly text: string
  readonly isWarning: boolean
}

// ---------------------------------------------------------------------------------------
// Values the hooks share that are never stored
// ---------------------------------------------------------------------------------------

/**
 * The tags of a `<task-notification>` user turn; `result` is the parsed JSON, null when absent
 * or unparsable. `status` stays text: the engine types a notification's status as a string
 * (`completed`, `failed`, `killed`, or another word its producer wrote).
 */
export type TaskNotification = {
  readonly toolUseId: string | null
  readonly taskId: string | null
  readonly status: string | null
  readonly summary: string | null
  /** The `<output-file>` the engine names: the task's full output, where a long result is kept whole. */
  readonly outputFile: string | null
  readonly result: unknown
}

/** The pane's tabs. */
export type Tab = 'flow' | 'plan' | 'design' | 'review'

declare module 'claude-code' {
  interface PluginState {
    'shipgate-hud': {
      /** What the band and the pane show; replaces v1's `position`, `lastError` and `isJournaled`. */
      view: Shaped<HudView>
      tab: Tab | null
      /** The Design section open in the pane; null means the first one. */
      designOpen: string | null
      /** The review rounds captured this session, with the user's marks and ticks. */
      review: Shaped<ReviewState>
      /** The sidecar's `version` when it is higher than the one this HUD knows; null otherwise (and with no project). */
      sidecarVersion: number | null
      /**
       * The session's context figures from the engine (HUD ADR 0012); null: none (the view is
       * `Off`, no read yet, or the engine gave none). Stored under the shape tag
       * `shipgate-hud.context-v1`.
       */
      context: Shaped<ContextFigures | null>
      /**
       * The handoff cap from the last decoded status brief; `Unknown` before one. A failed or
       * outdated status read keeps it. Stored under the shape tag `shipgate-hud.cap-v1`.
       */
      cap: Shaped<HandoffCap>
      /**
       * The account's usage windows from the engine's last reading (HUD ADR 0013), at most one
       * per kind; `{}`: none (the view is `Off`, no read yet, off a subscription). Stored under
       * the shape tag `shipgate-hud.usage-v1`.
       */
      usage: Shaped<UsageWindows>
      /**
       * The pane's header line as the last line sync computed it, with the clock's time for
       * the reset times (HUD ADR 0013); null: none (the view is `Off`, or neither a figure nor a
       * window). Written
       * only when it changes. Stored under the shape tag `shipgate-hud.header-v1`.
       */
      header: Shaped<PaneHeader | null>
    }
  }
}
